"""
evals.py — quality/reliability checks over a completed run.

Two tiers:
  REQUIRED (structural + routing + gating + memory): must pass on any run
    (offline or live). run_pipeline exits non-zero if any required check fails.
  GOLDEN (content): assert specific correct reasoning on known cases
    (e.g. the vague renewal summary O002 must fail QS001/QS004; the A008 brief
    must carry the SSO follow-up forward). Enforced on live runs with --strict.

Usage:
  python evals.py --run-id run_01            # required checks
  python evals.py --run-id run_01 --strict   # + golden content checks (live)
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
OUTPUTS_DIR = BASE_DIR / "outputs"


def _load(run_dir: Path, name: str):
    return json.loads((run_dir / name).read_text(encoding="utf-8"))


def _num(v, default=0.0):
    try:
        return float(v)
    except (TypeError, ValueError):
        return default


def evaluate(run_id: str, strict: bool = False) -> list[dict]:
    run_dir = OUTPUTS_DIR / run_id
    checks: list[dict] = []

    def check(name, passed, detail="", required=True):
        checks.append({"name": name, "passed": bool(passed),
                       "detail": detail, "required": required})

    try:
        monitor = _load(run_dir, "stage1_monitor.json")
        priorities = _load(run_dir, "stage2_prioritize.json")
        inbound = _load(run_dir, "stage3_inbound.json")
        concierge = _load(run_dir, "stage4_concierge.json")
        quality = _load(run_dir, "stage5_quality.json")
        intervention = _load(run_dir, "stage6_intervention.json")
        approvals = _load(run_dir, "approvals.json")
        crm_log = _load(run_dir, "crm_access_log.json")
    except FileNotFoundError as e:
        check("all stage outputs present", False, str(e))
        return checks

    # R1 schema: stage 1
    ok = all(m.get("account_id") and m.get("risk_level") in ("low", "medium", "high")
             and 0 <= _num(m.get("confidence")) <= 1 for m in monitor)
    check("R1 stage1 schema valid", ok, f"{len(monitor)} assessments")

    # R2 prioritization produced a ranking
    check("R2 prioritization ranked accounts", len(priorities.get("ranked", [])) > 0,
          f"{len(priorities.get('ranked', []))} ranked")

    # R3 routing sanity: High severity never 'immediate'; valid routes
    bad_route = [r for r in inbound if r.get("route") not in ("immediate", "scheduled", "escalate")]
    high_immediate = [r for r in inbound
                      if str(r.get("severity", "")).lower() == "high" and r.get("route") == "immediate"]
    check("R3 routing sanity (no High->immediate, valid routes)",
          not bad_route and not high_immediate,
          f"bad_route={len(bad_route)}, high_immediate={len(high_immediate)}")

    # R4 gating: every escalate / High item needs human review
    ungated = [r for r in inbound
               if (r.get("route") == "escalate" or str(r.get("severity", "")).lower() == "high")
               and not r.get("needs_human_review")]
    check("R4 escalations gated to human", not ungated, f"{len(ungated)} ungated")

    # R5 concierge continuity: every brief has carried-forward follow-ups + memory consulted
    searched = {c.get("account_id") for c in crm_log if c.get("op") == "search_history"}
    missing_follow = [c["checkin_id"] for c in concierge
                      if not c.get("meeting_brief", {}).get("follow_ups_carried_forward")]
    unsearched = [c["checkin_id"] for c in concierge if c.get("account_id") not in searched]
    check("R5 concierge pulls memory + carries follow-ups",
          not missing_follow and not unsearched,
          f"missing_follow={missing_follow}, no_memory={unsearched}")

    # R6 quality review scored every output on its standards; failures gated
    q_ok = all(q.get("standards") for q in quality)
    q_failed_ungated = [q["output_id"] for q in quality
                        if not q.get("overall_pass", True) and not q.get("needs_human_review")]
    check("R6 quality review scored + failures gated", q_ok and not q_failed_ungated,
          f"scored={len(quality)}, failed_ungated={q_failed_ungated}")

    # R7 intervention completeness
    iv_ok = bool(intervention.get("success_metric") and intervention.get("measurement_plan")
                 and intervention.get("accounts"))
    check("R7 intervention has metric+measurement+accounts", iv_ok,
          intervention.get("segment", "none"))

    # R8 HITL queue populated + writes to CRM occurred
    wrote = [c for c in crm_log if c.get("op") == "write_resolution"]
    check("R8 HITL queue populated", len(approvals) > 0, f"{len(approvals)} items")
    check("R8b CRM write-back occurred", len(wrote) > 0, f"{len(wrote)} resolutions written")

    # ---- GOLDEN content checks (enforced when strict/live) ----
    o002 = next((q for q in quality if q.get("output_id") == "O002"), None)
    if o002:
        failed_std = {s["id"] for s in o002.get("standards", []) if not s.get("pass")}
        g1 = ("QS001" in failed_std or "QS004" in failed_std) and not o002.get("overall_pass", True)
        check("G1 vague renewal summary O002 fails quality", g1,
              f"failed={sorted(failed_std)}", required=strict)

    a008 = next((c for c in concierge if c.get("account_id") == "A008"), None)
    if a008:
        text = json.dumps(a008.get("meeting_brief", {})).lower()
        g2 = "sso" in text or "rollout" in text
        check("G2 A008 brief carries SSO/rollout continuity", g2,
              "found" if g2 else "not found", required=strict)

    a017 = next((m for m in monitor if m.get("account_id") == "A017"), None)
    if a017:
        check("G3 A017 (no champion, neg NPS) rated high risk",
              a017.get("risk_level") == "high", a017.get("risk_level"), required=strict)

    return checks


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run-id", default="run_01")
    ap.add_argument("--strict", action="store_true")
    args = ap.parse_args()
    results = evaluate(args.run_id, strict=args.strict)

    failed_required = [c for c in results if c["required"] and not c["passed"]]
    print(f"=== Evals :: {args.run_id} :: {'STRICT' if args.strict else 'required'} ===")
    for c in results:
        icon = "PASS" if c["passed"] else ("FAIL" if c["required"] else "warn")
        print(f"  [{icon}] {c['name']} — {c['detail']}")
    print(f"{len(results)} checks, {len(failed_required)} required failures")
    return 1 if failed_required else 0


if __name__ == "__main__":
    raise SystemExit(main())
