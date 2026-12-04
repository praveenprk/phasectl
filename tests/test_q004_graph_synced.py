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
    first_graph = nx.node_link_graph(
        json.loads((tmp_path / "graph.json").read_text()),
        directed=True,
        multigraph=True,
        edges="edges",
        name="_node_key",
    )
    second = runner.invoke(app, ["graph", "--rebuild", session["id"]])

    assert first.exit_code == second.exit_code == 0
    second_graph = nx.node_link_graph(
        json.loads((tmp_path / "graph.json").read_text()),
        directed=True,
        multigraph=True,
        edges="edges",
        name="_node_key",
    )
    assert dict(first_graph.nodes(data=True)) == dict(second_graph.nodes(data=True))
    assert sorted(
        (src, dst, tuple(sorted(data.items())))
        for src, dst, data in first_graph.edges(data=True)
    ) == sorted(
        (src, dst, tuple(sorted(data.items())))
        for src, dst, data in second_graph.edges(data=True)
    )
    assert store.get_session(session["id"])["graph_synced"] == 1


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

    assert store.get_session("kept")["graph_synced"] == 0
    assert store.conn.execute("SELECT COUNT(*) FROM sessions").fetchone()[0] == 1
