import random

import pandas as pd
import streamlit as st

from src import ui, charts as ch

ui.setup("Bengkel Deck", "🛠")
ui.page_header("Bengkel Deck", "Susun deck 60 kartu berdasarkan aturan, lalu periksa apakah komposisinya sah.")

env = ui.get_env()
db, sim = env["db"], env["sim"]
manual, CARD, ELEMENTS = env["manual_decks"], env["sim"].CARD, env["db"].ELEMENTS

st.session_state.setdefault("deck_seed", 7)


def bump_seed():
    st.session_state["deck_seed"] = random.Random().randint(1, 9999)


left, right = st.columns([1, 2])
with left:
    ui.section("Pengaturan")
    el = st.selectbox("Elemen", ELEMENTS)
    mode = st.radio("Cara membangun", ["Deck rumus", "Variasi dari deck rumus", "Deck acak"])
    swaps = 6
    if mode == "Variasi dari deck rumus":
        swaps = st.slider("Jumlah kartu yang diganti", 2, 14, 6)
    locked = mode == "Deck rumus"
    st.number_input("Seed acak", min_value=1, max_value=9999, key="deck_seed", disabled=locked)
    st.button("Acak ulang seed", on_click=bump_seed, disabled=locked)
    if mode == "Deck rumus":
        ui.note("Deck dibangun dari skor kekuatan kartu tanpa unsur acak, sama seperti deck yang dipakai saat melatih agen.", "yellow")
    elif mode == "Variasi dari deck rumus":
        ui.note("Sebagian kartu deck rumus diganti kartu acak dari elemen yang sama. Variasi ini dipakai untuk menguji agen pada deck baru.", "amber")
    else:
        ui.note("Deck disusun dari kartu acak yang tetap memenuhi semua aturan. Biasanya jauh lebih lemah daripada deck rumus.", "orange")

rng = random.Random(int(st.session_state["deck_seed"]))
if mode == "Deck rumus":
    deck = manual[el]
elif mode == "Variasi dari deck rumus":
    deck = db.perturb_deck(manual[el], el, rng, n_swaps=swaps)
else:
    deck = db.random_deck(el, rng)

problems = db.validate_deck(deck)
table = db.deck_table(deck)
n_poke = sum(q for c, q in deck.items() if CARD[c]["Kind"] == "Pokémon")
n_train = sum(q for c, q in deck.items() if CARD[c]["Kind"] == "Trainer")
n_energy = sum(q for c, q in deck.items() if CARD[c]["Kind"] == "Energy")
hp_vals = [CARD[c]["HP"] for c, q in deck.items() if CARD[c]["Kind"] == "Pokémon" for _ in range(q)]

with right:
    ui.section("Hasil deck")
    if problems:
        st.markdown(ui.badge("Deck bermasalah", "red") + " " + " ".join(ui.badge(p, "white") for p in problems), unsafe_allow_html=True)
    else:
        st.markdown(ui.badge("Deck sah", "yellow") + ui.badge("60 kartu", "white") + ui.badge("maks 4 salinan", "white")
                    + ui.badge("rantai evolusi lengkap", "white"), unsafe_allow_html=True)
    ui.kpi_row([
        ("Total kartu", str(sum(deck.values())), "harus 60", "yellow"),
        ("Pokémon", str(n_poke), "kartu penyerang", "amber"),
        ("Trainer", str(n_train), "kartu pendukung", "orange"),
        ("Energy", str(n_energy), "sumber tenaga", "red"),
    ])
    show = table[["Jumlah", "Nama", "Jenis", "Tipe", "HP", "Damage maks"]].copy()
    show["HP"] = show["HP"].astype("Int64")
    show["Damage maks"] = show["Damage maks"].astype("Int64")
    ui.html_table(show)
    st.download_button("Unduh deck sebagai CSV", table.to_csv(index=False).encode("utf-8"), file_name=f"deck_{el}.csv", mime="text/csv")

ui.section("Analisis deck")
c1, c2 = st.columns(2)
with c1:
    st.pyplot(ch.bar(["Pokémon", "Trainer", "Energy"], [n_poke, n_train, n_energy], "Komposisi deck", decimals=0, highlight=0), use_container_width=True)
with c2:
    costs = [CARD[c]["best_attack_cost"] for c, q in deck.items() if CARD[c]["Kind"] == "Pokémon" and CARD[c]["max_damage"] > 0 for _ in range(q)]
    if costs:
        st.pyplot(ch.hist(costs, "Biaya energi serangan terkuat tiap Pokémon", xlabel="Biaya energi", bins=range(0, max(costs) + 2)), use_container_width=True)
    else:
        st.info("Deck ini tidak punya Pokémon yang bisa menyerang.")
if hp_vals:
    ui.note(f"HP rata rata Pokémon di deck ini {ui.idn(sum(hp_vals) / len(hp_vals), 0)} dan jumlah Energy {n_energy}. "
            "Deck dengan serangan mahal tetapi Energy sedikit cenderung macet di awal permainan.", "cream", "Bacaan cepat.")

ui.section("Uji cepat")
st.write("Adu deck ini melawan deck rumus tiap elemen. Kedua sisi memakai strategi heuristik, sehingga yang diukur hanya kekuatan deck.")
if st.button("Uji deck ini melawan semua elemen"):
    heur = ui.make_policy("Heuristik")
    rates = []
    with st.spinner("Memainkan 40 pertandingan untuk tiap elemen"):
        for k, opp in enumerate(ELEMENTS):
            summary, _ = sim.simulate_series(deck, manual[opp], heur, heur, n_games=40, seed=100 + k)
            rates.append(summary["win_rate_deck1"])
    st.session_state["deck_test"] = (el, mode, rates)
if "deck_test" in st.session_state:
    t_el, t_mode, rates = st.session_state["deck_test"]
    best_i = max(range(len(rates)), key=lambda i: rates[i])
    st.pyplot(ch.bar(ELEMENTS, rates, f"Win rate deck {t_el} melawan tiap elemen", decimals=2, hline=0.5, ylim=(0, 1.1), highlight=best_i, rotate=20,
                     figsize=(8, 3.6)), use_container_width=True)
    avg = sum(rates) / len(rates)
    ui.note(f"Rata rata win rate {ui.idn(avg, 2)}. Setiap elemen dimainkan 40 kali, sehingga selisih kecil dari 0,50 masih termasuk noise.", "yellow", "Hasil.")

with st.expander("Bagaimana deck rumus dipilih"):
    st.write("Pertama dipilih satu lini evolusi dengan skor kekuatan tertinggi, lengkap dengan tahap sebelumnya. "
             "Skor menggabungkan HP, damage, efisiensi serangan, ability, dan biaya energi. "
             "Kedua, slot Pokémon diisi Basic terbaik dari elemen yang sama atau Colorless. "
             "Ketiga, Trainer dipilih dari kartu Item dan Supporter yang efeknya draw, search, akselerasi energi, heal, switch, atau gust. "
             "Sisa slot diisi Basic Energy sesuai elemen sehingga total tepat 60 kartu.")

ui.footer()
