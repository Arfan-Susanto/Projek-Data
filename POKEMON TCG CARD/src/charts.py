"""Grafik bergaya neo brutalism (matplotlib murni, tanpa seaborn).

Palet analogous (kuning ke merah oranye) dengan netral hitam dan krem.
Semua fungsi mengembalikan objek Figure. Teks pada grafik sengaja tidak memakai tanda titik dua,
titik koma, atau em dash.
"""
from __future__ import annotations

import numpy as np
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap

INK = "#111111"
PAPER = "#FFF4CC"
CREAM = "#FFFBEB"
YELLOW = "#FFD93D"
AMBER = "#FFB627"
ORANGE = "#FF8A1F"
RED = "#F2542D"
PALETTE = [YELLOW, AMBER, ORANGE, RED]
SEQ = LinearSegmentedColormap.from_list("nb_seq", [CREAM, YELLOW, ORANGE, RED])
DIV = LinearSegmentedColormap.from_list("nb_div", [AMBER, "#FFFFFF", RED])

plt.rcParams.update({
    "font.family": "DejaVu Sans",
    "font.weight": "bold",
    "axes.labelweight": "bold",
    "axes.titleweight": "bold",
    "text.color": INK,
    "axes.labelcolor": INK,
    "xtick.color": INK,
    "ytick.color": INK,
})


def num(v, d=2):
    """Format angka dengan koma desimal ala Indonesia."""
    return f"{v:.{d}f}".replace(".", ",")


def _frame(figsize=(6.4, 3.6)):
    fig, ax = plt.subplots(figsize=figsize)
    fig.patch.set_facecolor("#FFFFFF")
    return fig, ax


def _style(ax, grid="y"):
    for s in ax.spines.values():
        s.set_linewidth(2.6)
        s.set_color(INK)
    ax.set_facecolor("#FFFFFF")
    ax.tick_params(colors=INK, width=2, length=5, labelsize=9)
    if grid:
        ax.grid(axis=grid, color=INK, alpha=0.13, linewidth=1)
    ax.set_axisbelow(True)


def _title(ax, title, ylabel="", xlabel=""):
    ax.set_title(title, loc="left", fontsize=12, fontweight="bold", color=INK, pad=12)
    if ylabel:
        ax.set_ylabel(ylabel, fontsize=9)
    if xlabel:
        ax.set_xlabel(xlabel, fontsize=9)


def bar(labels, values, title, ylabel="", highlight=None, ci=None, hline=None, ylim=None,
        decimals=2, rotate=0, figsize=(6.4, 3.6), base=AMBER, accent=RED):
    fig, ax = _frame(figsize)
    colors = [accent if (highlight is not None and i == highlight) else base for i in range(len(values))]
    x = np.arange(len(values))
    ax.bar(x, values, color=colors, edgecolor=INK, linewidth=2.6, width=0.68,
           yerr=ci, capsize=4, error_kw=dict(ecolor=INK, elinewidth=2.2, capthick=2.2))
    top = (max(values) if len(values) else 1)
    for i, v in enumerate(values):
        off = (ci[i] if ci is not None else 0) + top * 0.02
        ax.text(i, v + off, num(v, decimals), ha="center", va="bottom", fontsize=9, fontweight="bold")
    if hline is not None:
        ax.axhline(hline, color=INK, linestyle="--", linewidth=2)
    ax.set_xticks(x)
    ax.set_xticklabels(labels, rotation=rotate, ha="right" if rotate else "center")
    if ylim:
        ax.set_ylim(*ylim)
    else:
        ax.set_ylim(0, top * 1.18)
    _style(ax)
    _title(ax, title, ylabel)
    return fig


def grouped_bar(categories, series, title, ylabel="", ci=None, hline=None, ylim=None, decimals=2,
                rotate=0, figsize=(7.0, 3.8), colors=None):
    """series berupa dict nama ke daftar nilai. ci berupa dict nama ke daftar margin."""
    fig, ax = _frame(figsize)
    names = list(series)
    n = len(names)
    w = 0.8 / n
    colors = colors or [AMBER, RED, ORANGE, YELLOW]
    x = np.arange(len(categories))
    top = max(max(v) for v in series.values())
    for k, name in enumerate(names):
        vals = series[name]
        err = ci[name] if ci else None
        ax.bar(x + (k - (n - 1) / 2) * w, vals, w * 0.92, label=name, color=colors[k % len(colors)],
               edgecolor=INK, linewidth=2.4, yerr=err, capsize=3,
               error_kw=dict(ecolor=INK, elinewidth=2, capthick=2))
        if len(categories) <= 8:
            for i, v in enumerate(vals):
                e = err[i] if err is not None else 0
                ax.text(x[i] + (k - (n - 1) / 2) * w, v + e + top * 0.015, num(v, decimals), ha="center",
                        va="bottom", fontsize=7.5, fontweight="bold")
    if hline is not None:
        ax.axhline(hline, color=INK, linestyle="--", linewidth=2)
    ax.set_xticks(x)
    ax.set_xticklabels(categories, rotation=rotate, ha="right" if rotate else "center")
    if ylim:
        ax.set_ylim(*ylim)
    else:
        ax.set_ylim(0, top * 1.2)
    leg = ax.legend(frameon=True, fontsize=8, loc="upper right")
    leg.get_frame().set_edgecolor(INK)
    leg.get_frame().set_linewidth(2)
    _style(ax)
    _title(ax, title, ylabel)
    return fig


def hbar(labels, values, title, xlabel="", highlight=None, decimals=0, figsize=(6.4, 3.6), base=AMBER, accent=RED):
    fig, ax = _frame(figsize)
    y = np.arange(len(values))
    colors = [accent if (highlight is not None and i == highlight) else base for i in range(len(values))]
    ax.barh(y, values, color=colors, edgecolor=INK, linewidth=2.6, height=0.68)
    top = max(values) if len(values) else 1
    for i, v in enumerate(values):
        ax.text(v + top * 0.015, i, num(v, decimals) if decimals else f"{int(v):,}".replace(",", "."),
                va="center", fontsize=9, fontweight="bold")
    ax.set_yticks(y)
    ax.set_yticklabels(labels)
    ax.invert_yaxis()
    ax.set_xlim(0, top * 1.15)
    _style(ax, grid="x")
    _title(ax, title, xlabel=xlabel)
    return fig


def heatmap(df, title, cmap=SEQ, vmin=None, vmax=None, decimals=2, figsize=(6.2, 5.0), xlabel="", ylabel="", pct=False):
    fig, ax = _frame(figsize)
    data = df.values.astype(float)
    im = ax.imshow(data, cmap=cmap, vmin=vmin, vmax=vmax, aspect="auto")
    ax.set_xticks(range(df.shape[1]))
    ax.set_yticks(range(df.shape[0]))
    ax.set_xticklabels(df.columns, rotation=35, ha="right", fontsize=8.5)
    ax.set_yticklabels(df.index, fontsize=8.5)
    for i in range(df.shape[0]):
        for j in range(df.shape[1]):
            v = data[i, j]
            txt = f"{v:.0f}" if pct else num(v, decimals)
            ax.text(j, i, txt, ha="center", va="center", fontsize=7.5, fontweight="bold", color=INK)
    ax.set_xticks(np.arange(-.5, df.shape[1], 1), minor=True)
    ax.set_yticks(np.arange(-.5, df.shape[0], 1), minor=True)
    ax.grid(which="minor", color=INK, linewidth=1.2)
    ax.tick_params(which="minor", length=0)
    ax.grid(which="major", visible=False)
    for s in ax.spines.values():
        s.set_linewidth(2.6)
        s.set_color(INK)
    ax.tick_params(colors=INK, width=2, length=4)
    _title(ax, title, ylabel, xlabel)
    return fig


def hist(values, title, xlabel="", bins=30, figsize=(6.4, 3.6), color=AMBER):
    fig, ax = _frame(figsize)
    ax.hist(values, bins=bins, color=color, edgecolor=INK, linewidth=2)
    _style(ax)
    _title(ax, title, "Jumlah kartu", xlabel)
    return fig


def box(groups, title, ylabel="", figsize=(6.4, 3.6)):
    fig, ax = _frame(figsize)
    names = list(groups)
    bp = ax.boxplot([groups[n] for n in names], patch_artist=True, widths=0.55,
                    medianprops=dict(color=INK, linewidth=3),
                    whiskerprops=dict(color=INK, linewidth=2.2), capprops=dict(color=INK, linewidth=2.2),
                    boxprops=dict(edgecolor=INK, linewidth=2.4),
                    flierprops=dict(marker="o", markerfacecolor=ORANGE, markeredgecolor=INK, markersize=4))
    for patch, c in zip(bp["boxes"], PALETTE):
        patch.set_facecolor(c)
    ax.set_xticklabels(names)
    _style(ax)
    _title(ax, title, ylabel)
    return fig


def scatter(groups, title, xlabel="", ylabel="", figsize=(6.4, 3.8)):
    """groups berupa dict nama ke (x, y)."""
    fig, ax = _frame(figsize)
    for (name, (xs, ys)), c in zip(groups.items(), PALETTE):
        jitter = np.random.default_rng(1).uniform(-0.12, 0.12, len(xs))
        ax.scatter(np.asarray(xs) + jitter, ys, s=34, color=c, edgecolor=INK, linewidth=1.3, alpha=0.9, label=name)
    leg = ax.legend(frameon=True, fontsize=8, loc="upper left")
    leg.get_frame().set_edgecolor(INK)
    leg.get_frame().set_linewidth(2)
    _style(ax, grid="both")
    _title(ax, title, ylabel, xlabel)
    return fig


def outcome_bar(a, b, draw, name_a, name_b, figsize=(6.4, 1.9)):
    """Satu batang bertumpuk untuk A menang, seri, B menang (nilai berupa proporsi)."""
    fig, ax = _frame(figsize)
    left = 0.0
    for val, col, lab in [(a, YELLOW, name_a), (draw, "#FFFFFF", "Seri"), (b, RED, name_b)]:
        ax.barh([0], [val], left=left, color=col, edgecolor=INK, linewidth=2.6, height=0.6)
        if val > 0.30:
            ax.text(left + val / 2, 0, f"{lab} {num(val * 100, 0)} persen", ha="center", va="center",
                    fontsize=8.5, fontweight="bold")
        elif val > 0.06:
            ax.text(left + val / 2, 0, num(val * 100, 0), ha="center", va="center", fontsize=8.5, fontweight="bold")
        left += val
    ax.set_xlim(0, 1)
    ax.set_yticks([])
    ax.set_xticks([])
    for s in ax.spines.values():
        s.set_linewidth(2.6)
        s.set_color(INK)
    _title(ax, "Hasil seluruh pertandingan")
    return fig


def figure_texts(fig):
    """Kumpulkan semua teks yang tampil pada figure (untuk pemeriksaan aturan teks)."""
    out = []
    for ax in fig.axes:
        out += [ax.get_title(loc="left"), ax.get_title(), ax.get_xlabel(), ax.get_ylabel()]
        out += [t.get_text() for t in ax.get_xticklabels()] + [t.get_text() for t in ax.get_yticklabels()]
        out += [t.get_text() for t in ax.texts]
        leg = ax.get_legend()
        if leg:
            out += [t.get_text() for t in leg.get_texts()]
    return [t for t in out if t]
