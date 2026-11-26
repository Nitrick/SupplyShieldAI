"""CI gate: every eval suite must meet its thresholds."""
import pytest

from evals.run_evals import SUITES, load_cases, run_local


@pytest.mark.parametrize("suite_name", list(SUITES))
def test_eval_suite_meets_thresholds(suite_name):
    suite = SUITES[suite_name]
    scores = run_local(suite, load_cases(suite))
    for metric, gate in suite.thresholds.items():
        rows = scores[metric]
        mean = sum(s for _, s, _ in rows) / len(rows)
        failed = [cid for cid, s, _ in rows if not s]
        assert mean >= gate, f"{suite_name}/{metric}={mean:.2f} < {gate}; failing: {failed}"
