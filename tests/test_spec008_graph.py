import json

from typer.testing import CliRunner

from phasectl.cli import app
from phasectl.graph import GraphStore
from phasectl.store import SQLiteStore


def _environment(tmp_path, monkeypatch):
    graph_path = tmp_path / "graph.json"
    config = {
        "defaults": {"project": "proj"},
        "storage": {"db_path": str(tmp_path / "sessions.db")},
        "graph": {"path": str(graph_path)},
    }
    monkeypatch.setattr("phasectl.cli._load_config", lambda: config)
    return graph_path


def test_graph_json_filters_project_and_orders_sessions_descending(
    tmp_path, monkeypatch
):
    graph_path = _environment(tmp_path, monkeypatch)
    graph = GraphStore(str(graph_path))
    graph.save_session_node("older", "proj", "2026-01-01T00:00:00")
    graph.save_session_node("newer", "proj", "2026-02-01T00:00:00")
    graph.save_session_node("other-project", "elsewhere", "2026-03-01T00:00:00")
    graph.close()

    result = CliRunner().invoke(app, ["graph", "--project", "proj", "--json"])

    assert result.exit_code == 0, result.output
    assert json.loads(result.output) == {
        "sessions": [
            {
                "id": "newer",
                "created_at": "2026-02-01T00:00:00",
                "rfcs": [],
                "decisions": [],
            },
            {
                "id": "older",
                "created_at": "2026-01-01T00:00:00",
                "rfcs": [],
                "decisions": [],
            },
        ]
    }


def test_graph_json_for_missing_file_returns_empty_sessions(tmp_path, monkeypatch):
    graph_path = _environment(tmp_path, monkeypatch)
    assert not graph_path.exists()

    result = CliRunner().invoke(app, ["graph", "--json"])

    assert result.exit_code == 0, result.output
    assert json.loads(result.output) == {"sessions": []}


def test_graph_rebuild_without_session_attempts_all_closed_sessions(
    tmp_path, monkeypatch
):
    store = SQLiteStore(str(tmp_path / "sessions.db"))
    config = {
        "defaults": {"project": "proj"},
        "storage": {"db_path": str(tmp_path / "sessions.db")},
        "graph": {"path": str(tmp_path / "graph.json")},
    }
    monkeypatch.setattr("phasectl.cli._load_config", lambda: config)
    monkeypatch.setattr("phasectl.cli._retry_unsynced_graphs", lambda: None)
    for session_id in ("first", "second"):
        store.create_session(session_id, "proj", "design", "2026-01-01T00:00:00")
        store.close_session(session_id, "design", "RFC-12 DECISION-3", 0)
    store.create_session("open", "proj", "design", "2026-01-01T00:00:00")
    attempted = []

    def rebuild(store, session, config):
        attempted.append(session["id"])
        return True

    monkeypatch.setattr("phasectl.cli._rebuild_session_graph", rebuild)
    try:
        result = CliRunner().invoke(app, ["graph", "--rebuild"])

        assert result.exit_code == 0, result.output
        assert set(attempted) == {"first", "second"}
        assert len(attempted) == 2
    finally:
        store.conn.close()


def test_graph_rebuild_failure_reports_and_attempts_subsequent_sessions(
    tmp_path, monkeypatch
):
    store = SQLiteStore(str(tmp_path / "sessions.db"))
    config = {
        "defaults": {"project": "proj"},
        "storage": {"db_path": str(tmp_path / "sessions.db")},
        "graph": {"path": str(tmp_path / "graph.json")},
    }
    monkeypatch.setattr("phasectl.cli._load_config", lambda: config)
    monkeypatch.setattr("phasectl.cli._retry_unsynced_graphs", lambda: None)
    for session_id in ("first", "second", "third"):
        store.create_session(session_id, "proj", "design", "2026-01-01T00:00:00")
        store.close_session(session_id, "design", "RFC-12 DECISION-3", 0)
    attempted = []

    class FailingGraphStore:
        def save_session_node(self, session_id, project, created_at):
            attempted.append(session_id)
            if session_id == "first":
                raise RuntimeError("unavailable")

        def save_rfc(self, *args):
            pass

        def link_session_rfc(self, *args):
            pass

        def save_decision(self, *args):
            pass

        def link_session_decision(self, *args):
            pass

        def close(self):
            pass

    monkeypatch.setattr(
        "phasectl.api._get_graph_store", lambda config: FailingGraphStore()
    )
    try:
        result = CliRunner().invoke(app, ["graph", "--rebuild"])

        assert result.exit_code == 1
        assert (
            result.output.count(
                "warning: session graph not updated: RuntimeError: unavailable"
            )
            == 1
        )
        assert attempted == ["first", "second", "third"]
    finally:
        store.conn.close()


def test_graph_rebuild_all_excludes_sessions_without_closed_at(tmp_path, monkeypatch):
    store = SQLiteStore(str(tmp_path / "sessions.db"))
    config = {
        "defaults": {"project": "proj"},
        "storage": {"db_path": str(tmp_path / "sessions.db")},
        "graph": {"path": str(tmp_path / "graph.json")},
    }
    monkeypatch.setattr("phasectl.cli._load_config", lambda: config)
    monkeypatch.setattr("phasectl.cli._retry_unsynced_graphs", lambda: None)
    store.create_session("open", "proj", "design", "2026-01-01T00:00:00")

    try:
        assert store.closed_sessions() == []
        result = CliRunner().invoke(app, ["graph", "--rebuild"])

        assert result.exit_code == 0, result.output
        assert "warning:" not in result.output
    finally:
        store.conn.close()
