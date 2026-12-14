"""Nested coverage logic: AND / OR / "at least N of" over criterion ids, evaluated with three values.

A node is one of
    "CRITERION_ID"  or  {"id": "CRITERION_ID"}
    {"all": [node, ...]}                    every child must hold
    {"any": [node, ...]}                    at least one child holds
    {"at_least": N, "of": [node, ...]}      at least N children hold
and any group may carry a "label" that is shown in the trace and the reasons.

Every node evaluates to MET, NOT_MET or NOT_DOCUMENTED (unknown). Unknown is kept distinct from not met
because it changes the outcome: a group is only NOT_MET when no missing document could still rescue it.
"""
from __future__ import annotations

from .models import Status

MET, NOT_MET, UNKNOWN = Status.MET, Status.NOT_MET, Status.NOT_DOCUMENTED


def _kind(node) -> str:
    if isinstance(node, str) or (isinstance(node, dict) and "id" in node):
        return "leaf"
    if isinstance(node, dict):
        if "all" in node:
            return "all"
        if "any" in node:
            return "any"
        if "at_least" in node and "of" in node:
            return "at_least"
    raise ValueError(f"Unrecognized logic node: {node!r}")


def children(node) -> list:
    kind = _kind(node)
    return [] if kind == "leaf" else node["of" if kind == "at_least" else kind]


def leaf_ids(node) -> list[str]:
    if _kind(node) == "leaf":
        return [node if isinstance(node, str) else node["id"]]
    return [i for child in children(node) for i in leaf_ids(child)]


def validate(node, known_ids: set[str]) -> None:
    """Raise ValueError if the tree is malformed or names a criterion that does not exist."""
    kind = _kind(node)
    if kind == "leaf":
        cid = node if isinstance(node, str) else node["id"]
        if cid not in known_ids:
            raise ValueError(f"Logic tree names unknown criterion '{cid}'")
        return
    kids = children(node)
    if not kids:
        raise ValueError("Logic group has no children")
    if kind == "at_least":
        n = node["at_least"]
        if not isinstance(n, int) or not 1 <= n <= len(kids):
            raise ValueError(f"'at_least' must be between 1 and {len(kids)}, got {n!r}")
    for kid in kids:
        validate(kid, known_ids)


def evaluate(node, status: dict[str, Status], texts: dict[str, str] | None = None) -> dict:
    """Return the evaluated tree: {op, label, result, children | id}."""
    kind = _kind(node)
    if kind == "leaf":
        cid = node if isinstance(node, str) else node["id"]
        out = {"op": "leaf", "id": cid, "result": status.get(cid, UNKNOWN).value}
        if texts and cid in texts:
            out["text"] = texts[cid]
        return out
    kids = [evaluate(k, status, texts) for k in children(node)]
    res = [Status(k["result"]) for k in kids]
    met, not_met = res.count(MET), res.count(NOT_MET)
    need = {"all": len(kids), "any": 1, "at_least": node.get("at_least", 0)}[kind]
    if met >= need:
        result = MET
    elif len(kids) - not_met < need:  # even if every unknown child came back MET, the group could not reach `need`
        result = NOT_MET
    else:
        result = UNKNOWN
    out = {"op": kind, "result": result.value, "children": kids, "met": met, "of": len(kids)}
    if kind == "at_least":
        out["need"] = need
    if node.get("label"):
        out["label"] = node["label"]
    return out


def describe(t: dict) -> str:
    """Short human name for a group node: its label, else its rule."""
    rule = {"all": f"all {t['of']}", "any": "any one", "at_least": f"at least {t.get('need')} of {t['of']}"}.get(t["op"], "")
    return f"{t['label']} ({rule})" if t.get("label") else rule


def _leaves(t: dict, only: Status | None = None) -> list[str]:
    if t["op"] == "leaf":
        return [t["id"]] if only is None or t["result"] == only.value else []
    return [i for c in t["children"] for i in _leaves(c, only)]


def _blockers(t: dict) -> list[str]:
    """The smallest failed groups: descend through failed `all` nodes, stop at failed any/at-least groups."""
    if t["result"] != NOT_MET.value:
        return []
    if t["op"] == "leaf":
        return [f"{t['id']} not met"]
    if t["op"] == "all":
        return [b for c in t["children"] for b in _blockers(c)]
    failed = [c["id"] if c["op"] == "leaf" else describe(c) for c in t["children"] if c["result"] == NOT_MET.value]
    return [f"{describe(t)}: only {t['met']} met; failed: {', '.join(failed)}"]


def _missing(t: dict) -> list[str]:
    if t["result"] != UNKNOWN.value:
        return []
    if t["op"] == "leaf":
        return [t["id"]]
    return [m for c in t["children"] for m in _missing(c)]


def _satisfied(t: dict) -> list[str]:
    """One line per satisfied choice group (any / at-least-N), saying which alternatives satisfied it.
    Plain all-of groups add nothing to the explanation, so only their children are visited."""
    if t["result"] != MET.value or t["op"] == "leaf":
        return []
    lines = []
    if t["op"] in ("any", "at_least"):
        by = [c["id"] if c["op"] == "leaf" else describe(c) for c in t["children"] if c["result"] == MET.value]
        lines.append(f"{describe(t)}: satisfied by {', '.join(by)}")
    return lines + [x for c in t["children"] for x in _satisfied(c)]


def explain(trace: dict) -> tuple[str, list[str]]:
    """Map an evaluated tree to (decision name, reasons)."""
    if trace["result"] == MET.value:
        return "APPROVE", ["All policy logic satisfied"] + _satisfied(trace)
    if trace["result"] == NOT_MET.value:
        return "PEND_CLINICAL_REVIEW", ["Policy logic cannot be satisfied: " + "; ".join(_blockers(trace))]
    return "REQUEST_INFO", [f"Missing documentation for: {', '.join(dict.fromkeys(_missing(trace)))}"]
