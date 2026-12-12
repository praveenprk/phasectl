import json
import sqlite3
import sys

import networkx as nx
from typer.testing import CliRunner

from phasectl.cli import app
from phasectl.store import SQLiteStore


def _closed_session(store, session_id="session-1"):
    store.create_session(session_id, "proj", "design", "2026-01-01T00:00:00")
    store.close_session(session_id, "design", "RFC-12 DECISION-3", 0)
    return store.get_session(session_id)


def _active_session(store, session_id="active-1", content="RFC-42 DECISION-123"):
    store.create_session(session_id, "proj", "design", "2026-01-01T00:00:00")
    store.add_turn(
        session_id=session_id,
        phase="design",
        role="user",
        content=content,
        token_estimate=1,
        origin="user",
    )
    return store.get_session(session_id)


def _graph(tmp_path):
    return nx.node_link_graph(
        json.loads((tmp_path / "graph.json").read_text()),
        directed=True,
        multigraph=True,
        edges="edges",
        name="_node_key",
    )


def _environment(tmp_path, monkeypatch):
    store = SQLiteStore(str(tmp_path / "sessions.db"))
    config = {
        "defaults": {"project": "proj"},
        "storage": {"db_path": str(tmp_path / "sessions.db")},
        "graph": {"path": str(tmp_path / "graph.json")},
    }
    monkeypatch.setattr("phasectl.cli._load_config", lambda: config)
    return store, config


def _failed_persist(*args):
    print("warning: session graph not updated: OSError: simulated", file=sys.stderr)
    return False


def test_failed_graph_write_leaves_graph_synced_zero_and_warns(tmp_path, monkeypatch):
    store, _ = _environment(tmp_path, monkeypatch)
    session = _closed_session(store)
    monkeypatch.setattr("phasectl.cli.persist_session_graph", _failed_persist)

    result = CliRunner().invoke(app, ["status"])

    assert result.exit_code == 0
    assert store.get_session(session["id"])["graph_synced"] == 0
    assert "warning: session graph not updated" in result.output


def test_next_command_retries_and_marks_graph_synced(tmp_path, monkeypatch):
    store, _ = _environment(tmp_path, monkeypatch)
    session = _closed_session(store)
    monkeypatch.setattr("phasectl.cli.persist_session_graph", lambda *args: True)

    result = CliRunner().invoke(app, ["status"])

    assert result.exit_code == 0
    assert store.get_session(session["id"])["graph_synced"] == 1


def test_retry_failure_warns_without_blocking_command(tmp_path, monkeypatch):
    store, _ = _environment(tmp_path, monkeypatch)
    _closed_session(store)
    monkeypatch.setattr("phasectl.cli.persist_session_graph", _failed_persist)

    result = CliRunner().invoke(app, ["status"])

    assert result.exit_code == 0
    assert "warning: session graph not updated" in result.output


def test_graph_rebuild_session_is_idempotent(tmp_path, monkeypatch):
    store, _ = _environment(tmp_path, monkeypatch)
    session = _closed_session(store)
    runner = CliRunner()
    first = runner.invoke(app, ["graph", "--rebuild", session["id"]])
    first_graph = _graph(tmp_path)
    second = runner.invoke(app, ["graph", "--rebuild", session["id"]])

    assert first.exit_code == second.exit_code == 0
    second_graph = _graph(tmp_path)
    assert dict(first_graph.nodes(data=True)) == dict(second_graph.nodes(data=True))
    assert sorted(
        (src, dst, tuple(sorted(data.items())))
        for src, dst, data in first_graph.edges(data=True)
    ) == sorted(
        (src, dst, tuple(sorted(data.items())))
        for src, dst, data in second_graph.edges(data=True)
    )
    assert store.get_session(session["id"])["graph_synced"] == 1


def test_graph_rebuild_without_session_rebuilds_all_closed_sessions(
    tmp_path, monkeypatch
):
    store, _ = _environment(tmp_path, monkeypatch)
    monkeypatch.setattr("phasectl.cli._retry_unsynced_graphs", lambda: None)
    sessions = [
        _closed_session(store, "session-1"),
        _closed_session(store, "session-2"),
    ]

    result = CliRunner().invoke(app, ["graph", "--rebuild"])

    assert result.exit_code == 0, result.output
    graph = _graph(tmp_path)
    for session in sessions:
        assert f"session:{session['id']}" in graph
        assert store.get_session(session["id"])["graph_synced"] == 1


def test_graph_rebuild_failure_attempts_later_session_and_exits_one(
    tmp_path, monkeypatch
):
    store, _ = _environment(tmp_path, monkeypatch)
    monkeypatch.setattr("phasectl.cli._retry_unsynced_graphs", lambda: None)
    failed = _closed_session(store, "session-1")
    later = _closed_session(store, "session-2")
    attempts = []

    def fail_first_session(session_id, *args):
        attempts.append(session_id)
        return session_id != failed["id"]

    monkeypatch.setattr("phasectl.cli.persist_session_graph", fail_first_session)

    result = CliRunner().invoke(app, ["graph", "--rebuild"])

    assert result.exit_code == 1
    assert str(tmp_path / "graph.json") in result.stderr
    assert (
        "Repair or remove it, then rerun `phasectl graph --rebuild`." in result.stderr
    )
    assert attempts.index(failed["id"]) < attempts.index(later["id"])
    assert store.get_session(failed["id"])["graph_synced"] == 0
    assert store.get_session(later["id"])["graph_synced"] == 1


def test_close_marks_graph_synced_and_stores_graph_summary(tmp_path, monkeypatch):
    store, _ = _environment(tmp_path, monkeypatch)
    session = _active_session(store)

    result = CliRunner().invoke(app, ["close"])

    assert result.exit_code == 0, result.output
    stored = store.get_session(session["id"])
    assert stored["graph_synced"] == 1
    assert stored["graph_summary"].startswith("SNAPSHOT ")
    assert "DECISION-123" in stored["graph_summary"]


def test_rebuild_after_summarize_uses_the_close_snapshot(tmp_path, monkeypatch):
    store, _ = _environment(tmp_path, monkeypatch)
    session = _active_session(store)
    monkeypatch.setattr(
        "phasectl.cli.api_compress",
        lambda *args, **kwargs: "MODEL ONLY: RFC-999 DECISION-999",
    )
    runner = CliRunner()

    closed = runner.invoke(app, ["close", "--summarize"])
    assert closed.exit_code == 0, closed.output
    closing_graph = _graph(tmp_path)
    assert "decision:DECISION-123" in closing_graph
    assert "rfc:RFC-42" in closing_graph
    assert "decision:DECISION-999" not in closing_graph
    assert "rfc:RFC-999" not in closing_graph
    assert "MODEL ONLY" in store.get_session(session["id"])["final_summary"]

    rebuilt = runner.invoke(app, ["graph", "--rebuild", session["id"]])

    assert rebuilt.exit_code == 0, rebuilt.output
    rebuilt_graph = _graph(tmp_path)
    assert dict(rebuilt_graph.nodes(data=True)) == dict(closing_graph.nodes(data=True))
    assert sorted(
        (src, dst, tuple(sorted(data.items())))
        for src, dst, data in rebuilt_graph.edges(data=True)
    ) == sorted(
        (src, dst, tuple(sorted(data.items())))
        for src, dst, data in closing_graph.edges(data=True)
    )
    assert "decision:DECISION-999" not in rebuilt_graph


def test_graph_rebuild_unknown_session_reports_it(tmp_path, monkeypatch):
    _environment(tmp_path, monkeypatch)

    result = CliRunner().invoke(app, ["graph", "--rebuild", "missing-session"])

    assert result.exit_code == 1
    assert "Session not found: missing-session" in result.stderr


def test_graph_rebuild_open_session_reports_it(tmp_path, monkeypatch):
    store, _ = _environment(tmp_path, monkeypatch)
    session = _active_session(store)

    result = CliRunner().invoke(app, ["graph", "--rebuild", session["id"]])

    assert result.exit_code == 1
    assert session["id"] in result.stderr
    assert "not closed" in result.stderr


def test_migration_adds_graph_synced_without_losing_rows(tmp_path):
    path = tmp_path / "old.db"
    conn = sqlite3.connect(path)
    conn.execute(
        """CREATE TABLE sessions (
            id TEXT PRIMARY KEY, project TEXT NOT NULL, created_at TEXT NOT NULL,
            closed_at TEXT, opening_phase TEXT NOT NULL, closing_phase TEXT,
            final_summary TEXT, total_tokens INTEGER DEFAULT 0
        )"""
    )
    conn.execute(
        "INSERT INTO sessions (id, project, created_at, opening_phase) VALUES (?, ?, ?, ?)",
        ("kept", "proj", "2026-01-01", "design"),
    )
    conn.commit()
    conn.close()

    store = SQLiteStore(str(path))

    session = store.get_session("kept")
    assert session["graph_synced"] == 0
    assert session["graph_summary"] is None
    assert store.conn.execute("SELECT COUNT(*) FROM sessions").fetchone()[0] == 1
