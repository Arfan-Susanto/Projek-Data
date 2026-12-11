"""Cleaning & feature engineering katalog kartu Pokémon TCG.

Input : EN_Card_Data.csv (1 baris = 1 move/ability; satu kartu bisa punya banyak baris)
Output: cards_clean.csv (1 baris = 1 Card ID) dan attacks_clean.csv (1 baris = 1 serangan)

Pemakaian dari terminal:
    python -m src.data_prep data/EN_Card_Data.csv --out artifacts

Pemakaian dari Python:
    from src import data_prep as dp
    df_cards, attacks = dp.prepare(dp.load_raw("EN_Card_Data.csv"))
"""
from __future__ import annotations

import argparse
import os
import re

import numpy as np
import pandas as pd

MULTIPLY_FACTOR = 2   # damage bertanda "×" (mis. 30×) dihitung base × faktor ini (asumsi simulator)

KIND_MAP = {
    "Basic Pokémon": "Pokémon", "Stage 1 Pokémon": "Pokémon", "Stage 2 Pokémon": "Pokémon",
    "Item": "Trainer", "Supporter": "Trainer", "Pokémon Tool": "Trainer", "Stadium": "Trainer",
    "Basic Energy": "Energy", "Special Energy": "Energy",
}
SYMBOL_TO_TYPE = {
    "{G}": "Grass", "{R}": "Fire", "{W}": "Water", "{L}": "Lightning", "{P}": "Psychic",
    "{F}": "Fighting", "{D}": "Darkness", "{M}": "Metal", "{C}": "Colorless",
    "{Y}": "Fairy", "{N}": "Dragon", "{A}": "All", "{Team Rocket}": "Team Rocket",
}
ELEMENTS = ["Fire", "Water", "Grass", "Lightning", "Psychic", "Fighting", "Darkness", "Metal"]
TYPE_COLORS = {"Grass": "#4caf50", "Fire": "#f4511e", "Water": "#1e88e5", "Lightning": "#fdd835",
               "Psychic": "#ab47bc", "Fighting": "#8d6e63", "Darkness": "#455a64", "Metal": "#90a4ae",
               "Colorless": "#bdbdbd", "Dragon": "#7e57c2", "Fairy": "#f48fb1"}
EFF_COLS = ["eff_draw", "eff_search", "eff_search_energy", "eff_energy_accel", "eff_heal", "eff_gust", "eff_switch"]


def first_symbol(v):
    """'{G}' -> 'Grass'; '{A}{A}' -> 'All'; NaN -> NaN"""
    if pd.isna(v):
        return np.nan
    found = re.findall(r"\{[^}]+\}", str(v))
    return SYMBOL_TO_TYPE.get(found[0], found[0]) if found else np.nan


def count_cost(s):
    return len(re.findall(r"\{[^}]+\}|●", s)) if isinstance(s, str) else 0


def parse_damage(v):
    """'30×' -> (30,'multiply'); '120' -> (120,'flat'); '-120' -> (0,'minus'); NaN -> (0,'none')"""
    if pd.isna(v):
        return 0, "none"
    s = str(v).strip()
    if s.startswith("-"):
        return 0, "minus"
    num = re.sub(r"[^0-9]", "", s)
    mod = "multiply" if "×" in s else ("plus" if "+" in s else "flat")
    return (int(num) if num else 0), mod


def load_raw(path) -> pd.DataFrame:
    return pd.read_csv(path)


def prepare(raw: pd.DataFrame, multiply_factor: int = MULTIPLY_FACTOR):
    """Return (df_cards, attacks_tbl). Logika identik dengan bab 3 notebook."""
    df = raw.rename(columns={
        "Stage (Pokémon)/Type (Energy and Trainer)": "Stage",
        "Previos stage": "Previous stage",       # perbaikan typo nama kolom
        "Resistance (Type)": "Resistance",
    }).copy()
    df["Expansion"] = df["Expansion"].fillna("UNK")
    df["Kind"] = df["Stage"].map(KIND_MAP)
    assert df["Kind"].notna().all(), "Ada nilai Stage yang belum dipetakan ke Kind"

    df["Type_Full"] = df["Type"].apply(first_symbol)
    df["Weakness_Full"] = df["Weakness"].apply(first_symbol)
    df["Resistance_Full"] = df["Resistance"].apply(first_symbol)

    # --- Parsing Cost & Damage ---
    df["cost_total"] = df["Cost"].apply(count_cost)
    parsed = df["Damage"].apply(parse_damage)
    df["damage_base"] = [p[0] for p in parsed]
    df["damage_mod"] = [p[1] for p in parsed]
    df["dmg"] = np.where(df["damage_mod"] == "multiply", df["damage_base"] * multiply_factor, df["damage_base"])

    move = df["Move Name"].fillna("")
    df["has_ability"] = move.str.startswith("[Ability]").astype(int)
    df["is_tera"] = move.str.startswith("[Tera]").astype(int)
    is_attack = df["Move Name"].notna() & (df["has_ability"] == 0) & (df["is_tera"] == 0) & (df["Kind"] == "Pokémon")

    # --- Flag efek dari teks (hanya Item & Supporter yang dimodelkan di simulator) ---
    txt = df["Effect Explanation"].fillna("").str.lower().str.replace("’", "'", regex=False)
    trainer_mask = df["Stage"].isin(["Item", "Supporter"])

    def flag(pattern, mask=trainer_mask):
        return (txt.str.contains(pattern, regex=True) & mask).astype(int)

    gust_pat = r"switch in[^.]{0,40}opponent|opponent's[^.]{0,40}pok[eé]mon[^.]{0,40}active spot"
    is_gust = txt.str.contains(gust_pat, regex=True)
    df["eff_draw"] = flag(r"\bdraw\b")
    df["eff_search"] = flag(r"search your deck for[^.]{0,80}pok[eé]mon")
    df["eff_search_energy"] = flag(r"search your deck for[^.]{0,80}energy")
    df["eff_energy_accel"] = flag(r"attach[^.]{0,60}energy")
    df["eff_heal"] = flag(r"\bheal\b")
    df["eff_gust"] = (is_gust & trainer_mask).astype(int)
    df["eff_switch"] = (txt.str.contains(r"\bswitch\b", regex=True) & ~is_gust & trainer_mask).astype(int)
    ab = df["has_ability"] == 1
    df["ab_draw"] = (ab & txt.str.contains(r"\bdraw\b", regex=True)).astype(int)
    df["ab_accel"] = (ab & txt.str.contains(r"attach[^.]{0,60}energy", regex=True)).astype(int)

    # --- Tabel serangan (1 baris = 1 serangan) ---
    attacks_tbl = df.loc[is_attack, ["Card ID", "Card Name", "Move Name", "Cost", "cost_total",
                                     "damage_base", "damage_mod", "dmg"]].reset_index(drop=True)
    attacks_tbl["dmg_per_energy"] = attacks_tbl["dmg"] / attacks_tbl["cost_total"].clip(lower=1)
    dmg_att = attacks_tbl[attacks_tbl["dmg"] > 0]

    g_all = attacks_tbl.groupby("Card ID")
    g_dmg = dmg_att.groupby("Card ID")
    best = dmg_att.sort_values(["Card ID", "dmg"], ascending=[True, False]).drop_duplicates("Card ID").set_index("Card ID")
    atk = pd.DataFrame({
        "num_attacks": g_all.size(),
        "min_attack_cost": g_dmg["cost_total"].min(),
        "max_damage": g_dmg["dmg"].max(),
        "best_attack_cost": best["cost_total"],
        "damage_efficiency": g_dmg["dmg_per_energy"].max(),
    })

    # --- Agregasi ke level kartu (1 baris = 1 Card ID) ---
    first_cols = ["Card Name", "Expansion", "Collection No.", "Stage", "Kind", "Rule", "Category", "Previous stage",
                  "HP", "Type", "Type_Full", "Weakness_Full", "Resistance_Full", "Retreat"]
    agg_spec = {c: (c, "first") for c in first_cols}
    agg_spec["effect_text"] = ("Effect Explanation", "first")
    for c in ["has_ability", "is_tera", "ab_draw", "ab_accel"] + EFF_COLS:
        agg_spec[c] = (c, "max")
    df_cards = df.groupby("Card ID").agg(**agg_spec).reset_index()
    df_cards = df_cards.merge(atk, left_on="Card ID", right_index=True, how="left")

    for c in ["num_attacks", "min_attack_cost", "max_damage", "best_attack_cost", "damage_efficiency"]:
        df_cards[c] = df_cards[c].fillna(0)
    df_cards["damage_efficiency"] = df_cards["damage_efficiency"].round(1)
    for c in ["num_attacks", "min_attack_cost", "max_damage", "best_attack_cost"]:
        df_cards[c] = df_cards[c].astype(int)

    df_cards["HP"] = df_cards["HP"].fillna(0).astype(int)
    df_cards["Retreat"] = df_cards["Retreat"].fillna(0).astype(int)   # kosong pada Pokémon = retreat gratis
    df_cards["is_ex"] = df_cards["Rule"].isin(["Pokémon ex", "Mega Pokémon ex"]).astype(int)
    df_cards["is_mega"] = (df_cards["Rule"] == "Mega Pokémon ex").astype(int)
    df_cards["is_ace"] = (df_cards["Rule"] == "ACE SPEC").astype(int)
    df_cards["prize_value"] = np.where(df_cards["Kind"] != "Pokémon", 0,
                                       np.select([df_cards["is_mega"] == 1, df_cards["is_ex"] == 1], [3, 2], 1))
    df_cards["energy_value"] = np.where(
        df_cards["Kind"] == "Energy",
        df_cards["Type"].fillna("").apply(lambda s: max(1, len(re.findall(r"\{[^}]+\}", s)))), 0)

    # --- Validasi hasil cleaning ---
    poke = df_cards[df_cards["Kind"] == "Pokémon"]
    assert (poke["HP"] > 0).all(), "Ada Pokémon tanpa HP"
    assert df_cards["Card ID"].is_unique
    return df_cards, attacks_tbl


def save(df_cards: pd.DataFrame, attacks_tbl: pd.DataFrame, out_dir: str = "artifacts") -> None:
    os.makedirs(out_dir, exist_ok=True)
    df_cards.to_csv(os.path.join(out_dir, "cards_clean.csv"), index=False)
    attacks_tbl.to_csv(os.path.join(out_dir, "attacks_clean.csv"), index=False)


def load_clean(art_dir: str = "artifacts"):
    """Muat hasil cleaning (dipakai halaman EDA di Streamlit)."""
    return (pd.read_csv(os.path.join(art_dir, "cards_clean.csv")),
            pd.read_csv(os.path.join(art_dir, "attacks_clean.csv")))


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Cleaning katalog kartu Pokémon TCG")
    ap.add_argument("csv", help="path EN_Card_Data.csv")
    ap.add_argument("--out", default="artifacts", help="folder output (default: artifacts)")
    args = ap.parse_args()
    cards, attacks = prepare(load_raw(args.csv))
    save(cards, attacks, args.out)
    print(f"OK: {len(cards)} kartu, {len(attacks)} serangan -> {args.out}/")
