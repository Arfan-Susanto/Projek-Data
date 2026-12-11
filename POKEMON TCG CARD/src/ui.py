"""Komponen tampilan DECKMIND (neo brutalism, warna analogous) dan pemuat data untuk Streamlit.

Semua halaman memanggil ui.setup() paling awal. Gaya ditulis sebagai CSS kelas (nb-...) supaya HTML
yang ditampilkan bersih dari atribut style inline.
"""
from __future__ import annotations

import html
import json
import random
from pathlib import Path

import pandas as pd
import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
ART = ROOT / "artifacts"
SITE = "DECKMIND"
TAGLINE = "Agen AI untuk arena kartu"
DISCLAIMER = ("Proyek penggemar non komersial. Pokémon dan nama kartunya adalah merek dagang pemiliknya, "
              "dan situs ini tidak berafiliasi dengan mereka.")

CSS = """
@import url('https://fonts.googleapis.com/css2?family=Archivo+Black&family=Space+Grotesk:wght@400;500;700&family=Space+Mono:wght@400;700&display=swap');
:root{--ink:#111111;--paper:#FFF4CC;--cream:#FFFBEB;--yellow:#FFD93D;--amber:#FFB627;--orange:#FF8A1F;--red:#F2542D;}
.stApp{font-family:'Space Grotesk',system-ui,sans-serif;color:var(--ink);background-color:var(--paper);
background-image:radial-gradient(rgba(17,17,17,.16) 1.3px,transparent 1.3px);background-size:24px 24px;}
[data-testid="stHeader"]{background:transparent;}
.block-container{max-width:1180px;padding-top:2.2rem;padding-bottom:4rem;}
h1,h2,h3,h4{font-family:'Archivo Black','Space Grotesk',sans-serif!important;color:var(--ink)!important;text-transform:uppercase;letter-spacing:-.01em;}
button,input,textarea,select{font-family:'Space Grotesk',system-ui,sans-serif!important;}
code{font-family:'Space Mono',monospace;}

[data-testid="stSidebar"]{background:var(--orange);border-right:4px solid var(--ink);}
[data-testid="stSidebar"] *{color:var(--ink);}
[data-testid="stSidebarNav"] a,[data-testid="stSidebarNavLink"]{background:var(--cream);border:3px solid var(--ink);margin:6px 4px;
box-shadow:4px 4px 0 var(--ink);font-weight:700;border-radius:0;}
[data-testid="stSidebarNav"] a[aria-current="page"],[data-testid="stSidebarNavLink"][aria-current="page"]{background:var(--yellow);}

.stButton>button,.stDownloadButton>button,[data-testid="stBaseButton-secondary"],[data-testid="stBaseButton-primary"],
[data-testid="stPageLink-NavLink"]{background:var(--yellow);color:var(--ink);border:3px solid var(--ink);border-radius:0;
box-shadow:5px 5px 0 var(--ink);font-weight:700;text-transform:uppercase;letter-spacing:.02em;transition:transform .08s,box-shadow .08s;}
.stButton>button:hover,.stDownloadButton>button:hover,[data-testid="stPageLink-NavLink"]:hover{background:var(--amber);color:var(--ink);
border-color:var(--ink);transform:translate(-2px,-2px);box-shadow:7px 7px 0 var(--ink);}
.stButton>button:active,.stDownloadButton>button:active{transform:translate(4px,4px);box-shadow:1px 1px 0 var(--ink);}

div[data-baseweb="select"]>div,div[data-baseweb="input"]>div,[data-testid="stNumberInput"] input,.stTextInput input{
background:#fff!important;border:3px solid var(--ink)!important;border-radius:0!important;box-shadow:4px 4px 0 var(--ink);}
[data-testid="stSlider"] [role="slider"]{background:var(--red)!important;border:3px solid var(--ink)!important;box-shadow:none!important;}

.stTabs [data-baseweb="tab-list"]{gap:10px;border-bottom:none;margin-bottom:12px;flex-wrap:wrap;}
.stTabs [data-baseweb="tab"]{background:#fff;border:3px solid var(--ink);border-radius:0;padding:8px 18px;font-weight:700;
box-shadow:4px 4px 0 var(--ink);height:auto;}
.stTabs [aria-selected="true"]{background:var(--yellow);}
.stTabs [data-baseweb="tab-highlight"],.stTabs [data-baseweb="tab-border"]{display:none;}

[data-testid="stImage"] img{border:3px solid var(--ink);box-shadow:6px 6px 0 var(--ink);background:#fff;}
[data-testid="stDataFrame"]{border:3px solid var(--ink);box-shadow:6px 6px 0 var(--ink);}
[data-testid="stExpander"]{border:3px solid var(--ink)!important;border-radius:0!important;box-shadow:5px 5px 0 var(--ink);background:#fff;}
[data-testid="stAlert"]{border:3px solid var(--ink);border-radius:0;box-shadow:5px 5px 0 var(--ink);}

.nb-hero{background:var(--yellow);border:4px solid var(--ink);box-shadow:10px 10px 0 var(--ink);padding:34px 36px;margin-bottom:26px;}
.nb-kicker{display:inline-block;background:var(--ink);color:var(--yellow);font-family:'Space Mono',monospace;font-weight:700;
padding:4px 10px;font-size:.8rem;letter-spacing:.08em;margin-bottom:14px;}
.nb-hero h1{font-size:clamp(2.6rem,7vw,5.2rem);margin:0 0 8px 0;line-height:.95;padding:0;}
.nb-sub{font-size:1.2rem;font-weight:500;max-width:46rem;margin:0;}
.nb-page{background:var(--amber);border:4px solid var(--ink);box-shadow:8px 8px 0 var(--ink);padding:22px 28px;margin-bottom:24px;}
.nb-page h1{font-size:clamp(2rem,5vw,3.4rem);margin:0 0 6px 0;line-height:1;padding:0;}
.nb-page p{margin:0;font-size:1.05rem;font-weight:500;}
.nb-kpi{border:3px solid var(--ink);box-shadow:6px 6px 0 var(--ink);padding:14px 16px;min-height:132px;margin-bottom:10px;}
.nb-kpi .l{font-family:'Space Mono',monospace;font-size:.74rem;text-transform:uppercase;letter-spacing:.06em;font-weight:700;}
.nb-kpi .v{font-family:'Archivo Black',sans-serif;font-size:2.1rem;line-height:1.1;margin:4px 0;word-break:break-word;}
.nb-kpi .n{font-size:.88rem;font-weight:500;}
.nb-yellow{background:var(--yellow);}.nb-amber{background:var(--amber);}.nb-orange{background:var(--orange);}
.nb-red{background:var(--red);}.nb-white{background:#fff;}.nb-cream{background:var(--cream);}
.nb-card{background:#fff;border:3px solid var(--ink);box-shadow:6px 6px 0 var(--ink);padding:18px 20px;min-height:170px;margin-bottom:10px;}
.nb-card h4{margin:6px 0 8px 0;font-size:1.05rem;}
.nb-card p{margin:0;font-weight:500;}
.nb-step{font-family:'Archivo Black',sans-serif;font-size:2.6rem;line-height:1;}
.nb-note{border:3px solid var(--ink);box-shadow:5px 5px 0 var(--ink);padding:12px 16px;margin:10px 0 16px 0;font-weight:500;}
.nb-note b{font-weight:700;}
.nb-badge{display:inline-block;border:3px solid var(--ink);padding:2px 10px;font-weight:700;font-family:'Space Mono',monospace;
box-shadow:3px 3px 0 var(--ink);margin:2px 8px 8px 0;}
.nb-section{display:inline-block;background:var(--ink);color:var(--yellow);padding:6px 14px;font-family:'Archivo Black',sans-serif;
font-size:1.05rem;text-transform:uppercase;margin:26px 0 14px 0;box-shadow:5px 5px 0 var(--red);}
.nb-table{width:100%;border-collapse:collapse;background:#fff;border:3px solid var(--ink);box-shadow:6px 6px 0 var(--ink);font-size:.9rem;margin-bottom:14px;}
.nb-table th{background:var(--ink);color:var(--yellow);text-align:left;padding:8px 10px;font-family:'Space Mono',monospace;
text-transform:uppercase;font-size:.72rem;letter-spacing:.05em;}
.nb-table td{padding:7px 10px;border-top:2px solid var(--ink);}
.nb-table tr:nth-child(even) td{background:var(--cream);}
.nb-ticker{overflow:hidden;white-space:nowrap;background:var(--ink);color:var(--yellow);border:3px solid var(--ink);margin:0 0 26px 0;
padding:8px 0;font-family:'Space Mono',monospace;font-weight:700;}
.nb-ticker span{display:inline-block;animation:nbslide 40s linear infinite;}
@keyframes nbslide{from{transform:translateX(0);}to{transform:translateX(-50%);}}
@media (prefers-reduced-motion:reduce){.nb-ticker span{animation:none;}}
.nb-brand{font-family:'Archivo Black',sans-serif;font-size:1.7rem;line-height:1;margin-top:10px;}
.nb-brand-sub{font-family:'Space Mono',monospace;font-size:.78rem;font-weight:700;margin-bottom:8px;}
.nb-foot{border-top:4px solid var(--ink);margin-top:40px;padding-top:12px;font-size:.85rem;font-weight:500;}
"""


# ----------------------------------------------------------------------------- format angka
def idn(x, d=2):
    """0.5432 -> '0,54' (koma desimal)."""
    return f"{x:.{d}f}".replace(".", ",")


def idn_int(n):
    """1267 -> '1.267' (titik ribuan)."""
    return f"{int(n):,}".replace(",", ".")


def esc(s):
    return html.escape(str(s), quote=False)


# ----------------------------------------------------------------------------- setup halaman
def setup(page_title: str, icon: str = "🃏") -> None:
    st.set_page_config(page_title=f"{page_title} | {SITE}", page_icon=icon, layout="wide")
    st.markdown(f"<style>{CSS}</style>", unsafe_allow_html=True)
    st.sidebar.markdown(f'<div class="nb-brand">{SITE}</div><div class="nb-brand-sub">{esc(TAGLINE)}</div>',
                        unsafe_allow_html=True)


def hero(kicker, title, subtitle):
    st.markdown(f'<div class="nb-hero"><span class="nb-kicker">{esc(kicker)}</span><h1>{esc(title)}</h1>'
                f'<p class="nb-sub">{esc(subtitle)}</p></div>', unsafe_allow_html=True)


def page_header(title, subtitle):
    st.markdown(f'<div class="nb-page"><h1>{esc(title)}</h1><p>{esc(subtitle)}</p></div>', unsafe_allow_html=True)


def ticker(items):
    text = "   •   ".join(esc(i) for i in items)
    st.markdown(f'<div class="nb-ticker"><span>{text}   •   {text}</span></div>', unsafe_allow_html=True)


def section(title):
    st.markdown(f'<div class="nb-section">{esc(title)}</div>', unsafe_allow_html=True)


def kpi_html(label, value, note="", tone="yellow"):
    return (f'<div class="nb-kpi nb-{tone}"><div class="l">{esc(label)}</div><div class="v">{esc(value)}</div>'
            f'<div class="n">{esc(note)}</div></div>')


def kpi_row(items):
    """items berupa daftar (label, value, note, tone)."""
    cols = st.columns(len(items))
    for col, it in zip(cols, items):
        with col:
            st.markdown(kpi_html(*it), unsafe_allow_html=True)


def card(num_or_tag, title, text, tone="white"):
    return (f'<div class="nb-card nb-{tone}"><div class="nb-step">{esc(num_or_tag)}</div><h4>{esc(title)}</h4>'
            f'<p>{esc(text)}</p></div>')


def note(text, tone="cream", bold=None):
    lead = f"<b>{esc(bold)}</b> " if bold else ""
    st.markdown(f'<div class="nb-note nb-{tone}">{lead}{esc(text)}</div>', unsafe_allow_html=True)


def badge(text, tone="yellow"):
    return f'<span class="nb-badge nb-{tone}">{esc(text)}</span>'


def html_table(df: pd.DataFrame, decimals=None):
    """Tabel neo brutalism. decimals berupa dict kolom ke jumlah desimal."""
    decimals = decimals or {}
    head = "".join(f"<th>{esc(c)}</th>" for c in df.columns)
    rows = []
    for _, r in df.iterrows():
        cells = []
        for c in df.columns:
            v = r[c]
            if pd.isna(v):
                v = ""
            elif c in decimals and isinstance(v, (int, float)):
                v = idn(v, decimals[c])
            cells.append(f"<td>{esc(v)}</td>")
        rows.append("<tr>" + "".join(cells) + "</tr>")
    st.markdown(f'<table class="nb-table"><thead><tr>{head}</tr></thead><tbody>{"".join(rows)}</tbody></table>',
                unsafe_allow_html=True)


def footer():
    st.markdown(f'<div class="nb-foot">{esc(DISCLAIMER)}</div>', unsafe_allow_html=True)


# ----------------------------------------------------------------------------- pemuat data
@st.cache_resource(show_spinner=False)
def get_env():
    from . import bootstrap
    return bootstrap(str(ART))


@st.cache_data(show_spinner=False)
def cards() -> pd.DataFrame:
    return pd.read_csv(ART / "cards_clean.csv")


@st.cache_data(show_spinner=False)
def results() -> dict:
    with open(ART / "results_summary.json", encoding="utf-8") as f:
        return json.load(f)


@st.cache_data(show_spinner=False)
def rl_eval() -> pd.DataFrame:
    return pd.read_csv(ART / "rl_evaluation.csv", index_col=0)


@st.cache_data(show_spinner=False)
def rr(name: str) -> pd.DataFrame:
    return pd.read_csv(ART / f"{name}.csv", index_col=0)


@st.cache_data(show_spinner=False)
def tuning() -> pd.DataFrame:
    return pd.read_csv(ART / "tuning_results.csv")


def strength(mat: pd.DataFrame) -> pd.Series:
    """Rata-rata win rate tiap baris tanpa diagonal (melawan diri sendiri)."""
    arr = mat.values.astype(float).copy()
    for i in range(len(arr)):
        arr[i, i] = float("nan")
    return pd.Series(pd.DataFrame(arr).mean(axis=1, skipna=True).values, index=mat.index)


def verdict(ev: pd.DataFrame) -> dict:
    """Bandingkan agen dengan baseline memakai margin kesalahan 95 persen."""
    q, cq = ev.loc["Q-Learning", "Deck manual"], ev.loc["Q-Learning", "±CI (manual)"]
    rnd, agg = ev.loc["Acak", "Deck manual"], ev.loc["Selalu Aggro", "Deck manual"]
    vs_random = "lebih baik" if q - cq > rnd else "belum jelas lebih baik"
    if q - cq > agg:
        vs_aggro = "lebih baik"
    elif q + cq < agg:
        vs_aggro = "lebih lemah"
    else:
        vs_aggro = "setara"
    return {"q": q, "ci": cq, "random": rnd, "aggro": agg, "vs_random": vs_random, "vs_aggro": vs_aggro,
            "unseen": ev.loc["Q-Learning", "Deck tak terlihat"]}


# ----------------------------------------------------------------------------- policy untuk Arena
POLICY_NAMES = ["Agen Q-Learning", "Heuristik", "Selalu Aggro", "Selalu Setup", "Acak"]


def make_policy(name: str, seed: int = 0):
    ag = get_env()["ag"]
    if name == "Agen Q-Learning":
        return ag.load_agent(ART / "q_table.pkl", seed=seed)
    if name == "Heuristik":
        return ag.HeuristicPolicy()
    if name == "Selalu Aggro":
        return ag.FixedPolicy(0)
    if name == "Selalu Setup":
        return ag.FixedPolicy(1)
    return ag.RandomPolicy(random.Random(seed))


class LoggedPolicy:
    """Pembungkus policy yang mencatat keputusan tiap giliran (untuk fitur intip keputusan agen)."""

    def __init__(self, inner, is_agent: bool):
        self.inner, self.is_agent, self.log = inner, is_agent, []

    def begin(self):
        if hasattr(self.inner, "begin"):
            self.inner.begin()

    def finish(self, outcome, me, opp):
        if hasattr(self.inner, "finish"):
            self.inner.finish(outcome, me, opp)

    def act(self, me, opp, my_turn):
        ag = get_env()["ag"]
        info = ag.explain_decision(self.inner, me, opp, my_turn) if self.is_agent else None
        a = self.inner.act(me, opp, my_turn)
        a_mon = me.active
        row = {"Giliran": my_turn, "Pokémon aktif": a_mon.name, "HP": f"{a_mon.hp} dari {a_mon.max_hp}",
               "Energi": a_mon.energy, "Prize diambil": me.taken, "Prize lawan": opp.taken,
               "Aksi": ag.ACTION[a]}
        if info:
            for k, v in info["q_values"].items():
                row[f"Nilai {k}"] = v
        self.log.append(row)
        return a
