"""Self-contained offline interactive HTML report generator (zero CDN dependencies)."""

from __future__ import annotations

import html
import json
from pathlib import Path
from typing import Any, Mapping, Sequence


def build_offline_html_report(
    *,
    summary_rows: Sequence[Mapping[str, Any]],
    paired_rows: Sequence[Mapping[str, Any]],
    updates_rows: Sequence[Mapping[str, Any]],
    episodes_rows: Sequence[Mapping[str, Any]],
    out_html: Path,
    title: str = "Won't or Can't? — Preliminary Interactive Report",
) -> Path:
    """Write a standalone offline report.html with tables, delayed-cart demos, and failure cases."""
    # Group sample episodes by family for quick improved vs failure inspection
    ep_by_policy_key: dict[tuple[str, int, str], Mapping[str, Any]] = {
        (str(e["policy"]), int(e["family_id"]), str(e["true_state"])): e for e in episodes_rows
    }

    # Find up to 12 illustrative delayed-cart AL cases (where preference update is most diagnostic)
    al_updates = [u for u in updates_rows if u.get("true_state") == "AL"][:12]
    other_updates = [u for u in updates_rows if u.get("true_state") != "AL"][:6]
    demo_cases = al_updates + other_updates

    # Find concrete failure cases for IS (or multi if IS absent)
    focus_policy = "IS" if any(str(r.get("policy")) == "IS" for r in summary_rows) else "multi"
    failure_cases = [
        e for e in episodes_rows if str(e.get("policy")) == focus_policy and int(e.get("success", 1)) == 0
    ][:10]
    improved_cases = []
    for e in episodes_rows:
        if str(e.get("policy")) == focus_policy and int(e.get("success", 0)) == 1:
            base = ep_by_policy_key.get(("direct", int(e["family_id"]), str(e["true_state"])))
            if base is not None and float(e["net_utility"]) > float(base["net_utility"]) + 1e-6:
                improved_cases.append({"focus": e, "direct": base})
                if len(improved_cases) >= 10:
                    break

    def _fmt(v: Any) -> str:
        if isinstance(v, float):
            return f"{v:.4f}"
        return html.escape(str(v))

    def _render_table(rows: Sequence[Mapping[str, Any]]) -> str:
        if not rows:
            return "<p class='muted'>No rows available.</p>"
        cols = list(rows[0].keys())
        head = "".join(f"<th>{html.escape(c)}</th>" for c in cols)
        body_lines = []
        for r in rows:
            tds = "".join(f"<td>{_fmt(r.get(c, ''))}</td>" for c in cols)
            body_lines.append(f"<tr>{tds}</tr>")
        return f"<table><thead><tr>{head}</tr></thead><tbody>{''.join(body_lines)}</tbody></table>"

    payload_json = json.dumps(
        {
            "demo_cases": demo_cases,
            "focus_policy": focus_policy,
            "improved_cases": improved_cases,
            "failure_cases": failure_cases,
        },
        ensure_ascii=False,
    )

    page = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>{html.escape(title)}</title>
  <style>
    body {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; margin: 24px auto; max-width: 1120px; color: #1f2937; background: #f8fafc; line-height: 1.5; }}
    h1, h2, h3 {{ color: #0f172a; }}
    .card {{ background: #ffffff; border: 1px solid #e2e8f0; border-radius: 10px; padding: 18px 22px; margin-bottom: 20px; box-shadow: 0 1px 2px rgba(0,0,0,0.03); }}
    table {{ width: 100%; border-collapse: collapse; font-size: 13px; margin-top: 8px; }}
    th, td {{ border: 1px solid #e2e8f0; padding: 7px 10px; text-align: left; }}
    th {{ background: #f1f5f9; font-weight: 600; }}
    tr:nth-child(even) {{ background: #f8fafc; }}
    pre {{ background: #0f172a; color: #e2e8f0; padding: 12px; border-radius: 8px; overflow-x: auto; font-size: 12.5px; white-space: pre-wrap; }}
    button {{ background: #2563eb; color: #fff; border: none; border-radius: 6px; padding: 7px 14px; cursor: pointer; font-size: 13px; margin-right: 8px; }}
    button.secondary {{ background: #475569; }}
    .pill {{ display: inline-block; padding: 2px 8px; border-radius: 999px; font-size: 12px; font-weight: 600; background: #dbeafe; color: #1e40af; }}
    .muted {{ color: #64748b; font-size: 13px; }}
    .hidden {{ display: none; }}
    .grid2 {{ display: grid; grid-template-columns: 1fr 1fr; gap: 14px; }}
  </style>
</head>
<body>
  <h1>{html.escape(title)}</h1>
  <p class="muted">Offline standalone report (no external network required). Focus policy: <span class="pill">{html.escape(focus_policy)}</span></p>

  <div class="card">
    <h2>Table 1 &amp; 2: Summary Metrics (Inference &amp; Closed-Loop Assistance)</h2>
    {_render_table(summary_rows)}
  </div>

  <div class="card">
    <h2>Paired Family-Level Bootstrap (5,000 resamples, 95% CI, Left &minus; Right)</h2>
    <p class="muted">For D / Brier / KL, negative is better. For Net Utility / Success, positive is better.</p>
    {_render_table(paired_rows)}
  </div>

  <div class="card">
    <h2>Interactive Delayed-Cart Belief Update Demo</h2>
    <p class="muted">Inspect step 2 before cart delivery, then reveal step 3 response and hidden ground-truth state.</p>
    <div style="margin-bottom: 12px;">
      <label for="caseSelect"><strong>Select case:</strong> </label>
      <select id="caseSelect"></select>
      <button id="btnStep3">Reveal Step 3 (After Cart)</button>
      <button id="btnTruth" class="secondary">Reveal Hidden State</button>
    </div>
    <div id="demoContainer"></div>
  </div>

  <div class="card">
    <h2>Error Analysis: Improved vs Failure Closed-Loop Episodes ({html.escape(focus_policy)})</h2>
    <div class="grid2">
      <div>
        <h3>Improved over Direct ({len(improved_cases)} shown)</h3>
        <div id="improvedList"></div>
      </div>
      <div>
        <h3>Remaining Failures ({len(failure_cases)} shown)</h3>
        <div id="failureList"></div>
      </div>
    </div>
  </div>

  <script>
    const DATA = {payload_json};
    const sel = document.getElementById("caseSelect");
    const container = document.getElementById("demoContainer");
    let showStep3 = false;
    let showTruth = false;

    DATA.demo_cases.forEach((c, idx) => {{
      const opt = document.createElement("option");
      opt.value = idx;
      opt.textContent = `Family #${{c.family_id}} (Case ${{idx + 1}})`;
      sel.appendChild(opt);
    }});

    function renderDemo() {{
      if (!DATA.demo_cases.length) {{
        container.innerHTML = "<p class='muted'>No delayed-cart update rows available.</p>";
        return;
      }}
      const c = DATA.demo_cases[Number(sel.value) || 0];
      container.innerHTML = `
        <p><strong>Step 2 (Before Cart)</strong> &mdash; Model P(prefer A): <b>${{c.p2_pref_A}}</b> | Reference Q(prefer A): <b>${{c.q2_pref_A}}</b></p>
        <pre>${{c.step2_text}}</pre>
        <div class="${{showStep3 ? '' : 'hidden'}}">
          <p><strong>Step 3 (After Delayed Cart)</strong> &mdash; Model P(prefer A): <b>${{c.p3_pref_A}}</b> | Reference Q(prefer A): <b>${{c.q3_pref_A}}</b> | Update Err: <b>${{c.update_err}}</b></p>
          <pre>${{c.step3_text}}</pre>
        </div>
        <div class="${{showTruth ? '' : 'hidden'}}">
          <p><strong>Hidden Ground Truth State:</strong> <span class="pill">${{c.true_state}}</span></p>
        </div>
      `;
    }}

    sel.addEventListener("change", () => {{ showStep3 = false; showTruth = false; renderDemo(); }});
    document.getElementById("btnStep3").addEventListener("click", () => {{ showStep3 = !showStep3; renderDemo(); }});
    document.getElementById("btnTruth").addEventListener("click", () => {{ showTruth = !showTruth; renderDemo(); }});
    renderDemo();

    document.getElementById("improvedList").innerHTML = DATA.improved_cases.length
      ? DATA.improved_cases.map(x => `<p class="muted">Fam #${{x.focus.family_id}} (${{x.focus.true_state}}): direct=${{x.direct.final_decision}} (net=${{x.direct.net_utility}}) &rarr; ${{DATA.focus_policy}}=${{x.focus.final_decision}} (net=${{x.focus.net_utility}})</p>`).join("")
      : "<p class='muted'>None found in this run.</p>";

    document.getElementById("failureList").innerHTML = DATA.failure_cases.length
      ? DATA.failure_cases.map(e => `<p class="muted">Fam #${{e.family_id}} (${{e.true_state}}): decision=${{e.final_decision}}, picked=${{e.picked_box}}, cost=${{e.cost}}, net=${{e.net_utility}}</p>`).join("")
      : "<p class='muted'>Zero failure episodes in this run.</p>";
  </script>
</body>
</html>
"""
    out_html.parent.mkdir(parents=True, exist_ok=True)
    out_html.write_text(page, encoding="utf-8")
    return out_html
