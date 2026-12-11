"""Agen Reinforcement Learning (Q-Learning) + baseline policy + fungsi training/evaluasi.

Policy = objek dengan method act(me, opp, my_turn) -> 0 (Aggro) / 1 (Setup) / 2 (Defensive).

Pemakaian:
    from src import agent as ag
    agent = ag.load_agent("artifacts/q_table.pkl")
"""
from __future__ import annotations

import pickle
import random
from collections import Counter

import numpy as np

from . import simulator as sim
from .simulator import can_attack, best_attack, calc_damage, play_match
from .deck_builder import ELEMENTS, perturb_deck, expand_deck

ACTION = {0: "Aggro", 1: "Setup", 2: "Defensive"}
DEFAULT_CFG = dict(state="ringkas", shape=0.25, alpha=0.05, gamma=0.97, eps_min=0.1)


# ------------------------------------------------------------------ baseline policy (aturan, bukan ML)
class RandomPolicy:
    def __init__(self, rng):
        self.rng = rng

    def act(self, me, opp, my_turn):
        return self.rng.choice((0, 1, 2))


class HeuristicPolicy:
    """Baseline aturan sederhana: setup di awal, defensif saat sekarat, selain itu agresif."""

    def act(self, me, opp, my_turn):
        a = me.active
        if my_turn <= 2:
            return 1
        if a.hp <= 0.4 * a.max_hp and any(can_attack(m) for m in me.bench):
            return 2
        return 0


class FixedPolicy:
    """Selalu memilih strategi yang sama (0=Aggro, 1=Setup, 2=Defensive)."""

    def __init__(self, action):
        self.action = action

    def act(self, me, opp, my_turn):
        return self.action


HEUR = HeuristicPolicy()
AGGRO = FixedPolicy(0)


# ------------------------------------------------------------------ state & agen
def hp_bin(m):
    r = m.hp / m.max_hp
    return 0 if r <= 0.33 else 1 if r <= 0.66 else 2


def _core(me, opp):
    a, o = me.active, opp.active
    atk_o, atk_me = best_attack(o), best_attack(a)
    threat = int(atk_o is not None and calc_damage(o, atk_o[0], a) >= a.hp)
    ko_now = int(atk_me is not None and calc_damage(a, atk_me[0], o) >= o.hp)
    return a, threat, ko_now


def phase(my_turn):
    return 0 if my_turn <= 2 else 1 if my_turn <= 6 else 2


def q_state_ringkas(me, opp, my_turn):
    """State ringkas (144 kombinasi)."""
    a, threat, ko_now = _core(me, opp)
    return (int(can_attack(a)), hp_bin(a), int(any(can_attack(m) for m in me.bench)), threat, ko_now, phase(my_turn))


def q_state_kaya(me, opp, my_turn):
    """State lebih kaya (1.296 kombinasi): tambah ukuran Bench dan selisih Prize."""
    a, threat, ko_now = _core(me, opp)
    nb, diff = len(me.bench), me.taken - opp.taken
    return (int(can_attack(a)), hp_bin(a), 0 if nb == 0 else 1 if nb <= 2 else 2,
            int(any(can_attack(m) for m in me.bench)), 0 if diff < 0 else 1 if diff == 0 else 2,
            threat, ko_now, phase(my_turn))


STATE_FNS = {"ringkas": q_state_ringkas, "kaya": q_state_kaya}
STATE_COLS = {"ringkas": ["bisa_serang", "hp_active", "bench_siap", "ancaman_ko", "bisa_ko", "fase"],
              "kaya": ["bisa_serang", "hp_active", "bench", "bench_siap", "prize_diff", "ancaman_ko", "bisa_ko", "fase"]}


class QAgent:
    def __init__(self, rng, state_name="ringkas", alpha=0.1, gamma=0.97, eps=1.0, eps_min=0.1, eps_decay=0.999, shape=0.6):
        self.rng, self.state_name, self.state_fn = rng, state_name, STATE_FNS[state_name]
        self.alpha, self.gamma, self.shape = alpha, gamma, shape
        self.eps, self.eps_min, self.eps_decay = eps, eps_min, eps_decay
        self.q, self.visits, self.training, self.pending = {}, Counter(), True, None

    def qv(self, s):
        return self.q.setdefault(s, [0.0, 0.0, 0.0])

    def begin(self):
        self.pending = None

    def act(self, me, opp, my_turn):
        s = self.state_fn(me, opp, my_turn)
        diff = me.taken - opp.taken
        if self.training and self.pending is not None:
            ps, pa, pdiff = self.pending
            self._learn(ps, pa, self.shape * (diff - pdiff), s, False)
        qs = self.qv(s) if self.training else self.q.get(s, (0.0, 0.0, 0.0))   # evaluasi tidak boleh mengubah Q-table
        if self.training and self.rng.random() < self.eps:
            a = self.rng.randrange(3)
        else:
            m = max(qs)
            a = self.rng.choice([i for i in range(3) if qs[i] == m])
        if self.training:
            self.pending = (s, a, diff); self.visits[s] += 1
        return a

    def finish(self, outcome, me, opp):
        if self.training and self.pending is not None:
            ps, pa, pdiff = self.pending
            end = {"win": 1.0, "lose": -1.0, "draw": 0.0}[outcome]
            self._learn(ps, pa, self.shape * ((me.taken - opp.taken) - pdiff) + end, None, True)
        self.pending = None

    def _learn(self, s, a, r, s2, done):
        target = r if done else r + self.gamma * max(self.qv(s2))
        q = self.qv(s)
        q[a] += self.alpha * (target - q[a])


def save_agent(agent, path, config=None) -> None:
    with open(path, "wb") as f:
        pickle.dump({"q": agent.q, "visits": dict(agent.visits), "state_name": agent.state_name,
                     "state_cols": STATE_COLS[agent.state_name], "config": config}, f)


def load_agent(path, seed: int = 0):
    """Muat q_table.pkl menjadi agen greedy (tanpa eksplorasi) siap dipakai bertanding."""
    with open(path, "rb") as f:
        saved = pickle.load(f)
    agent = QAgent(random.Random(seed), state_name=saved["state_name"])
    agent.q, agent.training, agent.eps = saved["q"], False, 0.0
    agent.visits = Counter(saved.get("visits", {}))
    return agent


def explain_decision(agent, me, opp, my_turn: int) -> dict:
    """Untuk Streamlit: tunjukkan state, nilai-Q tiap aksi, dan aksi terpilih tanpa mengubah agen."""
    s = agent.state_fn(me, opp, my_turn)
    q = list(agent.q.get(s, [0.0, 0.0, 0.0]))
    return {"state": dict(zip(STATE_COLS[agent.state_name], s)), "q_values": {ACTION[i]: round(v, 3) for i, v in enumerate(q)},
            "action": ACTION[int(np.argmax(q))], "visits": int(agent.visits.get(s, 0))}


# ------------------------------------------------------------------ training & evaluasi
def training_decks(rng, manual_decks):
    """Variasi deck saat training: 50% deck manual, 50% variasi deck manual -> agen tidak menghafal 8 deck."""
    out = []
    for _ in range(2):
        e = rng.choice(ELEMENTS)
        out.append(manual_decks[e] if rng.random() < 0.5 else perturb_deck(manual_decks[e], e, rng, n_swaps=rng.randint(2, 12)))
    return out


def train_q_agent(episodes, cfg, manual_decks, seed=42):
    rng = random.Random(seed)
    agent = QAgent(rng, state_name=cfg["state"], alpha=cfg["alpha"], gamma=cfg["gamma"], shape=cfg["shape"],
                   eps_min=cfg["eps_min"], eps_decay=cfg["eps_min"] ** (1 / (0.7 * episodes)))
    results = []
    for _ in range(episodes):
        r1, r2 = training_decks(rng, manual_decks)
        res = play_match(expand_deck(r1), expand_deck(r2), agent, HEUR, rng)
        results.append(1.0 if res["winner"] == 0 else 0.5 if res["winner"] == -1 else 0.0)
        agent.eps = max(agent.eps_min, agent.eps * agent.eps_decay)
    agent.training, agent.eps = False, 0.0
    return agent, results


def eval_policy(make_pol, per_pair, seed, manual_decks, unseen=False):
    """Win rate policy vs heuristik di 64 pasang deck. unseen=True -> deck variasi yang tidak dipakai saat training.
    Deck dibuat dengan RNG terpisah sehingga semua policy dinilai pada deck yang SAMA (perbandingan berpasangan)."""
    rng, drng = random.Random(seed), random.Random(seed + 1)
    w = n = 0
    for e1 in ELEMENTS:
        for e2 in ELEMENTS:
            for g in range(per_pair):
                if unseen:
                    r1 = perturb_deck(manual_decks[e1], e1, drng, n_swaps=drng.randint(3, 12))
                    r2 = perturb_deck(manual_decks[e2], e2, drng, n_swaps=drng.randint(3, 12))
                else:
                    r1, r2 = manual_decks[e1], manual_decks[e2]
                res = play_match(expand_deck(r1), expand_deck(r2), make_pol(rng), HEUR, rng, p1_first=(g % 2 == 0))
                if res["winner"] >= 0:
                    w += res["winner"] == 0; n += 1
    p = w / n
    return p, 1.96 * (p * (1 - p) / n) ** 0.5, n
