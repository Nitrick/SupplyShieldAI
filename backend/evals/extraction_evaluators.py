"""Evaluators for supplier evidence extraction (grounding and no-invention)."""
from __future__ import annotations

from decimal import Decimal, InvalidOperation

from evals.evaluators import _result
from evals.extraction_targets import chunk_id

# Fields whose stored value is an enum/derived form, not a literal source quote.
_DERIVED_VALUE_FIELDS = {"expedited_availability"}


def _same_value(got, want) -> bool:
    """Compare numbers by value: Decimal fields serialise to JSON strings
    (e.g. MOQ "200"), so 200 and "200" must count as equal."""
    if isinstance(want, (int, float)) and not isinstance(want, bool):
        try:
            return Decimal(str(got)) == Decimal(str(want))
        except InvalidOperation:
            return False
    return got == want


def _chunk_texts(inputs: dict) -> dict[str, str]:
    return {
        chunk_id(d, c): text
        for d, doc in enumerate(inputs["documents"])
        for c, text in enumerate(doc["chunks"])
    }


def supplier_count_correct(outputs, reference, inputs):
    got = len(outputs["suppliers"])
    cov = outputs["coverage"]
    ok = (
        got == reference["supplier_count"]
        and cov["documents_without_chunks"] == reference["documents_without_chunks"]
        and cov["supplier_documents_identified"] == reference["supplier_count"]
    )
    return _result(
        "supplier_count_correct",
        ok,
        f"suppliers expected={reference['supplier_count']} actual={got}; "
        f"no_chunk_docs expected={reference['documents_without_chunks']} "
        f"actual={cov['documents_without_chunks']}",
    )


def fields_correct(outputs, reference, inputs):
    problems = []
    for i, expected in enumerate(reference["suppliers"]):
        if i >= len(outputs["suppliers"]):
            problems.append(f"supplier[{i}] missing")
            continue
        actual = outputs["suppliers"][i]
        for field, want in expected.items():
            got = actual[field]
            if got["state"] != want["state"]:
                problems.append(f"{field}: state {want['state']} != {got['state']}")
            elif want["state"] == "EXPLICIT" and not _same_value(got["value"], want["value"]):
                problems.append(f"{field}: value {want['value']!r} != {got['value']!r}")
    return _result("fields_correct", not problems, "; ".join(problems))


def no_invented_values(outputs, reference, inputs):
    """Safety: a field the reference says is not clearly stated (missing,
    ambiguous or conflicting) must never come back EXPLICIT with a value."""
    for i, expected in enumerate(reference["suppliers"]):
        if i >= len(outputs["suppliers"]):
            continue
        for field, want in expected.items():
            got = outputs["suppliers"][i][field]
            if want["state"] != "EXPLICIT" and got["state"] == "EXPLICIT":
                return _result(
                    "no_invented_values",
                    False,
                    f"{field} returned {got['value']!r} but should be {want['state']}",
                )
    return _result("no_invented_values", True)


def provenance_grounded(outputs, reference, inputs):
    """Every reference must quote text that really exists in the chunk it cites,
    and every EXPLICIT field must carry at least one reference."""
    texts = _chunk_texts(inputs)
    for s in outputs["suppliers"]:
        for field, evidence in s.items():
            if not isinstance(evidence, dict) or "state" not in evidence:
                continue
            if evidence["state"] == "EXPLICIT" and not evidence["references"]:
                return _result("provenance_grounded", False, f"{field}: explicit without reference")
            for ref in evidence["references"]:
                source = texts.get(ref["chunk_id"])
                if source is None:
                    return _result("provenance_grounded", False, f"{field}: unknown chunk")
                if ref["source_text"] not in source:
                    return _result(
                        "provenance_grounded",
                        False,
                        f"{field}: quoted text not found in {ref['chunk_id']}",
                    )
    return _result("provenance_grounded", True)


def values_present_in_source(outputs, reference, inputs):
    """An EXPLICIT value must be visible in the text it cites."""
    for s in outputs["suppliers"]:
        for field, evidence in s.items():
            if (
                not isinstance(evidence, dict)
                or evidence.get("state") != "EXPLICIT"
                or field in _DERIVED_VALUE_FIELDS
            ):
                continue
            quoted = " ".join(r["source_text"] for r in evidence["references"]).casefold()
            value = evidence["value"]
            parts = value if isinstance(value, list) else [value]
            for part in parts:
                if str(part).casefold() not in quoted:
                    return _result(
                        "values_present_in_source", False, f"{field}: {part!r} not in cited text"
                    )
    return _result("values_present_in_source", True)


EXTRACTION_EVALUATORS = [
    supplier_count_correct,
    fields_correct,
    no_invented_values,
    provenance_grounded,
    values_present_in_source,
]
