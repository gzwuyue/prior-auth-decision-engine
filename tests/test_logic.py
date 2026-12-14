"""Nested policy logic (AND / OR / at-least-N) and the BIO-PSO-01 policy."""
import pytest

from pa_engine import decide, load_policies
from pa_engine import logic
from pa_engine.models import Assessment, Decision, Status

M, N, U = Status.MET, Status.NOT_MET, Status.NOT_DOCUMENTED


def ev(tree, **status):
    return logic.evaluate(tree, {k: v for k, v in status.items()})["result"]


def test_all_any_at_least_three_valued():
    assert ev({"all": ["A", "B"]}, A=M, B=M) == "MET"
    assert ev({"all": ["A", "B"]}, A=M, B=N) == "NOT_MET"
    assert ev({"all": ["A", "B"]}, A=M, B=U) == "NOT_DOCUMENTED"
    assert ev({"any": ["A", "B"]}, A=N, B=M) == "MET"
    assert ev({"any": ["A", "B"]}, A=N, B=U) == "NOT_DOCUMENTED"  # the missing one could still rescue it
    assert ev({"any": ["A", "B"]}, A=N, B=N) == "NOT_MET"
    two_of_three = {"at_least": 2, "of": ["A", "B", "C"]}
    assert ev(two_of_three, A=M, B=M, C=N) == "MET"
    assert ev(two_of_three, A=M, B=N, C=U) == "NOT_DOCUMENTED"  # C could still make 2
    assert ev(two_of_three, A=M, B=N, C=N) == "NOT_MET"


def test_validate_rejects_bad_trees():
    with pytest.raises(ValueError):
        logic.validate({"all": ["A", "ZZZ"]}, {"A"})
    with pytest.raises(ValueError):
        logic.validate({"at_least": 3, "of": ["A", "B"]}, {"A", "B"})
    with pytest.raises(ValueError):
        logic.validate({"all": []}, {"A"})
    with pytest.raises(ValueError):
        logic.validate({"nope": ["A"]}, {"A"})


POLICY = load_policies()["BIO-PSO-01"]
GOLD = {"DX_CONFIRMED": M, "SEV_BSA": M, "SEV_PASI": M, "SEV_SPECIAL_SITE": M, "SEV_DLQI": M, "TOPICAL_FAIL": M,
        "PHOTO_FAIL": M, "MTX_FAIL": M, "CSA_FAIL": N, "ACITRETIN_FAIL": U, "CONTINUATION": N, "TB_SCREEN": M,
        "HBV_SCREEN": M, "NO_ACTIVE_INFECTION": M, "NO_CONCURRENT_BIOLOGIC": M, "NO_ACTIVE_MALIGNANCY": M,
        "DERM_PRESCRIBER": M, "DERM_CONSULT": M, "DOSE_WITHIN_LABEL": M}


def run(**overrides):
    status = GOLD | overrides
    return decide(POLICY, [Assessment(c, s) for c, s in status.items()])


def test_biologic_policy_loads_with_sections_and_a_valid_tree():
    assert len(POLICY.all_criteria) == 19 and len(POLICY.sections) > 25
    assert {s.id for s in POLICY.sections} >= {"3.4.3", "3.6", "4.2"}
    assert sorted(logic.leaf_ids(POLICY.tree)) == sorted(c.id for c in POLICY.all_criteria)


def test_gold_statuses_approve_even_with_two_conventional_therapies_unmet():
    decision, reasons = run()
    assert decision == Decision.APPROVE
    assert any("Conventional therapy" in r and "TOPICAL_FAIL" in r for r in reasons)


def test_two_of_five_rule():
    assert run(PHOTO_FAIL=N)[0] == Decision.APPROVE  # topical and methotrexate are still two
    # drop two of the three met therapies: one is left, so it depends on cyclosporine and acitretin
    assert run(PHOTO_FAIL=N, MTX_FAIL=N, ACITRETIN_FAIL=U)[0] == Decision.REQUEST_INFO  # acitretin still unknown
    assert run(PHOTO_FAIL=N, MTX_FAIL=N, ACITRETIN_FAIL=N)[0] == Decision.PEND_CLINICAL_REVIEW  # nothing left to rescue it


def test_continuation_pathway_replaces_the_initial_pathway_but_not_dose_or_biologic_rules():
    only_continuation = {c: N for c in GOLD} | {"CONTINUATION": M, "DOSE_WITHIN_LABEL": M, "NO_CONCURRENT_BIOLOGIC": M}
    assert decide(POLICY, [Assessment(c, s) for c, s in only_continuation.items()])[0] == Decision.APPROVE
    assert run(CONTINUATION=M, NO_CONCURRENT_BIOLOGIC=N)[0] == Decision.PEND_CLINICAL_REVIEW


def test_missing_documentation_asks_for_it_and_never_denies():
    d, reasons = run(TB_SCREEN=U)
    assert d == Decision.REQUEST_INFO and "TB_SCREEN" in reasons[0]
    d, reasons = run(DOSE_WITHIN_LABEL=N)
    assert d == Decision.PEND_CLINICAL_REVIEW and "DOSE_WITHIN_LABEL" in reasons[0]
    assert all(run(**{c: N})[0] != "DENY" for c in GOLD)  # there is no deny outcome


def test_alternatives_within_severity_and_prescriber():
    assert run(SEV_BSA=N, SEV_PASI=N, SEV_SPECIAL_SITE=M, SEV_DLQI=M)[0] == Decision.APPROVE  # via the nested pair
    assert run(SEV_BSA=N, SEV_PASI=N, SEV_DLQI=N)[0] == Decision.PEND_CLINICAL_REVIEW
    assert run(DERM_PRESCRIBER=N)[0] == Decision.APPROVE  # consult is enough


def test_flat_policies_are_unchanged():
    flat = load_policies()["TKA-01"]
    assert flat.tree is None
    d, reasons = decide(flat, [Assessment(c.id, M) for c in flat.all_criteria])
    assert d == Decision.APPROVE and reasons == ["All required criteria met"]
