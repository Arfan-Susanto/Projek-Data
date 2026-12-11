"""DECKMIND, beranda dan dashboard ringkas. Jalankan dengan  streamlit run app.py"""
import streamlit as st

from src import ui, charts as ch

ui.setup("Beranda", "🃏")

res, ev, cards = ui.results(), ui.rl_eval(), ui.cards()
rl, rr_info, cfg = res["rl"], res["round_robin"], res["config"]
v = ui.verdict(ev)
strength = ui.strength(ui.rr("round_robin_matrix")).sort_values(ascending=False)

ui.hero("PROYEK REINFORCEMENT LEARNING", "DECKMIND",
        "Agen AI yang belajar memilih strategi dalam permainan kartu lewat puluhan ribu pertandingan simulasi.")
ui.ticker(["AGEN BELAJAR DARI PENGALAMAN", f"{ui.idn_int(len(cards))} KARTU", "8 ELEMEN",
           f"{ui.idn_int(cfg['rl_episodes'])} EPISODE LATIHAN", "SIMULATOR BUATAN SENDIRI"])

ui.kpi_row([
    ("Kartu unik", ui.idn_int(len(cards)), f"dari {ui.idn_int(cards['Card Name'].nunique())} nama kartu", "yellow"),
    ("Pasangan deck diuji", "64", "delapan elemen saling berhadapan", "amber"),
    ("Win rate agen", ui.idn(v["q"], 3), f"strategi acak hanya {ui.idn(v['random'], 3)}", "orange"),
    ("Situasi dipelajari", ui.idn_int(rl["states_visited"]), "kondisi papan yang berbeda", "red"),
    ("Deck terkuat", rr_info["strongest"], "menurut round robin", "yellow"),
])

ui.section("Cara kerjanya")
c1, c2, c3 = st.columns(3)
with c1:
    st.markdown(ui.card("01", "Data kartu", "Katalog kartu dibersihkan menjadi tabel kartu dan tabel serangan yang siap dipakai simulator.", "yellow"),
                unsafe_allow_html=True)
with c2:
    st.markdown(ui.card("02", "Simulator", "Pertandingan dimainkan lengkap dengan Prize, Weakness, evolusi, dan efek Trainer, dengan beberapa penyederhanaan yang dijelaskan di Rapor Agen.", "amber"),
                unsafe_allow_html=True)
with c3:
    st.markdown(ui.card("03", "Agen", "Setiap giliran agen memilih satu dari tiga strategi yaitu Aggro, Setup, atau Defensive, sesuai kondisi papan.", "orange"),
                unsafe_allow_html=True)

ui.section("Dashboard singkat")
left, right = st.columns(2)
with left:
    fig = ch.grouped_bar(
        ev.index.tolist(),
        {"Deck manual": ev["Deck manual"].tolist(), "Deck tak terlihat": ev["Deck tak terlihat"].tolist()},
        "Win rate melawan lawan heuristik",
        ci={"Deck manual": ev["±CI (manual)"].tolist(), "Deck tak terlihat": ev["±CI (tak terlihat)"].tolist()},
        hline=0.5, ylim=(0.3, 0.7), rotate=15, decimals=2)
    st.pyplot(fig, use_container_width=True)
with right:
    fig = ch.hbar(strength.index.tolist(), strength.values.tolist(), "Kekuatan deck per elemen", highlight=0, decimals=2)
    st.pyplot(fig, use_container_width=True)

left, right = st.columns(2)
with left:
    stage = cards["Stage"].value_counts()
    st.pyplot(ch.hbar(stage.index.tolist(), stage.values.tolist(), "Jumlah kartu per jenis", highlight=0), use_container_width=True)
with right:
    ui.section("Temuan utama")
    ui.note(f"Agen {v['vs_random']} daripada strategi acak. Win rate agen {ui.idn(v['q'], 3)} sedangkan strategi acak {ui.idn(v['random'], 3)}, "
            f"dengan margin kesalahan sekitar {ui.idn(v['ci'], 3)}.", "yellow", "Melawan acak.")
    if v["vs_aggro"] == "setara":
        txt = (f"Agen setara dengan strategi selalu Aggro yang mencapai {ui.idn(v['aggro'], 3)}. Di simulator ini strategi paling sederhana "
               "sudah hampir optimal, jadi hasilnya dilaporkan apa adanya.")
    elif v["vs_aggro"] == "lebih baik":
        txt = f"Agen melampaui strategi selalu Aggro yang mencapai {ui.idn(v['aggro'], 3)}."
    else:
        txt = f"Agen masih di bawah strategi selalu Aggro yang mencapai {ui.idn(v['aggro'], 3)}."
    ui.note(txt, "amber", "Melawan baseline terbaik.")
    ui.note(f"Pada deck yang tidak pernah dilihat saat latihan, win rate agen tetap {ui.idn(v['unseen'], 3)}, jadi agen tidak sekadar menghafal delapan deck.",
            "orange", "Uji umum.")
    rho = rr_info["spearman_weakness_ablation"]
    if rho >= 0.9:
        wtxt = f"Peringkat elemen hampir tidak berubah saat Weakness dimatikan (korelasi peringkat {ui.idn(rho, 2)}), sehingga Weakness bukan penyebab utama kuatnya elemen tertentu."
    else:
        wtxt = f"Peringkat elemen berubah cukup jauh saat Weakness dimatikan (korelasi peringkat {ui.idn(rho, 2)}), sehingga Weakness ikut menentukan kekuatan elemen."
    ui.note(wtxt, "red", "Uji Weakness.")

ui.section("Mulai jelajah")
n1, n2, n3, n4 = st.columns(4)
with n1:
    st.page_link("pages/1_EDA.py", label="Jelajah Kartu")
with n2:
    st.page_link("pages/2_Deck_Builder.py", label="Bengkel Deck")
with n3:
    st.page_link("pages/3_Matchup_Simulator.py", label="Arena")
with n4:
    st.page_link("pages/4_Agent_Performance.py", label="Rapor Agen")

ui.footer()
