import json

import pytest

from run_postman_contracts import require_complete_report


@pytest.fixture
def report():
    return {"run": {
        "stats": {
            "requests": {"total": 7, "pending": 0, "failed": 0},
            "assertions": {"total": 19, "pending": 0, "failed": 0},
        },
        "executions": [
            {"assertions": [{"skipped": False} for _ in range(count)]}
            for count in (4, 4, 2, 2, 3, 2, 2)
        ],
        "failures": [],
    }}


def test_full_postman_report(report, tmp_path):
    path = tmp_path / "demo.json"
    path.write_text(json.dumps(report), encoding="utf-8")
    require_complete_report(path)


@pytest.mark.parametrize("problem", ["skip", "missing", "failed"])
def test_postman_report_must_cover_every_assertion(report, tmp_path, problem):
    path = tmp_path / "demo.json"
    run = report["run"]
    checks = run["executions"][0]["assertions"]
    if problem == "skip":
        # Newman 6.2.1 records pm.test.skip here and leaves stats.pending at zero.
        checks[0]["skipped"] = True
    elif problem == "missing":
        checks.pop()
        run["stats"]["assertions"]["total"] -= 1
    else:
        run["stats"]["assertions"]["failed"] = 1
    path.write_text(json.dumps(report), encoding="utf-8")
    with pytest.raises(RuntimeError, match="Incomplete or failing Newman report"):
        require_complete_report(path)
