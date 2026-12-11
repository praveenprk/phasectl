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
    _environment(tmp_path, monkeypatch)
    store = SQLiteStore(str(tmp_path / "sessions.db"))
    for session_id in ("closed-1", "closed-2"):
        store.create_session(session_id, "proj", "design", "2026-01-01T00:00:00")
        store.close_session(session_id, "design", "summary", 0)
    store.create_session("open", "proj", "design", "2026-01-01T00:00:00")
    store.conn.close()
    monkeypatch.setattr("phasectl.cli._retry_unsynced_graphs", lambda: None)
    attempted = []
    monkeypatch.setattr(
        "phasectl.cli._rebuild_session_graph",
        lambda _store, session, _config: attempted.append(session["id"]) or True,
    )

    result = CliRunner().invoke(app, ["graph", "--rebuild"])

    assert result.exit_code == 0, result.output
    assert set(attempted) == {"closed-1", "closed-2"}


def test_graph_rebuild_reports_failure_and_attempts_subsequent_sessions(
    tmp_path, monkeypatch
):
    _environment(tmp_path, monkeypatch)
    store = SQLiteStore(str(tmp_path / "sessions.db"))
    for session_id in ("failed", "subsequent"):
        store.create_session(session_id, "proj", "design", "2026-01-01T00:00:00")
        store.close_session(session_id, "design", "summary", 0)
    store.conn.close()
    monkeypatch.setattr("phasectl.cli._retry_unsynced_graphs", lambda: None)
    attempted = []
    save_session_node = GraphStore.save_session_node

    def save_node(graph, session_id, project, created_at):
        attempted.append(session_id)
        if session_id == "failed":
            raise OSError("simulated")
        return save_session_node(graph, session_id, project, created_at)

    monkeypatch.setattr(GraphStore, "save_session_node", save_node)

    result = CliRunner().invoke(app, ["graph", "--rebuild"])

    assert result.exit_code == 1
    assert "warning: session graph not updated: OSError: simulated" in result.stderr
    assert attempted == ["failed", "subsequent"]


def test_graph_rebuild_reports_false_result_and_attempts_subsequent_sessions(
    tmp_path, monkeypatch
):
    _environment(tmp_path, monkeypatch)
    store = SQLiteStore(str(tmp_path / "sessions.db"))
    for session_id in ("failed", "subsequent"):
        store.create_session(session_id, "proj", "design", "2026-01-01T00:00:00")
        store.close_session(session_id, "design", "summary", 0)
    store.conn.close()
    monkeypatch.setattr("phasectl.cli._retry_unsynced_graphs", lambda: None)
    attempted = []

    def rebuild(_store, session, _config):
        attempted.append(session["id"])
        return session["id"] != "failed"

    monkeypatch.setattr("phasectl.cli._rebuild_session_graph", rebuild)

    result = CliRunner().invoke(app, ["graph", "--rebuild"])

    assert result.exit_code == 1
    assert "warning: session graph not updated: failed" in result.stderr
    assert attempted == ["failed", "subsequent"]
