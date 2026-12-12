import json
from builtins import open as builtin_open

from typer.testing import CliRunner

from phasectl.cli import app
from phasectl.graph import GraphStore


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


def test_graph_json_for_malformed_file_returns_empty_sessions(tmp_path, monkeypatch):
    graph_path = _environment(tmp_path, monkeypatch)
    graph_path.write_text("{not valid json")

    result = CliRunner().invoke(app, ["graph", "--json"])

    assert result.exit_code == 0, result.output
    assert json.loads(result.output) == {"sessions": []}


def test_graph_json_for_unreadable_file_returns_empty_sessions(tmp_path, monkeypatch):
    graph_path = _environment(tmp_path, monkeypatch)

    def unreadable_open(path, *args, **kwargs):
        if path == str(graph_path):
            raise OSError("simulated read failure")
        return builtin_open(path, *args, **kwargs)

    monkeypatch.setattr("builtins.open", unreadable_open)
    graph_path.write_text("{}")

    result = CliRunner().invoke(app, ["graph", "--json"])

    assert result.exit_code == 0, result.output
    assert json.loads(result.output) == {"sessions": []}


def test_graph_human_output_lists_session_then_rfcs_then_decisions(
    tmp_path, monkeypatch
):
    graph_path = _environment(tmp_path, monkeypatch)
    graph = GraphStore(str(graph_path))
    graph.save_session_node("session-1", "proj", "2026-03-14T12:00:00")
    graph.save_rfc("RFC-123", "proj", "in-progress", "Graph output")
    graph.save_decision("DECISION-456", "proj", "Keep output stable")
    graph.link_session_rfc("session-1", "RFC-123")
    graph.link_session_decision("session-1", "DECISION-456")
    graph.close()

    result = CliRunner().invoke(app, ["graph", "--project", "proj"])

    assert result.exit_code == 0, result.output
    assert result.stdout == (
        "Session session-1 (2026-03-14)\n"
        "  RFC: RFC-123 [in-progress] Graph output\n"
        "  DECISION: DECISION-456 Keep output stable\n"
    )
