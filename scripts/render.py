#!/usr/bin/env python3
"""Render the images on this GitHub profile. Python standard library only.

Static (deterministic):  hero banner, pipeline figure, churn project card.
Live (re-rendered nightly by .github/workflows/profile.yml):
  - alphacast project card, from the forecast dashboard's published data bundle
  - activity card, from the GitHub contribution calendar (GraphQL API; public calendar page as fallback)

A live source that cannot be reached leaves the previous image in place, so the job never publishes a blank card.
"""

from __future__ import annotations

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
SANS = "-apple-system,BlinkMacSystemFont,'Segoe UI','Noto Sans',Helvetica,Arial,sans-serif"


# ---------------------------------------------------------------- svg helpers
def esc(s) -> str:
    return escape(str(s), quote=True)


def txt(x, y, s, size=16, fill=C["ink"], weight=400, font=SANS, anchor="start", extra="") -> str:
    return (f'<text x="{x:.1f}" y="{y:.1f}" font-family="{font}" font-size="{size}" font-weight="{weight}" '
            f'fill="{fill}" text-anchor="{anchor}" {extra}>{s}</text>')


def card(w: int, h: int, body: str, title: str, desc: str, style: str = "", band: bool = False) -> str:
    """A plain white box with GitHub's border colour; the hero gets a strip of the five chart colours on top."""
    strip = ""
    if band:
        sw = w / len(BAND)
        strip = "".join(f'<rect x="{k * sw:.1f}" y="0" width="{sw + .5:.1f}" height="8" fill="{c}"/>' for k, c in enumerate(BAND))
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" aria-labelledby="t d">
<title id="t">{esc(title)}</title><desc id="d">{esc(desc)}</desc>
<defs><clipPath id="card"><rect x="1" y="1" width="{w - 2}" height="{h - 2}" rx="12"/></clipPath></defs>
<style>{style}@media (prefers-reduced-motion: reduce){{*{{animation:none!important}}}}</style>
<g clip-path="url(#card)"><rect width="{w}" height="{h}" fill="{C['bg']}"/>{strip}
{body}
</g>
<rect x="1" y="1" width="{w - 2}" height="{h - 2}" rx="12" fill="none" stroke="{C['line']}" stroke-width="1.5"/>
</svg>
'''


def label(x, y, s, col) -> tuple[str, float]:
    """A GitHub-style issue label: tinted fill, coloured text."""
    w = len(s) * 7.9 + 24
    return (f'<rect x="{x:.1f}" y="{y}" width="{w:.1f}" height="28" rx="14" fill="{col}" fill-opacity=".12" stroke="{col}" stroke-opacity=".35"/>'
            + txt(x + w / 2, y + 19, esc(s), 13.5, col, 600, SANS, "middle")), w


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
    parts = [txt(52, 74, "Data science · Machine learning · AI/ML engineering", 16, C["ink2"], 600),
             txt(48, 148, "Senior Data Scientist", 66, C["ink"], 800, extra='letter-spacing="-1.5"'),
             txt(52, 194, "8+ years of predictive modeling, data pipelines and, more recently,", 19, C["ink2"]),
             txt(52, 220, "LLM and RAG systems that people rely on day to day.", 19, C["ink2"])]
    x = 52
    for s, col in (("LLM & RAG", C["plum"]), ("Predictive ML", C["blue"]), ("Data engineering", C["teal"]),
                   ("Evaluation", C["amber"]), ("MLOps", C["coral"])):
        svg, w = label(x, 248, s, col)
        parts.append(svg)
        x += w + 10

    # right: a small forecast figure, the kind of plot that ends up in most of my write-ups
    X0, X1, Y0, Y1 = 880, 1156, 56, 250
    parts.append(f'<rect x="{X0 - 16}" y="{Y0 - 22}" width="{X1 - X0 + 32}" height="{Y1 - Y0 + 64}" rx="10" fill="{C["soft"]}"/>')
    rnd = random.Random(1227)
    xo, n_h, n_f = X0 + 160, 28, 10
    y, hist = 172.0, []
    for i in range(n_h + 1):
        hist.append((X0 + (xo - X0) * i / n_h, y))
        y += rnd.gauss(-0.4, 5.0)
    yo, sig, dx = hist[-1][1], 6.4, (X1 - xo) / n_f
    band = lambda z: [(xo + k * dx, yo - z * sig * math.sqrt(k)) for k in range(n_f + 1)] + \
        [(xo + k * dx, yo + z * sig * math.sqrt(k)) for k in range(n_f, -1, -1)]
    real, ry, rr = [], yo, random.Random(7)
    for k in range(1, n_f + 1):
        ry = min(max(ry + rr.gauss(0.3, 4.6), yo - sig * math.sqrt(k)), yo + sig * math.sqrt(k))
        real.append((xo + k * dx, ry))
    parts += [txt(X0, Y0 - 2, "7-day forecast, 80% / 95% intervals", 12, C["ink2"], 600),
              f'<line x1="{X0}" x2="{X1}" y1="{Y1}" y2="{Y1}" stroke="{C["line"]}"/>',
              f'<line x1="{xo}" x2="{xo}" y1="{Y0 + 14}" y2="{Y1}" stroke="{C["ink3"]}" stroke-dasharray="3 3"/>',
              f'<path d="{path(band(1.96), True)}" fill="{C["blue"]}" fill-opacity=".15"/>',
              f'<path d="{path(band(1.2816), True)}" fill="{C["blue"]}" fill-opacity=".3"/>',
              f'<path d="{path([(xo, yo), (X1, yo)])}" stroke="{C["amber"]}" stroke-width="2" stroke-dasharray="5 4" fill="none"/>',
              f'<path d="{path(hist)}" fill="none" stroke="{C["ink"]}" stroke-width="2" stroke-linejoin="round"/>',
              "".join(f'<circle cx="{px:.1f}" cy="{py:.1f}" r="3.2" fill="{C["coral"]}"/>' for px, py in real),
              txt(X0, Y1 + 20, "history", 11.5, C["ink3"]), txt(xo + 6, Y1 + 20, "forecast", 11.5, C["ink3"]),
              txt(X1, Y1 + 20, "● actual", 11.5, C["coral"], 600, SANS, "end")]
    return card(1200, 310, "\n".join(parts), "Senior Data Scientist",
                "Senior Data Scientist: 8+ years of predictive modeling, data pipelines and LLM and RAG systems. "
                "A small forecast plot with 80% and 95% intervals and the actual values landing inside them.", band=True)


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


def pipeline() -> str:
    cw, gap, x0, top = 176, 16, 32, 28
    parts = []
    for i, (name, col, rows) in enumerate(STAGES):
        x = x0 + i * (cw + gap)
        parts.append(f'<rect x="{x}" y="{top}" width="{cw}" height="44" rx="8" fill="{col}"/>'
                     + txt(x + 16, top + 28, f"{i + 1}", 15, "#ffffff", 400, SANS, extra='fill-opacity=".8"')
                     + txt(x + 34, top + 28, name, 16, "#ffffff", 700)
                     + f'<rect x="{x}" y="{top + 52}" width="{cw}" height="250" rx="8" fill="{C["soft"]}"/>')
        for j, (main, sub) in enumerate(rows):
            y = top + 86 + j * 58
            parts.append(f'<rect x="{x + 14}" y="{y - 12}" width="4" height="34" rx="2" fill="{col}"/>'
                         + txt(x + 28, y + 1, esc(main), 14.5, C["ink"], 600) + txt(x + 28, y + 19, esc(sub), 12.5, C["ink2"]))
        if i < len(STAGES) - 1:
            ax = x + cw + 4
            parts.append(f'<path d="M{ax + 2},{top + 16}l6,6l-6,6" stroke="{C["ink3"]}" stroke-width="2" fill="none" stroke-linecap="round" stroke-linejoin="round"/>')
    return card(1200, 360, "\n".join(parts), "How a project usually goes",
                "Six stages from sources to serving, with the tools used at each: sources, ingest, transform, model, evaluate, serve.")


# ---------------------------------------------------------------- project cards
def project_card(repo, col, question, method, results, right, live=None, h=372, link="") -> str:
    style = """.ping{transform-box:fill-box;transform-origin:center;animation:ping 2s ease-out infinite}
@keyframes ping{from{transform:scale(1);opacity:.7}to{transform:scale(2.6);opacity:0}}"""
    parts = [f'<rect x="0" y="0" width="6" height="{h}" fill="{col}"/>', txt(40, 50, esc(repo), 14, col, 700, MONO)]
    if live:
        lw = len(live) * 7.4 + 38
        parts.append(f'<rect x="{1164 - lw:.1f}" y="31" width="{lw:.1f}" height="26" rx="13" fill="{C["green"]}" fill-opacity=".1" stroke="{C["green"]}" stroke-opacity=".4"/>'
                     f'<circle class="ping" cx="{1164 - lw + 15:.1f}" cy="44" r="4" fill="{C["green"]}"/><circle cx="{1164 - lw + 15:.1f}" cy="44" r="4" fill="{C["green"]}"/>'
                     + txt(1164 - lw + 27, 48.5, esc(live), 12.5, C["green"], 600))
    for k, line in enumerate(question):
        parts.append(txt(40, 92 + k * 30, esc(line), 23, C["ink"], 700))
    y = 92 + len(question) * 30 + 6
    for line in method:
        parts.append(txt(40, y, esc(line), 14, C["ink2"]))
        y += 21
    y += 16
    for mark, mcol, line in results:
        parts.append(f'<circle cx="49" cy="{y - 5}" r="9" fill="{mcol}"/>' + txt(49, y - 0.5, mark, 11, "#ffffff", 800, SANS, "middle")
                     + txt(68, y, esc(line), 15.5, C["ink"]))
        y += 29
    if link:
        parts.append(txt(40, h - 24, esc(link), 13, C["blue"], 500, MONO))
    parts.append(right)
    return card(1200, h, "\n".join(parts), repo, " ".join(question) + " " + " ".join(r[2] for r in results), style)


def panel(x, y, w, h, title) -> str:
    return (f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="10" fill="{C["soft"]}"/>'
            + txt(x + 18, y + 28, esc(title), 13, C["ink2"], 600))


def churn_card() -> str:
    X, Y = 680, 76
    right = [panel(X, Y, 484, 252, "Churners found per 100 calls, per week")]
    groups = [("Synthetic data, 13 test weeks", 9.4, 19.5), ("Real data (KKBox), 8 test weeks", 58, 97)]
    for g, (name, rule, model) in enumerate(groups):
        gy, top = Y + 64 + g * 96, max(rule, model)
        right.append(txt(X + 18, gy, esc(name), 13, C["ink"], 600))
        for k, (lab, v, col) in enumerate((("current rule", rule, C["grey"]), ("XGBoost list", model, C["coral"]))):
            by, bw = gy + 12 + k * 26, 230 * v / top
            right.append(txt(X + 18, by + 14, lab, 12.5, C["ink2"])
                         + f'<rect x="{X + 124}" y="{by + 2}" width="{bw:.1f}" height="17" rx="3" fill="{col}"/>'
                         + txt(X + 132 + bw, by + 15.5, f"{v:g}", 13, C["ink"], 700))
        right.append(txt(X + 466, gy + 42, f"{model / rule:.1f}×", 26, C["coral"], 800, SANS, "end"))
    right.append(txt(X + 18, Y + 238, "Churn = voluntary within 30 days (synthetic) / no renewal within 30 days (KKBox)", 11, C["ink3"]))
    return project_card(
        "customer-churn-retention-lab", C["coral"],
        ["Who should a 100-call retention team phone each", "Monday, and does calling them pay for itself?"],
        ["Point-in-time SQL snapshots, capacity-aware ranking, leakage audits,", "and a pre-registered trial judged on profit rather than AUC."],
        [("✓", C["green"], "About 2× the churners of the current rule, in all 13 test weeks"),
         ("✓", C["green"], "Holds on real data: 97 vs 58 churners per 100 calls"),
         ("!", C["amber"], "Trial cut churn by 3.6 pp, but the profit interval still includes 0")],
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
    X, Y, W = 680, 76, 484
    right = [panel(X, Y, W, 150, "CRPS skill vs. a tuned baseline, with 95% CI")]
    lo_ax, hi_ax = min(-0.5, *(m["lo"] * 100 for m in rows if m.get("lo") is not None)), max(1, *(m["hi"] * 100 for m in rows if m.get("hi") is not None))
    sx = lambda v: X + 104 + (W - 280) * (v - lo_ax) / (hi_ax - lo_ax)
    zx = sx(0)
    right.append(f'<line x1="{zx:.1f}" x2="{zx:.1f}" y1="{Y + 42}" y2="{Y + 136}" stroke="{C["ink3"]}" stroke-dasharray="3 4"/>'
                 + txt(zx, Y + 146, "0 = baseline", 10.5, C["ink3"], 400, SANS, "middle"))
    for k, m in enumerate(rows):
        yy = Y + 58 + k * 28
        ok = m.get("lo") is not None and m["lo"] > 0
        col = C["blue"] if ok else C["grey"]
        right.append(txt(X + 18, yy + 4.5, f"{4 * m['h']} hours", 13, C["ink"], 600))
        if m.get("lo") is not None:
            right.append(f'<line x1="{sx(m["lo"] * 100):.1f}" x2="{sx(m["hi"] * 100):.1f}" y1="{yy}" y2="{yy}" stroke="{col}" stroke-width="3" stroke-linecap="round"/>')
        right.append(f'<circle cx="{sx(m["skill"] * 100):.1f}" cy="{yy}" r="5.5" fill="{col}" stroke="{C["soft"]}" stroke-width="2"/>')
        lab = f'{m["skill"] * 100:+.1f}%' + (f' [{m["lo"] * 100:+.1f}, {m["hi"] * 100:+.1f}]' if m.get("lo") is not None else "")
        right.append(txt(X + W - 16, yy + 4.5, lab.replace("-", "−"), 12, C["ink"], 600, MONO, "end"))
    # tonight's 7-day range, on its own scale
    Y2 = Y + 162
    right.append(panel(X, Y2, W, 120, f"Live 7-day forecast, issued {issued} UTC"))
    a, b, c0, med = qi(r7, 0.025), qi(r7, 0.975), r7["last"], r7["median"]
    s2 = lambda v: X + 20 + (W - 40) * (v - a) / (b - a)
    right.append(f'<rect x="{s2(a):.1f}" y="{Y2 + 46}" width="{s2(b) - s2(a):.1f}" height="12" rx="6" fill="{C["blue"]}" fill-opacity=".2"/>'
                 f'<rect x="{s2(qi(r7, .1)):.1f}" y="{Y2 + 46}" width="{s2(qi(r7, .9)) - s2(qi(r7, .1)):.1f}" height="12" rx="6" fill="{C["blue"]}" fill-opacity=".55"/>'
                 f'<line x1="{s2(c0):.1f}" x2="{s2(c0):.1f}" y1="{Y2 + 40}" y2="{Y2 + 64}" stroke="{C["ink"]}" stroke-width="2" stroke-dasharray="2 2"/>'
                 f'<circle cx="{s2(med):.1f}" cy="{Y2 + 52}" r="5.5" fill="{C["amber"]}" stroke="{C["soft"]}" stroke-width="2"/>')
    right.append(txt(s2(a), Y2 + 77, "2.5%", 10.5, C["ink3"]) + txt(s2(b), Y2 + 77, "97.5%", 10.5, C["ink3"], 400, SANS, "end")
                 + txt(s2(c0), Y2 + 77, "now", 10.5, C["ink2"], 600, SANS, "middle"))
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
        "alphacast", C["blue"],
        ["Can on-chain pool data forecast a Bittensor subnet", "token better than a random walk?"],
        ["Eight models, walk-forward evaluation, CRPS against adaptive random walks.", ledger],
        results, "".join(right), live="live, updated nightly", h=380,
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
    days, _source = contrib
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
    T0, T1 = 104, 262
    B0, B1 = 282, 324
    n = len(days)
    sx = lambda i: X + W * i / max(1, n - 1)
    cum, acc = [], 0
    for _, v in days:
        acc += v
        cum.append(acc)
    sy = lambda c: T1 - (T1 - T0) * c / max(1, total)
    area = [(sx(i), sy(c)) for i, c in enumerate(cum)]
    vmax = max(v for _, v in days) or 1
    bars = "".join(f'<rect x="{sx(i) - 1:.1f}" y="{B1 - (B1 - B0) * v / vmax:.1f}" width="2.4" height="{(B1 - B0) * v / vmax:.1f}" fill="{C["teal"]}"/>'
                   for i, (_, v) in enumerate(days) if v)
    months = "".join(txt(sx(i), B1 + 19, d.strftime("%b"), 11.5, C["ink3"], 400, SANS, "middle")
                     for i, (d, _) in enumerate(days) if d.day == 1)
    halo = f'stroke="{C["bg"]}" stroke-width="4" paint-order="stroke"'
    mk = []
    for d, name in marks:
        i = (d - first).days
        if 0 <= i < n:
            x = sx(i)
            mk.append(f'<line x1="{x:.1f}" x2="{x:.1f}" y1="{T0 + 34}" y2="{B1}" stroke="{C["coral"]}" stroke-dasharray="3 3"/>'
                      + txt(x - 8, T0 + 84 + 18 * len(mk), "created " + esc(name), 12, C["ink"], 600, SANS, "end", halo))
    SX = 840
    stats = [("Contributions", f"{total:,}", C["blue"]), ("Active days", f"{active}", C["teal"]),
             ("Longest streak", f"{longest} days", C["amber"]), ("Busiest day", f"{peak[1]} on {peak[0]:%d %b}", C["coral"])]
    st = [panel(SX, 72, 324, 298, "Summary")]
    for k, (lab, val, col) in enumerate(stats):
        yy = 126 + k * 40
        st.append(f'<rect x="{SX + 18}" y="{yy - 11}" width="4" height="14" rx="2" fill="{col}"/>'
                  + txt(SX + 30, yy, esc(lab), 13.5, C["ink2"]) + txt(SX + 306, yy, esc(val), 19, C["ink"], 700, SANS, "end"))
    wmax = max(wd) or 1
    for k, v in enumerate(wd):
        bx, bh = SX + 30 + k * 40, 52 * v / wmax
        st.append(f'<rect x="{bx}" y="{344 - bh:.1f}" width="22" height="{bh:.1f}" rx="3" fill="{C["plum"]}" fill-opacity="{.35 + .65 * v / wmax:.2f}"/>'
                  + txt(bx + 11, 361, "MTWTFSS"[k], 11.5, C["ink3"], 500, SANS, "middle"))
    st.append(txt(SX + 18, 280, f"By weekday (most on {busiest})", 12, C["ink2"]))
    body = "\n".join([
        txt(40, 52, f"GitHub activity since {first:%B %Y}", 22, C["ink"], 700),
        txt(40, 78, "Redrawn every night from the contribution calendar.", 13.5, C["ink2"]),
        txt(X, T0 - 6, "Cumulative contributions", 12, C["ink2"], 600),
        f'<line x1="{X}" x2="{X + W}" y1="{T1}" y2="{T1}" stroke="{C["line"]}"/>',
        f'<path d="{path(area + [(sx(n - 1), T1), (X, T1)], True)}" fill="{C["blue"]}" fill-opacity=".12"/>',
        f'<path d="{path(area)}" fill="none" stroke="{C["blue"]}" stroke-width="2.2"/>',
        txt(X, B0 - 4, f"Per day (max {vmax})", 12, C["ink2"], 600),
        f'<line x1="{X}" x2="{X + W}" y1="{B1}" y2="{B1}" stroke="{C["line"]}"/>',
        bars, months, *mk,
        txt(X + W, sy(total) - 10, f"{total:,}", 14, C["ink"], 700, SANS, "end", halo),
        *st,
    ])
    return card(1200, 392, body, "GitHub activity",
                f"{total} contributions since {first:%B %Y}, {active} active days, longest streak {longest} days, busiest weekday {busiest}.")


# ---------------------------------------------------------------- main
def main() -> int:
    if "--live" not in sys.argv:
        print("static")
        write("hero.svg", hero())
        write("pipeline.svg", pipeline())
        write("churn.svg", churn_card())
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
