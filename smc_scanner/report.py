"""
Self-contained HTML dashboard renderer (Zerodha / TradingView feel).

No Jinja, no external CSS file -- just one string template + a small
helper that injects the rows.  Output: a single .html the user can open
locally.

Visual contract:
    * Top 5 trades highlighted with a star bar
    * Color coded: bullish = green, watchlist = yellow, bearish = red
    * Sortable table (click header)  -- vanilla JS
    * Legend at the bottom
    * "Why this trade" column with full reasoning
"""

from __future__ import annotations

from datetime import datetime
from typing import List, Iterable
from pathlib import Path
import html
import json

from .trade_planner import TradePlan


# ---------------------------------------------------------------------------
CATEGORY_CLASS = {
    "STRONG_POS":  "row-strong",
    "BTST":        "row-btst",
    "SWING":       "row-swing",
    "MULTIBAGGER": "row-multi",
    "BEAR_OPT":    "row-bear",
    "AVOID":       "row-avoid",
}

CATEGORY_ICON = {
    "STRONG_POS":  "[STRONG]",
    "BTST":        "[BTST]",
    "SWING":       "[SWING]",
    "MULTIBAGGER": "[MULTI]",
    "BEAR_OPT":    "[BEAR-OPT]",
    "AVOID":       "[AVOID]",
}


def _fmt(v, suffix: str = "", default: str = "—") -> str:
    if v is None or v == "":
        return default
    if isinstance(v, float):
        return f"{v:.2f}{suffix}"
    return f"{v}{suffix}"


def _pill(text: str, kind: str) -> str:
    return f'<span class="pill pill-{kind}">{html.escape(text)}</span>'


def _signal_pills(triggers: Iterable[str]) -> str:
    out = []
    for t in triggers:
        kind = "bull"
        if t.endswith("_BEAR") or t in ("PREMIUM_ZONE", "SUPPLY_REJECT"):
            kind = "bear"
        if t.startswith("FVG_"):
            kind = "neutral"
        out.append(_pill(t, kind))
    return " ".join(out)


def _options_block(plan: TradePlan) -> str:
    op = plan.options_plan
    if not op:
        return "—"
    return (
        f"Buy <b>{op['long_strike']:g} PE</b> · "
        f"Sell <b>{op['short_strike']:g} PE</b><br>"
        f"<small>{op['expiry_kind'].title()} | "
        f"Debit {op['net_debit']:g} | "
        f"Max Profit {op['max_reward']:g} | "
        f"BE {op['breakeven']:g} | R:R {op['risk_reward']:g}</small>"
    )


def _row(plan: TradePlan, is_top5: bool) -> str:
    cls = CATEGORY_CLASS.get(plan.category, "")
    star = '<span class="star">★</span>' if is_top5 else ""
    icon = CATEGORY_ICON.get(plan.category, "")
    rr_t1 = _fmt(plan.rr_t1)
    rr_t2 = _fmt(plan.rr_t2)
    rr_cell = f"{rr_t1} / {rr_t2}"
    strategy = _options_block(plan) if plan.category == "BEAR_OPT" else \
               ("Long Spot/CNC" if plan.direction == "BULL" else "—")

    return f"""
      <tr class="{cls}">
        <td class="sym">{star}<b>{html.escape(plan.symbol)}</b></td>
        <td class="num"><div class="score-bar"><span style="width:{plan.score}%"></span></div>{plan.score}</td>
        <td>{icon} {html.escape(plan.category_label)}</td>
        <td class="signals">{_signal_pills(plan.triggers)}</td>
        <td class="num">{_fmt(plan.last_close)}</td>
        <td class="num">{_fmt(plan.entry)}</td>
        <td class="num">{_fmt(plan.stop_loss)}</td>
        <td class="num">{_fmt(plan.target_1)}</td>
        <td class="num">{_fmt(plan.target_2)}</td>
        <td class="num">{_fmt(plan.target_3)}</td>
        <td class="num">{rr_cell}</td>
        <td class="num">{plan.confidence}%</td>
        <td>{strategy}</td>
        <td class="reason">{html.escape(plan.reason)}</td>
      </tr>
    """


# ---------------------------------------------------------------------------
_TEMPLATE = """<!doctype html>
<html lang="en"><head>
<meta charset="utf-8" />
<title>SMC Scanner — {generated}</title>
<meta name="viewport" content="width=device-width,initial-scale=1" />
<style>
:root {{
  --bg:#0e1116; --panel:#161a22; --line:#222a36;
  --txt:#e6edf3; --muted:#8b95a5;
  --green:#22c55e; --green-soft:#14532d;
  --yellow:#facc15; --yellow-soft:#3f3a14;
  --red:#ef4444; --red-soft:#451a1a;
  --blue:#3b82f6;
}}
* {{ box-sizing: border-box; }}
body {{ margin:0; background:var(--bg); color:var(--txt);
       font-family: ui-sans-serif, -apple-system, "Segoe UI", Roboto, sans-serif; }}
header {{ padding: 22px 28px; border-bottom: 1px solid var(--line);
         display:flex; align-items:center; justify-content:space-between; }}
header h1 {{ margin:0; font-size:20px; letter-spacing:.2px; }}
header .meta {{ color:var(--muted); font-size:13px; }}
.summary {{ display:flex; gap:14px; padding:18px 28px; flex-wrap:wrap; }}
.card {{ background:var(--panel); border:1px solid var(--line); border-radius:10px;
        padding:14px 18px; min-width:160px; }}
.card .label {{ color:var(--muted); font-size:12px; text-transform:uppercase;
              letter-spacing:.6px; }}
.card .value {{ font-size:22px; font-weight:600; margin-top:4px; }}
table {{ width:100%; border-collapse:separate; border-spacing:0;
        font-size:13px; }}
.table-wrap {{ padding: 0 28px 28px; }}
thead th {{ position:sticky; top:0; background:#1b2230; color:var(--muted);
           font-weight:600; text-transform:uppercase; font-size:11px;
           letter-spacing:.6px; padding:10px 8px; text-align:left;
           border-bottom:1px solid var(--line); cursor:pointer; user-select:none; }}
thead th:hover {{ color:var(--txt); }}
tbody td {{ padding:10px 8px; border-bottom:1px solid var(--line); vertical-align:top; }}
tbody tr:hover {{ background:#1a2230; }}
.num {{ text-align:right; font-variant-numeric: tabular-nums; }}
.sym b {{ font-weight:600; }}
.star {{ color:var(--yellow); margin-right:4px; }}
.row-strong {{ background: linear-gradient(90deg, rgba(34,197,94,.10), transparent 60%); }}
.row-btst   {{ background: linear-gradient(90deg, rgba(59,130,246,.10), transparent 60%); }}
.row-swing  {{ background: linear-gradient(90deg, rgba(34,197,94,.06), transparent 60%); }}
.row-multi  {{ background: linear-gradient(90deg, rgba(250,204,21,.10), transparent 60%); }}
.row-bear   {{ background: linear-gradient(90deg, rgba(239,68,68,.12), transparent 60%); }}
.row-avoid  {{ opacity:.55; }}
.signals .pill {{ display:inline-block; padding:2px 8px; border-radius:999px;
                 font-size:11px; margin:1px 2px; }}
.pill-bull   {{ background:var(--green-soft);  color:#bbf7d0; }}
.pill-bear   {{ background:var(--red-soft);    color:#fecaca; }}
.pill-neutral{{ background:#27313f; color:#cbd5e1; }}
.score-bar {{ width:60px; height:6px; background:#1f2937; border-radius:3px;
             display:inline-block; margin-right:6px; vertical-align:middle; }}
.score-bar span {{ display:block; height:100%; background:var(--green); border-radius:3px; }}
.row-bear .score-bar span {{ background: var(--red); }}
.row-multi .score-bar span {{ background: var(--yellow); }}
.reason {{ color:var(--muted); max-width: 360px; }}
.legend {{ padding: 16px 28px 32px; color:var(--muted); font-size:12px;
          line-height:1.7; }}
.legend b {{ color:var(--txt); }}
.legend .swatch {{ display:inline-block; width:10px; height:10px; border-radius:2px;
                  margin-right:6px; vertical-align:middle; }}
.controls {{ display:flex; gap:10px; align-items:center; padding: 0 28px 12px; }}
.controls input {{ background:#1b2230; border:1px solid var(--line); color:var(--txt);
                  padding:8px 10px; border-radius:8px; min-width: 220px; }}
.controls select {{ background:#1b2230; border:1px solid var(--line); color:var(--txt);
                   padding:8px 10px; border-radius:8px; }}
</style>
</head>
<body>

<header>
  <div>
    <h1>SMC Scanner Dashboard</h1>
    <div class="meta">Smart Money Concepts · Generated {generated}</div>
  </div>
  <div class="meta">{counts}</div>
</header>

<section class="summary">
  <div class="card"><div class="label">Total Setups</div><div class="value">{total}</div></div>
  <div class="card"><div class="label">Strong Positional</div><div class="value" style="color:var(--green)">{strong}</div></div>
  <div class="card"><div class="label">BTST</div><div class="value" style="color:var(--blue)">{btst}</div></div>
  <div class="card"><div class="label">Multibagger</div><div class="value" style="color:var(--yellow)">{multi}</div></div>
  <div class="card"><div class="label">Bear Options</div><div class="value" style="color:var(--red)">{bear}</div></div>
  <div class="card"><div class="label">Avg Confidence</div><div class="value">{avg_conf}%</div></div>
</section>

<div class="controls">
  <input id="q" placeholder="Filter by symbol or signal…" oninput="filterTable()" />
  <select id="cat" onchange="filterTable()">
    <option value="">All categories</option>
    <option>Strong Positional Buy</option>
    <option>BTST Candidate</option>
    <option>Swing / Trend Continuation</option>
    <option>Multibagger Watch</option>
    <option>Bearish Options Trade</option>
  </select>
</div>

<div class="table-wrap">
<table id="trades">
  <thead>
    <tr>
      <th onclick="sortTable(0,false)">Symbol</th>
      <th onclick="sortTable(1,true)">Score</th>
      <th onclick="sortTable(2,false)">Category</th>
      <th>Signals</th>
      <th onclick="sortTable(4,true)">LTP</th>
      <th onclick="sortTable(5,true)">Entry</th>
      <th onclick="sortTable(6,true)">SL</th>
      <th onclick="sortTable(7,true)">T1</th>
      <th onclick="sortTable(8,true)">T2</th>
      <th onclick="sortTable(9,true)">T3</th>
      <th>R:R (T1/T2)</th>
      <th onclick="sortTable(11,true)">Confidence</th>
      <th>Strategy</th>
      <th>Why this trade</th>
    </tr>
  </thead>
  <tbody>
    {rows}
  </tbody>
</table>
</div>

<div class="legend">
  <b>Legend</b><br>
  <span class="swatch" style="background:var(--green)"></span> Bullish setup &nbsp;
  <span class="swatch" style="background:var(--yellow)"></span> Watchlist / Multibagger &nbsp;
  <span class="swatch" style="background:var(--red)"></span> Bearish (options) &nbsp;
  <span class="swatch" style="background:var(--blue)"></span> BTST momentum<br>
  <b>Signal pills:</b>
  <span class="pill pill-bull">BOS_BULL</span> Break of Structure ·
  <span class="pill pill-bull">CHOCH_BULL</span> Change of Character ·
  <span class="pill pill-bull">BULL_OB</span> Bullish Order Block ·
  <span class="pill pill-bull">DISCOUNT_ZONE</span> Lower-half retest ·
  <span class="pill pill-neutral">FVG_BULL</span> Fair Value Gap (confirmation only) ·
  <span class="pill pill-bear">BOS_BEAR / CHOCH_BEAR / BEAR_OB / PREMIUM_ZONE / SUPPLY_REJECT</span> bearish equivalents.<br>
  <b>Smart-logic rule:</b> at least 2 strong signals required, FVG-only setups are blocked,
  trades with R:R&lt;1.2 to T1 are demoted to AVOID.
</div>

<script>
function sortTable(col, numeric) {{
  const tbody = document.querySelector("#trades tbody");
  const rows = Array.from(tbody.rows);
  const dir = tbody.dataset.sortcol == col && tbody.dataset.sortdir == "asc" ? "desc" : "asc";
  rows.sort((a,b) => {{
    let va = a.cells[col].innerText.replace(/[^0-9.\\-]/g,'');
    let vb = b.cells[col].innerText.replace(/[^0-9.\\-]/g,'');
    if (numeric) {{ va = parseFloat(va)||0; vb = parseFloat(vb)||0; return dir==="asc"?va-vb:vb-va; }}
    va = a.cells[col].innerText; vb = b.cells[col].innerText;
    return dir === "asc" ? va.localeCompare(vb) : vb.localeCompare(va);
  }});
  rows.forEach(r => tbody.appendChild(r));
  tbody.dataset.sortcol = col; tbody.dataset.sortdir = dir;
}}
function filterTable() {{
  const q = document.getElementById("q").value.toLowerCase();
  const cat = document.getElementById("cat").value;
  document.querySelectorAll("#trades tbody tr").forEach(r => {{
    const t = r.innerText.toLowerCase();
    const okq = !q || t.includes(q);
    const okc = !cat || r.cells[2].innerText.includes(cat);
    r.style.display = okq && okc ? "" : "none";
  }});
}}
</script>
</body></html>
"""


# ---------------------------------------------------------------------------
def build_report(plans: List[TradePlan], output_path: str) -> str:
    """Write the dashboard to disk and return the path."""
    plans = sorted(plans, key=lambda p: p.score, reverse=True)
    top5 = {p.symbol for p in plans[:5] if p.category != "AVOID"}

    rows_html = "\n".join(_row(p, p.symbol in top5) for p in plans)

    counts = {
        "STRONG_POS":  sum(1 for p in plans if p.category == "STRONG_POS"),
        "BTST":        sum(1 for p in plans if p.category == "BTST"),
        "SWING":       sum(1 for p in plans if p.category == "SWING"),
        "MULTIBAGGER": sum(1 for p in plans if p.category == "MULTIBAGGER"),
        "BEAR_OPT":    sum(1 for p in plans if p.category == "BEAR_OPT"),
    }
    avg_conf = round(sum(p.confidence for p in plans) / max(1, len(plans)))

    summary_line = (
        f"{counts['STRONG_POS']} Strong · {counts['BTST']} BTST · "
        f"{counts['MULTIBAGGER']} Multi · {counts['BEAR_OPT']} Bear"
    )

    html_out = _TEMPLATE.format(
        generated=datetime.now().strftime("%Y-%m-%d %H:%M"),
        counts=summary_line,
        total=len(plans),
        strong=counts["STRONG_POS"],
        btst=counts["BTST"],
        multi=counts["MULTIBAGGER"],
        bear=counts["BEAR_OPT"],
        avg_conf=avg_conf,
        rows=rows_html,
    )

    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(html_out, encoding="utf-8")
    return str(out)
