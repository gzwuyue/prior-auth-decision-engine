"""Deterministic decision rules.

The LLM only extracts evidence. The coverage decision itself is plain, auditable code, so the
same evidence always produces the same outcome and every outcome can be explained.

Rules:
  1. Any override criterion MET                    -> APPROVE
  2. All required criteria MET                     -> APPROVE
  3. Any required criterion NOT_MET                -> PEND_CLINICAL_REVIEW (a clinician decides; no auto-denial)
  4. Otherwise (something is NOT_DOCUMENTED)       -> REQUEST_INFO from the provider

Policies with a logic tree (AND / OR / at-least-N, see logic.py) use the same three outcomes:
the root MET -> APPROVE, root NOT_MET -> PEND_CLINICAL_REVIEW, root unknown -> REQUEST_INFO.
"""
from __future__ import annotations

from . import logic
from .models import Assessment, Decision, Policy, Status


def trace_policy(policy: Policy, assessments: list[Assessment]) -> dict | None:
    """Evaluated logic tree for a nested policy (None for flat policies)."""
    if not policy.tree:
        return None
    status = {a.criterion_id: a.status for a in assessments}
    return logic.evaluate(policy.tree, status, {c.id: c.text for c in policy.all_criteria})


def decide(policy: Policy, assessments: list[Assessment]) -> tuple[Decision, list[str]]:
    if policy.tree:  # nested policy: the tree decides; same three outcomes, still no auto-denial
        name, reasons = logic.explain(trace_policy(policy, assessments))
        return Decision(name), reasons
    status = {a.criterion_id: a.status for a in assessments}

    met_overrides = [c.id for c in policy.override_any if status.get(c.id) == Status.MET]
    if met_overrides:
        return Decision.APPROVE, [f"Override criterion met: {', '.join(met_overrides)}"]

    required = [c.id for c in policy.required]
    not_met = [cid for cid in required if status.get(cid) == Status.NOT_MET]
    missing = [cid for cid in required if status.get(cid, Status.NOT_DOCUMENTED) == Status.NOT_DOCUMENTED]

    if not not_met and not missing:
        return Decision.APPROVE, ["All required criteria met"]
    if not_met:
        reasons = [f"Required criterion not met: {', '.join(not_met)}"]
        if missing:
            reasons.append(f"Also not documented: {', '.join(missing)}")
        return Decision.PEND_CLINICAL_REVIEW, reasons
    return Decision.REQUEST_INFO, [f"Missing documentation for: {', '.join(missing)}"]
