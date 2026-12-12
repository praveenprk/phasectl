import json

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
    monkeypatch.setattr("phasectl.cli._retry_unsynced_graphs", lambda: None)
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


def test_graph_human_output_renders_sessions_in_descending_order(tmp_path, monkeypatch):
    graph_path = _environment(tmp_path, monkeypatch)
    graph = GraphStore(str(graph_path))
    graph.save_session_node("older", "proj", "2026-01-01T00:00:00")
    graph.save_session_node("newer", "proj", "2026-02-01T00:00:00")
    graph.save_rfc("RFC-12", "proj", "OPEN", "Add graph tests")
    graph.save_decision("DECISION-7", "proj", "Pin the display contract")
    graph.link_session_rfc("newer", "RFC-12")
    graph.link_session_decision("newer", "DECISION-7")
    graph.close()

    result = CliRunner().invoke(app, ["graph", "--project", "proj"])

    assert result.exit_code == 0, result.output
    assert result.stdout == (
        "Session newer (2026-02-01)\n"
        "  RFC: RFC-12 [OPEN] Add graph tests\n"
        "  DECISION: DECISION-7 Pin the display contract\n"
        "Session older (2026-01-01)\n"
    )


def test_graph_human_output_for_missing_file_reports_no_closed_sessions(
    tmp_path, monkeypatch
):
    graph_path = _environment(tmp_path, monkeypatch)
    assert not graph_path.exists()

    result = CliRunner().invoke(app, ["graph"])

    assert result.exit_code == 0, result.output
    assert result.stdout == (
        "(no sessions closed yet — graph will populate on first `phasectl close`)\n"
    )


def test_graph_human_output_for_existing_empty_graph_prints_empty_graph(
    tmp_path, monkeypatch
):
    graph_path = _environment(tmp_path, monkeypatch)
    graph = GraphStore(str(graph_path))
    graph.save_session_node("elsewhere", "other", "2026-01-01T00:00:00")
    graph.close()
    assert graph_path.exists()

    result = CliRunner().invoke(app, ["graph", "--project", "proj"])

    assert result.exit_code == 0, result.output
    assert result.stdout == "(empty graph)\n"


def test_graph_query_failure_reports_error_and_exits_one(tmp_path, monkeypatch):
    graph_path = _environment(tmp_path, monkeypatch)
    graph_path.write_text(json.dumps({"nodes": [], "edges": []}))

    def fail_query(self, project):
        raise RuntimeError("query exploded")

    monkeypatch.setattr(GraphStore, "get_project_graph", fail_query)

    result = CliRunner().invoke(app, ["graph", "--project", "proj"])

    assert result.exit_code == 1
    assert result.stderr == "Graph query failed: query exploded\n"


def test_graph_malformed_file_reports_error_and_exits_one(tmp_path, monkeypatch):
    graph_path = _environment(tmp_path, monkeypatch)
    graph_path.write_text("{malformed")

    result = CliRunner().invoke(app, ["graph", "--project", "proj"])

    assert result.exit_code == 1
    assert result.stdout == ""
    assert result.stderr.startswith("Graph query failed: ")
    assert "Expecting property name" in result.stderr


def test_graph_store_open_failure_reports_error_and_exits_one(tmp_path, monkeypatch):
    graph_path = _environment(tmp_path, monkeypatch)
    graph_path.write_text("{}")

    def fail_open(self, path=None):
        raise OSError("store unavailable")

    monkeypatch.setattr(GraphStore, "__init__", fail_open)

    result = CliRunner().invoke(app, ["graph", "--project", "proj"])

    assert result.exit_code == 1
    assert result.stdout == ""
    assert result.stderr == "Graph query failed: store unavailable\n"
