"""Uji kesetaraan: hasil src/*.py harus sama dengan artefak yang dihasilkan notebook (FAST_MODE = False).

Jalankan dari root proyek:   python -m tests.check_against_notebook
Catatan: butuh artifacts/ hasil notebook + EN_Card_Data.csv (path lewat argumen pertama atau data/EN_Card_Data.csv).
"""
import filecmp
import json
import os
import random
import sys
import tempfile
import time

import pandas as pd

from src import data_prep as dp, simulator as sim, deck_builder as db, agent as ag

ART = "artifacts"
RAW = sys.argv[1] if len(sys.argv) > 1 else "data/EN_Card_Data.csv"
SEED, FINAL_SEED, PER_PAIR = 42, 242, 20


def ok(msg, cond):
    print(("PASS  " if cond else "FAIL  ") + msg)
    return cond


results = []

# 1) cleaning menghasilkan CSV identik
with tempfile.TemporaryDirectory() as tmp:
    cards, attacks = dp.prepare(dp.load_raw(RAW))
    dp.save(cards, attacks, tmp)
    results.append(ok("cards_clean.csv identik dengan notebook", filecmp.cmp(f"{tmp}/cards_clean.csv", f"{ART}/cards_clean.csv", shallow=False)))
    results.append(ok("attacks_clean.csv identik dengan notebook", filecmp.cmp(f"{tmp}/attacks_clean.csv", f"{ART}/attacks_clean.csv", shallow=False)))

# 2) deck manual identik
sim.load_data(f"{ART}/cards_clean.csv", f"{ART}/attacks_clean.csv")
db.init_pools()
manual = db.build_manual_decks()
results.append(ok("8 deck manual identik dengan manual_decks.json", manual == db.load_manual_decks(f"{ART}/manual_decks.json")))

# 2b) determinisme: urutan baris data TIDAK boleh memengaruhi deck (tie-break eksplisit by Card ID)
_cards, _att = pd.read_csv(f"{ART}/cards_clean.csv"), pd.read_csv(f"{ART}/attacks_clean.csv")
sim.load_data(_cards.sample(frac=1, random_state=7).reset_index(drop=True), _att)
db.init_pools(force=True)
results.append(ok("deck tidak bergantung pada urutan baris data", db.build_manual_decks() == manual))
sim.load_data(f"{ART}/cards_clean.csv", f"{ART}/attacks_clean.csv")
db.init_pools(force=True)

# 3) evaluasi baseline identik (membuktikan simulator + perturb_deck setara)
saved = pd.read_csv(f"{ART}/rl_evaluation.csv", index_col=0)
makers = {"Acak": lambda r: ag.RandomPolicy(r), "Heuristik (mirror)": lambda r: ag.HeuristicPolicy(),
          "Selalu Aggro": lambda r: ag.FixedPolicy(0), "Selalu Setup": lambda r: ag.FixedPolicy(1)}
for name, mk in makers.items():
    p1, _, _ = ag.eval_policy(mk, PER_PAIR, FINAL_SEED, manual, unseen=False)
    p2, _, _ = ag.eval_policy(mk, PER_PAIR, FINAL_SEED, manual, unseen=True)
    results.append(ok(f"{name:<18} manual {p1:.4f} / tak terlihat {p2:.4f}",
                      abs(p1 - saved.loc[name, "Deck manual"]) < 6e-5 and abs(p2 - saved.loc[name, "Deck tak terlihat"]) < 6e-5))

# 4) training Q-Learning (seed sama) menghasilkan Q-table identik
cfg = json.load(open(f"{ART}/results_summary.json"))["rl"]["best_config"]
t0 = time.time()
agent, _ = ag.train_q_agent(20000, cfg, manual, seed=SEED)
saved_q = ag.load_agent(f"{ART}/q_table.pkl")
same_q = agent.q.keys() == saved_q.q.keys() and all(
    max(abs(a - b) for a, b in zip(agent.q[s], saved_q.q[s])) < 1e-12 for s in agent.q)
results.append(ok(f"Q-table hasil training ulang ({time.time() - t0:.0f} dtk) identik dengan q_table.pkl", same_q))
p, ci, _ = ag.eval_policy(lambda r: agent, PER_PAIR, FINAL_SEED, manual)
results.append(ok(f"Q-Learning manual {p:.4f}", abs(p - saved.loc["Q-Learning", "Deck manual"]) < 6e-5))

# 5) smoke test API untuk Streamlit
from src import bootstrap
env = bootstrap(ART)
summary, _ = sim.simulate_series(env["manual_decks"]["Fire"], env["manual_decks"]["Water"], env["agent"], ag.HEUR, n_games=50, seed=1)
results.append(ok(f"bootstrap + simulate_series: {summary['n_games']} game, win rate Fire(agen) {summary['win_rate_deck1']:.2f}",
                  0 <= summary["win_rate_deck1"] <= 1))
print("\nSEMUA LULUS" if all(results) else "\nADA YANG GAGAL")
sys.exit(0 if all(results) else 1)
