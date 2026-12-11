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

# palette: one editorial theme for every card. Warm paper, ink type, thin rules, a single cobalt accent.
T = dict(paper="#f5f3ee", card="#ffffff", ink="#16181d", ink2="#4b5060", ink3="#8a8f9b", rule="#e4e0d7",
         rule2="#cfc9bc", shade="#ddd7c9", accent="#2445c8", tint="#eef1fb", copper="#b4541a", green="#16803c",
         red="#b42318", grey="#a3a6ad")
# names the data cards were written against, mapped onto the theme
C = dict(bg0=T["paper"], bg1=T["paper"], panel=T["card"], line=T["rule"], line2=T["rule2"], ink=T["ink"],
         ink2=T["ink2"], ink3=T["ink3"], cyan=T["accent"], blue=T["accent"], indigo=T["accent"], violet=T["accent"],
         amber=T["copper"], green=T["green"], red=T["red"], grey=T["grey"])
MONO = "ui-monospace,SFMono-Regular,Menlo,Consolas,'Liberation Mono',monospace"
SANS = "-apple-system,BlinkMacSystemFont,'Segoe UI',Helvetica,Arial,sans-serif"
HEAVY = "'Segoe UI Black','Arial Black',-apple-system,BlinkMacSystemFont,'Segoe UI',Helvetica,Arial,sans-serif"
REDUCED = "@media (prefers-reduced-motion: reduce){*{animation:none!important}}"
RISE = ".rise{animation:rise .9s cubic-bezier(.2,.7,.2,1) both}@keyframes rise{from{opacity:0;transform:translateY(8px)}}"


# ---------------------------------------------------------------- svg helpers
def esc(s) -> str:
    return escape(str(s), quote=True)


def txt(x, y, s, size=16, fill=T["ink"], weight=400, font=SANS, anchor="start", extra="") -> str:
    return (f'<text x="{x:.1f}" y="{y:.1f}" font-family="{font}" font-size="{size}" font-weight="{weight}" '
            f'fill="{fill}" text-anchor="{anchor}" {extra}>{s}</text>')


def slab(w: int, h: int, body: str, title: str, desc: str, style: str = "") -> str:
    """The card every image sits on: paper, a 2.5px ink outline, a heavy top rule and a soft offset shadow."""
    cw, ch = w - 10, h - 10
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" aria-labelledby="t d">
<title id="t">{esc(title)}</title><desc id="d">{esc(desc)}</desc>
<defs><clipPath id="card"><rect x="2" y="2" width="{cw}" height="{ch}" rx="16"/></clipPath></defs>
<style>{style}{REDUCED}</style>
<rect x="8" y="8" width="{cw}" height="{ch}" rx="16" fill="{T['shade']}"/>
<rect x="2" y="2" width="{cw}" height="{ch}" rx="16" fill="{T['paper']}"/>
<g clip-path="url(#card)"><rect x="2" y="2" width="{cw}" height="7" fill="{T['ink']}"/>
{body}
</g>
<rect x="2" y="2" width="{cw}" height="{ch}" rx="16" fill="none" stroke="{T['ink']}" stroke-width="2.5"/>
</svg>
'''


def frame(w: int, h: int, body: str, title: str, desc: str, style: str = "", **_) -> str:
    """The data cards share the same card as everything else."""
    return slab(w, h, body, title, desc, style)


def box(x, y, w, h, fill=T["card"], stroke=T["rule2"], sw=1.5, rx=6, extra="") -> str:
    return f'<rect x="{x:g}" y="{y:g}" width="{w:g}" height="{h:g}" rx="{rx}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}" {extra}/>'


def eyebrow(x, y, label) -> str:
    """A small accent square and a spaced uppercase label above a heading."""
    return (f'<rect x="{x}" y="{y - 9}" width="9" height="9" fill="{T["accent"]}"/>'
            + txt(x + 19, y, esc(label), 12.5, T["ink3"], 700, MONO, extra='letter-spacing="2"'))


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
    style = RISE + """
.type{animation:type 6s steps(40) infinite}@keyframes type{0%,45%{clip-path:inset(0 100% 0 0)}70%,100%{clip-path:inset(0 0 0 0)}}"""
    left = [
        eyebrow(48, 66, "DATA SCIENCE · MACHINE LEARNING · GENERATIVE AI"),
        '<g class="rise" style="animation-delay:.1s">',
        txt(44, 160, "Senior Data", 80, T["ink"], 900, HEAVY, extra='letter-spacing="-1.5"'),
        txt(44, 246, f'Scientist<tspan fill="{T["accent"]}">.</tspan>', 80, T["ink"], 900, HEAVY, extra='letter-spacing="-1.5"'),
        f'<rect x="48" y="272" width="72" height="6" fill="{T["accent"]}"/>',
        "</g>",
        '<g class="rise" style="animation-delay:.3s">',
        txt(48, 316, "Machine Learning Engineer · AI/ML Engineer", 20, T["ink"], 700),
        txt(48, 350, "8+ years building predictive models, analytics systems and", 16.5, T["ink2"]),
        txt(48, 374, "generative AI: LLM + RAG systems for question answering and", 16.5, T["ink2"]),
        txt(48, 398, "summarization, on Python, SQL, Spark, Databricks and AWS.", 16.5, T["ink2"]),
        "</g>",
        '<g class="rise" style="animation-delay:.5s">',
    ]
    cx = 48
    for label in ("LLM + RAG", "PREDICTIVE ML", "DATA PIPELINES", "MLOPS"):
        w = round(len(label) * 8.2 + 26)
        left.append(box(cx, 420, w, 28, T["card"], T["ink"], 1.5, 4)
                    + txt(cx + 13, 438.5, esc(label), 12, T["ink"], 700, MONO, extra='letter-spacing="1"'))
        cx += w + 10
    left.append("</g>")

    # right: a retrieval-augmented answer, as the five steps a query passes through
    X, Y, W = 664, 48, 484
    right = ['<g class="rise" style="animation-delay:.2s">', box(X, Y, W, 246, T["card"], T["rule2"], 1.5, 8),
             txt(X + 20, Y + 31, f'rag.answer(<tspan fill="{T["accent"]}">query</tspan>, k=5)', 13.5, T["ink"], 700, MONO),
             txt(X + W - 20, Y + 31, "retrieval-augmented generation", 11.5, T["ink3"], 500, MONO, "end"),
             f'<line x1="{X}" x2="{X + W}" y1="{Y + 48}" y2="{Y + 48}" stroke="{T["rule"]}" stroke-width="1.5"/>']
    steps = [("QUERY", "user ask"), ("EMBED", "vectors"), ("SEARCH", "top-k docs"), ("LLM", "prompt"), ("ANSWER", "grounded")]
    bw, gap, by = 76, 18, Y + 72
    centres = []
    for k, (name, sub) in enumerate(steps):
        bx = X + 18 + k * (bw + gap)
        last = k == len(steps) - 1
        centres.append(bx + bw / 2)
        right.append(box(bx, by, bw, 52, T["accent"] if last else T["card"], T["accent"] if last else T["ink"], 1.5, 4)
                     + txt(bx + bw / 2, by + 31, name, 12, "#ffffff" if last else T["ink"], 800, MONO, "middle", 'letter-spacing=".5"')
                     + txt(bx + bw / 2, by + 96, sub, 11, T["ink3"], 500, MONO, "middle"))
        if not last:
            ax = bx + bw + 6
            right.append(f'<path d="M{ax},{by + 20}l6,6l-6,6" stroke="{T["ink2"]}" stroke-width="2" fill="none" stroke-linecap="round" stroke-linejoin="round"/>')
    ty = by + 70
    right.append(f'<line x1="{centres[0]}" x2="{centres[-1]}" y1="{ty}" y2="{ty}" stroke="{T["rule2"]}" stroke-width="1.5" stroke-dasharray="2 4"/>'
                 + "".join(f'<circle cx="{c}" cy="{ty}" r="3" fill="{T["card"]}" stroke="{T["rule2"]}" stroke-width="1.5"/>' for c in centres)
                 + f'<circle r="4.5" fill="{T["accent"]}"><animateMotion dur="6s" repeatCount="indefinite" keyPoints="0;1;1" keyTimes="0;.45;1" '
                   f'calcMode="linear" path="M{centres[0]},{ty}H{centres[-1]}"/></circle>')
    ay = Y + 186
    right.append(box(X + 18, ay, W - 36, 42, T["tint"], "none", 0, 4) + f'<rect x="{X + 18}" y="{ay}" width="4" height="42" fill="{T["accent"]}"/>'
                 + '<g class="type">' + txt(X + 36, ay + 26, 'answer grounded in 3 retrieved sources <tspan fill="%s">✓</tspan>' % T["green"], 13, T["ink"], 600, MONO) + "</g>")
    right.append("</g>")
    stats = [("8+", "YEARS IN ML, ANALYTICS", "AND GENERATIVE AI"), ("RAG", "LLM Q&A, SEARCH", "AND SUMMARIZATION"),
             ("E2E", "DATA → MODEL →", "API → MONITORING")]
    right.append(f'<g class="rise" style="animation-delay:.45s"><line x1="{X}" x2="{X + W}" y1="328" y2="328" stroke="{T["ink"]}" stroke-width="2"/>')
    for k, (big, s1, s2) in enumerate(stats):
        sx = X + k * 166
        if k:
            right.append(f'<line x1="{sx - 14}" x2="{sx - 14}" y1="344" y2="444" stroke="{T["rule2"]}" stroke-width="1.5"/>')
        right.append(txt(sx, 392, esc(big), 46, T["accent"] if k == 0 else T["ink"], 900, HEAVY, extra='letter-spacing="-1"')
                     + txt(sx, 420, esc(s1), 10.5, T["ink2"], 700, MONO, extra='letter-spacing=".5"')
                     + txt(sx, 436, esc(s2), 10.5, T["ink2"], 700, MONO, extra='letter-spacing=".5"'))
    right.append("</g>")
    return slab(1200, 480, "\n".join(left + right), "Senior Data Scientist · Machine Learning · AI/ML Engineer",
                "Banner: Senior Data Scientist. 8+ years building predictive models, analytics systems and generative AI. "
                "A query passes through the query, embed, search, LLM and answer steps of a RAG pipeline.", style)


# ---------------------------------------------------------------- whoami
FOCUS = [
    ("01", "LLM + RAG", ["LangChain · OpenAI APIs", "embeddings · vector search", "question answering", "document summarization"]),
    ("02", "Predictive ML", ["regression · classification", "XGBoost · PyTorch · TF", "clustering · random forest", "feature engineering"]),
    ("03", "Data pipelines", ["ETL / ELT · data cleaning", "Spark · Databricks · Airflow", "Snowflake · BigQuery", "SQL · Python · R"]),
    ("04", "Eval + MLOps", ["LLM + retrieval evaluation", "CV · F1 · ROC-AUC · RMSE", "A/B · hypothesis testing", "FastAPI · Docker · K8s · AWS"]),
]


def whoami() -> str:
    parts = [eyebrow(40, 60, "ABOUT · FOCUS AREAS"),
             txt(38, 116, f'What I build<tspan fill="{T["accent"]}">.</tspan>', 42, T["ink"], 900, HEAVY, extra='letter-spacing="-1"'),
             txt(1160, 112, f'class <tspan fill="{T["ink"]}" font-weight="700">SeniorDataScientist</tspan>(MLEngineer, AIEngineer)', 13.5, T["ink3"], 500, MONO, "end")]
    tw, gap, ty, th = 266, 22, 142, 206
    for i, (num, name, rows) in enumerate(FOCUS):
        x = 40 + i * (tw + gap)
        g = [f'<g class="rise" style="animation-delay:{.1 + i * .1:.2f}s">', box(x, ty, tw, th, T["card"], T["rule2"], 1.5, 4),
             f'<rect x="{x}" y="{ty}" width="{tw}" height="5" fill="{T["ink"]}"/>',
             txt(x + 20, ty + 38, num, 13, T["accent"], 800, MONO, extra='letter-spacing="1"'),
             txt(x + 20, ty + 68, esc(name), 22, T["ink"], 900, HEAVY),
             f'<line x1="{x + 20}" x2="{x + tw - 20}" y1="{ty + 86}" y2="{ty + 86}" stroke="{T["rule"]}" stroke-width="1.5"/>']
        for j, row in enumerate(rows):
            yy = ty + 114 + j * 26
            g.append(f'<rect x="{x + 20}" y="{yy - 6}" width="8" height="2" fill="{T["accent"]}"/>' + txt(x + 36, yy, esc(row), 14.5, T["ink2"]))
        g.append("</g>")
        parts.append("".join(g))
    y = 374
    parts.append(f'<line x1="40" x2="1160" y1="{y}" y2="{y}" stroke="{T["rule2"]}" stroke-width="1.5"/>'
                 + txt(40, y + 32, f'<tspan fill="{T["accent"]}" font-weight="700">principle</tspan> = "if it isn\'t out-of-sample, it didn\'t happen"'
                                   f'     <tspan fill="{T["accent"]}" font-weight="700">reports</tspan> = "intervals, not point estimates, and the misses too"',
                       13, T["ink2"], 500, MONO))
    return slab(1200, 440, "\n".join(parts), "What I build: four focus areas",
                "LLM and RAG applications; predictive machine learning; data pipelines; evaluation and MLOps. "
                "Principle: if it isn't out-of-sample, it didn't happen.", RISE)


# ---------------------------------------------------------------- divider
def divider() -> str:
    style = """.pk{animation:pk 7s cubic-bezier(.5,0,.5,1) infinite}@keyframes pk{from{transform:translateX(-80px)}to{transform:translateX(1280px)}}"""
    ticks = "".join(f'<line x1="{x}" x2="{x}" y1="13" y2="{19 if x % 120 == 0 else 16}" stroke="{C["line2"]}"/>' for x in range(0, 1201, 24))
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1200 28" width="1200" height="28" role="img" aria-label="divider">
<defs><linearGradient id="l" x1="0" x2="1"><stop offset="0" stop-color="{C['line2']}" stop-opacity="0"/><stop offset=".5" stop-color="{C['ink3']}"/><stop offset="1" stop-color="{C['line2']}" stop-opacity="0"/></linearGradient>
<linearGradient id="tr" x1="0" x2="1"><stop offset="0" stop-color="{C['cyan']}" stop-opacity="0"/><stop offset="1" stop-color="{C['cyan']}" stop-opacity=".9"/></linearGradient></defs>
<style>{style}{REDUCED}</style>
<line x1="0" x2="1200" y1="13" y2="13" stroke="url(#l)"/>{ticks}
<g class="pk"><rect x="-70" y="12" width="70" height="2" fill="url(#tr)"/><circle cx="0" cy="13" r="3.2" fill="{C['cyan']}"/></g>
</svg>
'''


# ---------------------------------------------------------------- pipeline
STAGES = [
    ("01", "SOURCES", [("Product events", "usage · adoption logs"), ("REST APIs", "markets · FX · prices"),
                       ("Documents", "PDFs · policies · FAQs"), ("Chain RPC", "Substrate storage")]),
    ("02", "INGEST", [("ETL / ELT", "retries · checksums"), ("Lakehouse", "Databricks · Parquet"),
                      ("Warehouse", "Snowflake · BigQuery"), ("Scale-out", "Spark · PySpark")]),
    ("03", "TRANSFORM", [("Point-in-time SQL", "no future joins"), ("Features", "engineered · versioned"),
                         ("Data contracts", "pandera · row identity"), ("Orchestration", "Airflow · Actions cron")]),
    ("04", "MODEL", [("Gradient boosting", "XGBoost · LightGBM"), ("Deep learning", "PyTorch · TensorFlow"),
                     ("LLM + RAG", "LangChain · embeddings"), ("Statistics", "time series · GARCH")]),
    ("05", "EVALUATE", [("Walk-forward / CV", "no look-ahead"), ("Model metrics", "F1 · ROC-AUC · CRPS"),
                        ("LLM + retrieval", "relevance · latency"), ("Experiments", "A/B · hypothesis tests")]),
    ("06", "SERVE", [("APIs", "FastAPI · REST"), ("Dashboards", "Tableau · Power BI"),
                     ("Deploy", "Docker · K8s · AWS"), ("Monitoring", "drift · ledger")]),
]
GATES = ["schema check", "point-in-time", "leakage audit", "beats baseline?", "release gate"]


def pipeline() -> str:
    W, H, cw, gap, x0, top = 1200, 580, 168, 27, 28, 128
    style = RISE + """
.flow{stroke-dasharray:4 5;animation:flow 1.2s linear infinite}@keyframes flow{to{stroke-dashoffset:-9}}
.gate{animation:gate 7s ease-in-out infinite}@keyframes gate{0%,100%{fill:#ffffff}50%{fill:""" + T["accent"] + "}}"
    parts = [eyebrow(36, 56, "HOW I WORK · PIPELINE.YML"),
             txt(34, 100, f'From raw data to a decision<tspan fill="{T["accent"]}">.</tspan>', 32, T["ink"], 900, HEAVY, extra='letter-spacing="-.5"'),
             txt(1160, 98, "how every project here is built", 13.5, T["ink3"], 500, MONO, "end")]
    lane_y = 488
    for i, (num, name, rows) in enumerate(STAGES):
        x = x0 + i * (cw + gap)
        g = [f'<g class="rise" style="animation-delay:{i * .1:.2f}s">', box(x, top, cw, 314, T["card"], T["rule2"], 1.5, 4),
             f'<rect x="{x}" y="{top}" width="{cw}" height="5" fill="{T["ink"]}"/>',
             txt(x + 14, top + 32, num, 12, T["accent"], 800, MONO), txt(x + 40, top + 32, name, 13, T["ink"], 800, MONO, extra='letter-spacing="1.5"'),
             f'<line x1="{x + 12}" x2="{x + cw - 12}" y1="{top + 46}" y2="{top + 46}" stroke="{T["rule"]}" stroke-width="1.5"/>']
        for j, (main, sub) in enumerate(rows):
            y = top + 58 + j * 63
            g.append(box(x + 10, y, cw - 20, 53, T["paper"], T["rule"], 1, 4) + f'<rect x="{x + 10}" y="{y}" width="3" height="53" fill="{T["accent"]}"/>')
            g.append(txt(x + 22, y + 23, esc(main), 14, T["ink"], 700))
            g.append(txt(x + 22, y + 41, esc(sub), 10.5, T["ink2"], 500, MONO))
        g.append("</g>")
        parts.append("".join(g))
        if i < len(STAGES) - 1:  # an arrow into the next stage, with its quality gate on the lane below
            ax = x + cw + 5
            parts.append(f'<path class="flow" d="M{ax},{top + 160}H{ax + gap - 12}" stroke="{T["ink2"]}" stroke-width="1.8" fill="none"/>'
                         f'<path d="M{ax + gap - 14},{top + 155}l5,5l-5,5" stroke="{T["ink2"]}" stroke-width="2" fill="none" stroke-linecap="round" stroke-linejoin="round"/>')
            gx = x + cw + gap / 2
            parts.append(f'<line x1="{gx}" x2="{gx}" y1="{top + 314}" y2="{lane_y - 9}" stroke="{T["rule2"]}" stroke-dasharray="2 3"/>'
                         f'<g transform="rotate(45 {gx} {lane_y})"><rect class="gate" style="animation-delay:{i * 1.2:.1f}s" x="{gx - 7}" y="{lane_y - 7}" width="14" height="14" fill="#ffffff" stroke="{T["ink"]}" stroke-width="2"/></g>'
                         + txt(gx, lane_y + 30, esc(GATES[i]), 11.5, T["ink2"], 600, MONO, "middle"))
    lane = f"M{x0},{lane_y}H{W - x0 - 8}"
    packets = "".join(f'<circle r="3.5" fill="{T["accent"]}"><animateMotion dur="9s" begin="{k * 1.8}s" repeatCount="indefinite" path="{lane}"/></circle>'
                      for k in range(5))
    parts.append(f'<path d="{lane}" stroke="{T["ink"]}" stroke-width="1.5"/>{packets}')
    parts.append(txt(36, 550, "Every arrow is guarded: a batch that fails its check stops the run instead of reaching a dashboard.", 12.5, T["ink3"], 500, MONO))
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
    parts = [txt(36, 46, esc(tag), 13, C["amber"], 700, MONO, extra='letter-spacing="1"'),
             txt(36 + len(tag) * 8.2 + 14, 46, esc(repo), 13, C["ink2"], 500, MONO)]
    if live:
        lw = len(live) * 7.1 + 40
        parts.append(f'<rect x="{1164 - lw}" y="28" width="{lw:.0f}" height="26" rx="13" fill="{C["green"]}" fill-opacity=".1" stroke="{C["green"]}" stroke-opacity=".5"/>'
                     f'<circle class="ping" cx="{1164 - lw + 15}" cy="41" r="4" fill="{C["green"]}"/><circle cx="{1164 - lw + 15}" cy="41" r="4" fill="{C["green"]}"/>'
                     + txt(1164 - lw + 27, 45.5, esc(live), 12, C["ink"], 600, MONO))
    for k, line in enumerate(question):
        parts.append(txt(36, 86 + k * 28, esc(line), 21, C["ink"], 650))
    y = 86 + len(question) * 28 + 8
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
    return (f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="12" fill="{C["panel"]}" fill-opacity=".85" stroke="{C["line2"]}"/>'
            + txt(x + 16, y + 26, esc(title), 12, C["ink2"], 600, MONO))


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
        right.append(txt(X + 468, gy + 40, f"{model / rule:.1f}×", 22, C["ink"], 800, SANS, "end", f'class="pop" style="animation-delay:{1 + g * .3}s"'))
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
        st.append(txt(SX + 18, yy, esc(lab), 12, C["ink2"], 400, MONO) + txt(SX + 306, yy, esc(val), 18, C["ink"], 700, SANS, "end"))
    wmax = max(wd) or 1
    for k, v in enumerate(wd):
        bx, bh = SX + 30 + k * 40, 56 * v / wmax
        st.append(f'<rect class="grow" style="animation-delay:{.3 + k * .06:.2f}s" x="{bx}" y="{340 - bh:.1f}" width="22" height="{bh:.1f}" rx="3" fill="{C["blue"]}" fill-opacity="{.35 + .65 * v / wmax:.2f}"/>'
                  + txt(bx + 11, 358, "MTWTFSS"[k], 11, C["ink3"], 500, MONO, "middle"))
    st.append(txt(SX + 18, 274, f"by weekday · busiest {busiest}", 11, C["ink3"], 400, MONO))
    body = "\n".join([
        txt(36, 46, f'$ python scripts/render.py <tspan fill="{C["ink3"]}">--source {source}</tspan>', 13, C["cyan"], 500, MONO),
        txt(36, 74, f"GitHub activity since {first.strftime('%B %Y')}", 17, C["ink"], 600),
        txt(X, T0 - 6, "cumulative contributions", 11, C["ink2"], 500, MONO),
        f'<line x1="{X}" x2="{X + W}" y1="{T1}" y2="{T1}" stroke="{C["line2"]}"/>',
        f'<path class="fade" d="{path(area + [(sx(n - 1), T1), (X, T1)], True)}" fill="{C["indigo"]}" fill-opacity=".16"/>',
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
def footer() -> str:
    cx, base, sd = 300, 150, 52
    pdf = lambda z: math.exp(-z * z / 2)
    curve = [(cx + z * sd, base - 100 * pdf(z)) for z in [i / 20 for i in range(-70, 71)]]
    tail = [(cx + z * sd, base - 100 * pdf(z)) for z in [1.645 + i / 20 for i in range(0, 48)]]
    tail = [(cx + 1.645 * sd, base)] + tail + [(tail[-1][0], base)]
    zobs = 3.1
    style = """.tail{animation:tail 9s ease-in-out infinite}@keyframes tail{0%,8%{opacity:0}22%,100%{opacity:1}}
.obs{animation:obs 9s ease-in-out infinite}@keyframes obs{0%,26%{opacity:0;transform:translateY(-10px)}36%,100%{opacity:1;transform:none}}
.verdict{animation:verdict 9s ease-in-out infinite}@keyframes verdict{0%,40%{opacity:0}50%,100%{opacity:1}}"""
    body = f'''
<line x1="{cx - 3.6 * sd}" x2="{cx + 3.8 * sd}" y1="{base}" y2="{base}" stroke="{C['line2']}"/>
<path d="{path(curve)}" fill="none" stroke="{C['ink2']}" stroke-width="2"/>
<path class="tail" d="{path(tail, True)}" fill="{C['red']}" fill-opacity=".35"/>
{txt(cx + 1.645 * sd + 8, base - 26, "α = 0.05", 11, C["ink2"], 500, MONO)}
<g class="obs"><line x1="{cx + zobs * sd}" x2="{cx + zobs * sd}" y1="{base - 70}" y2="{base}" stroke="{C['amber']}" stroke-width="2.4"/>
<circle cx="{cx + zobs * sd}" cy="{base - 70}" r="5" fill="{C['amber']}"/>{txt(cx + zobs * sd, base - 80, "z = 3.1", 12, C["ink"], 700, MONO, "middle")}</g>
{txt(640, 70, "H₀: this is just another GitHub profile.", 20, C["ink"], 650)}
{txt(640, 100, "test statistic z = 3.1  →  p ≈ 0.001 (one-sided)", 14, C["ink2"], 400, MONO)}
<g class="verdict">{txt(640, 138, "Reject H₀. Thanks for reading.", 20, C["green"], 700)}
{txt(640, 166, "(effect size not pre-registered; replication welcome)", 12, C["ink3"], 400, MONO)}</g>
'''
    return frame(1200, 200, body, "Footer: a hypothesis test", "A normal curve with a shaded rejection region; the observed statistic "
                 "z = 3.1 falls inside it, so the null hypothesis that this is just another profile is rejected.", style, glow=".25")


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
