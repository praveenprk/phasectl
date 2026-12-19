"""Focused contract tests for SPEC-004 — `status`."""

import json
import sqlite3

import pytest
from typer.testing import CliRunner

from phasectl.cli import app
from phasectl.session import open_session
from phasectl.store import SQLiteStore


@pytest.fixture
def env(tmp_path, monkeypatch):
    db_path = tmp_path / "sessions.db"
    store = SQLiteStore(str(db_path))
    project = tmp_path / "project"
    project.mkdir()
    config = {
        "defaults": {"project": "proj"},
        "storage": {"db_path": str(db_path)},
        "projects": {"proj": {"index_path": str(project)}},
    }
    monkeypatch.setattr("phasectl.cli._load_config", lambda: config)
    graph_writes = []
    monkeypatch.setattr(
        "phasectl.cli.persist_session_graph", lambda *args: graph_writes.append(args)
    )
    return store, config, db_path, graph_writes


def _status(*args):
    return CliRunner().invoke(app, ["status", *args])


def test_status_config_load_error_propagates(monkeypatch):
    class ConfigLoadError(Exception):
        pass

    def fail_load_config():
        raise ConfigLoadError("distinctive config load failure")

    monkeypatch.setattr("phasectl.cli._load_config", fail_load_config)

    result = _status()

    assert isinstance(result.exception, ConfigLoadError)
    assert str(result.exception) == "distinctive config load failure"
    assert result.stdout == ""


def test_inv_004_01_active_session_precedes_closed_history(env):
    store, _, _, _ = env
    closed = open_session(store, "proj", "old")
    store.update_session(closed.id, closed_at="2026-01-01T00:00:00", total_tokens=9)
    active = open_session(store, "proj", "current")

    result = _status("--json")

    assert result.exit_code == 0
    assert json.loads(result.stdout) == {
        "session_id": active.id[:8],
        "project": "proj",
        "phase": "current",
        "tokens": 0,
        "turns": 0,
    }


@pytest.mark.parametrize(
    ("opening_phase", "turn_phase", "closing_phase", "expected_phase"),
    [
        ("opening", "turn", "closing", "closing"),
        ("opening", "turn", "", "turn"),
        ("opening", None, None, "opening"),
    ],
)
def test_inv_004_02_active_phase_precedence(
    env, opening_phase, turn_phase, closing_phase, expected_phase
):
    store, _, _, _ = env
    session = open_session(store, "proj", opening_phase)
    if turn_phase:
        store.add_turn(session.id, turn_phase, "user", "message", 1)
    store.update_session(session.id, closing_phase=closing_phase)

    result = _status("--json")

    assert result.exit_code == 0
    assert json.loads(result.stdout)["phase"] == expected_phase


def test_inv_004_02_active_phase_prefers_closing_phase_then_last_turn(env):
    store, _, _, _ = env
    session = open_session(store, "proj", "design")
    store.add_turn(session.id, "build", "user", "hello", 7)

    store.update_session(session.id, closing_phase="review")
    closing_phase_result = _status("--json")

    assert closing_phase_result.exit_code == 0
    assert json.loads(closing_phase_result.stdout)["phase"] == "review"

    store.update_session(session.id, closing_phase="")
    last_turn_result = _status("--json")

    assert last_turn_result.exit_code == 0
    assert json.loads(last_turn_result.stdout)["phase"] == "build"


def test_inv_004_02_active_phase_falls_back_to_opening_phase_without_turns(env):
    store, _, _, _ = env
    session = open_session(store, "proj", "design")

    no_closing_phase_result = _status("--json")
    assert no_closing_phase_result.exit_code == 0
    assert json.loads(no_closing_phase_result.stdout)["phase"] == "design"

    store.update_session(session.id, closing_phase="")
    empty_closing_phase_result = _status("--json")
    assert empty_closing_phase_result.exit_code == 0
    assert json.loads(empty_closing_phase_result.stdout)["phase"] == "design"


def test_inv_004_03_active_session_reports_stored_token_and_turn_counts(env):
    store, _, _, _ = env
    session = open_session(store, "proj", "design")
    store.add_turn(session.id, "design", "user", "hello", 7)
    store.add_turn(session.id, "design", "assistant", "world", 11)

    result = _status("--json")

    assert result.exit_code == 0
    assert result.stderr == ""
    assert json.loads(result.stdout) == {
        "session_id": session.id[:8],
        "project": "proj",
        "phase": "design",
        "tokens": 18,
        "turns": 2,
    }


def test_inv_004_04_active_json_has_exact_contract_and_short_id(env):
    store, _, _, _ = env
    session = open_session(store, "proj", "design")
    store.add_turn(session.id, "design", "user", "hello", 3)

    result = _status("--json")

    payload = json.loads(result.stdout)
    assert set(payload) == {"session_id", "project", "phase", "tokens", "turns"}
    assert payload["session_id"] == session.id[:8]


def test_inv_004_05_closed_session_json_reports_contract_fields(env):
    store, _, _, _ = env
    session = open_session(store, "proj", "design")
    store.update_session(
        session.id,
        closed_at="2026-02-03T04:05:06",
        total_tokens=23,
    )

    result = _status("--json")

    assert result.exit_code == 0
    assert json.loads(result.stdout) == {
        "session_id": session.id[:8],
        "project": "proj",
        "phase": None,
        "tokens": 23,
        "turns": 0,
        "last_session": "2026-02-03",
    }


def test_inv_004_05_missing_total_tokens_defaults_to_zero(env, monkeypatch):
    monkeypatch.setattr(
        "phasectl.cli.SQLiteStore.get_last_session",
        lambda self, project: {
            "id": "12345678-closed",
            "closed_at": "2026-02-03T04:05:06",
        },
    )

    result = _status("--json")

    assert result.exit_code == 0
    assert json.loads(result.stdout)["tokens"] == 0


def test_inv_004_05_missing_closed_at_defaults_to_unknown(env, monkeypatch):
    monkeypatch.setattr(
        "phasectl.cli.SQLiteStore.get_last_session",
        lambda self, project: {"id": "12345678-closed", "total_tokens": 23},
    )

    result = _status("--json")

    assert result.exit_code == 0
    assert json.loads(result.stdout)["last_session"] == "unknown"


def test_inv_004_05_human_output_reports_last_session(env):
    store, _, _, _ = env
    session = open_session(store, "proj", "design")
    store.update_session(session.id, closed_at="2026-02-03T04:05:06")

    result = _status()

    assert result.exit_code == 0
    assert (
        result.stdout
        == f"No active session.\nLast session: 2026-02-03 ({session.id[:8]})\n"
    )


def test_inv_004_06_no_session_history_reports_empty_status(env):
    result = _status()

    assert result.exit_code == 0
    assert result.stdout.strip() == "No active session."
    payload_result = _status("--json")
    assert payload_result.exit_code == 0
    assert json.loads(payload_result.stdout) == {
        "session_id": None,
        "project": "proj",
        "phase": None,
        "tokens": 0,
        "turns": 0,
        "last_session": None,
    }


def test_inv_004_07_quiet_preserves_output_and_does_not_suppress_error(
    env, monkeypatch
):
    store, config, _, _ = env
    session = open_session(store, "proj", "design")
    store.add_turn(session.id, "design", "user", "hello", 7)
    regular = _status("--json")
    quiet = _status("--json", "--quiet")
    assert (quiet.exit_code, quiet.stdout, quiet.stderr) == (
        regular.exit_code,
        regular.stdout,
        regular.stderr,
    )

    config["defaults"] = {}
    config["projects"] = {}
    monkeypatch.chdir(env[2].parent)
    expected = "no project specified. Pass --project <name> or run from inside a project directory."
    regular_error = _status()
    quiet_error = _status("-q")
    assert regular_error.exit_code == quiet_error.exit_code == 1
    assert regular_error.stdout == quiet_error.stdout == ""
    assert expected in regular_error.stderr
    assert quiet_error.stderr == regular_error.stderr


def test_inv_004_08_success_exits_zero_without_session_or_graph_writes(env):
    store, _, db_path, graph_writes = env
    session = open_session(store, "proj", "design")
    store.add_turn(session.id, "design", "user", "hello", 7)
    before_session = store.get_session(session.id)
    before_turns = store.get_turns(session.id)

    result = _status()

    assert result.exit_code == 0
    assert result.stderr == ""
    assert result.stdout.startswith("Project: proj\n")
    assert store.get_session(session.id) == before_session
    assert store.get_turns(session.id) == before_turns
    with sqlite3.connect(db_path) as conn:
        assert conn.execute("SELECT COUNT(*) FROM sessions").fetchone()[0] == 1
        assert conn.execute("SELECT COUNT(*) FROM turns").fetchone()[0] == 1
    assert graph_writes == []


def test_inv_004_09_unresolved_project_refuses_with_error(env, monkeypatch):
    _, config, db_path, _ = env
    config["defaults"] = {}
    config["projects"] = {}
    monkeypatch.chdir(db_path.parent)

    result = _status()

    assert result.exit_code == 1
    assert result.stdout == ""
    assert (
        "no project specified. Pass --project <name> or run from inside a project directory."
        in result.stderr
    )
