#!/usr/bin/env python3
"""Render the images on this GitHub profile. Python standard library only.

Static (deterministic):  hero, "currently" strip, focus cards, divider, pipeline, churn project card, footer.
Live (re-rendered nightly by .github/workflows/profile.yml):
  - alphacast project card, from the forecast dashboard's published data bundle
  - activity card, from the GitHub contribution calendar (GraphQL API; public calendar page as fallback)

A live source that cannot be reached leaves the previous image in place, so the job never publishes a blank card.
"""

from __future__ import annotations

import base64
import datetime as dt
import json
import math
import os
import random
import re
import sys
import urllib.request
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "assets"
LOGIN = os.environ.get("PROFILE_LOGIN", "minion1227")
TOKEN = os.environ.get("GITHUB_TOKEN", "")
ALPHACAST = "https://minion1227.github.io/alphacast/data.json"
UA = {"User-Agent": "profile-render", "Accept": "application/json"}

# GitHub's own neutrals, plus five plain chart colours
C = {"bg": "#ffffff", "soft": "#f6f8fa", "line": "#d0d7de", "ink": "#1f2328", "ink2": "#59636e", "ink3": "#818b98",
     "blue": "#2f6db5", "teal": "#2a9d8f", "amber": "#e9a23b", "coral": "#e76f51", "plum": "#7a5ba6",
     "green": "#2f8a4f", "red": "#c9483b", "grey": "#b1b8c0"}
BAND = [C["blue"], C["teal"], C["amber"], C["coral"], C["plum"]]
MONO = "ui-monospace,SFMono-Regular,Menlo,Consolas,'Liberation Mono',monospace"
SANS = "Jost,-apple-system,BlinkMacSystemFont,'Segoe UI','Noto Sans',Helvetica,Arial,sans-serif"
DISPLAY = "ProfileDisplay,Georgia,'Times New Roman',serif"


def _fonts() -> str:
    """Embed the subset fonts in every card: an SVG shown as an <img> cannot fetch fonts from anywhere else."""
    faces = [("ProfileDisplay", "playfair-700.woff2", 700, "normal"), ("ProfileDisplay", "playfair-italic-600.woff2", 600, "italic"),
             ("Jost", "jost-400.woff2", 400, "normal"), ("Jost", "jost-600.woff2", 600, "normal")]
    css = []
    for fam, f, wt, st in faces:
        b64 = base64.b64encode((OUT / "fonts" / f).read_bytes()).decode()
        css.append(f'@font-face{{font-family:{fam};src:url(data:font/woff2;base64,{b64}) format("woff2");font-weight:{wt};font-style:{st}}}')
    css.append('text{font-variant-numeric:lining-nums;font-feature-settings:"lnum" 1}')  # Playfair defaults to old-style figures
    return "".join(css)


FONTS = _fonts()  # Playfair Display (renamed, subset) for headings, Jost for text; both SIL OFL, see assets/fonts/OFL.txt
REDUCED = "@media (prefers-reduced-motion: reduce){*{animation:none!important}}"


# ---------------------------------------------------------------- svg helpers
def esc(s) -> str:
    return escape(str(s), quote=True)


def txt(x, y, s, size=16, fill=C["ink"], weight=400, font=SANS, anchor="start", extra="") -> str:
    return (f'<text x="{x:.1f}" y="{y:.1f}" font-family="{font}" font-size="{size}" font-weight="{weight}" '
            f'fill="{fill}" text-anchor="{anchor}" {extra}>{s}</text>')


# soft three-colour backgrounds, one blend per card
BG = {"hero": ("#8d5e3e", "#a5734e", "#946545"), "whoami": ("#d2deef", "#c4d4e9", "#d6cdec"),
      "pipeline": ("#caeae2", "#d5e0f7", "#f7d5db"), "churn": ("#fbd5c6", "#fbe8c2", "#e8d7f7"),
      "alphacast": ("#cae0f9", "#caeae4", "#e0d5f7"), "activity": ("#d5e0f7", "#e4d5f7", "#caeae2"),
      "footer": ("#cdead7", "#d5e0f7", "#fbd5c6")}


MOTION = """.drift{animation:drift 16s ease-in-out infinite alternate}@keyframes drift{from{transform:translate(0,0)}to{transform:translate(46px,-28px)}}
.tw{transform-box:fill-box;transform-origin:center;animation:tw 3.4s ease-in-out infinite}
@keyframes tw{0%,100%{opacity:.25;transform:scale(.5) rotate(0deg)}50%{opacity:1;transform:scale(1) rotate(90deg)}}
.fl{animation:fl 2.6s ease-in-out infinite alternate}@keyframes fl{from{transform:translateY(0)}to{transform:translateY(-5px)}}
.rise{animation:rise .9s cubic-bezier(.2,.8,.2,1) both}@keyframes rise{from{opacity:0;transform:translateY(10px)}}
.pop{transform-box:fill-box;transform-origin:center;animation:pop .7s cubic-bezier(.3,1.5,.5,1) both}@keyframes pop{from{opacity:0;transform:scale(.6)}}
.ping{transform-box:fill-box;transform-origin:center;animation:ping 2s ease-out infinite}@keyframes ping{from{transform:scale(1);opacity:.75}to{transform:scale(2.8);opacity:0}}
.beat{transform-box:fill-box;transform-origin:center;animation:beat 2.4s ease-in-out infinite}@keyframes beat{0%,100%{transform:scale(1)}50%{transform:scale(1.07)}}
.cur{animation:blink 1.05s steps(1) infinite}@keyframes blink{50%{opacity:0}}"""


def sparkle(x, y, col, s=7, kind="star", delay=0.0) -> str:
    """A small decoration that twinkles: a four-point star, a ring, a plus or a dot."""
    shape = {"star": f'<path d="M0,{-s}Q0,0 {s},0Q0,0 0,{s}Q0,0 {-s},0Q0,0 0,{-s}Z" fill="{col}"/>',
             "ring": f'<circle r="{s * .7:.1f}" fill="none" stroke="{col}" stroke-width="2"/>',
             "plus": f'<path d="M{-s},0H{s}M0,{-s}V{s}" stroke="{col}" stroke-width="2.2" stroke-linecap="round"/>',
             "dot": f'<circle r="{s * .45:.1f}" fill="{col}"/>'}[kind]
    return f'<g transform="translate({x} {y})"><g class="tw" style="animation-delay:{delay:.2f}s">{shape}</g></g>'


def card(w: int, h: int, body: str, title: str, desc: str, style: str = "", band: bool = False, blobs=(), bg="hero", sparkles=()) -> str:
    """A white box with GitHub's border colour, optional soft colour glows, and (for the hero) a five-colour strip on top."""
    strip = ""
    if band:
        sw = w / len(BAND)
        strip = "".join(f'<rect x="{k * sw:.1f}" y="0" width="{sw + .5:.1f}" height="8" fill="{c}"/>' for k, c in enumerate(BAND))
    glow = "".join(f'<g class="drift" style="animation-duration:{14 + k * 4}s;animation-delay:-{k * 5}s"><circle cx="{x}" cy="{y}" r="{r}" fill="{c}" fill-opacity="{o}" filter="url(#blur)"/></g>'
                   for k, (x, y, r, c, o) in enumerate(blobs))
    deco = "".join(sparkle(*s[:5], delay=k * .55) if len(s) >= 5 else sparkle(*s, delay=k * .55) for k, s in enumerate(sparkles))
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" aria-labelledby="t d">
<title id="t">{esc(title)}</title><desc id="d">{esc(desc)}</desc>
<defs><clipPath id="card"><rect x="1" y="1" width="{w - 2}" height="{h - 2}" rx="12"/></clipPath>
<filter id="blur" x="-50%" y="-50%" width="200%" height="200%"><feGaussianBlur stdDeviation="46"/></filter>
<linearGradient id="bgg" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="{BG[bg][0]}"/><stop offset=".5" stop-color="{BG[bg][1]}"/><stop offset="1" stop-color="{BG[bg][2]}"/></linearGradient></defs>
<style>{FONTS}{MOTION}{style}{REDUCED}</style>
<g clip-path="url(#card)"><rect width="{w}" height="{h}" fill="url(#bgg)"/>{glow}{strip}
{body}{deco}
</g>
<rect x="1" y="1" width="{w - 2}" height="{h - 2}" rx="12" fill="none" stroke="{C['line']}" stroke-width="1.5"/>
</svg>
'''


def pill(x, y, s, col, h=28, size=13.5) -> tuple[str, float]:
    """A solid colour tag with white text."""
    w = len(s) * size * .58 + 26
    return (f'<rect x="{x:.1f}" y="{y}" width="{w:.1f}" height="{h}" rx="{h / 2}" fill="{col}"/>'
            + txt(x + w / 2, y + h / 2 + size * .36, esc(s), size, "#ffffff", 600, SANS, "middle")), w


def headed_box(x, y, w, h, head_h, col, rx=10) -> str:
    """A tinted box whose top is a solid colour header."""
    return (f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" fill="#ffffff" fill-opacity=".85"/>'
            f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" fill="{col}" fill-opacity=".08"/>'
            f'<rect x="{x}" y="{y}" width="{w}" height="{head_h}" rx="{rx}" fill="{col}"/>'
            f'<rect x="{x}" y="{y + head_h - rx}" width="{w}" height="{rx}" fill="{col}"/>')


def path(pts, close=False) -> str:
    return "M" + "L".join(f"{x:.1f},{y:.1f}" for x, y in pts) + ("Z" if close else "")


def write(name: str, svg: str) -> None:
    p = OUT / name
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(svg, encoding="utf-8")
    print(f"  wrote {p.relative_to(ROOT)} ({len(svg) / 1024:.1f} KB)")


def get(url: str, data: bytes | None = None, headers: dict | None = None, timeout: int = 30) -> bytes:
    req = urllib.request.Request(url, data=data, headers={**UA, **(headers or {})})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


# ---------------------------------------------------------------- hero
def hero() -> str:
    gold = ('<defs><linearGradient id="gold" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#fff0c8"/>'
            '<stop offset=".45" stop-color="#f3cf86"/><stop offset=".75" stop-color="#e6b766"/><stop offset="1" stop-color="#fbe3aa"/></linearGradient>'
            '<linearGradient id="sheen" x1="0" x2="1"><stop offset=".35" stop-color="#fff" stop-opacity="0"/><stop offset=".5" stop-color="#fff" stop-opacity=".85"/>'
            '<stop offset=".65" stop-color="#fff" stop-opacity="0"/><animateTransform attributeName="gradientTransform" type="translate" values="-1 0;1 0;1 0" keyTimes="0;.4;1" dur="6s" repeatCount="indefinite"/></linearGradient></defs>')
    parts = [gold, '<g class="type">', txt(52, 76, '<tspan fill="#a9cdf7">Data science</tspan>  ·  <tspan fill="#8ee6d8">Machine learning</tspan>'
                         '  ·  <tspan fill="#dcc6f7">AI/ML engineering</tspan>', 20, "#f6d68f", 600, DISPLAY, extra='font-style="italic"'), "</g>",
             '<g class="rise" style="animation-delay:.3s">',
             txt(48, 150, "Senior Data Scientist", 68, "url(#gold)", 700, DISPLAY, extra='letter-spacing="-.5"'),
             txt(48, 150, "Senior Data Scientist", 68, "url(#sheen)", 700, DISPLAY, extra='letter-spacing="-.5"'), "</g>"]
    parts += [f'<rect class="seg" style="animation-delay:{.6 + k * .15:.2f}s" x="{52 + k * 66}" y="170" width="58" height="6" rx="3" fill="{c}"/>' for k, c in enumerate(BAND)]
    parts += ['<g class="rise" style="animation-delay:.8s">', txt(52, 214, "8+ years of predictive modeling, data pipelines and, more recently,", 19, "#fbf0dc"),
              txt(52, 240, "LLM and RAG systems that people rely on day to day.", 19, "#fbf0dc"), "</g>"]
    x = 52
    for s, col in (("LLM & RAG", C["plum"]), ("Predictive ML", C["blue"]), ("Data engineering", C["teal"]),
                   ("Evaluation", C["amber"]), ("MLOps", C["coral"])):
        svg, w = pill(x, 268, s, col)
        k = len(parts)
        parts.append(f'<g class="pop" style="animation-delay:{1 + (k % 5) * .12:.2f}s"><g class="fl" style="animation-delay:-{(k % 5) * .5:.1f}s">{svg}</g></g>')
        x += w + 10

    # right: a small forecast figure, the kind of plot that ends up in most of my write-ups
    X0, X1, Y0, Y1 = 880, 1156, 66, 268
    parts.append(f'<rect x="{X0 - 18}" y="{Y0 - 30}" width="{X1 - X0 + 36}" height="{Y1 - Y0 + 70}" rx="12" fill="#fbf4e8" fill-opacity=".97" stroke="#d9b46a" stroke-opacity=".6"/>')
    rnd = random.Random(1227)
    xo, n_h, n_f = X0 + 160, 28, 10
    y, hist = 182.0, []
    for i in range(n_h + 1):
        hist.append((X0 + (xo - X0) * i / n_h, y))
        y += rnd.gauss(-0.4, 5.0)
    yo, sig, dx = hist[-1][1], 6.6, (X1 - xo) / n_f
    band = lambda z: [(xo + k * dx, yo - z * sig * math.sqrt(k)) for k in range(n_f + 1)] + \
        [(xo + k * dx, yo + z * sig * math.sqrt(k)) for k in range(n_f, -1, -1)]
    real, ry, rr = [], yo, random.Random(7)
    for k in range(1, n_f + 1):
        ry = min(max(ry + rr.gauss(0.3, 4.6), yo - sig * math.sqrt(k)), yo + sig * math.sqrt(k))
        real.append((xo + k * dx, ry))
    parts += [txt(X0, Y0 - 8, "7-day forecast, 80% / 95% intervals", 12.5, "#4a2c1c", 700),
              f'<line x1="{X0}" x2="{X1}" y1="{Y1}" y2="{Y1}" stroke="{C["line"]}"/>',
              f'<line x1="{xo}" x2="{xo}" y1="{Y0 + 10}" y2="{Y1}" stroke="{C["ink3"]}" stroke-dasharray="3 3"/>',
              f'<g class="fan"><path d="{path(band(1.96), True)}" fill="{C["blue"]}" fill-opacity=".18"/>',
              f'<path d="{path(band(1.2816), True)}" fill="{C["blue"]}" fill-opacity=".38"/>',
              f'<path class="march" d="{path([(xo, yo), (X1, yo)])}" stroke="{C["amber"]}" stroke-width="2.2" stroke-dasharray="5 4" fill="none"/></g>',
              f'<path class="draw" pathLength="1" d="{path(hist)}" fill="none" stroke="{C["plum"]}" stroke-width="2.2" stroke-linejoin="round"/>',
              "".join(f'<circle class="dot" style="animation-delay:{k * .18:.2f}s" cx="{px:.1f}" cy="{py:.1f}" r="3.4" fill="{C["coral"]}" stroke="#ffffff" stroke-width="1"/>' for k, (px, py) in enumerate(real)),
              f'<g class="dot" style="animation-delay:{(n_f - 1) * .18:.2f}s"><circle class="ping" cx="{real[-1][0]:.1f}" cy="{real[-1][1]:.1f}" r="4" fill="{C["coral"]}"/></g>',
              txt(X0, Y1 + 22, "● history", 12, C["plum"], 600), txt(xo + 4, Y1 + 22, "- - median", 12, C["amber"], 600),
              txt(X1, Y1 + 22, "● actual", 12, C["coral"], 600, SANS, "end")]
    style = """.type{animation:type 2.4s steps(52) .1s both}@keyframes type{from{clip-path:inset(0 100% 0 0)}to{clip-path:inset(0 0 0 0)}}
.seg{transform-box:fill-box;transform-origin:0 50%;animation:seg .9s cubic-bezier(.2,.8,.2,1) both}@keyframes seg{from{transform:scaleX(0)}}
.draw{stroke-dasharray:1;animation:draw 10s ease-in-out infinite}@keyframes draw{0%{stroke-dashoffset:1}25%,100%{stroke-dashoffset:0}}
.fan{transform-box:fill-box;transform-origin:0 50%;animation:fan 10s ease-out infinite}@keyframes fan{0%,22%{transform:scaleX(0);opacity:0}38%,100%{transform:scaleX(1);opacity:1}}
.dot{animation:dot 10s ease-out infinite}@keyframes dot{0%,40%{opacity:0}45%,96%{opacity:1}100%{opacity:0}}
.march{animation:march 1.1s linear infinite}@keyframes march{to{stroke-dashoffset:-9}}"""
    return card(1200, 340, "\n".join(parts), "Senior Data Scientist",
                "Senior Data Scientist: 8+ years of predictive modeling, data pipelines and LLM and RAG systems. "
                "A small forecast plot with 80% and 95% intervals and the actual values landing inside them.",
                band=True, blobs=[(1090, 60, 160, C["amber"], .2), (420, 330, 150, C["coral"], .12), (620, 10, 110, "#e2bf7a", .14)], bg="hero", style=style,
                sparkles=[(756, 70, "#f6d68f", 9), (812, 132, "#fbf0dc", 6, "dot"), (742, 204, "#a9cdf7", 8, "ring"), (700, 284, "#f6d68f", 7, "plus"),
                          (824, 268, "#f6d68f", 7), (30, 300, "#fbf0dc", 6), (612, 40, "#dcc6f7", 6, "dot"), (1184, 322, "#f6d68f", 6)])


# ---------------------------------------------------------------- currently
# (phrase, rendered width in px at Jost 21px, measured from the embedded font) - the width places the cursor
NOW = [("building RAG pipelines that answer with their sources", 476),
       ("tuning retrieval quality and latency against real evals", 461),
       ("forecasting with intervals, not point estimates", 397),
       ("shipping data pipelines that run unattended at 03:00", 469)]


def currently() -> str:
    n, slot = len(NOW), 4
    style = (f""".ph{{animation:ph {n * slot}s steps(34,end) infinite}}
@keyframes ph{{0%{{clip-path:inset(0 100% 0 0)}}11%,21%{{clip-path:inset(0 0 0 0)}}24.9%,100%{{clip-path:inset(0 100% 0 0)}}}}""")
    parts = [f'<circle class="ping" cx="42" cy="38" r="6" fill="{C["green"]}"/><circle cx="42" cy="38" r="6" fill="#3fbf6f"/>',
             txt(60, 44, "currently", 15, "#f6d68f", 600, MONO, extra='letter-spacing="1"'),
             txt(160, 44, "›", 22, "#f6d68f", 700)]
    for k, (s, w) in enumerate(NOW):
        parts.append(f'<g class="ph" style="animation-delay:-{((n - k) % n) * slot}s">' + txt(182, 45, esc(s), 21, "#fbf0dc", 500)
                     + f'<rect class="cur" x="{186 + w}" y="28" width="9" height="21" rx="1" fill="#f6d68f"/></g>')
    return card(1200, 76, "\n".join(parts), "Currently", "What I am working on: " + "; ".join(s for s, _ in NOW) + ".", style,
                blobs=[(1100, 40, 90, C["amber"], .2)], bg="hero",
                sparkles=[(1060, 26, "#f6d68f", 7), (1110, 52, "#fbf0dc", 5, "dot"), (1150, 28, "#a9cdf7", 6, "ring"), (1176, 56, "#f6d68f", 5, "plus")])


# ---------------------------------------------------------------- what I build
FOCUS = [
    ("01", "LLM + RAG", C["plum"], ["LangChain · OpenAI APIs", "embeddings · vector search", "question answering", "document summarization"]),
    ("02", "Predictive ML", C["blue"], ["regression · classification", "XGBoost · PyTorch · TF", "clustering · random forest", "feature engineering"]),
    ("03", "Data pipelines", C["teal"], ["ETL / ELT · data cleaning", "Spark · Databricks · Airflow", "Snowflake · BigQuery", "SQL · Python · R"]),
    ("04", "Eval + MLOps", C["coral"], ["LLM + retrieval evaluation", "CV · F1 · ROC-AUC · RMSE", "A/B · hypothesis testing", "FastAPI · Docker · K8s · AWS"]),
]


def whoami() -> str:
    style = """.shine{animation:shine 5s ease-in-out infinite}@keyframes shine{0%{transform:translateX(0)}35%,100%{transform:translateX(420px)}}
.pd{transform-box:fill-box;transform-origin:center;animation:pd 2.6s ease-in-out infinite}@keyframes pd{0%,100%{transform:scale(1)}50%{transform:scale(1.6)}}"""
    parts = ['<defs><linearGradient id="shg" x1="0" x2="1"><stop offset="0" stop-color="#fff" stop-opacity="0"/><stop offset=".5" stop-color="#fff" stop-opacity=".45"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></linearGradient></defs>',
             txt(40, 66, "What I build", 38, C["ink"], 700, DISPLAY),
             f'<rect class="cur" x="1164" y="49" width="8" height="16" rx="1" fill="{C["plum"]}"/>',
             txt(1160, 62, f'<tspan fill="{C["plum"]}">class</tspan> <tspan fill="{C["blue"]}" font-weight="700">SeniorDataScientist</tspan>'
                           f'(<tspan fill="{C["teal"]}">MLEngineer</tspan>, <tspan fill="{C["coral"]}">AIEngineer</tspan>):', 14, C["ink2"], 500, MONO, "end")]
    tw, gap, ty, th = 266, 22, 92, 262
    for i, (num, name, col, rows) in enumerate(FOCUS):
        x = 40 + i * (tw + gap)
        g = [f'<g class="rise" style="animation-delay:{i * .1:.1f}s">', headed_box(x, ty, tw, th, 66, col),
             txt(x + 20, ty + 26, num, 13, "#ffffff", 700, MONO, extra='fill-opacity=".8"'),
             (f'<clipPath id="h{i}"><rect x="{x}" y="{ty}" width="{tw}" height="66" rx="10"/></clipPath>'
              f'<g clip-path="url(#h{i})"><rect class="shine" style="animation-delay:{i * .7:.1f}s" x="{x - 130}" y="{ty}" width="110" height="66" fill="url(#shg)"/></g>'),
             txt(x + 20, ty + 53, esc(name), 24, "#ffffff", 700, DISPLAY)]
        for j, row in enumerate(rows):
            yy = ty + 106 + j * 38
            g.append(f'<circle class="pd" style="animation-delay:{i * .35 + j * .18:.2f}s" cx="{x + 26}" cy="{yy - 5}" r="4.5" fill="{col}"/>' + txt(x + 40, yy, esc(row), 15, C["ink"], 500))
        g.append("</g>")
        parts.append("".join(g))
    parts.append('<rect x="40" y="378" width="1120" height="42" rx="10" fill="#ffffff" fill-opacity=".75"/>'
                 + txt(60, 404, f'<tspan fill="{C["coral"]}" font-weight="700">principle</tspan> = "if it isn\'t out-of-sample, it didn\'t happen"'
                                f'     <tspan fill="{C["teal"]}" font-weight="700">reports</tspan> = "intervals, not point estimates, and the misses too"',
                       13.5, C["ink2"], 500, MONO))
    return card(1200, 450, "\n".join(parts), "What I build: four focus areas",
                "LLM and RAG applications; predictive machine learning; data pipelines; evaluation and MLOps. "
                "Principle: if it isn't out-of-sample, it didn't happen.", style,
                blobs=[(1150, 0, 120, C["blue"], .12), (40, 450, 120, C["plum"], .1)], bg="whoami",
                sparkles=[(290, 38, C["amber"], 9), (326, 64, C["teal"], 6, "dot"), (440, 44, C["plum"], 7, "plus"), (560, 62, C["blue"], 8, "ring"),
                          (680, 36, C["coral"], 7), (20, 230, C["amber"], 6), (1182, 240, C["teal"], 6, "dot"), (1182, 432, C["plum"], 6)])


# ---------------------------------------------------------------- divider
def divider() -> str:
    seg = "".join(f'<rect class="s" style="animation-delay:{k * .35:.2f}s" x="{518 + k * 34}" y="12" width="28" height="6" rx="3" fill="{c}"/>'
                  for k, c in enumerate(BAND))
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1200 30" width="1200" height="30" role="img" aria-label="divider">
<defs><linearGradient id="l" x1="0" x2="1"><stop offset="0" stop-color="{C['line']}" stop-opacity="0"/><stop offset="1" stop-color="{C['line']}"/></linearGradient>
<linearGradient id="r" x1="0" x2="1"><stop offset="0" stop-color="{C['line']}"/><stop offset="1" stop-color="{C['line']}" stop-opacity="0"/></linearGradient>
<linearGradient id="tail" x1="0" x2="1"><stop offset="0" stop-color="{C['blue']}" stop-opacity="0"/><stop offset="1" stop-color="{C['blue']}"/>
<animate attributeName="stop-color" values="{";".join(BAND + BAND[:1])}" dur="7s" repeatCount="indefinite"/></linearGradient></defs>
<style>.s{{animation:s 3.5s ease-in-out infinite}}@keyframes s{{0%,100%{{opacity:1}}50%{{opacity:.45}}}}
.comet{{animation:comet 7s cubic-bezier(.5,0,.5,1) infinite}}@keyframes comet{{from{{transform:translateX(60px)}}to{{transform:translateX(1180px)}}}}{REDUCED}</style>
<rect x="80" y="14" width="426" height="2" fill="url(#l)"/><rect x="694" y="14" width="426" height="2" fill="url(#r)"/>{seg}
<g class="comet"><rect x="-70" y="13.5" width="70" height="3" rx="1.5" fill="url(#tail)"/><circle cx="0" cy="15" r="4" fill="{C['blue']}"><animate attributeName="fill" values="{";".join(BAND + BAND[:1])}" dur="7s" repeatCount="indefinite"/></circle></g>
</svg>
'''


# ---------------------------------------------------------------- pipeline
STAGES = [
    ("Sources", C["blue"], [("Product events", "usage and adoption logs"), ("REST APIs", "markets, FX, prices"),
                            ("Documents", "PDFs, policies, FAQs"), ("Chain RPC", "Substrate storage")]),
    ("Ingest", C["teal"], [("ETL / ELT", "retries, checksums"), ("Lakehouse", "Databricks, Parquet"),
                           ("Warehouse", "Snowflake, BigQuery"), ("Scale-out", "Spark")]),
    ("Transform", C["green"], [("Point-in-time SQL", "no future joins"), ("Features", "engineered, versioned"),
                               ("Data contracts", "pandera, row checks"), ("Orchestration", "Airflow, Actions")]),
    ("Model", C["amber"], [("Gradient boosting", "XGBoost, LightGBM"), ("Deep learning", "PyTorch, TensorFlow"),
                           ("LLM + RAG", "LangChain, embeddings"), ("Statistics", "time series, GARCH")]),
    ("Evaluate", C["coral"], [("Walk-forward / CV", "no look-ahead"), ("Metrics", "F1, ROC-AUC, CRPS"),
                              ("LLM + retrieval", "relevance, latency"), ("Experiments", "A/B, hypothesis tests")]),
    ("Serve", C["plum"], [("APIs", "FastAPI, REST"), ("Dashboards", "Tableau, Power BI"),
                          ("Deploy", "Docker, K8s, AWS"), ("Monitoring", "drift, append-only log")]),
]
GATES = ["schema check", "point-in-time", "leakage audit", "beats baseline?", "release gate"]


def pipeline() -> str:
    cw, gap, x0, top, lane = 176, 16, 32, 28, 384
    style = """.wave{opacity:0;animation:wave 8s ease-in-out infinite}@keyframes wave{0%,100%{opacity:0}5%{opacity:.28}14%{opacity:0}}
.nudge{animation:nudge .9s ease-in-out infinite alternate}@keyframes nudge{to{transform:translateX(3px)}}
.gate{transform:rotate(45deg);animation:gate 6s ease-in-out infinite}
@keyframes gate{0%,100%{transform:rotate(45deg) scale(1)}50%{transform:rotate(45deg) scale(1.3)}}"""
    parts = []
    for i, (name, col, rows) in enumerate(STAGES):
        x = x0 + i * (cw + gap)
        parts.append(headed_box(x, top, cw, 306, 46, col)
                     + txt(x + 16, top + 30, f"{i + 1}", 15, "#ffffff", 400, SANS, extra='fill-opacity=".8"')
                     + txt(x + 34, top + 31, name, 19, "#ffffff", 700, DISPLAY))
        for j, (main, sub) in enumerate(rows):
            y = top + 84 + j * 62
            parts.append(f'<rect x="{x + 12}" y="{y - 20}" width="{cw - 24}" height="50" rx="8" fill="#ffffff"/>'
                         f'<rect class="wave" style="animation-delay:{i * 1.1 + j * .15:.2f}s" x="{x + 12}" y="{y - 20}" width="{cw - 24}" height="50" rx="8" fill="{col}"/>'
                         f'<rect x="{x + 12}" y="{y - 20}" width="4" height="50" rx="2" fill="{col}"/>'
                         + txt(x + 26, y + 1, esc(main), 14.5, C["ink"], 600) + txt(x + 26, y + 19, esc(sub), 12.5, C["ink2"]))
        if i < len(STAGES) - 1:
            nxt = STAGES[i + 1][1]
            ax, gx = x + cw + 4, x + cw + gap / 2
            parts.append(f'<path class="nudge" d="M{ax + 2},{top + 17}l6,6l-6,6" stroke="{nxt}" stroke-width="2.4" fill="none" stroke-linecap="round" stroke-linejoin="round"/>'
                         f'<line x1="{gx}" x2="{gx}" y1="{top + 310}" y2="{lane - 10}" stroke="{C["grey"]}" stroke-dasharray="2 3"/>'
                         f'<g transform="translate({gx} {lane})"><rect class="gate" style="animation-delay:{i * 1.1:.1f}s" x="-8" y="-8" width="16" height="16" rx="3" fill="{nxt}" stroke="#ffffff" stroke-width="2"/></g>'
                         + txt(gx, lane + 30, esc(GATES[i]), 13, nxt, 700, SANS, "middle"))
    lane_d = f"M{x0},{lane}H{1200 - x0}"
    packets = "".join(f'<circle r="4" fill="{c}"><animateMotion dur="10s" begin="{k * 2}s" repeatCount="indefinite" path="{lane_d}"/></circle>'
                      for k, c in enumerate(BAND))
    parts.append(f'<path d="{lane_d}" stroke="{C["line"]}" stroke-width="2"/>{packets}')
    return card(1200, 440, "\n".join(parts), "How a project usually goes",
                "Six stages from sources to serving, with the tools used at each, and a quality gate between stages: "
                "schema check, point-in-time joins, leakage audit, beating the baseline, and a release gate.", style, bg="pipeline",
                sparkles=[(18, 420, C["amber"], 6), (1182, 420, C["plum"], 6, "dot"), (14, 200, C["teal"], 5, "dot"), (1186, 200, C["coral"], 5)])


# ---------------------------------------------------------------- project cards
def project_card(tag, repo, col, question, method, results, right, live=None, h=372, link="", blob=None, bg="churn") -> str:
    style = """.res{animation:res .7s ease-out both}@keyframes res{from{opacity:0;transform:translateX(-12px)}}
.glint{animation:glint 3.6s ease-in-out infinite}@keyframes glint{from{transform:translateY(-90px)}to{transform:translateY(""" + str(h + 90) + """px)}}
.grow{transform-box:fill-box;transform-origin:0 50%;animation:grow 1.2s cubic-bezier(.2,.8,.2,1) both}@keyframes grow{from{transform:scaleX(0)}}"""
    tg, tw = pill(40, 30, tag, col, 26, 12.5)
    parts = [f'<rect x="0" y="0" width="8" height="{h}" fill="{col}"/>',
             '<defs><linearGradient id="gl" x1="0" x2="0" y1="0" y2="1"><stop offset="0" stop-color="#fff" stop-opacity="0"/><stop offset=".5" stop-color="#fff" stop-opacity=".8"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></linearGradient></defs>',
             '<rect class="glint" x="0" y="0" width="8" height="90" fill="url(#gl)"/>', tg, txt(40 + tw + 12, 48, esc(repo), 15, col, 700, MONO)]
    if live:
        lw = len(live) * 7.4 + 38
        parts.append(f'<rect x="{1164 - lw:.1f}" y="30" width="{lw:.1f}" height="26" rx="13" fill="{C["green"]}" fill-opacity=".12" stroke="{C["green"]}" stroke-opacity=".45"/>'
                     f'<circle class="ping" cx="{1164 - lw + 15:.1f}" cy="43" r="4" fill="{C["green"]}"/><circle cx="{1164 - lw + 15:.1f}" cy="43" r="4" fill="{C["green"]}"/>'
                     + txt(1164 - lw + 27, 47.5, esc(live), 12.5, C["green"], 700))
    for k, line in enumerate(question):
        parts.append(f'<g class="rise" style="animation-delay:{.1 + k * .15:.2f}s">' + txt(40, 94 + k * 31, esc(line), 25, C["ink"], 700, DISPLAY) + "</g>")
    y = 94 + len(question) * 31 + 6
    for line in method:
        parts.append(txt(40, y, esc(line), 14, C["ink2"]))
        y += 21
    y += 16
    for k, (mark, mcol, line) in enumerate(results):
        parts.append(f'<g class="res" style="animation-delay:{.6 + k * .3:.2f}s"><circle cx="49" cy="{y - 5}" r="9.5" fill="{mcol}"/>' + txt(49, y - 0.5, mark, 11, "#ffffff", 800, SANS, "middle")
                     + txt(68, y, esc(line), 15.5, C["ink"]) + "</g>")
        y += 29
    if link:
        parts.append(txt(40, h - 24, esc(link), 13, col, 600, MONO))
    parts.append(right)
    return card(1200, h, "\n".join(parts), f"{tag} {repo}", " ".join(question) + " " + " ".join(r[2] for r in results), style,
                blobs=[(1180, 10, 130, blob or col, .14)], bg=bg,
                sparkles=[(470, 34, col, 8), (530, 58, C["amber"], 5, "dot"), (600, 36, C["plum"], 6, "plus"), (16, 150, "#ffffff", 5, "dot"),
                          (760, 352, C["teal"], 7, "ring"), (930, 356, col, 6), (1100, 350, C["amber"], 5, "dot"), (640, 350, C["plum"], 6)])


def panel(x, y, w, h, title, col=None) -> str:
    col = col or C["blue"]
    return (f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="10" fill="#ffffff" fill-opacity=".8"/>'
            f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="10" fill="{col}" fill-opacity=".07" stroke="{col}" stroke-opacity=".3"/>'
            + txt(x + 18, y + 28, esc(title), 13.5, col, 700))


def churn_card() -> str:
    X, Y, col = 680, 76, C["coral"]
    right = [panel(X, Y, 484, 252, "Churners found per 100 calls, per week", col)]
    groups = [("Synthetic data, 13 test weeks", 9.4, 19.5), ("Real data (KKBox), 8 test weeks", 58, 97)]
    for g, (name, rule, model) in enumerate(groups):
        gy, top = Y + 64 + g * 96, max(rule, model)
        right.append(txt(X + 18, gy, esc(name), 13, C["ink"], 700))
        for k, (lab, v, bc) in enumerate((("current rule", rule, C["grey"]), ("XGBoost list", model, col))):
            by, bw = gy + 12 + k * 26, 230 * v / top
            right.append(txt(X + 18, by + 14, lab, 12.5, C["ink2"])
                         + f'<rect class="grow" style="animation-delay:{.2 + g * .3 + k * .15:.2f}s" x="{X + 124}" y="{by + 2}" width="{bw:.1f}" height="17" rx="4" fill="{bc}"/>'
                         + txt(X + 132 + bw, by + 15.5, f"{v:g}", 13, C["ink"], 700))
        right.append(f'<g class="beat" style="animation-delay:{g * 1.2}s"><rect x="{X + 400}" y="{gy + 14}" width="68" height="38" rx="8" fill="{C["plum"] if g else col}"/>'
                     + txt(X + 434, gy + 41, f"{model / rule:.1f}×", 22, "#ffffff", 700, DISPLAY, "middle") + "</g>")
    right.append(txt(X + 18, Y + 238, "Churn = voluntary within 30 days (synthetic) / no renewal within 30 days (KKBox)", 11, C["ink2"]))
    return project_card(
        "EXP-01", "customer-churn-retention-lab", col,
        ["Who should a 100-call retention team phone each", "Monday, and does calling them pay for itself?"],
        ["Point-in-time SQL snapshots, capacity-aware ranking, leakage audits,", "and a pre-registered trial judged on profit rather than AUC."],
        [("✓", C["green"], "About 2× the churners of the current rule, in all 13 test weeks"),
         ("✓", C["green"], "Holds on real data: 97 vs 58 churners per 100 calls"),
         ("!", C["amber"], "Trial cut churn by 3.6 pp, but the profit interval still includes 0")],
        "".join(right), link="github.com/minion1227/customer-churn-retention-lab", blob=C["amber"])


def alphacast_card(D: dict) -> str:
    lv = D["meta"]["levels"]
    qi = lambda r, l: r["q"][min(range(len(lv)), key=lambda i: abs(lv[i] - l))]
    head = D["meta"]["headline"]
    rows = sorted((m for m in D["metrics"] if m["freq"] == "4h" and m["model"] == head), key=lambda m: m["h"])
    m7 = next((m for m in D["metrics"] if m["freq"] == "1d" and m["model"] == head and m["h"] == 7), None)
    r7 = D["forecast"]["1d"][-1]
    issued = (D["meta"].get("issued") or D["meta"].get("built") or "")[:16].replace("T", " ")
    solid = [f"{4 * m['h']}h" for m in rows if m.get("lo") is not None and m["lo"] > 0]
    weak = [f"{4 * m['h']}h" for m in rows if not (m.get("lo") is not None and m["lo"] > 0)]
    X, Y, W = 680, 76, 484
    right = [panel(X, Y, W, 150, "CRPS skill vs. a tuned baseline, with 95% CI", C["blue"])]
    lo_ax, hi_ax = min(-0.5, *(m["lo"] * 100 for m in rows if m.get("lo") is not None)), max(1, *(m["hi"] * 100 for m in rows if m.get("hi") is not None))
    sx = lambda v: X + 104 + (W - 280) * (v - lo_ax) / (hi_ax - lo_ax)
    zx = sx(0)
    right.append(f'<line x1="{zx:.1f}" x2="{zx:.1f}" y1="{Y + 42}" y2="{Y + 136}" stroke="{C["ink3"]}" stroke-dasharray="3 4"/>'
                 + txt(zx, Y + 146, "0 = baseline", 10.5, C["ink2"], 400, SANS, "middle"))
    for k, m in enumerate(rows):
        yy = Y + 58 + k * 28
        ok = m.get("lo") is not None and m["lo"] > 0
        col = [C["blue"], C["teal"], C["plum"]][k % 3] if ok else C["grey"]
        right.append(txt(X + 18, yy + 4.5, f"{4 * m['h']} hours", 13, C["ink"], 700))
        if m.get("lo") is not None:
            right.append(f'<line class="grow" style="animation-delay:{.2 + k * .15:.2f}s" x1="{sx(m["lo"] * 100):.1f}" x2="{sx(m["hi"] * 100):.1f}" y1="{yy}" y2="{yy}" stroke="{col}" stroke-width="3.5" stroke-linecap="round"/>')
        right.append(f'<circle cx="{sx(m["skill"] * 100):.1f}" cy="{yy}" r="6" fill="{col}" stroke="#ffffff" stroke-width="2"/>')
        lab = f'{m["skill"] * 100:+.1f}%' + (f' [{m["lo"] * 100:+.1f}, {m["hi"] * 100:+.1f}]' if m.get("lo") is not None else "")
        right.append(txt(X + W - 16, yy + 4.5, lab.replace("-", "−"), 12, col if ok else C["ink2"], 700, MONO, "end"))
    # tonight's 7-day range, on its own scale
    Y2 = Y + 162
    right.append(panel(X, Y2, W, 120, f"Live 7-day forecast, issued {issued} UTC", C["teal"]))
    a, b, c0, med = qi(r7, 0.025), qi(r7, 0.975), r7["last"], r7["median"]
    s2 = lambda v: X + 20 + (W - 40) * (v - a) / (b - a)
    right.append(f'<rect class="grow" x="{s2(a):.1f}" y="{Y2 + 46}" width="{s2(b) - s2(a):.1f}" height="12" rx="6" fill="{C["teal"]}" fill-opacity=".25"/>'
                 f'<rect class="grow" style="animation-delay:.2s" x="{s2(qi(r7, .1)):.1f}" y="{Y2 + 46}" width="{s2(qi(r7, .9)) - s2(qi(r7, .1)):.1f}" height="12" rx="6" fill="{C["teal"]}" fill-opacity=".7"/>'
                 f'<line x1="{s2(c0):.1f}" x2="{s2(c0):.1f}" y1="{Y2 + 40}" y2="{Y2 + 64}" stroke="{C["ink"]}" stroke-width="2" stroke-dasharray="2 2"/>'
                 f'<circle class="ping" cx="{s2(med):.1f}" cy="{Y2 + 52}" r="6" fill="{C["amber"]}"/><circle cx="{s2(med):.1f}" cy="{Y2 + 52}" r="6" fill="{C["amber"]}" stroke="#ffffff" stroke-width="2"/>')
    right.append(txt(s2(a), Y2 + 77, "2.5%", 10.5, C["ink2"]) + txt(s2(b), Y2 + 77, "97.5%", 10.5, C["ink2"], 400, SANS, "end")
                 + txt(s2(c0), Y2 + 77, "now", 10.5, C["ink"], 700, SANS, "middle"))
    right.append(txt(X + 20, Y2 + 103, f"80% range τ{qi(r7, .1):.5f} – τ{qi(r7, .9):.5f}  ·  median τ{med:.5f}  ·  P(up) {r7['p_up'] * 100:.0f}%", 12, C["ink"], 500, MONO))
    track = D.get("track") or {}
    ledger = (f"Public ledger: {track.get('n_issued', 0)} forecasts issued, {track.get('n_scored', 0)} scored (spec {track.get('spec')})."
              if track.get("n_issued") else "Forecasts go into a public ledger with a frozen spec and get scored every night.")
    results = []
    if solid:
        results.append(("✓", C["green"], f"Real probabilistic edge at {' and '.join(solid)}: the interval clears zero"))
    if weak:
        results.append(("–", C["grey"], f"{', '.join(weak)}: within the noise"))
    results.append(("✗", C["red"], "No point forecast beats the random walk"))
    cov = f" · 7-day 80% range held {m7['cov80'] * 100:.1f}% of {int(m7['n'])} closes" if m7 and m7.get("cov80") is not None else ""
    return project_card(
        "EXP-02", "alphacast", C["blue"],
        ["Can on-chain pool data forecast a Bittensor subnet", "token better than a random walk?"],
        ["Eight models, walk-forward evaluation, CRPS against adaptive random walks.", ledger],
        results, "".join(right), live="live, updated nightly", h=380,
        link="minion1227.github.io/alphacast" + cov, blob=C["teal"], bg="alphacast")


# ---------------------------------------------------------------- activity
def contributions() -> tuple[list[tuple[dt.date, int]], str]:
    if TOKEN:
        q = {"query": "query($l:String!){user(login:$l){contributionsCollection{contributionCalendar{weeks{contributionDays{date contributionCount}}}}}}",
             "variables": {"l": LOGIN}}
        try:
            j = json.loads(get("https://api.github.com/graphql", json.dumps(q).encode(), {"Authorization": f"bearer {TOKEN}", "Content-Type": "application/json"}))
            weeks = j["data"]["user"]["contributionsCollection"]["contributionCalendar"]["weeks"]
            return [(dt.date.fromisoformat(d["date"]), d["contributionCount"]) for w in weeks for d in w["contributionDays"]], "github-graphql"
        except Exception as e:  # noqa: BLE001 - fall back to the public calendar page
            print(f"  graphql failed ({e}); using the public calendar page", file=sys.stderr)
    h = get(f"https://github.com/users/{LOGIN}/contributions", headers={"Accept": "text/html"}).decode("utf-8")
    ids = {i: d for d, i in re.findall(r'data-date="([0-9-]+)" id="(contribution-day-component-[0-9-]+)"', h)}
    out = []
    for f, t in re.findall(r'<tool-tip[^>]*for="(contribution-day-component-[0-9-]+)"[^>]*>([^<]*)</tool-tip>', h):
        m = re.match(r"(\d+) contributions?", t)
        if f in ids:
            out.append((dt.date.fromisoformat(ids[f]), int(m.group(1)) if m else 0))
    if len(out) < 300:
        raise RuntimeError("could not read the contribution calendar")
    return sorted(out), "public-calendar"


MILESTONE_REPOS = ("alphacast", "customer-churn-retention-lab")


def milestones() -> list[tuple[dt.date, str]]:
    try:
        hdr = {"Authorization": f"bearer {TOKEN}"} if TOKEN else {}
        rs = json.loads(get(f"https://api.github.com/users/{LOGIN}/repos?per_page=100&type=owner", headers=hdr))
        return sorted((dt.date.fromisoformat(r["created_at"][:10]), r["name"]) for r in rs
                      if not r["fork"] and r["name"] in MILESTONE_REPOS)
    except Exception as e:  # noqa: BLE001
        print(f"  repos failed ({e})", file=sys.stderr)
        return []


def activity(contrib: tuple[list[tuple[dt.date, int]], str], marks: list[tuple[dt.date, str]]) -> str:
    days, source = contrib
    first = next((d for d, v in days if v), days[0][0])
    first = first.replace(day=1)
    days = [(d, v) for d, v in days if d >= first]
    total, active = sum(v for _, v in days), sum(1 for _, v in days if v)
    longest = run = 0
    for _, v in days:
        run = run + 1 if v else 0
        longest = max(longest, run)
    wd = [0] * 7
    for d, v in days:
        wd[d.weekday()] += v
    busiest = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"][max(range(7), key=wd.__getitem__)]
    peak = max(days, key=lambda p: p[1])
    # two stacked panels on one time axis, each with its own scale: cumulative total above, daily counts below
    X, W = 40, 756
    T0, T1 = 112, 266
    B0, B1 = 286, 328
    n = len(days)
    sx = lambda i: X + W * i / max(1, n - 1)
    cum, acc = [], 0
    for _, v in days:
        acc += v
        cum.append(acc)
    sy = lambda c: T1 - (T1 - T0) * c / max(1, total)
    area = [(sx(i), sy(c)) for i, c in enumerate(cum)]
    vmax = max(v for _, v in days) or 1
    bars = "".join(f'<rect x="{sx(i) - 1:.1f}" y="{B1 - (B1 - B0) * v / vmax:.1f}" width="2.4" height="{(B1 - B0) * v / vmax:.1f}" fill="url(#bars)"/>'
                   for i, (_, v) in enumerate(days) if v)
    months = "".join(txt(sx(i), B1 + 19, d.strftime("%b"), 11.5, C["ink2"], 500, SANS, "middle")
                     for i, (d, _) in enumerate(days) if d.day == 1)
    halo = f'stroke="{C["bg"]}" stroke-width="4" paint-order="stroke"'
    mk = []
    for d, name in marks:
        i = (d - first).days
        if 0 <= i < n:
            x = sx(i)
            mk.append(f'<line x1="{x:.1f}" x2="{x:.1f}" y1="{T0 + 34}" y2="{B1}" stroke="{C["coral"]}" stroke-dasharray="3 3"/>'
                      + txt(x - 8, T0 + 84 + 18 * len(mk), "new repo: " + esc(name), 12, C["coral"], 700, SANS, "end", halo))
    style = """.draw{stroke-dasharray:1;animation:draw 2.6s cubic-bezier(.45,.05,.25,1) both}@keyframes draw{from{stroke-dashoffset:1}}
.grow{transform-box:fill-box;transform-origin:50% 100%;animation:grow 1s ease-out both}@keyframes grow{from{transform:scaleY(0)}}"""
    SX = 840
    stats = [("Contributions", f"{total:,}", C["blue"]), ("Active days", f"{active}", C["teal"]),
             ("Longest streak", f"{longest} days", C["amber"]), ("Busiest day", f"{peak[1]} · {peak[0]:%d %b}", C["coral"])]
    st = []
    for k, (lab, val, col) in enumerate(stats):
        tx, ty = SX + (k % 2) * 166, 30 + (k // 2) * 84
        st.append(f'<g class="rise" style="animation-delay:{.2 + k * .15:.2f}s"><rect x="{tx}" y="{ty}" width="158" height="74" rx="10" fill="#ffffff" fill-opacity=".8"/><rect x="{tx}" y="{ty}" width="158" height="74" rx="10" fill="{col}" fill-opacity=".1" stroke="{col}" stroke-opacity=".35"/>'
                  + txt(tx + 14, ty + 26, esc(lab), 13, col, 600) + txt(tx + 14, ty + 58, esc(val), 25, C["ink"], 700, DISPLAY) + "</g>")
    st.append(f'<rect x="{SX}" y="204" width="324" height="166" rx="10" fill="#ffffff" fill-opacity=".8"/><rect x="{SX}" y="204" width="324" height="166" rx="10" fill="{C["plum"]}" fill-opacity=".07" stroke="{C["plum"]}" stroke-opacity=".3"/>'
              + txt(SX + 14, 230, f"By weekday · busiest {busiest}", 12.5, C["plum"], 700))
    wmax = max(wd) or 1
    wcol = [C["blue"], C["teal"], C["green"], C["amber"], C["coral"], C["plum"], C["blue"]]
    for k, v in enumerate(wd):
        bx, bh = SX + 30 + k * 40, 90 * v / wmax
        st.append(f'<rect class="grow" style="animation-delay:{.3 + k * .06:.2f}s" x="{bx}" y="{340 - bh:.1f}" width="24" height="{bh:.1f}" rx="4" fill="{wcol[k]}"/>'
                  + txt(bx + 12, 360, "MTWTFSS"[k], 11.5, C["ink2"], 600, SANS, "middle"))
    defs = (f'<defs><linearGradient id="area" x1="0" x2="1"><stop offset="0" stop-color="{C["blue"]}"/><stop offset="1" stop-color="{C["plum"]}"/></linearGradient>'
            f'<linearGradient id="bars" x1="0" x2="0" y1="0" y2="1"><stop offset="0" stop-color="{C["teal"]}"/><stop offset="1" stop-color="{C["blue"]}"/></linearGradient></defs>')
    body = "\n".join([
        defs,
        txt(40, 46, f'$ python scripts/render.py <tspan fill="{C["ink3"]}">--source {source}</tspan>', 13, C["teal"], 600, MONO),
        txt(40, 82, f'GitHub activity <tspan font-style="italic" font-weight="600" fill="{C["plum"]}">since {first:%B %Y}</tspan>', 28, C["ink"], 700, DISPLAY),
        txt(X, T0 - 8, "Cumulative contributions", 12, C["blue"], 700),
        f'<line x1="{X}" x2="{X + W}" y1="{T1}" y2="{T1}" stroke="{C["line"]}"/>',
        f'<path d="{path(area + [(sx(n - 1), T1), (X, T1)], True)}" fill="url(#area)" fill-opacity=".16"/>',
        f'<path class="draw" pathLength="1" d="{path(area)}" fill="none" stroke="url(#area)" stroke-width="2.6"/>',
        txt(X, B0 - 4, f"Per day (max {vmax})", 12, C["teal"], 700),
        f'<line x1="{X}" x2="{X + W}" y1="{B1}" y2="{B1}" stroke="{C["line"]}"/>',
        bars, months, *mk,
        txt(X + W, sy(total) - 10, f"{total:,}", 14, C["plum"], 800, SANS, "end", halo),
        f'<circle class="ping" cx="{X + W}" cy="{sy(total):.1f}" r="5" fill="{C["plum"]}"/><circle cx="{X + W}" cy="{sy(total):.1f}" r="5" fill="{C["plum"]}" stroke="#ffffff" stroke-width="2"/>',
        *st,
        txt(40, 384, f"rendered {dt.datetime.now(dt.UTC):%Y-%m-%d %H:%M} UTC by .github/workflows/profile.yml · no third-party stat widgets", 11.5, C["ink3"], 400, MONO),
    ])
    return card(1200, 400, body, "GitHub activity",
                f"{total} contributions since {first:%B %Y}, {active} active days, longest streak {longest} days, busiest weekday {busiest}.", style, bg="activity",
                sparkles=[(520, 36, C["amber"], 8), (580, 62, C["teal"], 5, "dot"), (650, 40, C["plum"], 6, "plus"), (730, 60, C["blue"], 7, "ring"),
                          (1182, 384, C["coral"], 6), (14, 200, C["teal"], 5, "dot")])


# ---------------------------------------------------------------- footer
H0 = 'H<tspan font-size="16" dy="5">0</tspan><tspan dy="-5">'


def footer() -> str:
    cx, base, sd = 300, 172, 54
    pdf = lambda z: math.exp(-z * z / 2)
    curve = [(cx + z * sd, base - 108 * pdf(z)) for z in [i / 20 for i in range(-70, 71)]]
    tail = [(cx + z * sd, base - 108 * pdf(z)) for z in [1.645 + i / 20 for i in range(48)]]
    tail = [(cx + 1.645 * sd, base)] + tail + [(tail[-1][0], base)]
    body_ = [(cx + z * sd, base - 108 * pdf(z)) for z in [i / 20 for i in range(-70, 34)]]
    body_ = [(cx - 3.5 * sd, base)] + body_ + [(body_[-1][0], base)]
    zx = cx + 3.1 * sd
    rnd = random.Random(42)
    confetti = "".join(
        f'<g transform="translate({rnd.uniform(560, 1180):.0f} 0)"><rect class="conf" style="animation-duration:{rnd.uniform(4.5, 8):.1f}s;animation-delay:-{rnd.uniform(0, 8):.1f}s" '
        f'x="-3" y="-12" width="{rnd.choice([5, 6, 7])}" height="{rnd.choice([9, 11, 12])}" rx="1.5" fill="{BAND[k % 5]}" fill-opacity=".5"/></g>'
        for k in range(16))
    style = """.conf{animation:conf 6s linear infinite}@keyframes conf{from{transform:translateY(-20px) rotate(0deg)}to{transform:translateY(250px) rotate(600deg)}}
.tail{animation:tail 9s ease-in-out infinite}@keyframes tail{0%,8%{opacity:0}22%,100%{opacity:1}}
.obs{animation:obs 9s ease-in-out infinite}@keyframes obs{0%,26%{opacity:0;transform:translateY(-10px)}36%,100%{opacity:1;transform:none}}
.verdict{animation:verdict 9s ease-in-out infinite}@keyframes verdict{0%,40%{opacity:0}50%,100%{opacity:1}}"""
    body = f'''
{confetti}
<line x1="{cx - 3.6 * sd}" x2="{cx + 3.8 * sd}" y1="{base}" y2="{base}" stroke="{C['ink3']}"/>
<path d="{path(body_, True)}" fill="{C['blue']}" fill-opacity=".14"/>
<path d="{path(curve)}" fill="none" stroke="{C['blue']}" stroke-width="2.4"/>
<path class="tail" d="{path(tail, True)}" fill="{C['coral']}" fill-opacity=".75"/>
{txt(cx + 1.645 * sd + 22, base + 22, "α = 0.05", 13, C["coral"], 700, SANS, "middle")}
<g class="obs"><line x1="{zx}" x2="{zx}" y1="{base - 76}" y2="{base}" stroke="{C['plum']}" stroke-width="2.6"/>
<circle cx="{zx}" cy="{base - 76}" r="6" fill="{C['plum']}"/>{txt(zx, base - 88, "z = 3.1", 14, C["plum"], 800, SANS, "middle")}</g>
{txt(640, 74, H0 + ": this is just another GitHub profile.</tspan>", 27, C["ink"], 700, DISPLAY)}
{txt(640, 104, f'test statistic <tspan fill="{C["plum"]}" font-weight="700">z = 3.1</tspan>  →  <tspan fill="{C["coral"]}" font-weight="700">p ≈ 0.001</tspan> (one-sided)', 14, C["ink2"], 400, MONO)}
<g class="verdict">{txt(640, 150, "Reject " + H0 + ". Thanks for reading.</tspan>", 28, C["green"], 600, DISPLAY, extra='font-style="italic"')}
{txt(640, 176, "(effect size not pre-registered; replication welcome)", 13, C["ink3"], 400, MONO)}</g>
'''
    return card(1200, 220, body, "Footer: a hypothesis test", "A normal curve with a shaded rejection region; the observed statistic "
                "z = 3.1 falls inside it, so the null hypothesis that this is just another profile is rejected.", style, band=True,
                blobs=[(1160, 200, 120, C["green"], .14), (80, 20, 110, C["amber"], .12)], bg="footer",
                sparkles=[(40, 60, C["amber"], 8), (90, 120, C["plum"], 5, "dot"), (560, 40, C["teal"], 7, "plus"), (530, 190, C["coral"], 6)])


# ---------------------------------------------------------------- main
def main() -> int:
    if "--live" not in sys.argv:
        print("static")
        write("hero.svg", hero())
        write("currently.svg", currently())
        write("whoami.svg", whoami())
        write("divider.svg", divider())
        write("pipeline.svg", pipeline())
        write("churn.svg", churn_card())
        write("footer.svg", footer())
    print("live")
    failures = 0
    try:
        write("generated/alphacast.svg", alphacast_card(json.loads(get(ALPHACAST))))
    except Exception as e:  # noqa: BLE001 - keep yesterday's card
        failures += 1
        print(f"  alphacast card kept as is: {e}", file=sys.stderr)
    try:
        write("generated/activity.svg", activity(contributions(), milestones()))
    except Exception as e:  # noqa: BLE001
        failures += 1
        print(f"  activity card kept as is: {e}", file=sys.stderr)
    return 1 if failures == 2 else 0


if __name__ == "__main__":
    sys.exit(main())
