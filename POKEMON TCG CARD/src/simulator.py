"""Simulator Pokémon TCG (versi disederhanakan) — environment untuk Reinforcement Learning.

Aturan yang dimodelkan: Prize (1 / ex 2 / Mega ex 3), Weakness ×2, Resistance −30, evolusi, retreat,
Trainer draw/search/accel/heal/switch/gust, pemain pertama tanpa draw/Supporter/serangan di giliran 1.
Penyederhanaan: tipe energi diabaikan (hanya jumlah), Tool & Stadium tidak dimodelkan, efek tambahan
serangan diabaikan. Lihat bagian Limitation di notebook.

Pemakaian:
    from src import simulator as sim
    sim.load_data("artifacts/cards_clean.csv", "artifacts/attacks_clean.csv")
    hasil = sim.play_match(deck1, deck2, policy1, policy2, random.Random(0))
"""
from __future__ import annotations

import os
import random

import numpy as np
import pandas as pd

MAX_TURNS = 60        # batas giliran global (30 per pemain)
MAX_BENCH = 5

# Tabel pencarian yang diisi oleh load_data() (diperbarui di tempat agar impor "from ... import CARD" tetap valid)
CARD: dict = {}            # Card ID -> dict kolom df_cards
ATTACKS: dict = {}         # Card ID -> [(damage, biaya), ...] urut damage menurun (hanya serangan ber-damage)
MIN_COST: dict = {}        # Card ID -> biaya serangan termurah
TOP_COST: dict = {}        # Card ID -> biaya serangan terkuat
BASIC_ENERGY: dict = {}    # elemen -> Card ID Basic Energy
DF_CARDS = None            # DataFrame kartu (dipakai deck_builder)


def load_data(cards, attacks) -> int:
    """Isi tabel pencarian dari cards_clean.csv & attacks_clean.csv (path atau DataFrame). Return jumlah kartu."""
    global DF_CARDS
    df_cards = pd.read_csv(cards) if isinstance(cards, (str, os.PathLike)) else cards
    attacks_tbl = pd.read_csv(attacks) if isinstance(attacks, (str, os.PathLike)) else attacks
    DF_CARDS = df_cards
    for d in (CARD, ATTACKS, MIN_COST, TOP_COST, BASIC_ENERGY):
        d.clear()
    CARD.update(df_cards.set_index("Card ID").to_dict("index"))
    dmg_att = attacks_tbl[attacks_tbl["dmg"] > 0]
    for cid, grp in dmg_att.groupby("Card ID"):
        lst = sorted(zip(grp["dmg"].astype(int), grp["cost_total"].astype(int)), reverse=True)
        ATTACKS[cid] = lst
        MIN_COST[cid] = min(c for _, c in lst)
        TOP_COST[cid] = lst[0][1]
    BASIC_ENERGY.update({r["Type_Full"]: cid for cid, r in sorted(CARD.items(), reverse=True) if r["Stage"] == "Basic Energy"})  # reprint: ID terkecil
    return len(CARD)


class Mon:
    """Pokémon yang sedang berada di arena (Active/Bench)."""
    __slots__ = ("cid", "name", "max_hp", "hp", "energy", "played", "evolved_turn", "type", "weak", "res", "retreat")

    def __init__(self, cid, turn):
        self._load(cid)
        self.hp = self.max_hp
        self.energy = 0
        self.played = turn
        self.evolved_turn = -1

    def _load(self, cid):
        d = CARD[cid]
        self.cid, self.name = cid, d["Card Name"]
        self.max_hp, self.type = int(d["HP"]), d["Type_Full"]
        self.weak, self.res, self.retreat = d["Weakness_Full"], d["Resistance_Full"], int(d["Retreat"])

    def evolve(self, cid, turn):
        taken = self.max_hp - self.hp
        self._load(cid)
        self.hp = max(10, self.max_hp - taken)
        self.evolved_turn = turn


def can_attack(m):
    return m.energy >= MIN_COST.get(m.cid, 999)


def best_attack(m):
    for dmg, cost in ATTACKS.get(m.cid, ()):
        if cost <= m.energy:
            return dmg, cost
    return None


USE_WEAKNESS = True
DECK_SAFETY = 12   # pemain tidak memainkan efek draw bila sisa deck <= batas ini (hindari deck-out sendiri)


def set_weakness(flag: bool) -> None:
    """Nyalakan/matikan efek Weakness & Resistance (untuk uji penyebab/ablation)."""
    global USE_WEAKNESS
    USE_WEAKNESS = bool(flag)


def calc_damage(att, dmg, defender):
    if USE_WEAKNESS:
        if att.type == defender.weak:
            dmg *= 2
        elif att.type == defender.res:
            dmg = max(0, dmg - 30)
    return dmg


class Player:
    def __init__(self, deck_ids, rng):
        self.deck0, self.rng = list(deck_ids), rng
        self.deck, self.hand, self.prizes, self.discard = [], [], [], []
        self.active, self.bench = None, []
        self.mulligans = self.kos = self.dmg_dealt = 0
        self.win_reason = None

    @property
    def taken(self):
        return 6 - len(self.prizes)

    def setup(self):
        while True:
            deck = self.deck0[:]
            self.rng.shuffle(deck)
            hand = deck[:7]
            if any(CARD[c]["Stage"] == "Basic Pokémon" for c in hand):
                break
            self.mulligans += 1
            if self.mulligans > 100:
                raise ValueError("Deck tidak punya Basic Pokémon")
        self.hand, self.prizes, self.deck = hand, deck[7:13], deck[13:]
        basics = sorted([c for c in hand if CARD[c]["Stage"] == "Basic Pokémon"],
                        key=lambda c: (CARD[c]["max_damage"], CARD[c]["HP"]), reverse=True)
        self.hand.remove(basics[0])
        self.active = Mon(basics[0], 0)
        for c in basics[1:1 + MAX_BENCH]:
            self.hand.remove(c)
            self.bench.append(Mon(c, 0))


def mons(p):
    return [p.active] + p.bench


def take_energy_from_deck(p):
    for i in range(len(p.deck) - 1, -1, -1):
        if CARD[p.deck[i]]["Kind"] == "Energy":
            return CARD[p.deck.pop(i)]["energy_value"]
    return 0


def choose_energy_target(me, action):
    need = [m for m in mons(me) if m.energy < TOP_COST.get(m.cid, 0)]
    if not need:
        return me.active
    if action == 1:  # Setup: bangun Pokémon di bench lebih dulu
        bench_need = [m for m in need if m is not me.active]
        if bench_need:
            return max(bench_need, key=lambda m: CARD[m.cid]["max_damage"])
    return me.active if me.active in need else max(need, key=lambda m: CARD[m.cid]["max_damage"])


def swap_active(me, new):
    me.bench.remove(new)
    me.bench.append(me.active)
    me.active = new


def trainer_priority(d, action):
    if action == 0:   # Aggro
        return 3 * d["eff_gust"] + 2 * d["eff_energy_accel"] + d["eff_search_energy"] + d["eff_draw"]
    if action == 1:   # Setup
        return 3 * d["eff_draw"] + 3 * d["eff_search"] + 2 * d["eff_search_energy"] + d["eff_energy_accel"]
    return 3 * d["eff_heal"] + 3 * d["eff_switch"] + d["eff_draw"]   # Defensive


def play_trainer(me, opp, d, is_supporter):
    used = False
    if d["eff_draw"] and len(me.deck) > DECK_SAFETY:
        for _ in range(min(3 if is_supporter else 2, len(me.deck))):
            me.hand.append(me.deck.pop())
        used = True
    if d["eff_search"]:
        evo_need = {m.name for m in mons(me)}
        pool = [c for c in me.deck if CARD[c]["Kind"] == "Pokémon"]
        evo = [c for c in pool if CARD[c]["Previous stage"] in evo_need]
        pick = evo[0] if evo else (max(pool, key=lambda c: CARD[c]["HP"]) if pool else None)
        if pick is not None:
            me.deck.remove(pick); me.hand.append(pick); me.rng.shuffle(me.deck); used = True
    if d["eff_search_energy"]:
        got = 0
        for c in list(me.deck):
            if CARD[c]["Kind"] == "Energy" and got < 2:
                me.deck.remove(c); me.hand.append(c); got += 1
        if got:
            me.rng.shuffle(me.deck); used = True
    if d["eff_energy_accel"]:
        e = take_energy_from_deck(me)
        if e:
            choose_energy_target(me, 0).energy += e; used = True
    if d["eff_heal"]:
        hurt = [m for m in mons(me) if m.hp < m.max_hp]
        if hurt:
            m = min(hurt, key=lambda x: x.hp)
            m.hp = min(m.max_hp, m.hp + 40); used = True
    if d["eff_switch"]:
        ready = [m for m in me.bench if can_attack(m)]
        if ready and not can_attack(me.active):
            swap_active(me, max(ready, key=lambda m: m.hp)); used = True
    if d["eff_gust"] and opp.bench:
        atk = best_attack(me.active)
        if atk:
            target = min(opp.bench, key=lambda m: m.hp)
            if calc_damage(me.active, atk[0], target) >= target.hp and \
               calc_damage(me.active, atk[0], opp.active) < opp.active.hp:
                opp.bench.remove(target); opp.bench.append(opp.active); opp.active = target; used = True
    return used


def take_turn(me, opp, my_turn, action, opening=False):
    """Satu giliran penuh. Return 'win' / 'lose' / None.
    opening=True = giliran pertama pemain yang jalan duluan: tidak draw, tidak boleh Supporter, tidak boleh menyerang."""
    if not opening:
        if not me.deck:
            return "lose"                               # deck-out
        me.hand.append(me.deck.pop())

    # 1) Ability Pokémon (draw / energy acceleration)
    drawn, accel_done = 0, False
    for m in mons(me):
        d = CARD[m.cid]
        if d["ab_draw"] and drawn < 2 and len(me.deck) > DECK_SAFETY:
            me.hand.append(me.deck.pop()); drawn += 1
        if d["ab_accel"] and not accel_done:
            e = take_energy_from_deck(me)
            if e:
                choose_energy_target(me, action).energy += e; accel_done = True

    # 2) Taruh Basic Pokémon ke Bench
    for c in [c for c in me.hand if CARD[c]["Stage"] == "Basic Pokémon"]:
        if len(me.bench) >= MAX_BENCH:
            break
        me.hand.remove(c); me.bench.append(Mon(c, my_turn))

    # 3) Evolusi (tidak di giliran pertama, tidak di Pokémon yang baru dimainkan)
    if my_turn >= 2:
        for c in [c for c in me.hand if CARD[c]["Stage"] in ("Stage 1 Pokémon", "Stage 2 Pokémon")]:
            prev = CARD[c]["Previous stage"]
            for m in mons(me):
                if m.name == prev and m.played < my_turn and m.evolved_turn != my_turn:
                    me.hand.remove(c); m.evolve(c, my_turn); break

    # 4) Pasang 1 Energy dari tangan
    energies = [c for c in me.hand if CARD[c]["Kind"] == "Energy"]
    if energies:
        c = max(energies, key=lambda x: CARD[x]["energy_value"])
        me.hand.remove(c)
        choose_energy_target(me, action).energy += CARD[c]["energy_value"]

    # 5) Trainer (Item bebas, maks 1 Supporter) — urutan prioritas ditentukan oleh strategi
    trainers = [c for c in me.hand if CARD[c]["Stage"] in ("Item", "Supporter")]
    trainers.sort(key=lambda c: -trainer_priority(CARD[c], action))
    supporter_used = False
    for c in trainers:
        d = CARD[c]
        sup = d["Stage"] == "Supporter"
        if sup and (supporter_used or opening):
            continue
        if play_trainer(me, opp, d, sup):
            me.hand.remove(c); me.discard.append(c)
            supporter_used = supporter_used or sup

    # 6) Retreat
    a = me.active
    ready = [m for m in me.bench if can_attack(m)]
    if ready and a.energy >= a.retreat:
        stuck = not can_attack(a)
        hurt = action == 2 and a.hp <= 0.5 * a.max_hp
        if stuck or hurt:
            a.energy -= a.retreat
            swap_active(me, max(ready, key=lambda m: m.hp))

    # 7) Serangan
    if opening:
        return None
    atk = best_attack(me.active)
    if atk is None:
        return None
    dmg = calc_damage(me.active, atk[0], opp.active)
    opp.active.hp -= dmg
    me.dmg_dealt += dmg
    if opp.active.hp <= 0:
        me.kos += 1
        for _ in range(min(CARD[opp.active.cid]["prize_value"], len(me.prizes))):
            me.hand.append(me.prizes.pop())
        if not me.prizes or not opp.bench:
            me.win_reason = "prizes" if not me.prizes else "no_bench"
            return "win"
        nxt = max(opp.bench, key=lambda m: (can_attack(m), m.hp))
        opp.bench.remove(nxt)
        opp.active = nxt
    return None


def play_match(deck1, deck2, pol1, pol2, rng, p1_first=None, max_turns=MAX_TURNS):
    players = [Player(deck1, rng), Player(deck2, rng)]
    for p in players:
        p.setup()
    pols = [pol1, pol2]
    for pl in pols:
        if hasattr(pl, "begin"):
            pl.begin()
    first = (rng.random() < 0.5) if p1_first is None else p1_first
    order = [0, 1] if first else [1, 0]
    my_turn, outcome, turns = [0, 0], None, 0
    for t in range(max_turns):
        i = order[t % 2]
        me, opp = players[i], players[1 - i]
        my_turn[i] += 1
        action = pols[i].act(me, opp, my_turn[i])
        res = take_turn(me, opp, my_turn[i], action, opening=(t == 0))
        turns = t + 1
        if res == "win":
            outcome = i; break
        if res == "lose":
            outcome = 1 - i; players[1 - i].win_reason = "deck_out"; break
    if outcome is None:  # batas giliran: pemenang = Prize terbanyak
        t1, t2 = players[0].taken, players[1].taken
        outcome = 0 if t1 > t2 else 1 if t2 > t1 else -1
    for i, pl in enumerate(pols):
        if hasattr(pl, "finish"):
            pl.finish("win" if outcome == i else "draw" if outcome == -1 else "lose", players[i], players[1 - i])
    reason = players[outcome].win_reason if outcome >= 0 else "draw"
    if outcome >= 0 and reason is None:
        reason = "turn_limit"
    return {"winner": outcome, "turns": turns, "p1_first": first, "reason": reason,
            "taken1": players[0].taken, "taken2": players[1].taken}


def simulate_series(deck1, deck2, pol1, pol2, n_games=100, seed=0):
    """Mainkan n_games pertandingan (pemain pertama bergantian). Return (ringkasan dict, DataFrame per game).
    deck1/deck2 = resep {card_id: qty}; pol1/pol2 = objek policy dengan method act(me, opp, my_turn)."""
    rng = random.Random(seed)
    d1, d2 = [], []
    for c, q in deck1.items():
        d1.extend([c] * q)
    for c, q in deck2.items():
        d2.extend([c] * q)
    rows = [play_match(d1, d2, pol1, pol2, rng, p1_first=(g % 2 == 0)) for g in range(n_games)]
    df = pd.DataFrame(rows)
    decided = df[df["winner"] >= 0]
    summary = {
        "n_games": n_games,
        "win_rate_deck1": float((decided["winner"] == 0).mean()) if len(decided) else float("nan"),
        "win_rate_deck2": float((decided["winner"] == 1).mean()) if len(decided) else float("nan"),
        "draw_rate": float((df["winner"] == -1).mean()),
        "avg_turns": float(df["turns"].mean()),
        "avg_prizes_deck1": float(df["taken1"].mean()),
        "avg_prizes_deck2": float(df["taken2"].mean()),
        "win_reasons": df.loc[df["winner"] >= 0, "reason"].value_counts().to_dict(),
    }
    return summary, df
