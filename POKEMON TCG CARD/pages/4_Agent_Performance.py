from collections import Counter

import numpy as np
import pandas as pd
import streamlit as st

from src import ui, charts as ch

ui.setup("Rapor Agen", "📊")
ui.page_header("Rapor Agen", "Seberapa bagus agen dibanding strategi sederhana, apa yang dipelajarinya, dan apa saja batasannya.")

env = ui.get_env()
agent, ag = env["agent"], env["ag"]
ev, res = ui.rl_eval(), ui.results()
v = ui.verdict(ev)
ELEMENTS = env["db"].ELEMENTS

tabs = st.tabs(["Nilai Akhir", "Antar Elemen", "Isi Otak Agen", "Tuning", "Batasan"])

# ------------------------------------------------------------------ Nilai akhir
with tabs[0]:
    ui.kpi_row([
        ("Agen pada deck manual", ui.idn(v["q"], 3), f"margin kesalahan sekitar {ui.idn(v['ci'], 3)}", "yellow"),
        ("Agen pada deck baru", ui.idn(v["unseen"], 3), "deck yang tidak dilihat saat latihan", "amber"),
        ("Strategi acak", ui.idn(v["random"], 3), "pembanding paling dasar", "orange"),
        ("Selalu Aggro", ui.idn(v["aggro"], 3), "pembanding sederhana terbaik", "red"),
    ])
    st.pyplot(ch.grouped_bar(ev.index.tolist(), {"Deck manual": ev["Deck manual"].tolist(), "Deck tak terlihat": ev["Deck tak terlihat"].tolist()},
                             "Win rate melawan lawan heuristik pada 64 pasang deck",
                             ci={"Deck manual": ev["±CI (manual)"].tolist(), "Deck tak terlihat": ev["±CI (tak terlihat)"].tolist()},
                             hline=0.5, ylim=(0.3, 0.7), rotate=10, figsize=(10, 3.8)), use_container_width=True)
    table = ev.reset_index().rename(columns={"Policy": "Strategi"})
    ui.html_table(table, decimals={c: 3 for c in table.columns if c != "Strategi"})
    ui.note(f"Agen {v['vs_random']} daripada strategi acak.", "yellow", "Melawan acak.")
    if v["vs_aggro"] == "setara":
        ui.note("Agen setara dengan strategi selalu Aggro karena selisihnya masih dalam margin kesalahan. Artinya di simulator ini strategi paling sederhana sudah hampir optimal.", "amber", "Melawan baseline terbaik.")
    elif v["vs_aggro"] == "lebih baik":
        ui.note("Agen melampaui strategi selalu Aggro secara statistik.", "amber", "Melawan baseline terbaik.")
    else:
        ui.note("Agen masih di bawah strategi selalu Aggro secara statistik.", "amber", "Melawan baseline terbaik.")
    ui.note("Win rate di atas 0,50 berarti agen menang lebih sering daripada lawan heuristik. Garis putus putus pada grafik menandai 0,50.", "cream", "Cara membaca.")

# ------------------------------------------------------------------ Antar elemen
with tabs[1]:
    rr_h, rr_q, rr_n = ui.rr("round_robin_matrix"), ui.rr("round_robin_qlearning"), ui.rr("round_robin_no_weakness")
    c1, c2, c3 = st.columns(3)
    with c1:
        st.pyplot(ch.heatmap(rr_h, "Heuristik melawan heuristik", cmap=ch.SEQ, vmin=0.1, vmax=0.9, figsize=(5.2, 4.6)), use_container_width=True)
    with c2:
        st.pyplot(ch.heatmap(rr_q, "Agen melawan heuristik", cmap=ch.SEQ, vmin=0.1, vmax=0.9, figsize=(5.2, 4.6)), use_container_width=True)
    with c3:
        st.pyplot(ch.heatmap(rr_q - rr_h, "Selisih agen dikurangi heuristik", cmap=ch.DIV, vmin=-0.3, vmax=0.3, figsize=(5.2, 4.6)), use_container_width=True)
    ui.note("Baris adalah deck yang dimainkan dan kolom adalah lawannya. Selisih di bawah sekitar 0,08 masih termasuk noise pengambilan sampel.", "cream", "Cara membaca.")

    s_h, s_q, s_n = ui.strength(rr_h), ui.strength(rr_q), ui.strength(rr_n)
    order = s_h.sort_values(ascending=False).index.tolist()
    st.pyplot(ch.grouped_bar(order, {"Heuristik": [s_h[e] for e in order], "Agen": [s_q[e] for e in order]},
                             "Kekuatan rata rata tiap elemen", hline=0.5, ylim=(0.2, 0.8), figsize=(10, 3.6)), use_container_width=True)
    ui.section("Uji Weakness")
    st.write("Pertanyaannya, apakah elemen tertentu kuat hanya karena banyak Pokémon yang lemah terhadapnya. Untuk menjawab, Weakness dimatikan lalu peringkat elemen dibandingkan.")
    st.pyplot(ch.grouped_bar(order, {"Dengan Weakness": [s_h[e] for e in order], "Tanpa Weakness": [s_n[e] for e in order]},
                             "Kekuatan elemen saat Weakness dihidupkan dan dimatikan", hline=0.5, ylim=(0.2, 0.8), figsize=(10, 3.6),
                             colors=[ch.AMBER, ch.ORANGE]), use_container_width=True)
    rho = s_h.corr(s_n, method="spearman")
    if rho >= 0.9:
        ui.note(f"Korelasi peringkat {ui.idn(rho, 2)}. Peringkat hampir identik, sehingga Weakness bukan penyebab utama perbedaan kekuatan antar elemen.", "yellow", "Hasil uji.")
    else:
        ui.note(f"Korelasi peringkat {ui.idn(rho, 2)}. Peringkat berubah cukup jauh, sehingga Weakness ikut membentuk kekuatan elemen.", "yellow", "Hasil uji.")
    ui.note(f"Elemen terkuat adalah {order[0]} dan yang terlemah adalah {order[-1]} menurut simulasi ini.", "amber", "Peringkat.")

# ------------------------------------------------------------------ Isi otak agen
with tabs[2]:
    cols = ag.STATE_COLS[agent.state_name]
    MEANING = {
        "bisa_serang": "Pokémon aktif punya cukup energi untuk menyerang",
        "hp_active": "Sisa HP Pokémon aktif, 0 rendah, 1 sedang, 2 tinggi",
        "bench": "Jumlah Pokémon di bench, 0 kosong, 1 sedikit, 2 banyak",
        "bench_siap": "Ada Pokémon di bench yang siap menyerang",
        "prize_diff": "Selisih Prize, 0 tertinggal, 1 imbang, 2 unggul",
        "ancaman_ko": "Lawan bisa menjatuhkan Pokémon aktif pada giliran berikutnya",
        "bisa_ko": "Pokémon aktif bisa menjatuhkan lawan sekarang",
        "fase": "Tahap permainan, 0 awal, 1 tengah, 2 akhir",
    }
    st.write("Agen mencatat nilai untuk tiga strategi pada setiap situasi papan. Situasi dirangkum dari fitur berikut.")
    ui.html_table(pd.DataFrame({"Fitur situasi": cols, "Arti": [MEANING[c] for c in cols]}))
    ui.kpi_row([
        ("Situasi dipelajari", ui.idn_int(len(agent.q)), "kombinasi kondisi papan", "yellow"),
        ("Total kunjungan", ui.idn_int(sum(agent.visits.values())), "keputusan selama latihan", "amber"),
        ("Kemungkinan situasi", ui.idn_int(2 * 3 * 3 * 2 * 3 * 2 * 2 * 3 if agent.state_name == "kaya" else 144), "ruang situasi seluruhnya", "orange"),
    ])
    rows = []
    for s_, n_ in agent.visits.most_common(12):
        q = agent.q[s_]
        srt = sorted(q)
        rows.append({**dict(zip(cols, s_)), "Aksi terbaik": ag.ACTION[int(np.argmax(q))], "Selisih nilai": round(srt[-1] - srt[-2], 3), "Kunjungan": n_})
    ui.section("Situasi paling sering")
    ui.html_table(pd.DataFrame(rows), decimals={"Selisih nilai": 3})
    share = Counter(int(np.argmax(vals)) for s_, vals in agent.q.items() if agent.visits.get(s_, 0) >= 30)
    if share:
        st.pyplot(ch.bar([ag.ACTION[k] for k in (0, 1, 2)], [share.get(k, 0) for k in (0, 1, 2)], "Aksi terbaik pada situasi yang sering muncul", decimals=0,
                         highlight=int(np.argmax([share.get(k, 0) for k in (0, 1, 2)])), figsize=(6.4, 3.2)), use_container_width=True)
    ui.note("Selisih nilai yang kecil berarti dua strategi hampir sama baiknya pada situasi itu. Ini sejalan dengan temuan bahwa pilihan strategi punya pengaruh kecil dibanding komposisi deck.",
            "cream", "Cara membaca.")

# ------------------------------------------------------------------ Tuning
with tabs[3]:
    tn = ui.tuning().sort_values("win_rate", ascending=False).reset_index(drop=True)
    tn["Konfigurasi"] = tn.apply(lambda r: f"{r['state']} {ui.idn(r['shape'], 2)} {ui.idn(r['alpha'], 2)}", axis=1)
    st.write("Delapan konfigurasi dicoba, yaitu dua desain situasi, dua tingkat reward shaping, dan dua learning rate. Label konfigurasi berurutan dari desain situasi, shaping, lalu learning rate.")
    st.pyplot(ch.bar(tn["Konfigurasi"].tolist(), tn["win_rate"].tolist(), "Win rate tiap konfigurasi", ci=tn["ci95"].tolist(), hline=0.5, ylim=(0.3, 0.7),
                     highlight=0, rotate=30, figsize=(9, 4)), use_container_width=True)
    show = tn[["Konfigurasi", "win_rate", "ci95", "n_state"]].rename(columns={"win_rate": "Win rate", "ci95": "Margin 95 persen", "n_state": "Situasi dipelajari"})
    ui.html_table(show, decimals={"Win rate": 3, "Margin 95 persen": 3})
    spread, mean_ci = tn["win_rate"].max() - tn["win_rate"].min(), tn["ci95"].mean()
    if spread < 3 * mean_ci:
        ui.note(f"Selisih terbesar antar konfigurasi {ui.idn(spread, 3)} hanya sekitar {ui.idn(spread / mean_ci, 1)} kali margin kesalahan {ui.idn(mean_ci, 3)}. "
                "Karena itu konfigurasi terbaik sebagian dipengaruhi noise dan jangan dianggap pasti paling unggul.", "yellow", "Bacaan jujur.")
    else:
        ui.note(f"Selisih terbesar antar konfigurasi {ui.idn(spread, 3)} jauh di atas margin kesalahan {ui.idn(mean_ci, 3)}, jadi pilihan konfigurasi berpengaruh nyata.", "yellow", "Bacaan jujur.")

# ------------------------------------------------------------------ Batasan
with tabs[4]:
    st.write("Bagian ini sengaja ditulis terbuka supaya hasil di halaman lain dibaca dengan konteks yang tepat.")
    items = [
        ("01", "Simulator disederhanakan", "Tipe energi hanya dihitung sebagai jumlah, Tool dan Stadium tidak dimodelkan, dan efek tambahan serangan diabaikan.", "yellow"),
        ("02", "Agen memilih strategi makro", "Agen hanya memilih satu dari tiga strategi per giliran, bukan kartu atau target serangan tertentu.", "amber"),
        ("03", "Lawan latihan hanya heuristik", "Performa melawan gaya bermain lain belum diuji.", "orange"),
        ("04", "Pemain pertama sedikit diuntungkan", "Pada pengukuran 6.000 pertandingan, pemain yang jalan duluan menang sekitar 56 persen.", "red"),
        ("05", "Bukan meta kompetitif", "Hasil antar elemen mencerminkan simulator dan deck builder ini, bukan turnamen sungguhan.", "yellow"),
        ("06", "Agen dekat dengan baseline", f"Agen {v['vs_aggro']} dibanding strategi selalu Aggro, jadi klaim kecerdasan agen perlu disampaikan hati hati.", "amber"),
    ]
    for r in range(2):
        cols_ = st.columns(3)
        for col, it in zip(cols_, items[r * 3:(r + 1) * 3]):
            with col:
                st.markdown(ui.card(*it[:3], tone=it[3]), unsafe_allow_html=True)

ui.footer()
