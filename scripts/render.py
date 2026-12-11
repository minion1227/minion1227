#!/usr/bin/env python3
"""Render every image on this GitHub profile. Python standard library only.

Static (deterministic, seeded):  hero, whoami, divider, pipeline, churn experiment card, footer.
Live (re-rendered nightly by .github/workflows/profile.yml):
  - alphacast experiment card, from the forecast dashboard's published data bundle
  - activity card, from the GitHub contribution calendar (GraphQL API; public calendar page as fallback)

A live source that cannot be reached leaves the previous image in place: the job never publishes a blank card.
"""

from __future__ import annotations

import datetime as dt
import json
import math
import os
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

# palette: ivory pages with champagne-gold hairlines; onyx "covers" (hero, footer) with gold type.
X_ = dict(ivory="#faf7f0", card="#fffdf9", cream="#f4eee1", ink="#141316", ink2="#55515c", ink3="#8f8a93",
          hair="#e3d6b6", hair2="#d2bf8f", gold="#b8924a", goldtext="#8a6a2e",
          onyx0="#0a0a0b", onyx1="#171614", dink="#f4efe6", dink2="#bdb5a8", dink3="#857e74", champ="#dcc28b",
          navy="#1f2a48", emerald="#2f6b55", wine="#8e3b46", stone="#bdb6a8")
# names the data cards were written against, mapped onto the ivory page
C = dict(bg0=X_["ivory"], bg1=X_["ivory"], panel=X_["card"], line=X_["hair"], line2=X_["hair2"], ink=X_["ink"],
         ink2=X_["ink2"], ink3=X_["ink3"], cyan=X_["navy"], blue=X_["navy"], indigo=X_["navy"], violet=X_["navy"],
         amber=X_["gold"], green=X_["emerald"], red=X_["wine"], grey=X_["stone"])
MONO = "ui-monospace,SFMono-Regular,Menlo,Consolas,'Liberation Mono',monospace"
SANS = "-apple-system,BlinkMacSystemFont,'Segoe UI',Helvetica,Arial,sans-serif"
SERIF = "Didot,'Bodoni 72','Playfair Display','Cormorant Garamond',Georgia,'Times New Roman',serif"
REDUCED = "@media (prefers-reduced-motion: reduce){*{animation:none!important}}"
FADE = ".rise{animation:rise 1.2s cubic-bezier(.2,.7,.2,1) both}@keyframes rise{from{opacity:0;transform:translateY(6px)}}"


# ---------------------------------------------------------------- svg helpers
def esc(s) -> str:
    return escape(str(s), quote=True)


def txt(x, y, s, size=16, fill=X_["ink"], weight=400, font=SANS, anchor="start", extra="") -> str:
    return (f'<text x="{x:.1f}" y="{y:.1f}" font-family="{font}" font-size="{size}" font-weight="{weight}" '
            f'fill="{fill}" text-anchor="{anchor}" {extra}>{s}</text>')


def caps(x, y, s, fill, size=11.5, anchor="start", spacing=3.2) -> str:
    """Spaced small capitals: the label style used everywhere."""
    return txt(x, y, esc(s.upper()), size, fill, 600, SANS, anchor, f'letter-spacing="{spacing}"')


def diamond(cx, cy, r, fill, stroke="none", extra="") -> str:
    return f'<path d="M{cx:g},{cy - r:g}L{cx + r:g},{cy:g}L{cx:g},{cy + r:g}L{cx - r:g},{cy:g}Z" fill="{fill}" stroke="{stroke}" {extra}/>'


def flourish(x0, x1, y, col, opacity=1) -> str:
    """A hairline with a diamond at its centre."""
    m = (x0 + x1) / 2
    return (f'<g opacity="{opacity}"><line x1="{x0}" x2="{m - 10}" y1="{y}" y2="{y}" stroke="{col}"/>'
            f'<line x1="{m + 10}" x2="{x1}" y1="{y}" y2="{y}" stroke="{col}"/>{diamond(m, y, 4, col)}</g>')


GOLD_DEFS = """<linearGradient id="gold" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#f1dfae"/><stop offset=".42" stop-color="#c9a35a"/><stop offset=".7" stop-color="#9c7a3c"/><stop offset="1" stop-color="#e2c78a"/></linearGradient>
<linearGradient id="sheen" x1="0" x2="1" y1="0" y2="0"><stop offset=".3" stop-color="#fff" stop-opacity="0"/><stop offset=".5" stop-color="#fff" stop-opacity=".75"/><stop offset=".7" stop-color="#fff" stop-opacity="0"/>
<animateTransform attributeName="gradientTransform" type="translate" values="-1 0;1 0;1 0" keyTimes="0;.35;1" dur="8s" repeatCount="indefinite"/></linearGradient>"""


def slab(w: int, h: int, body: str, title: str, desc: str, style: str = "", dark: bool = False, ornate: bool = True) -> str:
    """The card: ivory (or onyx), a gold hairline edge, a soft shadow and, when ornate, an inner frame with diamond corners."""
    cw, ch = w - 4, h - 10
    if dark:
        bg = f'<linearGradient id="bg" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="{X_["onyx0"]}"/><stop offset="1" stop-color="{X_["onyx1"]}"/></linearGradient>'
        glow, gop, edge, inner, iop = "#c9a35a", ".12", "url(#gold)", X_["champ"], ".28"
    else:
        bg = f'<linearGradient id="bg" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{X_["card"]}"/><stop offset="1" stop-color="{X_["ivory"]}"/></linearGradient>'
        glow, gop, edge, inner, iop = "#ead7a6", ".5", X_["hair2"], X_["gold"], ".35"
    frame_ = ""
    if ornate:
        i = 12
        frame_ = (f'<rect x="{2 + i}" y="{2 + i}" width="{cw - 2 * i}" height="{ch - 2 * i}" rx="10" fill="none" stroke="{inner}" stroke-opacity="{iop}"/>'
                  + "".join(diamond(cx, cy, 3.5, inner, extra=f'opacity="{float(iop) * 2:.2f}"')
                            for cx in (2 + i, 2 + cw - i) for cy in (2 + i, 2 + ch - i)))
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" aria-labelledby="t d">
<title id="t">{esc(title)}</title><desc id="d">{esc(desc)}</desc>
<defs>{bg}{GOLD_DEFS}
<radialGradient id="glow" gradientUnits="userSpaceOnUse" cx="{w * .88:.0f}" cy="0" r="{w * .6:.0f}"><stop offset="0" stop-color="{glow}" stop-opacity="{gop}"/><stop offset="1" stop-color="{glow}" stop-opacity="0"/></radialGradient>
<filter id="soft" x="-5%" y="-5%" width="110%" height="125%"><feDropShadow dx="0" dy="4" stdDeviation="5" flood-color="#4a3c20" flood-opacity=".14"/></filter>
<clipPath id="card"><rect x="2" y="2" width="{cw}" height="{ch}" rx="18"/></clipPath></defs>
<style>{style}{REDUCED}</style>
<rect x="2" y="2" width="{cw}" height="{ch}" rx="18" fill="{X_['onyx0'] if dark else X_['ivory']}" filter="url(#soft)"/>
<rect x="2" y="2" width="{cw}" height="{ch}" rx="18" fill="url(#bg)"/>
<g clip-path="url(#card)"><rect width="{w}" height="{h}" fill="url(#glow)"/>{frame_}
{body}
</g>
<rect x="2.6" y="2.6" width="{cw - 1.2}" height="{ch - 1.2}" rx="17.4" fill="none" stroke="{edge}" stroke-width="1.2"/>
</svg>
'''


def frame(w: int, h: int, body: str, title: str, desc: str, style: str = "", **_) -> str:
    """The data cards sit on the same ivory page, without the inner frame."""
    return slab(w, h, body, title, desc, style, ornate=False)


def eyebrow(x, y, label, col) -> str:
    return f'<line x1="{x}" x2="{x + 30}" y1="{y - 4}" y2="{y - 4}" stroke="{col}" stroke-width="1.2"/>' + caps(x + 42, y, label, col)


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
    D = X_
    style = FADE + """
.orbit{transform-origin:1012px 190px;animation:orbit 60s linear infinite}@keyframes orbit{to{transform:rotate(360deg)}}
.breathe{animation:breathe 4s ease-in-out infinite}@keyframes breathe{0%,100%{opacity:.35}50%{opacity:1}}"""
    left = [
        eyebrow(64, 84, "Data science · Machine learning · Generative AI", D["champ"]),
        '<g class="rise" style="animation-delay:.1s">',
        txt(60, 180, "Senior Data", 90, D["dink"], 400, SERIF, extra='letter-spacing="-1"'),
        txt(62, 272, "Scientist", 90, "url(#gold)", 400, SERIF, extra='font-style="italic" letter-spacing="-1"'),
        txt(62, 272, "Scientist", 90, "url(#sheen)", 400, SERIF, extra='font-style="italic" letter-spacing="-1"'),
        flourish(66, 246, 304, D["gold"]),
        "</g>",
        '<g class="rise" style="animation-delay:.35s">',
        caps(66, 344, "Machine learning engineer  ·  AI/ML engineer", D["dink"], 12.5, spacing=3.4),
        txt(66, 382, "8+ years building predictive models, analytics systems and", 16.5, D["dink2"]),
        txt(66, 407, "generative AI: LLM + RAG systems for question answering and", 16.5, D["dink2"]),
        txt(66, 432, "summarization, on Python, SQL, Spark, Databricks and AWS.", 16.5, D["dink2"]),
        "</g>",
        '<g class="rise" style="animation-delay:.55s">',
    ]
    cx = 66
    for label in ("LLM + RAG", "Predictive ML", "Data pipelines", "MLOps"):
        w = round(len(label) * (10.5 * .66 + 2.6) + 34)
        left.append(f'<rect x="{cx}" y="{456}" width="{w}" height="30" rx="15" fill="#ffffff" fill-opacity=".03" stroke="{D["gold"]}" stroke-opacity=".7"/>'
                    + caps(cx + w / 2, 475.5, label, D["champ"], 10.5, "middle", 2.6))
        cx += w + 12
    left.append("</g>")

    # right: a retrieval-augmented answer, set inside two slow gold orbits
    X, Y, W = 676, 64, 460
    right = [(f'<g class="orbit"><circle cx="1012" cy="190" r="236" fill="none" stroke="{D["gold"]}" stroke-opacity=".14"/>'
              f'<circle cx="1012" cy="-46" r="3" fill="{D["champ"]}" class="breathe"/></g>'
              f'<circle cx="1012" cy="190" r="168" fill="none" stroke="{D["gold"]}" stroke-opacity=".1" stroke-dasharray="1 6"/>'),
             '<g class="rise" style="animation-delay:.25s">',
             f'<rect x="{X}" y="{Y}" width="{W}" height="258" rx="16" fill="#ffffff" fill-opacity=".035" stroke="{D["gold"]}" stroke-opacity=".4"/>',
             caps(X + 26, Y + 36, "Retrieval-augmented generation", D["champ"], 10.5, spacing=3),
             diamond(X + W - 30, Y + 32, 3.5, D["gold"]),
             f'<line x1="{X + 26}" x2="{X + W - 26}" y1="{Y + 54}" y2="{Y + 54}" stroke="{D["gold"]}" stroke-opacity=".22"/>']
    steps = [("Query", "user ask"), ("Embed", "vectors"), ("Search", "top-k docs"), ("LLM", "prompt"), ("Answer", "grounded")]
    ny, step = Y + 112, (W - 112) / 4
    xs = [X + 56 + k * step for k in range(5)]
    right.append(f'<line x1="{xs[0]}" x2="{xs[-1]}" y1="{ny}" y2="{ny}" stroke="{D["gold"]}" stroke-opacity=".45"/>')
    for k, ((name, sub), nx) in enumerate(zip(steps, xs)):
        last = k == len(steps) - 1
        right.append(f'<circle cx="{nx:.1f}" cy="{ny}" r="24" fill="{"url(#gold)" if last else D["onyx1"]}" stroke="{D["gold"]}" stroke-opacity="{1 if last else .65}" stroke-width="1.2"/>'
                     + txt(nx, ny + 6, ["i", "ii", "iii", "iv", "v"][k], 17, D["onyx0"] if last else D["champ"], 400, SERIF, "middle", 'font-style="italic"')
                     + caps(nx, ny + 52, name, D["dink"], 10, "middle", 2.4)
                     + txt(nx, ny + 72, sub, 13, D["dink3"], 400, SERIF, "middle", 'font-style="italic"'))
    right.append(f'<circle r="3.5" fill="#fff6dc"><animateMotion dur="6s" repeatCount="indefinite" keyPoints="0;1;1" keyTimes="0;.5;1" '
                 f'calcMode="linear" path="M{xs[0] + 26},{ny}H{xs[-1] - 26}"/><animate attributeName="opacity" values="0;1;1;0;0" keyTimes="0;.05;.45;.5;1" dur="6s" repeatCount="indefinite"/></circle>')
    right.append(f'<line x1="{X + 26}" x2="{X + W - 26}" y1="{Y + 206}" y2="{Y + 206}" stroke="{D["gold"]}" stroke-opacity=".22"/>'
                 + txt(X + W / 2, Y + 238, f'<tspan fill="{D["gold"]}">“</tspan>Answer grounded in three retrieved sources.<tspan fill="{D["gold"]}">”</tspan>',
                       17, D["dink"], 400, SERIF, "middle", 'font-style="italic"'))
    right.append("</g>")
    stats = [("8+", "years in ML, analytics", "& generative AI"), ("RAG", "LLM Q&A, search", "& summarization"),
             ("E2E", "data → model →", "API → monitoring")]
    right.append(f'<g class="rise" style="animation-delay:.5s"><line x1="{X}" x2="{X + W}" y1="352" y2="352" stroke="{D["gold"]}" stroke-opacity=".3"/>')
    for k, (big, s1, s2) in enumerate(stats):
        sx = X + 8 + k * 156
        if k:
            right.append(f'<line x1="{sx - 22}" x2="{sx - 22}" y1="374" y2="478" stroke="{D["gold"]}" stroke-opacity=".25"/>')
        right.append(txt(sx, 428, esc(big), 56, "url(#gold)", 400, SERIF)
                     + caps(sx, 456, s1, D["dink2"], 9.5, spacing=1.8) + caps(sx, 473, s2, D["dink2"], 9.5, spacing=1.8))
    right.append("</g>")
    return slab(1200, 520, "\n".join(left + right), "Senior Data Scientist · Machine Learning · AI/ML Engineer",
                "Banner: Senior Data Scientist. 8+ years building predictive models, analytics systems and generative AI. "
                "A query passes through the query, embed, search, LLM and answer steps of a RAG pipeline.", style, dark=True)


# ---------------------------------------------------------------- whoami
FOCUS = [
    ("I.", "LLM + RAG", ["LangChain · OpenAI APIs", "embeddings · vector search", "question answering", "document summarization"]),
    ("II.", "Predictive ML", ["regression · classification", "XGBoost · PyTorch · TF", "clustering · random forest", "feature engineering"]),
    ("III.", "Data pipelines", ["ETL / ELT · data cleaning", "Spark · Databricks · Airflow", "Snowflake · BigQuery", "SQL · Python · R"]),
    ("IV.", "Eval + MLOps", ["LLM + retrieval evaluation", "CV · F1 · ROC-AUC · RMSE", "A/B · hypothesis testing", "FastAPI · Docker · K8s · AWS"]),
]


def whoami() -> str:
    D = X_
    parts = [eyebrow(56, 76, "About · Focus areas", D["goldtext"]),
             txt(54, 136, f'What I <tspan font-style="italic" fill="{D["gold"]}">build</tspan>', 52, D["ink"], 400, SERIF, extra='letter-spacing="-.5"'),
             txt(1144, 130, f'class <tspan fill="{D["ink"]}">SeniorDataScientist</tspan>(MLEngineer, AIEngineer)', 13, D["ink3"], 400, MONO, "end")]
    tw, gap, ty, th = 260, 24, 166, 222
    for i, (num, name, rows) in enumerate(FOCUS):
        x = 56 + i * (tw + gap)
        g = [f'<g class="rise" style="animation-delay:{.1 + i * .12:.2f}s">',
             f'<rect x="{x}" y="{ty}" width="{tw}" height="{th}" rx="14" fill="{D["card"]}" stroke="{D["hair"]}" filter="url(#soft)"/>',
             txt(x + 26, ty + 52, num, 34, "url(#gold)", 400, SERIF, extra='font-style="italic"'),
             txt(x + 26, ty + 90, esc(name), 26, D["ink"], 400, SERIF),
             f'<line x1="{x + 26}" x2="{x + 66}" y1="{ty + 108}" y2="{ty + 108}" stroke="{D["gold"]}" stroke-width="1.2"/>']
        for j, row in enumerate(rows):
            yy = ty + 138 + j * 24
            g.append(diamond(x + 29, yy - 4.5, 3, D["gold"]) + txt(x + 42, yy, esc(row), 14, D["ink2"]))
        g.append("</g>")
        parts.append("".join(g))
    parts.append(flourish(296, 392, 430, D["gold"]) + flourish(808, 904, 430, D["gold"])
                 + txt(600, 436, "If it isn’t out-of-sample, it didn’t happen.", 20, D["ink"], 400, SERIF, "middle", 'font-style="italic"'))
    return slab(1200, 480, "\n".join(parts), "What I build: four focus areas",
                "LLM and RAG applications; predictive machine learning; data pipelines; evaluation and MLOps. "
                "Principle: if it isn't out-of-sample, it didn't happen.", FADE)


# ---------------------------------------------------------------- divider
def divider() -> str:
    g = X_["gold"]
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1200 36" width="1200" height="36" role="img" aria-label="divider">
<defs><linearGradient id="l" x1="0" x2="1"><stop offset="0" stop-color="{g}" stop-opacity="0"/><stop offset=".5" stop-color="{g}" stop-opacity=".9"/><stop offset="1" stop-color="{g}" stop-opacity="0"/></linearGradient>
<radialGradient id="gl"><stop offset="0" stop-color="#fff3cf"/><stop offset="1" stop-color="#fff3cf" stop-opacity="0"/></radialGradient></defs>
<line x1="60" x2="572" y1="18" y2="18" stroke="url(#l)"/><line x1="628" x2="1140" y1="18" y2="18" stroke="url(#l)"/>
{diamond(600, 18, 6, g)}{diamond(582, 18, 3, "none", g)}{diamond(618, 18, 3, "none", g)}
<circle cy="18" r="9" fill="url(#gl)"><animate attributeName="cx" values="60;572;572" keyTimes="0;.45;1" dur="9s" repeatCount="indefinite"/></circle>
<circle cy="18" r="9" fill="url(#gl)"><animate attributeName="cx" values="1140;628;628" keyTimes="0;.45;1" dur="9s" repeatCount="indefinite"/></circle>
</svg>
'''


# ---------------------------------------------------------------- pipeline
STAGES = [
    ("01", "Sources", [("Product events", "usage · adoption logs"), ("REST APIs", "markets · FX · prices"),
                       ("Documents", "PDFs · policies · FAQs"), ("Chain RPC", "Substrate storage")]),
    ("02", "Ingest", [("ETL / ELT", "retries · checksums"), ("Lakehouse", "Databricks · Parquet"),
                      ("Warehouse", "Snowflake · BigQuery"), ("Scale-out", "Spark · PySpark")]),
    ("03", "Transform", [("Point-in-time SQL", "no future joins"), ("Features", "engineered · versioned"),
                         ("Data contracts", "pandera · row identity"), ("Orchestration", "Airflow · Actions cron")]),
    ("04", "Model", [("Gradient boosting", "XGBoost · LightGBM"), ("Deep learning", "PyTorch · TensorFlow"),
                     ("LLM + RAG", "LangChain · embeddings"), ("Statistics", "time series · GARCH")]),
    ("05", "Evaluate", [("Walk-forward / CV", "no look-ahead"), ("Model metrics", "F1 · ROC-AUC · CRPS"),
                        ("LLM + retrieval", "relevance · latency"), ("Experiments", "A/B · hypothesis tests")]),
    ("06", "Serve", [("APIs", "FastAPI · REST"), ("Dashboards", "Tableau · Power BI"),
                     ("Deploy", "Docker · K8s · AWS"), ("Monitoring", "drift · ledger")]),
]
GATES = ["schema check", "point-in-time", "leakage audit", "beats baseline", "release gate"]


def pipeline() -> str:
    D = X_
    W, H, cw, gap, x0, top = 1200, 616, 164, 25, 46, 158
    style = FADE + """
.flow{stroke-dasharray:2 5;animation:flow 1.4s linear infinite}@keyframes flow{to{stroke-dashoffset:-7}}
.gate{transform-box:fill-box;transform-origin:center;animation:gate 7s ease-in-out infinite}@keyframes gate{0%,100%{transform:scale(1)}50%{transform:scale(1.35)}}"""
    parts = [eyebrow(52, 74, "How I work · pipeline.yml", D["goldtext"]),
             txt(50, 132, f'From raw data to a <tspan font-style="italic" fill="{D["gold"]}">decision</tspan>', 48, D["ink"], 400, SERIF, extra='letter-spacing="-.5"'),
             txt(1148, 128, "how every project here is built", 13, D["ink3"], 400, MONO, "end")]
    lane_y = 522
    for i, (num, name, rows) in enumerate(STAGES):
        x = x0 + i * (cw + gap)
        g = [f'<g class="rise" style="animation-delay:{i * .1:.2f}s">',
             f'<rect x="{x}" y="{top}" width="{cw}" height="320" rx="14" fill="{D["card"]}" stroke="{D["hair"]}" filter="url(#soft)"/>',
             txt(x + 18, top + 42, num, 28, "url(#gold)", 400, SERIF, extra='font-style="italic"'),
             caps(x + 18, top + 64, name, D["ink"], 11.5, spacing=3),
             f'<line x1="{x + 18}" x2="{x + cw - 18}" y1="{top + 80}" y2="{top + 80}" stroke="{D["hair"]}"/>']
        for j, (main, sub) in enumerate(rows):
            y = top + 92 + j * 56
            g.append(f'<rect x="{x + 10}" y="{y}" width="{cw - 20}" height="50" rx="9" fill="{D["cream"]}" fill-opacity=".7"/>')
            g.append(txt(x + 20, y + 21, esc(main), 13.5, D["ink"], 600))
            g.append(txt(x + 20, y + 38, esc(sub), 10, D["ink2"], 400, MONO))
        g.append("</g>")
        parts.append("".join(g))
        if i < len(STAGES) - 1:  # an arrow into the next stage, with its quality gate on the lane below
            ax = x + cw + 4
            parts.append(f'<path class="flow" d="M{ax},{top + 160}H{ax + gap - 9}" stroke="{D["gold"]}" stroke-width="1.4" fill="none"/>'
                         f'<path d="M{ax + gap - 12},{top + 156}l4,4l-4,4" stroke="{D["gold"]}" stroke-width="1.4" fill="none" stroke-linecap="round" stroke-linejoin="round"/>')
            gx = x + cw + gap / 2
            parts.append(f'<line x1="{gx}" x2="{gx}" y1="{top + 324}" y2="{lane_y - 8}" stroke="{D["hair2"]}" stroke-dasharray="1 4"/>'
                         + diamond(gx, lane_y, 7, "url(#gold)", extra=f'class="gate" style="animation-delay:{i * 1.2:.1f}s"')
                         + caps(gx, lane_y + 28, GATES[i], D["ink2"], 9.5, "middle", 2))
    lane = f"M{x0},{lane_y}H{W - x0 - 4}"
    packets = "".join(f'<circle r="3" fill="{D["gold"]}"><animateMotion dur="10s" begin="{k * 2}s" repeatCount="indefinite" path="{lane}"/></circle>'
                      for k in range(5))
    parts.append(f'<line x1="{x0}" x2="{W - x0 - 4}" y1="{lane_y}" y2="{lane_y}" stroke="{D["gold"]}" stroke-opacity=".6"/>{packets}')
    parts.append(txt(600, 576, "Every arrow is guarded: a batch that fails its check stops the run instead of reaching a dashboard.",
                     15, D["ink2"], 400, SERIF, "middle", 'font-style="italic"'))
    return slab(W, H, "\n".join(parts), "pipeline.yml: how every project is built",
                "Six stages from sources to serving, each listing the tools used, with a quality gate between stages: "
                "schema check, point-in-time joins, leakage audit, beating the baseline, and a release gate.", style)


# ---------------------------------------------------------------- experiment cards
def exp_card(tag, repo, question, method, results, right, live=None, h=372, link="") -> str:
    style = """
.ping{transform-box:fill-box;transform-origin:center;animation:ping 2s ease-out infinite}
@keyframes ping{from{transform:scale(1);opacity:.8}to{transform:scale(3);opacity:0}}
.grow{transform-box:fill-box;transform-origin:0 50%;animation:grow 1.3s cubic-bezier(.2,.8,.2,1) both}
@keyframes grow{from{transform:scaleX(0)}}
.pop{animation:pop .8s ease-out both}@keyframes pop{from{opacity:0}}"""
    parts = [caps(36, 46, tag, X_["goldtext"], 11.5, spacing=3), f'<line x1="{36 + len(tag) * 10.6 + 10}" x2="{36 + len(tag) * 10.6 + 30}" y1="42" y2="42" stroke="{X_["gold"]}"/>',
             txt(36 + len(tag) * 10.6 + 40, 46, esc(repo), 13, C["ink2"], 400, MONO)]
    if live:
        lw = len(live) * 7.1 + 40
        parts.append(f'<rect x="{1164 - lw}" y="28" width="{lw:.0f}" height="26" rx="13" fill="{C["green"]}" fill-opacity=".1" stroke="{C["green"]}" stroke-opacity=".5"/>'
                     f'<circle class="ping" cx="{1164 - lw + 15}" cy="41" r="4" fill="{C["green"]}"/><circle cx="{1164 - lw + 15}" cy="41" r="4" fill="{C["green"]}"/>'
                     + txt(1164 - lw + 27, 45.5, esc(live), 12, C["ink"], 600, MONO))
    for k, line in enumerate(question):
        parts.append(txt(36, 88 + k * 30, esc(line), 24, C["ink"], 400, SERIF))
    y = 88 + len(question) * 30 + 6
    for line in method:
        parts.append(txt(36, y, esc(line), 12.5, C["ink3"], 400, MONO))
        y += 19
    y += 14
    for mark, col, line in results:
        parts.append(f'<circle cx="44" cy="{y - 5}" r="9" fill="{col}" fill-opacity=".15" stroke="{col}" stroke-opacity=".6"/>'
                     + txt(44, y - 1, mark, 11, col, 800, SANS, "middle") + txt(62, y, line, 15, C["ink"], 400))
        y += 28
    if link:
        parts.append(txt(36, h - 22, esc(link), 12.5, C["blue"], 500, MONO))
    parts.append(right)
    return frame(1200, h, "\n".join(parts), f"{tag} {repo}", " ".join(question) + " " + " ".join(r[2] for r in results), style, glow=".9")


def panel(x, y, w, h, title) -> str:
    return (f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="12" fill="{C["panel"]}" stroke="{C["line"]}" filter="url(#soft)"/>'
            + txt(x + 16, y + 26, esc(title), 12, C["ink2"], 500, MONO))


def churn_card() -> str:
    X, Y = 680, 74
    right = [panel(X, Y, 484, 250, "future churners on a 100-call list, per week")]
    groups = [("synthetic world · 13 test weeks", 9.4, 19.5), ("real data · KKBox · 8 test weeks", 58, 97)]
    for g, (label, rule, model) in enumerate(groups):
        gy, top = Y + 62 + g * 96, max(rule, model)
        right.append(txt(X + 16, gy, esc(label), 12, C["ink"], 600, MONO))
        for k, (name, v, col) in enumerate((("rule today", rule, C["grey"]), ("XGBoost list", model, C["blue"]))):
            by, bw = gy + 12 + k * 26, 236 * v / top
            right.append(txt(X + 16, by + 14, name, 12, C["ink2"], 400, MONO)
                         + f'<rect class="grow" style="animation-delay:{.2 + g * .3 + k * .15:.2f}s" x="{X + 128}" y="{by + 2}" width="{bw:.1f}" height="16" rx="4" fill="{col}"/>'
                         + txt(X + 136 + bw, by + 15, f"{v:g}", 13, C["ink"], 700, SANS))
        right.append(txt(X + 468, gy + 42, f"{model / rule:.1f}×", 32, "url(#gold)", 400, SERIF, "end", f'class="pop" style="animation-delay:{1 + g * .3}s"'))
    right.append(txt(X + 16, Y + 240, "synthetic: voluntary churn ≤30d · KKBox: no renewal ≤30d", 11, C["ink3"], 400, MONO))
    return exp_card(
        "EXP-01", "customer-churn-retention-lab",
        ["Who should a 100-call retention team phone each", "Monday, and does calling them pay for itself?"],
        ["point-in-time SQL snapshots · capacity-aware ranking", "leakage audits · pre-registered trial judged on profit"],
        [("✓", C["green"], "2.1× the churners of today's rule, in 13 of 13 test weeks"),
         ("✓", C["green"], "holds on real data: 97 vs 58 per 100 calls (KKBox)"),
         ("!", C["amber"], "trial: −3.6 pp churn, but profit CI spans 0 → iterate")],
        "".join(right), link="github.com/minion1227/customer-churn-retention-lab")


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
    X, Y, W = 680, 74, 484
    right = [panel(X, Y, W, 150, "CRPS skill vs tougher baseline · 95% CI")]
    lo_ax, hi_ax = min(-0.5, *(m["lo"] * 100 for m in rows if m.get("lo") is not None)), max(1, *(m["hi"] * 100 for m in rows if m.get("hi") is not None))
    sx = lambda v: X + 104 + (W - 280) * (v - lo_ax) / (hi_ax - lo_ax)
    zx = sx(0)
    right.append(f'<line x1="{zx:.1f}" x2="{zx:.1f}" y1="{Y + 40}" y2="{Y + 138}" stroke="{C["ink3"]}" stroke-dasharray="3 4"/>'
                 + txt(zx, Y + 146, "0 = baseline", 10, C["ink3"], 400, MONO, "middle"))
    for k, m in enumerate(rows):
        yy = Y + 56 + k * 28
        ok = m.get("lo") is not None and m["lo"] > 0
        col = C["blue"] if ok else C["grey"]
        right.append(txt(X + 16, yy + 4, f"{4 * m['h']} hours", 12, C["ink"], 600, MONO))
        if m.get("lo") is not None:
            right.append(f'<line class="grow" style="animation-delay:{.2 + k * .15:.2f}s" x1="{sx(m["lo"] * 100):.1f}" x2="{sx(m["hi"] * 100):.1f}" y1="{yy}" y2="{yy}" stroke="{col}" stroke-width="3" stroke-linecap="round"/>')
        right.append(f'<circle cx="{sx(m["skill"] * 100):.1f}" cy="{yy}" r="5.5" fill="{col}" stroke="{C["panel"]}" stroke-width="2"/>')
        lab = f'{m["skill"] * 100:+.1f}%' + (f' [{m["lo"] * 100:+.1f}, {m["hi"] * 100:+.1f}]' if m.get("lo") is not None else "")
        right.append(txt(X + W - 14, yy + 4, lab.replace("-", "−"), 11.5, C["ink"], 600, MONO, "end"))
    # tonight's 7-day range, on its own scale
    Y2 = Y + 162
    right.append(panel(X, Y2, W, 120, f"live 7-day forecast · issued {issued} UTC"))
    a, b, c0, med = qi(r7, 0.025), qi(r7, 0.975), r7["last"], r7["median"]
    s2 = lambda v: X + 20 + (W - 40) * (v - a) / (b - a)
    right.append(f'<rect class="grow" x="{s2(a):.1f}" y="{Y2 + 46}" width="{s2(b) - s2(a):.1f}" height="12" rx="6" fill="{C["blue"]}" fill-opacity=".2"/>'
                 f'<rect class="grow" style="animation-delay:.2s" x="{s2(qi(r7, .1)):.1f}" y="{Y2 + 46}" width="{s2(qi(r7, .9)) - s2(qi(r7, .1)):.1f}" height="12" rx="6" fill="{C["blue"]}" fill-opacity=".55"/>'
                 f'<line x1="{s2(c0):.1f}" x2="{s2(c0):.1f}" y1="{Y2 + 40}" y2="{Y2 + 64}" stroke="{C["ink"]}" stroke-width="2" stroke-dasharray="2 2"/>'
                 f'<circle cx="{s2(med):.1f}" cy="{Y2 + 52}" r="5" fill="{C["amber"]}" stroke="{C["panel"]}" stroke-width="2"/>')
    right.append(txt(s2(a), Y2 + 76, "2.5%", 10, C["ink3"], 400, MONO) + txt(s2(b), Y2 + 76, "97.5%", 10, C["ink3"], 400, MONO, "end")
                 + txt(s2(c0), Y2 + 76, "now", 10, C["ink2"], 600, MONO, "middle"))
    right.append(txt(X + 20, Y2 + 102, f"80% range τ{qi(r7, .1):.5f} – τ{qi(r7, .9):.5f}  ·  median τ{med:.5f}  ·  P(up) {r7['p_up'] * 100:.0f}%", 12, C["ink"], 500, MONO))
    track = D.get("track") or {}
    ledger = (f"public ledger: {track.get('n_issued', 0)} issued · {track.get('n_scored', 0)} scored (spec {track.get('spec')})"
              if track.get("n_issued") else "public ledger: frozen spec v2-2026-12-10, scored nightly")
    results = []
    if solid:
        results.append(("✓", C["green"], f"probabilistic edge at {' and '.join(solid)}: interval clears zero"))
    if weak:
        results.append(("–", C["grey"], f"{', '.join(weak)}: inside the noise, and reported as such"))
    results.append(("✗", C["red"], "no point forecast beats the random walk (stated up front)"))
    cov = f" · 7-day 80% range held {m7['cov80'] * 100:.1f}% of {int(m7['n'])} closes" if m7 and m7.get("cov80") is not None else ""
    return exp_card(
        "EXP-02", "alphacast",
        ["Can on-chain pool data forecast a Bittensor subnet", "token better than a random walk?"],
        ["8 models · walk-forward · CRPS vs adaptive random walks", f"{ledger}"],
        results, "".join(right), live="LIVE · nightly", h=372,
        link="minion1227.github.io/alphacast" + cov)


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
    busiest = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"][max(range(7), key=wd.__getitem__)]
    peak = max(days, key=lambda p: p[1])
    # two stacked panels on one time axis, each with its own scale: cumulative total above, daily counts below
    X, W = 36, 760
    T0, T1 = 104, 262  # cumulative panel (top, baseline)
    B0, B1 = 280, 322  # daily strip (top, baseline)
    n = len(days)
    sx = lambda i: X + W * i / max(1, n - 1)
    cum, acc = [], 0
    for _, v in days:
        acc += v
        cum.append(acc)
    sy = lambda c: T1 - (T1 - T0) * c / max(1, total)
    area = [(sx(i), sy(c)) for i, c in enumerate(cum)]
    vmax = max(v for _, v in days) or 1
    bars = "".join(f'<rect x="{sx(i) - 1:.1f}" y="{B1 - (B1 - B0) * v / vmax:.1f}" width="2.2" height="{(B1 - B0) * v / vmax:.1f}" fill="{C["cyan"]}" fill-opacity=".8"/>'
                   for i, (_, v) in enumerate(days) if v)
    months = "".join(txt(sx(i), B1 + 18, d.strftime("%b"), 11, C["ink3"], 400, MONO, "middle")
                     for i, (d, _) in enumerate(days) if d.day == 1)
    halo = f'stroke="{C["bg0"]}" stroke-width="4" paint-order="stroke"'
    mk = []
    for d, name in marks:
        i = (d - first).days
        if 0 <= i < n:
            x = sx(i)
            mk.append(f'<line x1="{x:.1f}" x2="{x:.1f}" y1="{T0 + 34}" y2="{B1}" stroke="{C["amber"]}" stroke-opacity=".75" stroke-dasharray="3 3"/>'
                      + txt(x - 8, T0 + 84 + 17 * len(mk), "new repo: " + esc(name), 11, C["ink"], 600, MONO, "end", halo))
    style = """.draw{stroke-dasharray:1;animation:draw 2.6s cubic-bezier(.45,.05,.25,1) both}@keyframes draw{from{stroke-dashoffset:1}}
.fade{animation:fade 2s ease-out .6s both}@keyframes fade{from{opacity:0}}
.grow{transform-box:fill-box;transform-origin:50% 100%;animation:grow 1s ease-out both}@keyframes grow{from{transform:scaleY(0)}}"""
    SX = 840
    stats = [("contributions", f"{total:,}"), ("active days", f"{active}"), ("longest streak", f"{longest} days"),
             ("peak day", f"{peak[1]} · {peak[0].strftime('%d %b')}")]
    st = [panel(SX, 70, 324, 300, "summary(activity)")]
    for k, (lab, val) in enumerate(stats):
        yy = 122 + k * 42
        st.append(txt(SX + 18, yy, esc(lab), 12, C["ink2"], 400, MONO) + txt(SX + 306, yy, esc(val), 22, C["ink"], 400, SERIF, "end"))
    wmax = max(wd) or 1
    for k, v in enumerate(wd):
        bx, bh = SX + 30 + k * 40, 56 * v / wmax
        st.append(f'<rect class="grow" style="animation-delay:{.3 + k * .06:.2f}s" x="{bx}" y="{340 - bh:.1f}" width="22" height="{bh:.1f}" rx="3" fill="{C["blue"]}" fill-opacity="{.35 + .65 * v / wmax:.2f}"/>'
                  + txt(bx + 11, 358, "MTWTFSS"[k], 11, C["ink3"], 500, MONO, "middle"))
    st.append(txt(SX + 18, 274, f"by weekday · busiest {busiest}", 11, C["ink3"], 400, MONO))
    body = "\n".join([
        txt(36, 46, f'$ python scripts/render.py <tspan fill="{C["ink3"]}">--source {source}</tspan>', 13, C["cyan"], 500, MONO),
        txt(36, 78, f'GitHub activity <tspan font-style="italic" fill="{X_["gold"]}">since {first.strftime("%B %Y")}</tspan>', 24, C["ink"], 400, SERIF),
        txt(X, T0 - 6, "cumulative contributions", 11, C["ink2"], 500, MONO),
        f'<line x1="{X}" x2="{X + W}" y1="{T1}" y2="{T1}" stroke="{C["line2"]}"/>',
        f'<path class="fade" d="{path(area + [(sx(n - 1), T1), (X, T1)], True)}" fill="url(#gold)" fill-opacity=".32"/>',
        f'<path class="draw" pathLength="1" d="{path(area)}" fill="none" stroke="{C["indigo"]}" stroke-width="2.2"/>',
        txt(X, B0 - 4, f"per day (max {vmax})", 11, C["ink2"], 500, MONO),
        f'<line x1="{X}" x2="{X + W}" y1="{B1}" y2="{B1}" stroke="{C["line2"]}"/>',
        f'<g class="fade">{bars}</g>', months, *mk,
        txt(X + W, sy(total) - 10, f"{total:,}", 13, C["ink"], 700, MONO, "end", halo),
        *st,
        txt(36, 384, f"rendered {dt.datetime.now(dt.UTC).strftime('%Y-%m-%d %H:%M')} UTC by .github/workflows/profile.yml · no third-party stat widgets", 11.5, C["ink3"], 400, MONO),
    ])
    return frame(1200, 400, body, "GitHub activity of minion1227",
                 f"{total} contributions since {first:%B %Y}, {active} active days, longest streak {longest} days, busiest weekday {busiest}.",
                 style, glow=".3")


# ---------------------------------------------------------------- footer
H0 = f'H<tspan font-family="{SANS}" font-size="16" font-style="normal" dy="6">0</tspan><tspan dy="-6">: '


def footer() -> str:
    D = X_
    cx, base, sd = 300, 172, 54
    pdf = lambda z: math.exp(-z * z / 2)
    curve = [(cx + z * sd, base - 104 * pdf(z)) for z in [i / 20 for i in range(-70, 71)]]
    tail = [(cx + z * sd, base - 104 * pdf(z)) for z in [1.645 + i / 20 for i in range(48)]]
    tail = [(cx + 1.645 * sd, base)] + tail + [(tail[-1][0], base)]
    zx = cx + 3.1 * sd
    style = """.tail{animation:tail 9s ease-in-out infinite}@keyframes tail{0%,8%{opacity:0}22%,100%{opacity:1}}
.obs{animation:obs 9s ease-in-out infinite}@keyframes obs{0%,26%{opacity:0;transform:translateY(-10px)}36%,100%{opacity:1;transform:none}}
.verdict{animation:verdict 9s ease-in-out infinite}@keyframes verdict{0%,40%{opacity:0}50%,100%{opacity:1}}"""
    body = f'''
<line x1="{cx - 3.6 * sd}" x2="{cx + 3.8 * sd}" y1="{base}" y2="{base}" stroke="{D['gold']}" stroke-opacity=".45"/>
<path d="{path(curve)}" fill="none" stroke="{D['dink2']}" stroke-width="1.4"/>
<path class="tail" d="{path(tail, True)}" fill="url(#gold)" fill-opacity=".55"/>
{txt(cx + 1.645 * sd + 8, base - 28, "α = 0.05", 13, D["champ"], 400, SERIF, extra='font-style="italic"')}
<g class="obs"><line x1="{zx}" x2="{zx}" y1="{base - 72}" y2="{base}" stroke="{D['champ']}" stroke-width="1.6"/>
{diamond(zx, base - 72, 5, "url(#gold)")}{txt(zx, base - 84, "z = 3.1", 14, D["dink"], 400, SERIF, "middle", 'font-style="italic"')}</g>
{caps(640, 66, "Hypothesis test", D["champ"], 10.5, spacing=3)}
{txt(640, 104, H0 + "this is just another GitHub profile.</tspan>", 27, D["dink"], 400, SERIF)}
{txt(640, 132, "test statistic z = 3.1  →  p ≈ 0.001 (one-sided)", 13, D["dink3"], 400, MONO)}
<g class="verdict">{txt(640, 174, "Reject " + H0.replace(": ", ". ") + "Thank you for reading.</tspan>", 27, "url(#gold)", 400, SERIF, extra='font-style="italic"')}
{txt(640, 198, "(effect size not pre-registered; replication welcome)", 12, D["dink3"], 400, MONO)}</g>
'''
    return slab(1200, 236, body, "Footer: a hypothesis test", "A normal curve with a shaded rejection region; the observed statistic "
                "z = 3.1 falls inside it, so the null hypothesis that this is just another profile is rejected.", style, dark=True)


# ---------------------------------------------------------------- main
def main() -> int:
    live_only = "--live" in sys.argv
    if not live_only:
        print("static")
        write("hero.svg", hero())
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
