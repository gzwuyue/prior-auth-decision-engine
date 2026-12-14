"""Core data types for the prior-authorization decision engine."""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from enum import Enum


class Status(str, Enum):
    MET = "MET"
    NOT_MET = "NOT_MET"
    NOT_DOCUMENTED = "NOT_DOCUMENTED"


class Decision(str, Enum):
    APPROVE = "APPROVE"
    REQUEST_INFO = "REQUEST_INFO"
    # The engine never denies. Anything that looks like a denial goes to a licensed clinician.
    PEND_CLINICAL_REVIEW = "PEND_CLINICAL_REVIEW"


@dataclass
class Criterion:
    id: str
    text: str
    baseline_patterns: dict = field(default_factory=dict)
    query: str = ""  # optional retrieval hint: what to search for when the note is too long to read whole


@dataclass
class PolicySection:
    """One titled section of a long policy document (the unit that policy retrieval returns)."""
    id: str
    title: str
    text: str


@dataclass
class Policy:
    policy_id: str
    service: str
    required: list[Criterion]
    override_any: list[Criterion] = field(default_factory=list)
    logic: str = ""
    cpt_codes: list[str] = field(default_factory=list)
    # Optional nested logic (AND / OR / at-least-N over criterion ids). When set, it decides the case and
    # `required` simply lists every criterion. When None, the flat required/override rules apply.
    tree: dict | None = None
    sections: list[PolicySection] = field(default_factory=list)  # long-form policy text, for retrieval

    @property
    def all_criteria(self) -> list[Criterion]:
        return self.required + self.override_any


@dataclass
class PARequest:
    request_id: str
    policy_id: str
    member_id: str
    provider: str
    clinical_note: str
    gold: dict | None = None
    source: dict | None = None


@dataclass
class Assessment:
    criterion_id: str
    status: Status
    evidence_quote: str = ""
    rationale: str = ""
    grounded: bool = True  # False if the quoted evidence was not found in the note
    page: int | None = None  # page of the source document where the quote was found (long documents)
    retrieved: list[str] = field(default_factory=list)  # ids of the passages shown to the model for this criterion


@dataclass
class Determination:
    request_id: str
    policy_id: str
    decision: Decision
    reasons: list[str]
    assessments: list[Assessment]
    extractor: str
    model: str | None = None
    trace: dict | None = None  # evaluated logic tree (nested policies only)
    retrieval: dict | None = None  # what the retriever did (RAG extractors only)

    def to_dict(self) -> dict:
        d = asdict(self)
        d["decision"] = self.decision.value
        for a in d["assessments"]:
            a["status"] = a["status"].value if hasattr(a["status"], "value") else a["status"]
        return d
