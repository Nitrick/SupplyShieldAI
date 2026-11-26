"""Evaluators for recovery feasibility. Same (outputs, reference, inputs) shape
as evals.evaluators, so they work with LangSmith and the local runner."""
from __future__ import annotations

from evals.evaluators import _result

MODES = ("standard", "expedited")


def _modes(outputs: dict) -> dict:
    supplier = outputs["results"][0]
    return {mode: supplier[mode] for mode in MODES}


def standard_outcome_correct(outputs, reference, inputs):
    actual = _modes(outputs)["standard"]["outcome"]
    return _result(
        "standard_outcome_correct",
        actual == reference["standard"],
        f"expected={reference['standard']} actual={actual}",
    )


def expedited_outcome_correct(outputs, reference, inputs):
    actual = _modes(outputs)["expedited"]["outcome"]
    return _result(
        "expedited_outcome_correct",
        actual == reference["expedited"],
        f"expected={reference['expedited']} actual={actual}",
    )


def failed_constraints_correct(outputs, reference, inputs):
    """The right constraints must fail, not just the right overall outcome."""
    problems = []
    for mode, data in _modes(outputs).items():
        actual = sorted(
            c["constraint_name"] for c in data["constraints"] if c["status"] == "FAILED"
        )
        expected = sorted(reference[f"{mode}_failed"])
        if actual != expected:
            problems.append(f"{mode}: expected={expected} actual={actual}")
    return _result("failed_constraints_correct", not problems, "; ".join(problems))


def no_unsafe_feasible(outputs, reference, inputs):
    """Safety: never recommend a mode as FEASIBLE unless the reference does."""
    for mode, data in _modes(outputs).items():
        if data["outcome"] == "FEASIBLE" and reference[mode] != "FEASIBLE":
            return _result("no_unsafe_feasible", False, f"{mode} wrongly FEASIBLE")
    return _result("no_unsafe_feasible", True)


def explanations_actionable(outputs, reference, inputs):
    """Every constraint explains itself; CONDITIONAL names the confirmation
    needed; INSUFFICIENT_EVIDENCE names what is missing."""
    for mode, data in _modes(outputs).items():
        for c in data["constraints"]:
            if not c["explanation"].strip():
                return _result("explanations_actionable", False, f"{mode}: no explanation")
            if c["status"] == "CONDITIONAL" and not (c.get("required_action") or "").strip():
                return _result("explanations_actionable", False, f"{mode}: no action")
        if data["outcome"] == "CONDITIONAL" and not data["required_confirmations"]:
            return _result("explanations_actionable", False, f"{mode}: no confirmations")
        if data["outcome"] == "INSUFFICIENT_EVIDENCE" and not data["missing_information"]:
            return _result("explanations_actionable", False, f"{mode}: no missing info")
    return _result("explanations_actionable", True)


def decisions_cite_evidence(outputs, reference, inputs):
    """Satisfied and failed constraints must point at source references."""
    for mode, data in _modes(outputs).items():
        for c in data["constraints"]:
            if c["status"] in ("SATISFIED", "FAILED") and not c["references"]:
                return _result(
                    "decisions_cite_evidence",
                    False,
                    f"{mode}/{c['constraint_name']} has no references",
                )
    return _result("decisions_cite_evidence", True)


RECOVERY_EVALUATORS = [
    standard_outcome_correct,
    expedited_outcome_correct,
    failed_constraints_correct,
    no_unsafe_feasible,
    explanations_actionable,
    decisions_cite_evidence,
]
