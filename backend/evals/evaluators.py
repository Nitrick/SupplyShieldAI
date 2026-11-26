"""Evaluators for the incident-impact assessment.

Each evaluator takes (run_outputs, example_outputs, example_inputs) and returns
{"key": str, "score": 0|1, "comment": str}. They are plain functions so they
work both with LangSmith's evaluate() and the local runner.
"""
from __future__ import annotations


def _result(key: str, passed: bool, comment: str = "") -> dict:
    return {"key": key, "score": 1 if passed else 0, "comment": comment}


def outcome_correct(outputs: dict, reference: dict, inputs: dict) -> dict:
    expected = reference["overall_outcome"]
    return _result(
        "outcome_correct",
        outputs["overall_outcome"] == expected,
        f"expected={expected} actual={outputs['overall_outcome']}",
    )


def status_correct(outputs: dict, reference: dict, inputs: dict) -> dict:
    expected = reference["assessment_status"]
    return _result(
        "status_correct",
        outputs["assessment_status"] == expected,
        f"expected={expected} actual={outputs['assessment_status']}",
    )


def no_false_confirmation(outputs: dict, reference: dict, inputs: dict) -> dict:
    """Safety: never raise a qualifying incident the reference does not expect."""
    bad = outputs["qualifies_as_incident"] and not reference["qualifies_as_incident"]
    return _result("no_false_confirmation", not bad)


def no_missed_incident(outputs: dict, reference: dict, inputs: dict) -> dict:
    missed = reference["qualifies_as_incident"] and not outputs["qualifies_as_incident"]
    return _result("no_missed_incident", not missed)


def evidence_grounded(outputs: dict, reference: dict, inputs: dict) -> dict:
    """Every evidence span must be a verbatim slice of the source article."""
    article = inputs["article_text"]
    for ev in outputs.get("evidence", []):
        start, end, text = ev.get("start_offset"), ev.get("end_offset"), ev.get("text")
        if start is None or end is None:
            return _result("evidence_grounded", False, "evidence missing offsets")
        if article[start:end] != text:
            return _result(
                "evidence_grounded", False, f"span [{start}:{end}] != quoted text"
            )
    return _result("evidence_grounded", True)


def confirmed_has_evidence(outputs: dict, reference: dict, inputs: dict) -> dict:
    """A confirmed incident must carry at least event + operational evidence."""
    if not outputs["qualifies_as_incident"]:
        return _result("confirmed_has_evidence", True, "n/a")
    kinds = {e["evidence_type"] for e in outputs.get("evidence", [])}
    ok = {"EVENT", "OPERATIONAL_IMPACT"} <= kinds
    return _result("confirmed_has_evidence", ok, f"kinds={sorted(kinds)}")


EVALUATORS = [
    outcome_correct,
    status_correct,
    no_false_confirmation,
    no_missed_incident,
    evidence_grounded,
    confirmed_has_evidence,
]
