"""Redraw every figure with Japanese text: figures/*.png -> figures/ja/*.png.

The analyses save each figure object to data/figcache/<name>.pkl (common.savefig). This script loads them,
replaces every title, label, legend entry, annotation and tick label (Pokémon names from PokeAPI via names_ja.py,
everything else from the table in text_ja.py) and saves the result. No battle data is needed.

    .venv/bin/python analysis/translate.py            # write figures/ja/
    .venv/bin/python analysis/translate.py --missing  # list strings that have no translation yet
"""
import glob
import os
import pickle
import re
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.text import Text  # noqa: E402
from matplotlib.ticker import Formatter  # noqa: E402

from common import DATA, FIG, NEUTRAL  # noqa: E402
from names_ja import load  # noqa: E402
from text_ja import EXACT, PATTERNS, WORDS  # noqa: E402

JA_FONT = "Noto Sans CJK JP"
OUT = os.path.join(FIG, "ja")
species_ja = load()
missing = {}


def is_number(s):
    return re.fullmatch(r"[\s−\-+0-9.,%×^{}$→]*", s) is not None and any(ch.isdigit() for ch in s)


def T(s, where=""):
    if not s or not s.strip() or is_number(s):
        return s
    if s in EXACT:
        return EXACT[s]
    if "\n" in s:
        return "\n".join(T(line, where) for line in s.split("\n"))
    for pat, rep in PATTERNS:
        m = re.fullmatch(pat, s)
        if m:
            return rep(m) if callable(rep) else m.expand(rep)
    j = species_ja(s)
    if j:
        return j
    if s in WORDS:
        return WORDS[s]
    missing.setdefault(s, set()).add(where)
    return s


class Translated(Formatter):
    """Wraps an axis formatter and translates what it returns."""

    def __init__(self, inner, where):
        self.inner, self.where = inner, where

    def set_axis(self, axis):
        self.axis = axis
        self.inner.set_axis(axis)

    def set_locs(self, locs):
        self.inner.set_locs(locs)

    def __call__(self, x, pos=None):
        return T(self.inner(x, pos), self.where)

    def format_ticks(self, values):
        return [T(s, self.where) for s in self.inner.format_ticks(values)]

    def get_offset(self):
        return self.inner.get_offset()


def separate(fig, ax, texts):
    """Last resort for labels whose points nearly coincide: push a label that still overlaps another one down."""
    r = fig.canvas.get_renderer()
    inv = ax.transData.inverted()
    for _ in range(3):
        boxes = [t.get_window_extent(r) for t in texts]
        moved = False
        for i in range(len(texts)):
            for j in range(i):
                if boxes[i].overlaps(boxes[j]):
                    x, y = texts[i].get_position()
                    shift = boxes[j].y0 - boxes[i].y1 - 2  # pixels, so the label ends just below the other
                    (_, y0), (_, y1) = inv.transform([(0, 0), (0, shift)])
                    texts[i].set_position((x, y + (y1 - y0)))
                    boxes[i] = texts[i].get_window_extent(r)
                    moved = True
        if not moved:
            break


def translate(fig, name):
    placed = [ax for ax in fig.axes if getattr(ax, "_placed_labels", None)]
    for ax in placed:  # labels go back to their points and are placed again below, at their new widths
        for a in ax._label_artists:
            a.remove()
        for t in ax._placed_labels:
            t.set_position(t._anchor)
    for t in fig.findobj(Text):
        t.set_text(T(t.get_text(), name))
        t.set_fontfamily(JA_FONT)
    for ax in fig.axes:
        for axis in (ax.xaxis, ax.yaxis):
            axis.set_major_formatter(Translated(axis.get_major_formatter(), name))
            axis.set_minor_formatter(Translated(axis.get_minor_formatter(), name))
        for t in ax.texts:  # captions under the axes: Japanese glyphs are taller, give them a little more room
            x, y = t.get_position()
            if t.get_transform() == ax.transAxes and y < 0:
                t.set_y(y - 0.015)
    if placed:
        from adjustText import adjust_text
        fig.canvas.draw()
        for ax in placed:
            adjust_text(ax._placed_labels, ax=ax, expand=(1.15, 1.4),
                        arrowprops=dict(arrowstyle="-", color=NEUTRAL, lw=0.6))
            separate(fig, ax, ax._placed_labels)


def main():
    plt.rcParams["font.family"] = "sans-serif"
    plt.rcParams["font.sans-serif"] = [JA_FONT, "DejaVu Sans"]
    plt.rcParams["axes.unicode_minus"] = False
    plt.rcParams["savefig.bbox"] = "tight"
    plt.rcParams["savefig.dpi"] = 160
    only_missing = "--missing" in sys.argv
    os.makedirs(OUT, exist_ok=True)
    for path in sorted(glob.glob(os.path.join(DATA, "figcache", "*.pkl"))):
        name = os.path.basename(path)[:-4]
        with open(path, "rb") as f:
            fig = pickle.load(f)
        translate(fig, name)
        if only_missing:
            fig.canvas.draw()  # runs the tick formatters
        else:
            fig.savefig(os.path.join(OUT, f"{name}.png"))
            print("wrote", os.path.join(OUT, f"{name}.png"))
        plt.close(fig)
    if missing:
        print(f"\n{len(missing)} strings without translation:")
        for s, where in sorted(missing.items()):
            print(f"  {s!r}  [{', '.join(sorted(where))}]")


if __name__ == "__main__":
    main()
