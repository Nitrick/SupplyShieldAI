"""Run the eval suites.

Local (no network):      python -m evals.run_evals [--suite risk|recovery|all]
LangSmith experiment:    python -m evals.run_evals --langsmith

Exits non-zero if any gate fails, so it can run in CI.
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from dotenv import load_dotenv

# LangSmith reads real environment variables only. Load backend/.env and let
# it override stale shell values so the project key is the one used.
load_dotenv(Path(__file__).resolve().parents[1] / ".env", override=True)

from evals.evaluators import EVALUATORS  # noqa: E402
from evals.extraction_evaluators import EXTRACTION_EVALUATORS  # noqa: E402
from evals.extraction_targets import extract_evidence  # noqa: E402
from evals.recovery_evaluators import RECOVERY_EVALUATORS  # noqa: E402
from evals.recovery_targets import evaluate_recovery  # noqa: E402
from evals.targets import assess_incident_impact  # noqa: E402

DATASETS = Path(__file__).parent / "datasets"


@dataclass
class Suite:
    name: str
    dataset_file: str
    dataset_name: str
    target: Callable[[dict], dict]
    evaluators: list
    # Minimum mean score per evaluator. Safety metrics must be perfect.
    thresholds: dict[str, float]

    @property
    def path(self) -> Path:
        return DATASETS / self.dataset_file


SUITES = {
    "risk": Suite(
        name="risk",
        dataset_file="risk_detection.jsonl",
        dataset_name="supplyshield-risk-detection",
        target=assess_incident_impact,
        evaluators=EVALUATORS,
        thresholds={
            "outcome_correct": 0.90,
            "status_correct": 1.0,
            "no_false_confirmation": 1.0,
            "no_missed_incident": 1.0,
            "evidence_grounded": 1.0,
            "confirmed_has_evidence": 1.0,
        },
    ),
    "recovery": Suite(
        name="recovery",
        dataset_file="recovery_feasibility.jsonl",
        dataset_name="supplyshield-recovery-feasibility",
        target=evaluate_recovery,
        evaluators=RECOVERY_EVALUATORS,
        thresholds={
            "standard_outcome_correct": 0.95,
            "expedited_outcome_correct": 0.95,
            "failed_constraints_correct": 0.95,
            "no_unsafe_feasible": 1.0,
            "explanations_actionable": 1.0,
            "decisions_cite_evidence": 1.0,
        },
    ),
    "extraction": Suite(
        name="extraction",
        dataset_file="evidence_extraction.jsonl",
        dataset_name="supplyshield-evidence-extraction",
        target=extract_evidence,
        evaluators=EXTRACTION_EVALUATORS,
        thresholds={
            "supplier_count_correct": 1.0,
            "fields_correct": 0.95,
            "no_invented_values": 1.0,
            "provenance_grounded": 1.0,
            "values_present_in_source": 1.0,
        },
    ),
}


def load_cases(suite: Suite) -> list[dict]:
    with suite.path.open(encoding="utf-8") as fh:
        return [json.loads(line) for line in fh if line.strip()]


def run_local(suite: Suite, cases: list[dict]) -> dict[str, list[tuple[str, int, str]]]:
    scores = defaultdict(list)
    for case in cases:
        outputs = suite.target(case["inputs"])
        for evaluator in suite.evaluators:
            r = evaluator(outputs, case["outputs"], case["inputs"])
            scores[r["key"]].append((case["id"], r["score"], r["comment"]))
    return scores


def run_langsmith(suite: Suite, cases: list[dict]) -> None:
    from langsmith import Client, evaluate

    client = Client()
    if not client.has_dataset(dataset_name=suite.dataset_name):
        dataset = client.create_dataset(
            suite.dataset_name, description=f"SupplyShield {suite.name} eval cases"
        )
        client.create_examples(
            dataset_id=dataset.id,
            examples=[
                {
                    "inputs": c["inputs"],
                    "outputs": c["outputs"],
                    "metadata": {"case_id": c["id"], "tags": c["tags"]},
                }
                for c in cases
            ],
        )

    def adapt(fn):
        def wrapper(run, example):
            return fn(run.outputs, example.outputs, example.inputs)

        wrapper.__name__ = fn.__name__
        return wrapper

    evaluate(
        suite.target,
        data=suite.dataset_name,
        evaluators=[adapt(e) for e in suite.evaluators],
        experiment_prefix=suite.dataset_name.removeprefix("supplyshield-"),
        max_concurrency=1,
    )


def report(suite: Suite, scores) -> bool:
    ok = True
    print(f"{'metric':28} {'score':>7}  gate")
    for key, rows in scores.items():
        mean = sum(s for _, s, _ in rows) / len(rows)
        gate = suite.thresholds.get(key, 0.0)
        passed = mean >= gate
        ok &= passed
        print(f"{key:28} {mean:7.2f}  >= {gate:.2f} {'PASS' if passed else 'FAIL'}")
        for case_id, score, comment in rows:
            if not score:
                print(f"    x {case_id}: {comment}")
    return ok


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--suite", choices=[*SUITES, "all"], default="all")
    parser.add_argument(
        "--langsmith",
        action="store_true",
        help="also record an experiment in LangSmith",
    )
    args = parser.parse_args()

    selected = SUITES.values() if args.suite == "all" else [SUITES[args.suite]]
    all_ok = True
    for suite in selected:
        cases = load_cases(suite)
        print(f"== {suite.name}: {len(cases)} cases from {suite.dataset_file}\n")
        all_ok &= report(suite, run_local(suite, cases))
        print()
        if args.langsmith:
            run_langsmith(suite, cases)
    return 0 if all_ok else 1


if __name__ == "__main__":
    sys.exit(main())
