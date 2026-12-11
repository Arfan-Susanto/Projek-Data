import pandas as pd
import streamlit as st

from src import ui, charts as ch

ui.setup("Jelajah Kartu", "🔎")
ui.page_header("Jelajah Kartu", "Lihat bagaimana katalog kartu tersusun sebelum dipakai melatih agen.")

cards = ui.cards()
poke = cards[cards["Kind"] == "Pokémon"]
trainer = cards[cards["Kind"] == "Trainer"]
energy = cards[cards["Kind"] == "Energy"]
ELEMENTS = ["Fire", "Water", "Grass", "Lightning", "Psychic", "Fighting", "Darkness", "Metal"]
STAGES = ["Basic Pokémon", "Stage 1 Pokémon", "Stage 2 Pokémon"]

tabs = st.tabs(["Gambaran", "Elemen", "Kekuatan", "Cari Kartu"])

# ------------------------------------------------------------------ Gambaran
with tabs[0]:
    total = len(cards)
    ui.kpi_row([
        ("Kartu unik", ui.idn_int(total), f"dari {ui.idn_int(cards['Card Name'].nunique())} nama kartu", "yellow"),
        ("Pokémon", ui.idn_int(len(poke)), f"{ui.idn(len(poke) / total * 100, 0)} persen katalog", "amber"),
        ("Trainer", ui.idn_int(len(trainer)), "Item, Supporter, Tool, Stadium", "orange"),
        ("Energy", ui.idn_int(len(energy)), "dasar dan spesial", "red"),
    ])
    c1, c2 = st.columns(2)
    with c1:
        stage = cards["Stage"].value_counts()
        st.pyplot(ch.hbar(stage.index.tolist(), stage.values.tolist(), "Jumlah kartu per jenis", highlight=0), use_container_width=True)
    with c2:
        rule = cards["Rule"].fillna("Tanpa rule").value_counts()
        st.pyplot(ch.bar(rule.index.tolist(), rule.values.tolist(), "Kartu per rule", decimals=0, highlight=0, rotate=15), use_container_width=True)
    exp = cards["Expansion"].value_counts()
    st.pyplot(ch.bar(exp.index.tolist(), exp.values.tolist(), "Kartu per set rilisan", decimals=0, rotate=45, figsize=(12, 3.4)), use_container_width=True)
    reprint = cards.groupby("Card Name")["Card ID"].nunique()
    ui.note(f"{int((reprint > 1).sum())} nama kartu punya lebih dari satu versi. Aturan maksimal empat salinan dihitung per nama kartu, bukan per nomor ID.",
            "yellow", "Cetak ulang.")
    basic_n = int((poke["Stage"] == "Basic Pokémon").sum())
    ui.note(f"Pokémon Basic mendominasi dengan {basic_n} kartu, disusul Stage 1 dan Stage 2. Banyaknya Basic membuat deck mudah dimulai.",
            "amber", "Komposisi.")

# ------------------------------------------------------------------ Elemen
with tabs[1]:
    type_cnt, weak_cnt = poke["Type_Full"].value_counts(), poke["Weakness_Full"].value_counts()
    order = [t for t in ["Grass", "Fire", "Water", "Lightning", "Psychic", "Fighting", "Darkness", "Metal", "Colorless", "Dragon"]
             if t in type_cnt.index or t in weak_cnt.index]
    st.pyplot(ch.grouped_bar(order, {"Pokémon bertipe ini": [int(type_cnt.get(t, 0)) for t in order],
                                     "Pokémon lemah terhadap tipe ini": [int(weak_cnt.get(t, 0)) for t in order]},
                             "Jumlah Pokémon per tipe dan per Weakness", decimals=0, rotate=0, figsize=(10, 3.8)),
              use_container_width=True)
    c1, c2 = st.columns(2)
    with c1:
        ct = (pd.crosstab(poke["Type_Full"], poke["Weakness_Full"], normalize="index") * 100)
        st.pyplot(ch.heatmap(ct, "Weakness tiap tipe dalam persen", pct=True, figsize=(6.2, 5.2)), use_container_width=True)
    with c2:
        el_stats = poke[poke["Type_Full"].isin(ELEMENTS)].groupby("Type_Full")[["HP", "max_damage"]].mean().loc[ELEMENTS]
        st.pyplot(ch.bar(ELEMENTS, el_stats["HP"].tolist(), "HP rata rata per elemen", decimals=0, rotate=30, figsize=(6.2, 2.5)), use_container_width=True)
        st.pyplot(ch.bar(ELEMENTS, el_stats["max_damage"].tolist(), "Damage maksimum rata rata per elemen", decimals=0, rotate=30,
                         figsize=(6.2, 2.5), base=ch.ORANGE, accent=ch.RED), use_container_width=True)
    top2 = weak_cnt.head(2).index.tolist()
    ui.note(f"Weakness paling umum ada pada {top2[0]} dan {top2[1]}, sehingga deck bertipe itu berpeluang lebih sering mendapat bonus dua kali lipat.",
            "yellow", "Temuan.")
    ui.note("Halaman Rapor Agen memuat uji yang mematikan Weakness untuk melihat apakah hal itu memengaruhi peringkat elemen.", "cream", "Catatan.")

# ------------------------------------------------------------------ Kekuatan
with tabs[2]:
    c1, c2 = st.columns(2)
    with c1:
        st.pyplot(ch.hist(poke["HP"], "Sebaran HP Pokémon", xlabel="HP", bins=25), use_container_width=True)
    with c2:
        st.pyplot(ch.box({s.split(" ")[0] + " " + s.split(" ")[1] if s != "Basic Pokémon" else "Basic": poke[poke["Stage"] == s]["HP"] for s in STAGES},
                         "HP menurut tahap evolusi", "HP"), use_container_width=True)
    att = poke[poke["max_damage"] > 0]
    c1, c2 = st.columns(2)
    with c1:
        groups = {s.replace(" Pokémon", ""): (att[att["Stage"] == s]["best_attack_cost"].tolist(), att[att["Stage"] == s]["max_damage"].tolist()) for s in STAGES}
        st.pyplot(ch.scatter(groups, "Biaya energi dan damage serangan terkuat", "Biaya energi", "Damage"), use_container_width=True)
    with c2:
        cc = ["HP", "max_damage", "best_attack_cost", "damage_efficiency", "Retreat", "num_attacks", "has_ability", "is_ex"]
        corr = poke[cc].corr()
        corr.index = corr.columns = ["HP", "Damage", "Biaya", "Efisiensi", "Retreat", "Jml serangan", "Ability", "ex"]
        st.pyplot(ch.heatmap(corr, "Korelasi antar fitur Pokémon", cmap=ch.DIV, vmin=-1, vmax=1, figsize=(6.2, 4.8)), use_container_width=True)
    ex, non = poke[poke["is_ex"] == 1], poke[poke["is_ex"] == 0]
    st.pyplot(ch.grouped_bar(["HP median", "Damage median"],
                             {"Pokémon biasa": [float(non["HP"].median()), float(non[non["max_damage"] > 0]["max_damage"].median())],
                              "Pokémon ex": [float(ex["HP"].median()), float(ex[ex["max_damage"] > 0]["max_damage"].median())]},
                             "Pokémon ex dibanding Pokémon biasa", decimals=0, figsize=(7, 3.2)), use_container_width=True)
    r = poke["HP"].corr(poke["max_damage"])
    strength_word = "cukup kuat" if abs(r) >= 0.4 else "lemah"
    ui.note(f"Korelasi HP dan damage sebesar {ui.idn(r, 2)} dan tergolong {strength_word}. Pokémon ex punya HP median {int(ex['HP'].median())} "
            f"sedangkan Pokémon biasa {int(non['HP'].median())}.", "yellow", "Temuan.")

# ------------------------------------------------------------------ Cari kartu
with tabs[3]:
    f1, f2, f3 = st.columns(3)
    kind_sel = f1.multiselect("Jenis kartu", ["Pokémon", "Trainer", "Energy"], default=["Pokémon"])
    el_sel = f2.multiselect("Elemen Pokémon", sorted(poke["Type_Full"].dropna().unique().tolist()), default=[])
    stage_sel = f3.multiselect("Tahap atau tipe", sorted(cards["Stage"].unique().tolist()), default=[])
    keyword = st.text_input("Cari nama kartu", "")
    hp_max = int(cards["HP"].max())
    hp_range = st.slider("Rentang HP", 0, hp_max, (0, hp_max))

    sel = cards[cards["Kind"].isin(kind_sel)] if kind_sel else cards
    if el_sel:
        sel = sel[sel["Type_Full"].isin(el_sel)]
    if stage_sel:
        sel = sel[sel["Stage"].isin(stage_sel)]
    if keyword.strip():
        sel = sel[sel["Card Name"].str.contains(keyword.strip(), case=False, regex=False)]
    sel = sel[(sel["HP"] >= hp_range[0]) & (sel["HP"] <= hp_range[1])]

    show = sel[["Card ID", "Card Name", "Expansion", "Stage", "Type_Full", "HP", "max_damage", "best_attack_cost", "Retreat", "Weakness_Full", "Rule"]].rename(columns={
        "Card ID": "ID", "Card Name": "Nama", "Expansion": "Set", "Stage": "Jenis", "Type_Full": "Tipe", "max_damage": "Damage maks",
        "best_attack_cost": "Biaya serangan", "Weakness_Full": "Weakness"})
    st.markdown(ui.badge(f"{ui.idn_int(len(show))} kartu ditemukan", "yellow"), unsafe_allow_html=True)
    if len(show) == 0:
        st.info("Tidak ada kartu yang cocok. Longgarkan filter di atas.")
    else:
        st.dataframe(show, use_container_width=True, hide_index=True, height=420)
        st.download_button("Unduh hasil sebagai CSV", show.to_csv(index=False).encode("utf-8"), file_name="kartu_terfilter.csv", mime="text/csv")

ui.footer()
