"""SPEC-005 — `switch`: change the active session phase."""

from unittest.mock import Mock

import pytest
from typer.testing import CliRunner

from phasectl import api
from phasectl.cli import app
from phasectl.graph import GraphStore
from phasectl.phases import load_phase
from phasectl.session import open_session
from phasectl.store import SQLiteStore


@pytest.fixture
def env(tmp_path, monkeypatch):
    db_path = tmp_path / "sessions.db"
    store = SQLiteStore(str(db_path))
    repo = tmp_path / "repo"
    repo.mkdir()
    config = {
        "defaults": {"project": "proj"},
        "storage": {"db_path": str(db_path)},
        "projects": {"proj": {"index_path": str(repo)}},
    }
    monkeypatch.setattr("phasectl.cli._load_config", lambda: config)
    graph = Mock()
    monkeypatch.setattr("phasectl.cli.persist_session_graph", graph)
    return store, graph


def _switch(*args):
    return CliRunner().invoke(app, ["switch", *args])


def test_inv_005_01_02_success_persists_phase_without_turns_or_graph(env, monkeypatch):
    store, graph = env
    for method in (
        "__init__",
        "_save",
        "save_session_node",
        "save_rfc",
        "save_decision",
        "save_symbol",
        "_add_edge",
        "link_session_rfc",
        "link_session_decision",
        "link_session_symbol",
    ):
        monkeypatch.setattr(
            GraphStore,
            method,
            lambda *args, **kwargs: pytest.fail(
                f"switch handler must not write to graph ({method})"
            ),
        )
    session = open_session(store, "proj", "design")
    store.add_turn(session.id, "design", "user", "existing", 1)
    turns_before = store.get_turns(session.id)

    result = _switch("--phase", "impl")

    assert result.exit_code == 0, result.output
    assert store.get_session(session.id)["closing_phase"] == "impl"
    active_session = store.get_active_session("proj")
    assert active_session is not None
    assert active_session["id"] == session.id
    assert active_session["closed_at"] is None
    assert store.get_turns(session.id) == turns_before
    graph.assert_not_called()


def test_inv_005_02_command_entry_retry_may_write_graph(env, monkeypatch, tmp_path):
    store, _ = env
    config = {
        "defaults": {"project": "proj"},
        "storage": {"db_path": str(tmp_path / "sessions.db")},
        "graph": {"path": str(tmp_path / "graph.json")},
    }
    monkeypatch.setattr("phasectl.cli._load_config", lambda: config)
    monkeypatch.setattr("phasectl.cli.persist_session_graph", api.persist_session_graph)
    session = open_session(store, "proj", "design")
    store.close_session(session.id, "review", "RFC-12 DECISION-3", 0)
    assert store.unsynced_closed_sessions()

    graph_writes = []
    for method in (
        "save_session_node",
        "save_rfc",
        "save_decision",
        "link_session_rfc",
        "link_session_decision",
    ):
        original = getattr(GraphStore, method)

        def record_graph_write(self, *args, _method=method, _original=original):
            graph_writes.append(_method)
            return _original(self, *args)

        monkeypatch.setattr(GraphStore, method, record_graph_write)

    result = _switch("--phase", "impl")

    assert result.exit_code == 3
    assert store.get_session(session.id)["graph_synced"] == 1
    assert graph_writes == [
        "save_session_node",
        "save_rfc",
        "link_session_rfc",
        "save_decision",
        "link_session_decision",
    ]
    assert not store.get_turns(session.id)
    assert not store.get_active_session("proj")


def test_inv_005_03_no_active_session_refuses_without_update(env):
    store, _ = env
    result = _switch("--phase", "impl")

    assert result.exit_code == 3
    assert "No active session. Run 'phasectl start' first." in result.stderr
    assert store.get_active_session("proj") is None


def test_inv_005_03_closed_session_closing_phase_is_unchanged(env):
    store, _ = env
    session = open_session(store, "proj", "design")
    store.close_session(session.id, "review", None, 0)
    closed_at = store.get_session(session.id)["closed_at"]

    result = _switch("--phase", "impl")

    assert result.exit_code == 3
    assert store.get_session(session.id)["closing_phase"] == "review"
    assert store.get_session(session.id)["closed_at"] == closed_at


def test_switch_no_active_session_precedes_unknown_phase_without_update(env):
    store, _ = env
    session = open_session(store, "proj", "design")
    store.close_session(session.id, "review", None, 0)

    result = _switch("--phase", "unknown")

    assert result.exit_code == 3
    assert "No active session. Run 'phasectl start' first." in result.stderr
    assert "Phase 'unknown' not found." not in result.stderr
    assert store.get_session(session.id)["closing_phase"] == "review"


def test_inv_005_04_unknown_phase_refuses_with_sorted_names_without_update(env):
    store, _ = env
    session = open_session(store, "proj", "design")

    result = _switch("--phase", "unknown")

    assert result.exit_code == 1
    assert "Phase 'unknown' not found. Available phases: " in result.stderr
    names = result.stderr.rsplit(": ", maxsplit=1)[-1].strip().split(", ")
    assert names == sorted(names)
    assert store.get_session(session.id)["closing_phase"] is None


def test_inv_005_05_success_confirmation_reports_phase_budget_and_prompt(env):
    store, _ = env
    open_session(store, "proj", "design")
    phase = load_phase("impl")

    result = _switch("--phase", "impl")

    assert result.exit_code == 0, result.output
    assert result.stdout == ""
    assert (
        f"Switched to impl. Budget: {phase.token_budget} tokens.\n"
        f"[impl] {phase.system_prompt[:150]}..."
    ) in result.stderr


def test_inv_005_05_quiet_suppresses_success_confirmation(env):
    store, _ = env
    open_session(store, "proj", "design")

    result = _switch("--phase", "impl", "--quiet")

    assert result.exit_code == 0, result.output
    assert result.stderr == ""


def test_inv_005_05_short_quiet_suppresses_success_confirmation(env):
    store, _ = env
    open_session(store, "proj", "design")

    result = _switch("--phase", "impl", "-q")

    assert result.exit_code == 0, result.output
    assert result.stdout == ""
    assert result.stderr == ""
