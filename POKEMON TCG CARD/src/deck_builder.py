"""Deck builder berbasis aturan (BUKAN model ML) + generator variasi deck.

Resep deck = dict {card_id: jumlah}, total 60 kartu. Aturan: maks 4 salinan per nama kartu (selain Basic Energy),
maks 1 ACE SPEC, minimal 1 Basic Pokémon, rantai evolusi lengkap, minimal 8 Energy.

Pemakaian:
    from src import simulator as sim, deck_builder as db
    sim.load_data("artifacts/cards_clean.csv", "artifacts/attacks_clean.csv")
    db.init_pools()
    fire = db.build_deck_auto("Fire")
"""
from __future__ import annotations

import json
import random
from collections import Counter, defaultdict

import numpy as np
import pandas as pd

from . import simulator as sim
from .simulator import CARD, BASIC_ENERGY

ELEMENTS = ["Fire", "Water", "Grass", "Lightning", "Psychic", "Fighting", "Darkness", "Metal"]
UNIVERSAL_NAMES = ("Boss", "Professor", "Ciphermaniac", "Explorer", "Morty", "Colress", "Janine", "Bianca")
TYPE_SYMBOL = {"Grass": "{G}", "Fire": "{R}", "Water": "{W}", "Lightning": "{L}",
               "Psychic": "{P}", "Fighting": "{F}", "Darkness": "{D}", "Metal": "{M}"}

# Diisi oleh init_pools()
POKE_POOL: dict = {}      # elemen -> [Card ID Pokémon (tanpa duplikat nama)]
BASIC_POOL: dict = {}     # elemen -> [Card ID Basic Pokémon]
TRAINER_POOL: dict = {}   # elemen -> [(Card ID, utility)]
NAME_TO_IDS: defaultdict = defaultdict(list)
_DF = None                # df_cards + kolom power_score
_READY = False


def init_pools(force: bool = False) -> None:
    """Bangun kolam kandidat per elemen. Panggil sekali setelah sim.load_data()."""
    global _DF, _READY
    if _READY and not force:
        return
    assert sim.DF_CARDS is not None, "Panggil simulator.load_data() terlebih dahulu"
    df_cards = sim.DF_CARDS.copy()
    df_cards["power_score"] = np.where(
        df_cards["Kind"] == "Pokémon",
        df_cards["HP"] * 0.4 + df_cards["max_damage"] * 0.6 + df_cards["damage_efficiency"] * 0.5
        + df_cards["has_ability"] * 45 + (df_cards["ab_draw"] + df_cards["ab_accel"]) * 30
        - df_cards["min_attack_cost"] * 15, 0.0)
    for cid, v in zip(df_cards["Card ID"], df_cards["power_score"]):
        CARD[cid]["power_score"] = v
    _DF = df_cards
    for d in (POKE_POOL, BASIC_POOL, TRAINER_POOL, NAME_TO_IDS):
        d.clear()
    tr_all = df_cards[df_cards["Stage"].isin(["Item", "Supporter"]) & df_cards["Card Name"].apply(is_universal_trainer)]
    for el in ELEMENTS:
        p = df_cards[(df_cards["Kind"] == "Pokémon") & df_cards["Type_Full"].isin([el, "Colorless"])]
        p = p.sort_values(["power_score", "Card ID"], ascending=[False, True]).drop_duplicates("Card Name")
        POKE_POOL[el] = p["Card ID"].tolist()
        BASIC_POOL[el] = p[p["Stage"] == "Basic Pokémon"]["Card ID"].tolist()
        t = tr_all.copy()
        t["utility"] = t.apply(lambda r: trainer_utility(r, el), axis=1)
        t = t[t["utility"] > 0].sort_values(["utility", "Card ID"], ascending=[False, True]).drop_duplicates("Card Name")
        TRAINER_POOL[el] = list(zip(t["Card ID"], t["utility"]))
    for cid, d in sorted(CARD.items()):
        NAME_TO_IDS[d["Card Name"]].append(cid)
    _READY = True


def is_universal_trainer(name):
    if ("'s " in name or "’s " in name) and not name.startswith(UNIVERSAL_NAMES):
        return False
    return True


def trainer_utility(row, element):
    txt_ = str(row["effect_text"])
    sym = TYPE_SYMBOL.get(element, "")
    other = [s for t, s in TYPE_SYMBOL.items() if t != element]
    synergy = 30 if sym and sym in txt_ else (-100 if any(s in txt_ for s in other) else 0)
    return (row["eff_draw"] * 40 + row["eff_search"] * 40 + row["eff_search_energy"] * 30
            + row["eff_energy_accel"] * 35 + row["eff_switch"] * 20 + row["eff_gust"] * 20
            + row["eff_heal"] * 10 + (row["Stage"] == "Item") * 15 + synergy)


def validate_deck(recipe):
    """Return list masalah (kosong = valid)."""
    problems, per_name = [], Counter()
    for c, q in recipe.items():
        per_name[CARD[c]["Card Name"]] += q if CARD[c]["Stage"] != "Basic Energy" else 0
    total = sum(recipe.values())
    if total != 60:
        problems.append(f"total {total} != 60")
    if any(v > 4 for v in per_name.values()):
        problems.append("ada kartu >4 salinan")
    if sum(q for c, q in recipe.items() if CARD[c]["is_ace"]) > 1:
        problems.append("ACE SPEC > 1")
    if not any(CARD[c]["Stage"] == "Basic Pokémon" for c in recipe):
        problems.append("tidak ada Basic Pokémon")
    return problems


def build_deck_auto(element, n_pokemon=16, n_trainer=30):
    recipe, per_name, ace = {}, Counter(), [False]

    def add(cid, max_qty):
        d = CARD[cid]; nm = d["Card Name"]
        q = min(max_qty, 4 - per_name[nm])
        if d["is_ace"]:
            if ace[0]:
                return 0
            q = min(q, 1)
        if q <= 0:
            return 0
        recipe[cid] = recipe.get(cid, 0) + q; per_name[nm] += q
        ace[0] = ace[0] or bool(d["is_ace"])
        return q

    pool = _DF[_DF["Card ID"].isin(POKE_POOL[element])]
    by_stage = lambda s: pool[pool["Stage"] == s]
    n_poke = 0
    for _, evo in pool[pool["Stage"].isin(["Stage 1 Pokémon", "Stage 2 Pokémon"])].sort_values(["power_score", "Card ID"], ascending=[False, True]).iterrows():
        if evo["Stage"] == "Stage 1 Pokémon":
            b = by_stage("Basic Pokémon")[by_stage("Basic Pokémon")["Card Name"] == evo["Previous stage"]]
            if len(b):
                n_poke += add(b.iloc[0]["Card ID"], 4) + add(evo["Card ID"], 3); break
        else:
            s1 = by_stage("Stage 1 Pokémon")[by_stage("Stage 1 Pokémon")["Card Name"] == evo["Previous stage"]]
            if len(s1):
                b = by_stage("Basic Pokémon")[by_stage("Basic Pokémon")["Card Name"] == s1.iloc[0]["Previous stage"]]
                if len(b):
                    n_poke += add(b.iloc[0]["Card ID"], 4) + add(s1.iloc[0]["Card ID"], 2) + add(evo["Card ID"], 3); break
    for cid in BASIC_POOL[element]:
        if n_poke >= n_pokemon:
            break
        n_poke += add(cid, min(3, n_pokemon - n_poke))
    n_tr = 0
    for cid, _ in TRAINER_POOL[element]:
        if n_tr >= n_trainer:
            break
        n_tr += add(cid, min(4, n_trainer - n_tr))
    e_id = BASIC_ENERGY[element]
    recipe[e_id] = 60 - sum(recipe.values())
    return recipe


def finalize_deck(counts, element, rng, energy_target=13):
    """Ubah {card_id: qty} (tanpa Basic Energy) menjadi resep 60 kartu yang valid."""
    cap = 60 - max(8, energy_target)
    counts = {c: q for c, q in counts.items() if q > 0 and CARD[c]["Kind"] != "Energy"}
    per_name, ace, clipped = Counter(), 0, {}
    for c, q in counts.items():
        nm = CARD[c]["Card Name"]
        q = min(q, 4 - per_name[nm])
        if CARD[c]["is_ace"]:
            q = min(q, 1 - ace); ace += max(q, 0)
        if q > 0:
            clipped[c] = q; per_name[nm] += q
    counts = clipped

    def fix_structure():
        if not any(CARD[c]["Stage"] == "Basic Pokémon" for c in counts):
            c = rng.choice(BASIC_POOL[element]); counts[c] = counts.get(c, 0) + 2
        for c in list(counts):
            prev = CARD[c]["Previous stage"]
            if CARD[c]["Stage"] in ("Stage 1 Pokémon", "Stage 2 Pokémon") and isinstance(prev, str):
                if not any(CARD[x]["Card Name"] == prev for x in counts):
                    cands = [x for x in NAME_TO_IDS.get(prev, []) if CARD[x]["Kind"] == "Pokémon"]
                    if cands:
                        counts[cands[0]] = max(2, min(3, counts[c]))
                    else:
                        del counts[c]

    for _ in range(4):
        fix_structure()
        total = sum(counts.values())
        while total > cap:
            drop = rng.choice([c for c in counts for _ in range(counts[c])])
            counts[drop] -= 1
            if counts[drop] == 0:
                del counts[drop]
            total -= 1
        fix_structure()
        if sum(counts.values()) <= cap:
            break
    while sum(counts.values()) > 60 - 8:         # pengaman: minimal 8 Energy
        drop = rng.choice([c for c in counts for _ in range(counts[c])])
        counts[drop] -= 1
        if counts[drop] == 0:
            del counts[drop]
    guard = 0
    while sum(counts.values()) < cap and guard < 200:
        guard += 1
        if rng.random() < 0.55 and TRAINER_POOL[element]:
            c = rng.choice(TRAINER_POOL[element])[0]
        else:
            c = rng.choice(BASIC_POOL[element])
        nm = CARD[c]["Card Name"]
        used = sum(q for x, q in counts.items() if CARD[x]["Card Name"] == nm)
        if used >= 4 or (CARD[c]["is_ace"] and any(CARD[x]["is_ace"] for x in counts)):
            continue
        counts[c] = counts.get(c, 0) + 1
    recipe = dict(counts)
    recipe[BASIC_ENERGY[element]] = 60 - sum(counts.values())
    return recipe


def random_deck(element, rng):
    counts = Counter()
    for _ in range(rng.randint(2, 4)):                      # lini evolusi / Pokémon utama
        c = rng.choice(POKE_POOL[element])
        counts[c] += rng.randint(1, 4 if CARD[c]["Stage"] == "Basic Pokémon" else 3)
    for _ in range(rng.randint(1, 3)):                      # Basic tambahan
        counts[rng.choice(BASIC_POOL[element])] += rng.randint(1, 3)
    for _ in range(rng.randint(4, 9)):                      # Trainer
        if TRAINER_POOL[element]:
            counts[rng.choice(TRAINER_POOL[element])[0]] += rng.randint(1, 4)
    return finalize_deck(dict(counts), element, rng, energy_target=rng.randint(9, 16))


def perturb_deck(recipe, element, rng, n_swaps=8):
    """Variasi deck: ganti n_swaps salinan kartu non-energi dengan kartu acak dari kolam elemen yang sama.
    Menghasilkan deck yang kekuatannya mirip deck asal tetapi belum pernah dilihat."""
    counts = {c: q for c, q in recipe.items() if CARD[c]["Kind"] != "Energy"}
    energy = 60 - sum(counts.values())
    for _ in range(n_swaps):
        drop = rng.choice([c for c in counts for _ in range(counts[c])])
        counts[drop] -= 1
        if counts[drop] == 0:
            del counts[drop]
        new = rng.choice(POKE_POOL[element] if rng.random() < 0.4 else [c for c, _ in TRAINER_POOL[element]])
        counts[new] = counts.get(new, 0) + 1
    return finalize_deck(counts, element, rng, energy_target=energy)


def expand_deck(recipe):
    out = []
    for c, q in recipe.items():
        out.extend([c] * q)
    return out


def build_manual_decks() -> dict:
    """Satu deck rumus (power score) per elemen."""
    init_pools()
    decks = {el: build_deck_auto(el) for el in ELEMENTS}
    for el, rcp in decks.items():
        assert not validate_deck(rcp), (el, validate_deck(rcp))
    return decks


def load_manual_decks(path) -> dict:
    """Muat manual_decks.json (kunci Card ID tersimpan sebagai string)."""
    with open(path) as f:
        raw = json.load(f)
    return {el: {int(c): int(q) for c, q in r.items()} for el, r in raw.items()}


def deck_table(recipe: dict) -> pd.DataFrame:
    """Resep deck -> tabel rapi (untuk ditampilkan di Streamlit)."""
    rows = [{"Jumlah": q, "Card ID": c, "Nama": CARD[c]["Card Name"], "Jenis": CARD[c]["Stage"],
             "Tipe": CARD[c]["Type_Full"], "HP": CARD[c]["HP"] or None, "Damage maks": CARD[c]["max_damage"] or None}
            for c, q in recipe.items()]
    t = pd.DataFrame(rows)
    order = {"Basic Pokémon": 0, "Stage 1 Pokémon": 1, "Stage 2 Pokémon": 2, "Supporter": 3, "Item": 4,
             "Basic Energy": 5, "Special Energy": 5}
    t["_u"] = t["Jenis"].map(order).fillna(9)
    return t.sort_values(["_u", "Jumlah"], ascending=[True, False]).drop(columns="_u").reset_index(drop=True)


def show_deck(recipe: dict, title: str = "Deck") -> pd.DataFrame:
    t = deck_table(recipe)
    print(f"=== {title} | total {t['Jumlah'].sum()} kartu ===")
    return t
