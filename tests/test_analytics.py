import json
import sqlite3
from contextlib import closing

import pytest

from resumeforge.analytics import rate, read_analytics, summarize
from resumeforge.cli import main as cli_main
from resumeforge.records import Application, journal, main


def app(**changes):
    values = {"employer": "Sensitive synthetic employer", "role": "Private synthetic role",
              "applied": "2026-01-01", "outcome": "applied",
              "resume_sha256": "1" * 64, "jd_sha256": "2" * 64}
    return Application(**(values | changes))


def test_known_denominators_and_private_cohorts():
    records = [
        app(application_id="one", cohort="baseline", shortlisted=False),
        app(application_id="two", cohort="optimized", shortlisted=True, interviewed=True),
        app(application_id="three"),
    ]
    result = summarize(records)
    assert result["overall"]["shortlist"]["known"] == 2
    assert result["overall"]["shortlist"]["unknown"] == 1
    assert result["overall"]["shortlist"]["observed_rate"] == 0.5
    assert result["overall"]["interview"]["known"] == 1
    assert result["overall"]["offer"]["observed_rate"] is None
    assert result["cohorts"]["baseline"]["shortlist"]["observed_rate"] == 0
    assert result["cohorts"]["optimized"]["shortlist"]["observed_rate"] == 1
    assert result["causal_effect_estimated"] is False
    assert "Sensitive synthetic employer" not in json.dumps(result)
    assert "Private synthetic role" not in json.dumps(result)
    assert "1" * 64 not in json.dumps(result)


def test_intervals_and_unknown_flags():
    assert rate([None])["wilson_95_interval"] is None
    assert rate([False])["observed_rate"] == 0
    assert rate([True])["wilson_95_interval"][1] == 1
    assert 0 < rate([True])["wilson_95_interval"][0] < 1


def test_status_flag_conflicts_are_visible():
    result = summarize([app(outcome="offer", offered=False)])
    assert result["status_flag_conflicts"] == 1
    assert result["overall"]["offer"]["observed_rate"] == 0


def test_returning_to_old_snapshot_is_not_ignored(tmp_path):
    db = tmp_path / "events"
    original = app(shortlisted=False)
    journal(db, original)
    journal(db, original.model_copy(update={"shortlisted": True}))
    result = journal(db, original)
    assert result["applications"] == 1
    assert result["observed_shortlist_rate"] == 0
    with closing(sqlite3.connect(db)) as conn:
        assert conn.execute("SELECT count(*) FROM application_events").fetchone()[0] == 3


def test_stable_application_id_survives_version_correction(tmp_path):
    db = tmp_path / "events"
    original = app(application_id="stable-one", shortlisted=False)
    journal(db, original)
    changed = original.model_copy(update={"resume_sha256": "3" * 64, "shortlisted": True})
    assert journal(db, changed)["applications"] == 1
    assert read_analytics(db)["overall"]["shortlist"]["observed_rate"] == 1


def legacy_db(path):
    record = app(shortlisted=True).model_dump(mode="json")
    for key in ("application_id", "cohort", "interviewed", "offered"):
        record.pop(key)
    with closing(sqlite3.connect(path)) as conn:
        conn.execute("CREATE TABLE entries(kind TEXT,payload TEXT,UNIQUE(kind,payload))")
        conn.execute("INSERT INTO entries VALUES(?,?)", ("Application", json.dumps(record)))
        conn.commit()


def test_readonly_legacy_analytics_and_atomic_migration(tmp_path):
    db = tmp_path / "old database"
    legacy_db(db)
    before = db.read_bytes()
    assert read_analytics(db)["overall"]["shortlist"]["observed_rate"] == 1
    assert db.read_bytes() == before
    result = journal(db, app(shortlisted=False))
    assert result["applications"] == 1
    assert result["observed_shortlist_rate"] == 0
    journal(db)
    with closing(sqlite3.connect(db)) as conn:
        assert conn.execute("SELECT count(*) FROM application_events").fetchone()[0] == 2
        assert conn.execute("SELECT count(*) FROM entries").fetchone()[0] == 1


def test_missing_readonly_journal_is_not_created(tmp_path):
    db = tmp_path / "missing"
    with pytest.raises(ValueError, match="journal"):
        read_analytics(db)
    assert not db.exists()


def test_cli_analytics_exports_only_aggregates(tmp_path, monkeypatch, capsys):
    db = tmp_path / "journal"
    journal(db, app(shortlisted=True))
    monkeypatch.setattr("sys.argv", ["records", "analytics", "--db", str(db)])
    main()
    result = json.loads(capsys.readouterr().out)
    assert result["overall"]["shortlist"]["known"] == 1
    assert "measurements" not in result
    assert "employer" not in result


def test_cli_invalid_record_does_not_print_private_values(tmp_path, monkeypatch, capsys):
    record = tmp_path / "record.json"
    record.write_text('{"employer": "PRIVATE-SYNTHETIC-MARKER"}')
    monkeypatch.setattr("sys.argv", ["records", "application", "--db", str(tmp_path / "db"),
                       "--record", str(record)])
    with pytest.raises(SystemExit):
        main()
    assert "PRIVATE-SYNTHETIC-MARKER" not in capsys.readouterr().err


def test_installed_analytics_cli(tmp_path, capsys):
    db = tmp_path / "events"
    journal(db, app(application_id="one", cohort="optimized", interviewed=True))
    cli_main(["analytics", "--db", str(db)])
    result = json.loads(capsys.readouterr().out)
    assert result["overall"]["interview"]["known"] == 1
    assert "Sensitive synthetic employer" not in json.dumps(result)


def test_context_is_aggregate_only_and_missing_cohort_is_explicit():
    report = summarize([app(cohort="baseline", eligibility="fail"), app(cohort="optimized")])
    context = report["cohort_context"]
    assert context["baseline"]["eligibility_counts"]["fail"] == 1
    assert context["optimized"]["eligibility_counts"]["unknown"] == 1
    assert context["baseline"]["distinct_employers"] == 1
    assert context["unknown"]["distinct_application_months"] == 0
    assert "Sensitive" not in json.dumps(context)
