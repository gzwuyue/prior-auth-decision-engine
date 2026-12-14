"""Loading policies and requests from the data/ folder."""
from __future__ import annotations

import json
from pathlib import Path

import re

from . import logic
from .models import Criterion, PARequest, Policy, PolicySection

DATA_DIR = Path(__file__).resolve().parent.parent / "data"


def load_policy_sections(path: Path) -> list[PolicySection]:
    """Split a long policy document into sections at its `## 3.4.1 Title` headings."""
    sections, current = [], None
    for line in path.read_text().splitlines():
        m = re.match(r"##\s+(\S+)\s+(.*)", line)
        if m:
            current = PolicySection(id=m.group(1), title=m.group(2).strip(), text="")
            sections.append(current)
        elif current is not None:
            current.text += line + "\n"
    for sec in sections:
        sec.text = sec.text.strip()
    return sections


def load_policies(path: Path | None = None) -> dict[str, Policy]:
    path = path or DATA_DIR / "policies.json"
    raw = json.loads(path.read_text())
    policies = {}
    for p in raw["policies"]:
        tree = p.get("tree")
        if tree:  # nested policy: one flat list of criteria plus a logic tree over their ids
            criteria = [Criterion(**c) for c in p["criteria"]]
            logic.validate(tree, {c.id for c in criteria})
            unused = {c.id for c in criteria} - set(logic.leaf_ids(tree))
            if unused:
                raise ValueError(f"{p['policy_id']}: criteria not used by the logic tree: {sorted(unused)}")
            required, override = criteria, []
        else:
            required = [Criterion(**c) for c in p["required"]]
            override = [Criterion(**c) for c in p.get("override_any", [])]
        sections = load_policy_sections(path.parent / p["policy_text"]) if p.get("policy_text") else []
        policies[p["policy_id"]] = Policy(
            policy_id=p["policy_id"],
            service=p["service"],
            logic=p.get("logic", ""),
            cpt_codes=p.get("cpt_codes", []),
            required=required,
            override_any=override,
            tree=tree,
            sections=sections,
        )
    return policies


def load_requests(path: Path | None = None) -> list[PARequest]:
    lines = (path or DATA_DIR / "requests.jsonl").read_text().splitlines()
    return [PARequest(**json.loads(line)) for line in lines if line.strip()]


def load_public_notes(path: Path | None = None) -> list[PARequest]:
    """Real transcription samples from MTSamples (unlabeled; see data/public_notes_NOTICE.md)."""
    return load_requests(path or DATA_DIR / "public_notes.jsonl")


def cpt_index(policies: dict[str, Policy]) -> dict[str, str]:
    return {code.upper(): pid for pid, p in policies.items() for code in p.cpt_codes}
