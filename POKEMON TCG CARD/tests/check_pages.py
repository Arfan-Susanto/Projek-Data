"""Uji halaman Streamlit tanpa membuka browser.

Streamlit diganti objek palsu yang merekam semua teks dan grafik. Pemeriksaan
  1. semua halaman berjalan tanpa error pada berbagai skenario (semua mode dan tombol)
  2. set_page_config adalah perintah pertama di tiap halaman
  3. tautan page_link menunjuk file yang ada
  4. semua teks yang tampil (markdown, label, judul grafik, nama kolom) bebas dari tanda titik dua,
     titik koma, em dash, en dash, dan pola "Istilah. Istilah adalah"

Jalankan dari root proyek   python -m tests.check_pages
Simpan gambar grafik        RENDER_DIR=hasil_render python -m tests.check_pages
"""
import html
import os
import re
import sys
import types
from collections import Counter
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.chdir(ROOT)
RENDER = os.environ.get("RENDER_DIR")
if RENDER:
    os.makedirs(RENDER, exist_ok=True)


class Stop(Exception):
    pass


class Ctx:
    def __init__(self, st):
        self._st = st

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def __getattr__(self, name):
        return getattr(self._st, name)


class FakeSt(types.ModuleType):
    def __init__(self):
        super().__init__("streamlit")
        self.sidebar = Ctx(self)
        self.reset()

    def reset(self, press=(), override=None, clear_state=True):
        self.texts, self.calls, self.page_links, self.n_fig = [], [], [], 0
        self.press, self.override = set(press), override or {}
        if clear_state or not hasattr(self, "session_state"):
            self.session_state = {}
        self.page = "?"

    # ---- perekam teks
    def _rec(self, s):
        if isinstance(s, str):
            self.texts.append(s)

    def _call(self, name):
        self.calls.append(name)

    # ---- konfigurasi
    def set_page_config(self, **k):
        self._call("set_page_config")
        self._rec(k.get("page_title"))

    def cache_resource(self, *a, **k):
        return a[0] if a and callable(a[0]) else (lambda f: f)

    cache_data = cache_resource

    # ---- teks
    def markdown(self, body, unsafe_allow_html=False, **k):
        self._call("markdown")
        if isinstance(body, str) and "<style" not in body:
            self._rec(body)

    def write(self, *a, **k):
        self._call("write")
        for x in a:
            self._rec(x)

    def title(self, b, **k): self._call("title"); self._rec(b)
    def header(self, b, **k): self._call("header"); self._rec(b)
    def subheader(self, b, **k): self._call("subheader"); self._rec(b)
    def caption(self, b, **k): self._call("caption"); self._rec(b)
    def info(self, b, **k): self._call("info"); self._rec(b)
    def warning(self, b, **k): self._call("warning"); self._rec(b)
    def error(self, b, **k): self._call("error"); self._rec(b)
    def success(self, b, **k): self._call("success"); self._rec(b)

    def metric(self, label, value, delta=None, **k):
        self._call("metric"); self._rec(label); self._rec(str(value)); self._rec(delta)

    # ---- tata letak
    def columns(self, spec, **k):
        self._call("columns")
        return [Ctx(self) for _ in range(spec if isinstance(spec, int) else len(spec))]

    def tabs(self, labels, **k):
        self._call("tabs")
        for l in labels:
            self._rec(l)
        return [Ctx(self) for _ in labels]

    def expander(self, label, **k): self._call("expander"); self._rec(label); return Ctx(self)
    def spinner(self, msg="", **k): self._call("spinner"); self._rec(msg); return Ctx(self)
    def container(self, **k): return Ctx(self)
    def empty(self): return Ctx(self)

    # ---- widget
    def _w(self, label):
        self._call("widget")
        self._rec(label)
        return self.override.get(label)

    def selectbox(self, label, options, index=0, **k):
        o = self._w(label)
        options = list(options)
        return o if o is not None else options[index]

    def radio(self, label, options, index=0, **k):
        return self.selectbox(label, options, index)

    def multiselect(self, label, options, default=None, **k):
        o = self._w(label)
        return o if o is not None else list(default or [])

    def slider(self, label, min_value=None, max_value=None, value=None, step=None, **k):
        o = self._w(label)
        return o if o is not None else (value if value is not None else min_value)

    def number_input(self, label, min_value=None, max_value=None, value=None, key=None, **k):
        self._w(label)
        if key is not None:
            return self.session_state.setdefault(key, value if value is not None else min_value)
        return value if value is not None else min_value

    def text_input(self, label, value="", **k):
        o = self._w(label)
        return o if o is not None else value

    def button(self, label, on_click=None, **k):
        self._w(label)
        pressed = label in self.press
        if pressed and on_click:
            on_click()
        return pressed

    def download_button(self, label, data=None, **k):
        self._w(label)
        return False

    def page_link(self, page, label=None, **k):
        self._call("page_link")
        self._rec(label)
        self.page_links.append(page)

    # ---- keluaran data
    def dataframe(self, df, **k):
        self._call("dataframe")
        for c in df.columns:
            self._rec(str(c))

    def pyplot(self, fig, **k):
        self._call("pyplot")
        from src import charts as ch
        for t in ch.figure_texts(fig):
            self._rec(t)
        self.n_fig += 1
        if RENDER:
            fig.savefig(os.path.join(RENDER, f"{self.page}_{self.n_fig:02d}.png"), dpi=100, bbox_inches="tight")
        plt.close(fig)

    def stop(self):
        raise Stop()


FAKE = FakeSt()
sys.modules["streamlit"] = FAKE

import runpy  # noqa: E402

PAGES = ["app.py", "pages/1_EDA.py", "pages/2_Deck_Builder.py", "pages/3_Matchup_Simulator.py", "pages/4_Agent_Performance.py"]
SCENARIOS = [
    ("app.py", {}),
    ("pages/1_EDA.py", {}),
    ("pages/1_EDA.py", {"override": {"Cari nama kartu": "char", "Elemen Pokémon": ["Fire"], "Rentang HP": (50, 200)}}),
    ("pages/1_EDA.py", {"override": {"Cari nama kartu": "zzzzzzzz"}}),
    ("pages/2_Deck_Builder.py", {}),
    ("pages/2_Deck_Builder.py", {"override": {"Elemen": "Psychic", "Cara membangun": "Variasi dari deck rumus"}, "press": ["Uji deck ini melawan semua elemen"]}),
    ("pages/2_Deck_Builder.py", {"override": {"Elemen": "Metal", "Cara membangun": "Deck acak"}, "press": ["Acak ulang seed"]}),
    ("pages/3_Matchup_Simulator.py", {}),
    ("pages/3_Matchup_Simulator.py", {"override": {"Jumlah pertandingan": 40}, "press": ["Mulai pertandingan", "Mainkan satu pertandingan dengan catatan"]}),
    ("pages/3_Matchup_Simulator.py", {"override": {"Jumlah pertandingan": 40, "Strategi A": "Acak", "Strategi B": "Selalu Aggro", "Jenis deck A": "Variasi acak"},
                                      "press": ["Mulai pertandingan", "Mainkan satu pertandingan dengan catatan"]}),
    ("pages/4_Agent_Performance.py", {}),
]

BAD = [":", ";", "—", "–"]
TERM_REPEAT = re.compile(r"(?:^|\n)\s*([A-Za-zÀ-ÿ][\w\- ]{1,30})\.\s+\1\s+(?:adalah|merupakan)\b", re.IGNORECASE)


def visible(text):
    text = re.sub(r"(?s)<style.*?</style>", " ", text)
    text = re.sub(r"<[^>]+>", " ", text)
    return html.unescape(text)


def main():
    failures, total_texts, total_figs = [], 0, 0
    for page, sc in SCENARIOS:
        FAKE.reset(press=sc.get("press", ()), override=sc.get("override"), clear_state=True)
        FAKE.page = Path(page).stem
        label = f"{page} {sc if sc else ''}"
        try:
            runpy.run_path(str(ROOT / page), run_name="__main__")
        except Stop:
            pass
        except Exception as e:  # noqa: BLE001
            import traceback
            failures.append(f"ERROR {label}\n{traceback.format_exc()}")
            continue
        if not FAKE.calls or FAKE.calls[0] != "set_page_config":
            failures.append(f"FAIL {label}  set_page_config bukan perintah pertama ({FAKE.calls[:3]})")
        for p in FAKE.page_links:
            if not (ROOT / p).exists():
                failures.append(f"FAIL {label}  page_link ke file yang tidak ada {p}")
        for t in FAKE.texts:
            v = visible(t)
            for b in BAD:
                if b in v:
                    failures.append(f"FAIL {label}  karakter terlarang {b!r} pada teks  {v.strip()[:110]!r}")
            if TERM_REPEAT.search(v):
                failures.append(f"FAIL {label}  pola 'Istilah. Istilah adalah' pada  {v.strip()[:110]!r}")
        total_texts += len(FAKE.texts)
        total_figs += FAKE.n_fig
        print(f"OK    {label[:110]:<110} teks={len(FAKE.texts):>3} grafik={FAKE.n_fig}")
    print(f"\nTotal {total_texts} teks dan {total_figs} grafik diperiksa")
    if failures:
        seen = set()
        for f in failures:
            if f not in seen:
                print(f)
                seen.add(f)
        print(f"\nADA {len(seen)} MASALAH")
        sys.exit(1)
    print("SEMUA LULUS")


if __name__ == "__main__":
    main()
