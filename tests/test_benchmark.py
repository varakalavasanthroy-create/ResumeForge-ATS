import json
from pathlib import Path

import pytest

from resumeforge.benchmark import run_benchmark
from resumeforge.cli import main

CASES = Path(__file__).resolve().parents[1] / "examples" / "industry_benchmarks.json"


def test_cross_industry_regressions_are_measured_and_offline(monkeypatch):
    def forbidden(*args, **kwargs):
        raise AssertionError("Network must not be used in synthetic benchmarks")
    monkeypatch.setattr("http.client.HTTPConnection", forbidden)
    result = run_benchmark(CASES)
    assert result["case_count"] == 22
    assert result["passed"] == 22
    assert len({row["domain"] for row in result["results"]}) == 7
    assert all(not row["external_target_verified"] for row in result["results"])
    assert "Synthetic academic project" not in json.dumps(result)
    failed = next(row for row in result["results"] if row["id"] == "failed-eligibility")
    assert failed["best_coverage"] == 100
    assert failed["eligibility"] == "fail"
    interest = next(row for row in result["results"] if row["id"] == "interest-only")
    assert interest["best_coverage"] == 0


def test_benchmark_results_are_reproducible():
    assert run_benchmark(CASES) == run_benchmark(CASES)


def test_benchmark_cli_preserves_existing_output(tmp_path):
    output = tmp_path / "report.json"
    main(["benchmark", "--cases", str(CASES), "--output", str(output)])
    assert json.loads(output.read_text())["passed"] == 22
    before = output.read_bytes()
    with pytest.raises(SystemExit):
        main(["benchmark", "--cases", str(CASES), "--output", str(output)])
    assert output.read_bytes() == before


def test_fixture_mismatch_returns_a_failed_case(tmp_path):
    data = json.loads(CASES.read_text(encoding="utf-8"))
    data["cases"] = [dict(data["cases"][0], expected_best=0)]
    path = tmp_path / "cases.json"
    path.write_text(json.dumps(data))
    result = run_benchmark(path)
    assert result["passed"] == 0


@pytest.mark.parametrize("changes", [{"synthetic": False}, {"schema": 2}])
def test_unmarked_dataset_is_rejected(tmp_path, changes):
    data = json.loads(CASES.read_text(encoding="utf-8")) | changes
    path = tmp_path / "cases.json"
    path.write_text(json.dumps(data))
    with pytest.raises(ValueError):
        run_benchmark(path)


def test_duplicate_or_unsafe_case_ids_rejected(tmp_path):
    data = json.loads(CASES.read_text(encoding="utf-8"))
    data["cases"][0]["id"] = "../private"
    path = tmp_path / "cases.json"
    path.write_text(json.dumps(data))
    with pytest.raises(ValueError):
        run_benchmark(path)
