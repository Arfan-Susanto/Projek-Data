"""Pokémon TCG — Reinforcement Learning project (modul inti).

Pemakaian cepat (Streamlit / skrip):
    from src import bootstrap
    env = bootstrap("artifacts")        # memuat data, kolam deck, deck manual, dan agen
    env["agent"], env["manual_decks"]
"""
import os

__all__ = ["bootstrap"]


def bootstrap(art_dir: str = "artifacts") -> dict:
    """Muat semua yang dibutuhkan app. Aman dipanggil di dalam @st.cache_resource."""
    from . import simulator as sim, deck_builder as db, agent as ag

    sim.load_data(os.path.join(art_dir, "cards_clean.csv"), os.path.join(art_dir, "attacks_clean.csv"))
    db.init_pools(force=True)
    return {
        "manual_decks": db.load_manual_decks(os.path.join(art_dir, "manual_decks.json")),
        "agent": ag.load_agent(os.path.join(art_dir, "q_table.pkl")),
        "sim": sim, "db": db, "ag": ag,
    }
