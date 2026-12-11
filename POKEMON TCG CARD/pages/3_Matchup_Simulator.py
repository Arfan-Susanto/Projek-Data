import random

import pandas as pd
import streamlit as st

from src import ui, charts as ch

ui.setup("Arena", "⚔")
ui.page_header("Arena", "Adu dua deck dengan strategi pilihanmu dan lihat siapa yang menang dalam ratusan pertandingan.")

env = ui.get_env()
db, sim = env["db"], env["sim"]
manual, ELEMENTS = env["manual_decks"], env["db"].ELEMENTS
DECK_KINDS = ["Deck rumus", "Variasi acak"]
REASONS = {"prizes": "Semua Prize diambil", "no_bench": "Lawan kehabisan Pokémon", "deck_out": "Deck lawan habis", "turn_limit": "Batas giliran"}


def get_deck(element, kind, seed):
    if kind == "Deck rumus":
        return manual[element]
    rng = random.Random(seed)
    return db.perturb_deck(manual[element], element, rng, n_swaps=rng.randint(3, 12))


ca, cb = st.columns(2)
with ca:
    ui.section("Pemain A")
    el_a = st.selectbox("Elemen A", ELEMENTS, index=0)
    kind_a = st.selectbox("Jenis deck A", DECK_KINDS, index=0)
    pol_a = st.selectbox("Strategi A", ui.POLICY_NAMES, index=0)
with cb:
    ui.section("Pemain B")
    el_b = st.selectbox("Elemen B", ELEMENTS, index=1)
    kind_b = st.selectbox("Jenis deck B", DECK_KINDS, index=0)
    pol_b = st.selectbox("Strategi B", ui.POLICY_NAMES, index=1)

g1, g2 = st.columns(2)
games = g1.slider("Jumlah pertandingan", 20, 600, 200, step=20)
seed = int(g2.number_input("Seed acak", min_value=1, max_value=9999, value=11))

deck_a, deck_b = get_deck(el_a, kind_a, seed + 1), get_deck(el_b, kind_b, seed + 2)
name_a, name_b = f"A ({el_a})", f"B ({el_b})"

if st.button("Mulai pertandingan"):
    with st.spinner(f"Memainkan {games} pertandingan"):
        summary, df = sim.simulate_series(deck_a, deck_b, ui.make_policy(pol_a, seed), ui.make_policy(pol_b, seed + 1), n_games=games, seed=seed)
    st.session_state["arena"] = dict(summary=summary, df=df, name_a=name_a, name_b=name_b, pol_a=pol_a, pol_b=pol_b)

if "arena" not in st.session_state:
    ui.note("Pilih deck dan strategi untuk kedua pemain, lalu tekan Mulai pertandingan.", "yellow", "Siap bertanding.")
else:
    A = st.session_state["arena"]
    s, df = A["summary"], A["df"]
    decided = df[df["winner"] >= 0]
    n_dec = max(len(decided), 1)
    pa, pb, pd_ = s["win_rate_deck1"], s["win_rate_deck2"], s["draw_rate"]
    margin = 1.96 * (pa * (1 - pa) / n_dec) ** 0.5

    ui.section("Hasil")
    ui.kpi_row([
        (f"Menang {A['name_a']}", f"{ui.idn(pa * 100, 1)} persen", A["pol_a"], "yellow"),
        (f"Menang {A['name_b']}", f"{ui.idn(pb * 100, 1)} persen", A["pol_b"], "red"),
        ("Seri", f"{ui.idn(pd_ * 100, 1)} persen", "batas giliran tercapai", "amber"),
        ("Rata rata durasi", f"{ui.idn(s['avg_turns'], 1)} giliran", "dihitung dari dua pemain", "orange"),
    ])
    st.pyplot(ch.outcome_bar(pa, pb, pd_, A["name_a"], A["name_b"]), use_container_width=True)
    if abs(pa - 0.5) <= margin:
        ui.note(f"Dengan {s['n_games']} pertandingan, margin kesalahan sekitar {ui.idn(margin * 100, 1)} poin persentase. "
                "Selisih kedua pemain masih dalam batas itu, jadi belum bisa disebut ada yang lebih unggul.", "cream", "Kesimpulan.")
    else:
        who = A["name_a"] if pa > pb else A["name_b"]
        ui.note(f"Pemain {who} unggul secara statistik. Margin kesalahan sekitar {ui.idn(margin * 100, 1)} poin persentase.", "yellow", "Kesimpulan.")

    c1, c2, c3 = st.columns(3)
    with c1:
        reasons = {REASONS.get(k, k): v for k, v in s["win_reasons"].items()}
        if reasons:
            st.pyplot(ch.hbar(list(reasons), list(reasons.values()), "Cara pertandingan berakhir", figsize=(5.2, 3.2)), use_container_width=True)
    with c2:
        st.pyplot(ch.hist(df["turns"], "Durasi pertandingan", xlabel="Giliran", bins=20, figsize=(5.2, 3.2)), use_container_width=True)
    with c3:
        first = decided[decided["p1_first"]]
        second = decided[~decided["p1_first"]]
        wr_first = float((first["winner"] == 0).mean()) if len(first) else 0.0
        wr_second = float((second["winner"] == 0).mean()) if len(second) else 0.0
        st.pyplot(ch.bar(["A jalan duluan", "A jalan belakangan"], [wr_first, wr_second], "Win rate A menurut urutan main", hline=0.5,
                         ylim=(0, 1.1), figsize=(5.2, 3.2)), use_container_width=True)

ui.section("Intip keputusan")
st.write("Mainkan satu pertandingan dan lihat pilihan strategi Pemain A di setiap giliran. Untuk agen, tabel juga menampilkan nilai yang diberikan pada tiap strategi.")
if st.button("Mainkan satu pertandingan dengan catatan"):
    logged = ui.LoggedPolicy(ui.make_policy(pol_a, seed + 5), is_agent=(pol_a == "Agen Q-Learning"))
    res = sim.play_match(db.expand_deck(deck_a), db.expand_deck(deck_b), logged, ui.make_policy(pol_b, seed + 6), random.Random(seed + 5), p1_first=True)
    st.session_state["peek"] = (res, pd.DataFrame(logged.log), name_a, name_b)
if "peek" in st.session_state:
    res, log, n_a, n_b = st.session_state["peek"]
    if res["winner"] == 0:
        msg = f"Pemain {n_a} menang pada giliran ke {res['turns']} dengan alasan {REASONS.get(res['reason'], res['reason']).lower()}."
    elif res["winner"] == 1:
        msg = f"Pemain {n_b} menang pada giliran ke {res['turns']} dengan alasan {REASONS.get(res['reason'], res['reason']).lower()}."
    else:
        msg = "Pertandingan berakhir seri karena batas giliran tercapai."
    ui.note(msg, "yellow", "Hasil.")
    ui.html_table(log.head(25), decimals={c: 2 for c in log.columns if c.startswith("Nilai")})
    if any(c.startswith("Nilai") for c in log.columns):
        ui.note("Strategi dengan nilai tertinggi adalah yang dipilih agen. Jika selisih nilainya kecil, agen sebenarnya hampir tidak punya preferensi pada situasi itu.", "cream", "Cara membaca.")

ui.footer()
