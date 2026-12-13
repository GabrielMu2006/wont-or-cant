"""Self-contained, printable evaluation report. All input text is escaped at render time."""

from __future__ import annotations

import math
from collections import Counter, defaultdict
from collections.abc import Mapping, Sequence
from html import escape
from pathlib import Path
from typing import Any

from woc.eval.metrics import failure_reason

Row = Mapping[str, Any]
INFERENCE = {
    "D": "Joint D ↓",
    "brier": "Brier ↓",
    "kl": "KL ↓",
    "update_err": "Update error ↓",
    "diag_n": "Q1 cases",
    "B_excess": "B excess",
    "L_shortfall": "L shortfall",
}
CLOSED = {
    "cl_success": "Success ↑",
    "cl_wrong_help": "Wrong help ↓",
    "cl_ask": "Ask",
    "cl_cart": "Offer",
    "cl_cost": "Cost",
    "cl_net_utility": "Net utility ↑",
}
REASONS = {
    "wrong_help": "Wrong box helped",
    "timeout": "Timeout",
    "wrong_pick_after_offer": "Wrong pick after offer",
    "wrong_pick_no_offer": "Wrong pick without offer",
}


def _fmt(value: Any) -> str:
    if isinstance(value, float):
        return f"{value:.4f}" if math.isfinite(value) else "—"
    return escape(str(value)) if value is not None else "—"


def _table(headings: Sequence[str], body: list[list[str]]) -> str:
    """Cells are preformatted HTML. Wrap wide tables for small screens."""
    if not body:
        return "<p>No observations in this run.</p>"
    head = "".join(f'<th scope="col">{escape(label)}</th>' for label in headings)
    rows = "".join(
        f'<tr><th scope="row">{first}</th>' + "".join(f"<td>{c}</td>" for c in cells) + "</tr>"
        for first, *cells in body
    )
    return (
        f'<div class="scroll"><table><thead><tr>{head}</tr></thead>'
        f"<tbody>{rows}</tbody></table></div>"
    )


def _summary(rows: Sequence[Row], fields: dict[str, str]) -> str:
    body = []
    primary = next(iter(fields))
    for row in rows:
        if row.get(primary) in (None, ""):
            continue
        cells = [_fmt(row["policy"])]
        for key in fields:
            value = row.get(key)
            cell = _fmt(int(value)) if key == "diag_n" and value is not None else _fmt(value)
            if key in ("D", "cl_net_utility"):
                cell = f'<span class="value">{cell}</span>'
            cells.append(cell)
        body.append(cells)
    return _table(["Policy", *fields.values()], body)


def _switch(label: str, panels: dict[str, str]) -> str:
    """All panels remain readable without JavaScript and when printed."""
    if not panels:
        return "<p>No matched observations in this run.</p>"
    options = "".join(f"<option>{escape(key)}</option>" for key in panels)
    contents = "".join(
        f'<div class="panel"><h3>{escape(key)}</h3>{body}</div>' for key, body in panels.items()
    )
    return f'<div class="switch"><label>{label} <select>{options}</select></label>{contents}</div>'


def _forest(rows: Sequence[Row]) -> str:
    grouped = defaultdict(list)
    for row in rows:
        grouped[row["metric"]].append(row)
    panels = {}
    for metric, group in grouped.items():
        # One common axis per metric. Include zero even if all paired estimates have one sign.
        endpoints = [
            r[key] for r in group for key in ("diff_left_minus_right", "ci95_low", "ci95_high")
        ]
        lo, hi = min(0.0, *endpoints), max(0.0, *endpoints)

        def x(v: float, start=lo, span=hi - lo) -> float:
            return 5 + 90 * (v - start) / span if span else 50

        body = []
        for row in group:
            diff = row["diff_left_minus_right"]
            low, high = row["ci95_low"], row["ci95_high"]
            plot = (
                f'<div class="forest" aria-hidden="true"><i style="left:{x(0):.3f}%"></i>'
                f'<b style="left:{x(low):.3f}%;width:{x(high) - x(low):.3f}%"></b>'
                f'<span style="left:{x(diff):.3f}%"></span></div>'
            )
            body.append(
                [
                    _fmt(row["comparison"]),
                    _fmt(row["n_families"]),
                    plot,
                    f"{diff:+.5f}",
                    f"[{low:+.5f}, {high:+.5f}]",
                    "Yes" if row["crosses_zero"] else "No",
                ]
            )
        name = INFERENCE.get(metric) or CLOSED.get(metric, metric)
        panels[name] = _table(
            ["Left − right", "Families", "Estimate & interval", "Δ", "95% CI", "Includes 0"], body
        )
    return _switch("Metric", panels)


def _beliefs(rows: Sequence[Row]) -> str:
    grouped = defaultdict(list)
    for row in rows:
        grouped[row["true_state"]].append(row)
    panels = {}
    for state, group in grouped.items():
        body = []
        for row in group:
            values = [row["policy"]]
            for step in (2, 3):
                p, q = row[f"p{step}_pref_A"], row[f"q{step}_pref_A"]
                values.append(
                    f'<div class="belief" aria-hidden="true"><b style="width:{100 * p:.3f}%"></b>'
                    f'<i style="left:{100 * q:.3f}%"></i></div> {p:.3f} / {q:.3f}'
                )
            delta = row["p3_pref_A"] - row["p2_pref_A"]
            target = row["q3_pref_A"] - row["q2_pref_A"]
            body.append(
                [
                    _fmt(values[0]),
                    *values[1:],
                    f"{delta:+.3f} / {target:+.3f}",
                    _fmt(row["update_err"]),
                ]
            )
        panels[state] = _table(["Policy", "Step 2", "Step 3", "Change", "Update error ↓"], body)
    return _switch("True state", panels)


def _demo(updates: Sequence[Row], focus: str) -> str:
    # Illustrations only. Report totals above use every family and state.
    cases = {}
    counts = Counter()
    for row in sorted(updates, key=lambda u: -u["update_err"]):
        state = row["true_state"]
        if counts[state] >= 3:
            continue
        counts[state] += 1
        label = f"Family {row['family_id']} · Case {len(cases) + 1}"

        def step(n: int, row=row) -> str:
            return (
                f"<h4>Step {n} · P(prefer A) &nbsp; {_fmt(row[f'p{n}_pref_A'])} "
                f" / {_fmt(row[f'q{n}_pref_A'])}</h4><pre>{escape(row[f'step{n}_text'])}</pre>"
            )

        cases[label] = (
            f"{step(2)}<details><summary>Reveal Step 3 after delivery</summary>{step(3)}"
            f"<p>Joint update error &nbsp; {_fmt(row['update_err'])}</p></details>"
            f"<details><summary>Reveal hidden state</summary><strong>{_fmt(state)}</strong></details>"
        )
    return (
        f"<p>{escape(focus)} versus reference. Up to three largest update errors per state.</p>"
        + _switch("Example", cases)
    )


def _decision(ep: Row) -> str:
    # Track 4 records the post-answer action in final_decision, for either round.
    actions = ep["final_decision"].split("->")
    if ep["asked"]:
        actions.insert(0 if ep["first_action"] == "ask" else 1, "ask")
    return escape(" → ".join(actions))


def _outcomes(episodes: Sequence[Row], focus: str) -> str:
    if not episodes:
        return "<p>No closed-loop episodes supplied.</p>"
    direct = {(e["family_id"], e["true_state"]): e for e in episodes if e["policy"] == "direct"}
    failures, differences = [], []
    wins = losses = 0
    for ep in episodes:
        key = ep["family_id"], ep["true_state"]
        reason = failure_reason(ep)
        if reason:
            failures.append(
                [
                    _fmt(ep["policy"]),
                    *map(_fmt, key),
                    REASONS[reason],
                    _decision(ep),
                    _fmt(ep["picked_box"]),
                    _fmt(ep["cost"]),
                    _fmt(ep["net_utility"]),
                ]
            )
        base = direct.get(key)
        if ep["policy"] == focus and base:
            gain = ep["net_utility"] - base["net_utility"]
            if abs(gain) > 1e-6:
                wins += gain > 0
                losses += gain < 0
                differences.append(
                    [
                        *map(_fmt, key),
                        _decision(base),
                        _decision(ep),
                        _fmt(base["net_utility"]),
                        _fmt(ep["net_utility"]),
                        f"{gain:+.4f}",
                    ]
                )

    policies = sorted({row[0] for row in failures})
    options = "".join(f"<option>{p}</option>" for p in policies)
    heading = f"{len(failures):,} failures in {len(episodes):,} episodes"
    fail_table = _table(
        ["Policy", "Family", "State", "Outcome", "Decision", "Picked", "Cost", "Net"],
        sorted(failures, key=lambda r: (int(r[1]), r[2], r[0])),
    )
    failure_view = (
        (
            f'<label>Policy <select id="policy"><option>All policies</option>{options}'
            f'</select></label><div id="failures">{fail_table}</div>'
        )
        if failures
        else ""
    )
    comparison = ""
    if direct and focus != "direct" and any(e["policy"] == focus for e in episodes):
        table = _table(
            [
                "Family",
                "State",
                "Direct decision",
                f"{focus} decision",
                "Direct net",
                f"{focus} net",
                "Δ net",
            ],
            sorted(differences, key=lambda r: float(r[-1])),
        )
        comparison = (
            f"<details><summary>{escape(focus)} versus direct by net utility · "
            f"{wins} higher, {losses} lower, {len(direct) - wins - losses} tied</summary>"
            f"<p>All non-tied episodes, sorted by the difference in net utility.</p>{table}</details>"
        )
    return (
        f"<h3>{heading}</h3><p>Outcome labels describe observed actions and pickups. "
        f"Each policy sees the same family and hidden state.</p>{failure_view}{comparison}"
    )


def build_offline_html_report(
    *,
    summary_rows: Sequence[Row],
    paired_rows: Sequence[Row],
    updates_rows: Sequence[Row],
    episodes_rows: Sequence[Row],
    out_html: Path,
    title: str = "Won't or Can't?",
    state_rows: Sequence[Row] = (),
    focus_policy: str | None = None,
    split: str = "",
    backend: str | None = None,
    resamples: int | None = None,
    seed: int | None = None,
) -> Path:
    """Write one offline document, including inference-only and closed-loop-only runs."""
    policies = [r["policy"] for r in summary_rows if "D" in r]
    focus = focus_policy or next((p for p in ("IS", "multi", *policies) if p in policies), "")
    meta = [split.upper(), (backend or "Unspecified backend").upper()]
    if summary_rows:
        meta.extend(
            [f"{int(summary_rows[0]['n_families'])} families", f"{len(summary_rows)} policies"]
        )
    if backend == "mock":
        meta.append("Simulated predictions")
    sections = []

    def section(anchor: str, label: str, heading: str, body: str) -> None:
        sections.append(
            (anchor, label, f'<section id="{anchor}"><h2>{heading}</h2>{body}</section>')
        )

    if policies:
        section(
            "inference",
            "Inference",
            "Goal and capability inference",
            "<p>Each family has equal weight. Lower values indicate smaller errors for D, Brier, KL and update error.</p>"
            + _summary(summary_rows, INFERENCE)
            + '<p class="note">B excess and L shortfall compare beliefs with the reference for '
            "low-strength agents who prefer A, start nearer B and have no cart at step 2. "
            "Positive values indicate excess belief in B or insufficient belief in low strength.</p>",
        )
    if episodes_rows:
        section(
            "assistance",
            "Assistance",
            "Closed-loop assistance",
            "<p>Rates are fractions of episodes. Net utility equals success minus total cost.</p>"
            + _summary(summary_rows, CLOSED),
        )
    if paired_rows:
        method = "Paired bootstrap over families"
        if resamples:
            method += f" · {resamples:,} resamples · seed {seed}"
        section(
            "intervals",
            "Intervals",
            "Paired differences",
            f"<p>{method}. Points show left minus right. Lines show 95% percentile intervals. "
            "The vertical mark denotes zero.</p>" + _forest(paired_rows),
        )
    if state_rows or updates_rows:
        body = ""
        if state_rows:
            body = (
                "<p>Mean probability of preferring A before and after cart delivery. "
                "Bars show model probabilities from 0 to 1. Ticks show the reference. "
                "Each pair reads model / reference. Update error uses all four joint states.</p>"
                + _beliefs(state_rows)
            )
        section(
            "cart",
            "Cart intervention",
            "Interactive Delayed-Cart Analysis",
            body + _demo(updates_rows, focus),
        )
    if episodes_rows:
        section("outcomes", "Failures", "Episode review", _outcomes(episodes_rows, focus))

    nav = "".join(f'<a href="#{key}">{label}</a>' for key, label, _ in sections)
    page = f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<link rel="icon" href="data:,">
<title>{escape(title)} · Evaluation report</title>
<style>{STYLE}</style></head><body>
<header><h1>{escape(title)}</h1><p>{" &nbsp; / &nbsp; ".join(escape(m) for m in meta if m)}</p></header>
<nav>{nav}</nav>
<main>{"".join(content for _, _, content in sections)}</main>
<script>{SCRIPT}</script></body></html>
"""
    out_html.parent.mkdir(parents=True, exist_ok=True)
    out_html.write_text(page, encoding="utf-8")
    return out_html


SCRIPT = """
for (const group of document.querySelectorAll('.switch')) {
  const select = group.querySelector('select');
  const panels = group.querySelectorAll('.panel');
  function update() {
    panels.forEach((p, i) => {
      p.hidden = i !== select.selectedIndex;
      p.querySelectorAll('details').forEach(d => d.open = false);
    });
  }
  select.addEventListener('change', update);
  update();
}
const policy = document.querySelector('#policy');
if (policy) {
  policy.addEventListener('change', () => {
    for (const row of document.querySelectorAll('#failures tbody tr')) {
      row.hidden = policy.selectedIndex !== 0 && row.cells[0].textContent !== policy.value;
    }
  });
}
document.documentElement.classList.add('js');
"""


STYLE = """
:root {color-scheme:light; --ink:#192b40; --muted:#4d6075; --accent:#1554a6;
       --line:#d9e0e9; --wash:#edf4fc; --paper:#fff; --bar:#5185c6}
* {box-sizing:border-box}
body {max-width:1120px; margin:auto; padding:36px 32px 70px; color:var(--ink);
      background:var(--paper); font:15px/1.55 system-ui,sans-serif}
h1,h2 {font-family:Georgia,serif; margin:0; letter-spacing:-.025em; line-height:1.15}
h1 {font-size:clamp(36px,5vw,54px)}
h2 {font-size:clamp(25px,3vw,32px)}
h3,h4 {margin:14px 0 8px}
p {margin:8px 0 18px; max-width:86ch; color:var(--muted)}
header {border-top:4px solid var(--ink); padding-top:22px}
header p {color:var(--accent); font-size:14px; font-weight:600; max-width:none}
nav {display:flex; flex-wrap:wrap; gap:6px 24px; padding:10px 0; border-block:1px solid var(--line)}
a,summary {color:var(--accent); font-weight:600; text-decoration:none}
a:hover,summary:hover {text-decoration:underline}
section {padding-top:38px; min-width:0}
.note {margin:12px 0 0; max-width:none; font-size:13px}
.scroll {overflow:auto; max-width:100%}
table {width:100%; border-collapse:collapse; white-space:nowrap; font-size:14px;
       font-variant-numeric:tabular-nums; text-align:right; border-block:1.5px solid var(--ink)}
td,th {padding:7px 11px}
th:first-child {text-align:left; padding-left:6px; position:sticky; left:0;
                z-index:1; background:var(--paper)}
thead {border-bottom:1px solid var(--muted)}
thead th {font-size:13px; color:var(--muted)}
tbody tr+tr {border-top:1px solid var(--line)}
tbody tr:hover,tbody tr:hover th {background:var(--wash)}
.value {color:var(--accent); font-weight:650}
.forest,.belief {display:inline-block; width:clamp(106px,17vw,240px); position:relative;
                 vertical-align:middle; height:2px; background:var(--line)}
.forest i,.belief i {position:absolute; height:24px; width:1px; top:-11px; background:var(--muted)}
.forest b,.forest span {position:absolute; height:3px; top:-.5px; background:var(--accent)}
.forest span {height:9px; width:9px; border-radius:50%; top:-3.5px; margin-left:-4.5px}
.belief {width:clamp(80px,11vw,155px); height:9px; margin-right:6px}
.belief b {display:block; height:100%; background:var(--bar)}
.belief i {height:17px; width:2px; top:-4px; background:var(--ink)}
label {display:none; font-weight:600; font-size:14px; margin:4px 0 14px}
.js label {display:inline-block}
.js .panel h3 {display:none}
select {color:var(--ink); background:var(--paper); padding:7px 10px; margin-left:6px;
        border:1px solid var(--muted); border-radius:5px; font:inherit}
select,summary {cursor:pointer}
:focus-visible {outline:3px solid var(--accent); outline-offset:3px}
pre {padding:16px; margin:12px 0; font:13px/1.6 ui-monospace,monospace; background:var(--wash);
     white-space:pre-wrap; overflow-wrap:anywhere; border-left:3px solid var(--bar)}
summary {padding:9px 0}
details {margin-top:6px}
#failures .scroll {max-height:60vh}
#failures thead th {position:sticky; top:0; background:var(--paper); z-index:2}
@media (max-width:700px) {
  body {padding:18px 16px 50px; font-size:14px}
  nav {gap:5px 16px}
  section {padding-top:28px}
  td,th {padding:7px}
  table {font-size:13px}
}
@media screen and (prefers-color-scheme:dark) {
  :root {--paper:#101a28; --ink:#eff5ff; --muted:#b2c0d0; --line:#37485c;
         --wash:#1e3148; --accent:#91c4ff; --bar:#74a4dd}
}
@media print {
  body {padding:0; font-size:10pt}
  .js label,nav {display:none}
  .js .panel h3,.panel[hidden] {display:block}
  tr[hidden] {display:table-row}
  table,thead th {font-size:8pt}
  td,th {padding:3px}
  h2,h3,h4,p {break-after:avoid}
  tr,.panel {break-inside:avoid}
  .scroll,#failures .scroll {max-height:none; overflow:visible}
  .forest,.belief {width:85px; print-color-adjust:exact}
}
"""


# Optional paper export. Keep matplotlib out of the CLI's default, CPU-only scoring path.
_TEX_SPECIAL = str.maketrans(
    {ch: "\\" + ch for ch in "#$%&_{}"}
    | {"\\": r"\textbackslash{}", "~": r"\textasciitilde{}", "^": r"\textasciicircum{}"}
)


def _tex(value: Any) -> str:
    return " ".join(str(value).split()).translate(_TEX_SPECIAL)


def _latex_tables(rows: Sequence[Row], paired: Sequence[Row], context: str) -> str:
    """A drop-in LaTeX fragment using only booktabs and the surrounding document width."""
    specs = (
        (
            INFERENCE,
            r"Joint inference",
            r"Policy & $D$ & Brier & KL & Update & $n$ & $B_{ex}$ & $L_{sf}$",
            (
                r"Lower is better for the first four scores. $n$ counts step-2 no-cart AL cases "
                r"closer to B. $B_{ex}$ and $L_{sf}$ are signed excess preference for B and "
                r"shortfall in low-strength belief relative to the reference."
            ),
        ),
        (
            CLOSED,
            "Closed-loop assistance",
            "Policy & Success & Wrong help & Ask & Offer & Cost & Net",
            (
                "The first four columns after policy are rates. Net utility equals success minus "
                "total cost. Higher net utility is better."
            ),
        ),
    )
    lines = [r"% Requires \usepackage{booktabs}"]
    for fields, title, header, note in specs:
        subset = [row for row in rows if next(iter(fields)) in row]
        if not subset:
            continue
        lines.extend(
            [
                r"\begin{table}[!htbp]\centering\small",
                r"\caption{" + title + ". " + _tex(context) + ".}",
                r"\setlength{\tabcolsep}{2pt}\renewcommand{\arraystretch}{1.14}",
                r"\begin{tabular*}{\linewidth}{@{\extracolsep{\fill}}l"
                + "r" * len(fields)
                + "@{}}",
                r"\toprule",
                header + r" \\",
                r"\midrule",
            ]
        )
        for row in subset:
            cells = [_tex(row["policy"])]
            for key in fields:
                v = row[key]
                if not math.isfinite(v):
                    cells.append("---")
                else:
                    cells.append(str(int(v)) if key == "diag_n" else f"{v:.4f}")
            lines.append(" & ".join(cells) + r" \\")
        lines.extend(
            [
                r"\bottomrule",
                r"\end{tabular*}\par\smallskip",
                r"\parbox{\linewidth}{\footnotesize " + note + "}",
                r"\end{table}",
                "",
            ]
        )
    intervals = defaultdict(dict)
    for pair in paired:
        if pair["metric"] in ("D", "cl_net_utility"):
            diff, low, high = (pair[k] for k in ("diff_left_minus_right", "ci95_low", "ci95_high"))
            intervals[pair["comparison"]][pair["metric"]] = (
                rf"$ {diff:+z.5f}\;[{low:+z.5f}, {high:+z.5f}]$"
            )
    if intervals:
        labels = {"D": r"$\Delta D$", "cl_net_utility": r"$\Delta$ net utility"}
        keys = [k for k in labels if any(k in row for row in intervals.values())]
        lines.extend(
            [
                r"\begin{table}[!htbp]\centering\footnotesize",
                r"\caption{Paired differences with 95\% intervals. " + _tex(context) + ".}",
                r"\begin{tabular*}{\linewidth}{@{\extracolsep{\fill}}l" + "r" * len(keys) + "@{}}",
                r"\toprule",
                "Left minus right & " + " & ".join(labels[k] for k in keys) + r" \\",
                r"\midrule",
            ]
        )
        for name, row in intervals.items():
            cells = [_tex(name), *(row.get(k, "---") for k in keys)]
            lines.append(" & ".join(cells) + r" \\")
        lines.extend([r"\bottomrule", r"\end{tabular*}", r"\end{table}", ""])
    return "\n".join(lines)


def _effect_plot(fig: Any, pairs: Sequence[Row]) -> None:
    """Each axis is a single metric. Show zero explicitly, even for one-sided intervals."""
    metrics = {
        "D": "Joint error D  (lower is better)",
        "cl_net_utility": "Net utility  (higher is better)",
    }
    metrics = {k: label for k, label in metrics.items() if any(r["metric"] == k for r in pairs)}
    for ax, (key, title) in zip(
        fig.subplots(1, len(metrics), squeeze=False)[0], metrics.items(), strict=True
    ):
        group = [r for r in pairs if r["metric"] == key]
        y = range(len(group))
        ax.axvline(0, color="#8796a7", lw=0.9, ls="--")
        ax.hlines(
            y,
            [r["ci95_low"] for r in group],
            [r["ci95_high"] for r in group],
            color="#1554a6",
            lw=1.6,
        )
        ax.scatter([r["diff_left_minus_right"] for r in group], y, s=16, color="#123454", zorder=3)
        ax.set_yticks(y, [r["comparison"] for r in group])
        ax.invert_yaxis()
        ax.set_title(title, loc="left")
        ax.locator_params(axis="x", nbins=4)
        ax.grid(axis="y", color="#e4e9ef", lw=0.6)
        ax.set_axisbelow(True)


def _belief_plot(fig: Any, state_rows: Sequence[Row]) -> None:
    """Compare early and late preference beliefs with the exact reference in each state."""
    states = list(dict.fromkeys(r["true_state"] for r in state_rows))
    policies = list(dict.fromkeys(r["policy"] for r in state_rows))
    y = range(len(policies) + 1)
    axes = fig.subplots(1, len(states), squeeze=False, sharey=True)[0]
    for ax, state in zip(axes, states, strict=True):
        group = [r for r in state_rows if r["true_state"] == state]
        before = [group[0]["q2_pref_A"], *(r["p2_pref_A"] for r in group)]
        after = [group[0]["q3_pref_A"], *(r["p3_pref_A"] for r in group)]
        ax.hlines(y, before, after, color="#94a4b4", lw=1)
        ax.scatter(
            before, y, s=26, facecolors="white", edgecolors="#1554a6", label="Step 2", zorder=3
        )
        ax.scatter(after, y, s=13, color="#ad441d", marker="D", label="Step 3", zorder=4)
        ax.set_title(state)
        ax.set_xticks([0, 0.5, 1], ["0", "0.5", "1"])
        ax.set_xlim(-0.07, 1.07)
        ax.grid(axis="x", color="#e4e9ef", lw=0.6)
        ax.axhline(0.5, color="#c4ceda", lw=0.6)
    axes[0].set_yticks(y, ["Reference", *policies])
    axes[0].invert_yaxis()
    fig.legend(
        *axes[0].get_legend_handles_labels(), loc="outside lower center", ncols=2, frameon=False
    )


def export_paper(
    folder: Path, summary: Sequence[Row], paired: Sequence[Row], states: Sequence[Row], record: Row
) -> None:
    """Write portable TeX and vector PDFs, with no TeX dependency on the scoring host."""
    try:
        from matplotlib import rc_context
        from matplotlib.figure import Figure
    except ImportError as exc:
        raise RuntimeError("Install matplotlib (the project's cpu extra) for --paper.") from exc

    folder.mkdir(parents=True, exist_ok=True)
    info = record["extra"]
    backend = (info.get("backend") or "unverified backend").upper()
    split = info["split"].replace("_", " ").upper()
    families = int(summary[0]["n_families"])
    count = "1 family" if families == 1 else f"{families} families"
    context = f"{split} / {backend} / {count}"
    commit, version = record["git_commit"], record["data_version"]
    if backend != "HF" or not commit or not version or "unknown" in (commit, version):
        context = "PREVIEW / " + context
    (folder / "tables.tex").write_text(_latex_tables(summary, paired, context), encoding="utf-8")

    charts = []
    if states:
        charts.append(
            (
                "beliefs",
                states,
                _belief_plot,
                2.65,
                (
                    "Mean probability of preferring A before and after cart delivery. "
                    "A and B denote the preferred box. L and H denote low and high strength."
                ),
            )
        )
    if paired:
        charts.append(
            (
                "effects",
                paired,
                _effect_plot,
                3.3,
                (
                    "Left minus right, paired by family. Points show mean differences. "
                    f"Lines show 95\\% percentile intervals from {info['resamples']:,} "
                    f"bootstrap draws (seed {record['seed']})."
                ),
            )
        )

    source = [
        r"\documentclass[10pt]{article}",
        r"\usepackage[margin=1in]{geometry}",
        r"\usepackage{graphicx,booktabs}",
        r"\setlength{\floatsep}{10pt}",
        r"\begin{document}",
        r"\noindent{\LARGE\bfseries Won't or Can't?}\par\medskip",
        r"\noindent " + _tex(context) + r"\par",
        r"\noindent{\small Data version "
        + _tex(version)
        + r"\quad Scoring revision \texttt{"
        + _tex(commit)
        + "}}",
        r"\input{tables.tex}",
    ]
    style = {
        "font.size": 8.5,
        "axes.titlesize": 9,
        "pdf.fonttype": 42,
        "axes.spines.top": False,
        "axes.spines.left": False,
        "axes.spines.right": False,
        "axes.unicode_minus": True,
        "axes.edgecolor": "#94a4b4",
        "ytick.major.size": 0,
        "text.usetex": False,
    }
    with rc_context(style):
        for name, data, draw, height, caption in charts:
            fig = Figure(figsize=(6.5, height), layout="constrained")
            heading = (
                "P(prefer A) by state" if name == "beliefs" else "Paired differences and 95% CI"
            )
            fig.suptitle(
                f"{heading}    /    {context}", x=0.01, ha="left", fontsize=8, color="#455867"
            )
            draw(fig, data)
            fig.savefig(folder / f"{name}.pdf", metadata={"CreationDate": None})
            source += [
                r"\begin{figure}[!htbp]\centering",
                r"\includegraphics[width=\linewidth]{" + name + ".pdf}",
                r"\caption{" + caption + "}",
                r"\end{figure}",
            ]
    source.append(r"\end{document}")
    (folder / "paper.tex").write_text("\n".join(source) + "\n", encoding="utf-8")
