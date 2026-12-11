import json
import shutil
import sqlite3
import subprocess
from contextlib import closing

import pytest
from typer.testing import CliRunner

from phasectl import api, cli, graph, provider
from phasectl.store import SQLiteStore

INFER_PROJECT_FROM_CWD = cli._infer_project_from_cwd


@pytest.fixture
def check_env(tmp_path, monkeypatch):
    config_dir = tmp_path / "phasectl"
    config_dir.mkdir()
    config_file = config_dir / "config.toml"
    config_file.write_text('[provider]\nbackend = "anthropic"\n')
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(
        cli, "_load_config", lambda: {"provider": {"backend": "anthropic"}}
    )
    monkeypatch.setattr(cli, "list_phases", lambda: ["one"])
    monkeypatch.setattr(cli, "load_phase", lambda name: {})
    monkeypatch.setattr(shutil, "which", lambda command: None)
    monkeypatch.setattr(cli, "_infer_project_from_cwd", lambda config: None)
    monkeypatch.setattr(cli, "key_source", lambda: "not set")
    monkeypatch.setattr(cli, "is_git_repo", lambda path: False)
    runner = CliRunner()
    return runner, config_dir, config_file


def test_check_catches_subsystem_exceptions_and_continues(check_env, monkeypatch):
    runner, _, _ = check_env
    monkeypatch.setattr(
        cli, "key_source", lambda: (_ for _ in ()).throw(ValueError("auth broke"))
    )
    result = runner.invoke(cli.app, ["check", "--json"])
    payload = json.loads(result.stdout)

    assert result.exit_code == 1
    assert payload["checks"][1] == {
        "name": "auth",
        "ok": False,
        "status": "fail",
        "message": "error: auth broke",
    }
    assert [row["name"] for row in payload["checks"]] == [
        "config",
        "auth",
        "db",
        "phases",
        "index",
        "indexer",
        "git",
    ]
    assert payload["checks"][2]["status"] == "ok"


def test_check_does_not_make_api_request_or_write_graph(check_env, monkeypatch):
    runner, _, _ = check_env
    graph_writes = []
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key")

    def fail_if_called(*args, **kwargs):
        pytest.fail("check must not construct an API provider or write to the graph")

    def record_graph_write(*args, **kwargs):
        graph_writes.append((args, kwargs))
        pytest.fail("check must not write to the graph")

    monkeypatch.setattr(api, "get_provider", fail_if_called)
    monkeypatch.setattr(provider, "get_provider", fail_if_called)
    monkeypatch.setattr(cli, "persist_session_graph", record_graph_write)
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
        monkeypatch.setattr(graph.GraphStore, method, record_graph_write)

    result = runner.invoke(cli.app, ["check", "--json"])

    assert result.exit_code == 0
    assert graph_writes == []


def test_inv_006_01_command_entry_retry_may_write_graph(
    check_env, monkeypatch, tmp_path
):
    runner, _, _ = check_env
    config = {
        "defaults": {"project": "project"},
        "storage": {"db_path": str(tmp_path / "sessions.db")},
        "graph": {"path": str(tmp_path / "graph.json")},
    }
    monkeypatch.setattr(cli, "_load_config", lambda: config)
    store = SQLiteStore(config["storage"]["db_path"])
    store.create_session("closed", "project", "design", "2026-01-01T00:00:00")
    store.close_session("closed", "design", "RFC-12 DECISION-3", 0)
    assert store.unsynced_closed_sessions()

    real_persist = api.persist_session_graph
    writes = []
    graph_writes = []

    for method in (
        "save_session_node",
        "save_rfc",
        "save_decision",
        "link_session_rfc",
        "link_session_decision",
    ):
        original = getattr(graph.GraphStore, method)

        def record_graph_write(self, *args, _method=method, _original=original):
            graph_writes.append(_method)
            return _original(self, *args)

        monkeypatch.setattr(graph.GraphStore, method, record_graph_write)

    def record_persist(*args, **kwargs):
        writes.append(args[0])
        return real_persist(*args, **kwargs)

    monkeypatch.setattr(cli, "persist_session_graph", record_persist)
    result = runner.invoke(cli.app, ["check", "--json"])

    assert result.exit_code == 0
    assert writes == ["closed"]
    assert graph_writes == [
        "save_session_node",
        "save_rfc",
        "link_session_rfc",
        "save_decision",
        "link_session_decision",
    ]
    assert store.get_session("closed")["graph_synced"] == 1
    assert "warning: session graph not updated" not in result.output


@pytest.mark.parametrize(
    ("auth_status", "exit_code", "overall"),
    [("fail", 1, False), ("unconfigured", 0, True), ("ok", 0, True)],
)
def test_check_exit_status_follows_result_statuses(
    check_env, monkeypatch, auth_status, exit_code, overall
):
    runner, _, _ = check_env
    monkeypatch.setattr(
        cli,
        "key_source",
        lambda: (
            (_ for _ in ()).throw(RuntimeError("broken"))
            if auth_status == "fail"
            else "not set"
            if auth_status == "unconfigured"
            else "environment"
        ),
    )
    result = runner.invoke(cli.app, ["check", "--json"])

    assert result.exit_code == exit_code
    assert json.loads(result.stdout)["ok"] is overall


def test_check_json_shape_and_ok_semantics(check_env, monkeypatch):
    runner, _, _ = check_env
    monkeypatch.setattr(cli, "_infer_project_from_cwd", lambda config: None)
    result = runner.invoke(cli.app, ["check", "--json"])
    payload = json.loads(result.stdout)

    assert result.exit_code == 0
    assert payload["project"] is None
    assert payload["ok"] is True
    assert len(result.stdout.splitlines()) == 1
    assert all(
        set(row) == {"name", "ok", "status", "message"}
        and row["ok"] is (row["status"] == "ok")
        for row in payload["checks"]
    )


def test_check_human_output_uses_status_markers(check_env, monkeypatch):
    runner, _, _ = check_env
    monkeypatch.setattr(cli, "key_source", lambda: "not set")
    result = runner.invoke(cli.app, ["check"])

    assert result.exit_code == 0
    assert "config:    " in result.stdout and "✓" in result.stdout
    assert "auth:      " in result.stdout and "—" in result.stdout
    assert "git:       " in result.stdout and "—" in result.stdout
    assert len(result.stdout.splitlines()) == 7


def test_check_human_output_uses_each_rows_status_marker(check_env, monkeypatch):
    runner, _, _ = check_env
    monkeypatch.setattr(
        cli, "key_source", lambda: (_ for _ in ()).throw(ValueError("auth broke"))
    )
    result = runner.invoke(cli.app, ["check"])
    lines = {line.split(":", 1)[0]: line for line in result.stdout.splitlines()}

    assert result.exit_code == 1
    assert "✗" in lines["auth"]
    assert "✓" in lines["config"]
    assert "—" in lines["git"]


def test_check_project_falls_back_to_git_repository_basename(
    check_env, monkeypatch, tmp_path
):
    runner, _, _ = check_env
    repo = tmp_path / "sample-repository"
    repo.mkdir()
    config = {"defaults": {}, "projects": {}}
    monkeypatch.setattr(cli, "_load_config", lambda: config)
    monkeypatch.setattr(cli, "_infer_project_from_cwd", INFER_PROJECT_FROM_CWD)
    monkeypatch.chdir(repo)
    subprocess.run(["git", "init", str(repo)], check=True, capture_output=True)

    result = runner.invoke(cli.app, ["check", "--json"])

    assert result.exit_code == 0
    assert json.loads(result.stdout)["project"] == "sample-repository"


def test_check_db_counts_sessions_without_writing_data(check_env, monkeypatch):
    runner, config_dir, _ = check_env
    db_path = config_dir / "sessions.db"
    with sqlite3.connect(db_path) as connection:
        connection.execute(
            """CREATE TABLE sessions (
                id TEXT PRIMARY KEY, project TEXT NOT NULL, created_at TEXT NOT NULL,
                closed_at TEXT, opening_phase TEXT NOT NULL, closing_phase TEXT,
                final_summary TEXT, total_tokens INTEGER DEFAULT 0
            )"""
        )
        connection.executemany(
            """INSERT INTO sessions (id, project, created_at, opening_phase)
               VALUES (?, 'project', 'now', 'phase')""",
            [("a",), ("b",)],
        )
        connection.execute(
            """CREATE TABLE turns (
                id INTEGER PRIMARY KEY AUTOINCREMENT, session_id TEXT NOT NULL,
                phase TEXT NOT NULL, role TEXT NOT NULL, content TEXT NOT NULL,
                token_estimate INTEGER NOT NULL, timestamp TEXT NOT NULL,
                compressed INTEGER NOT NULL DEFAULT 0, origin TEXT
            )"""
        )
    result = runner.invoke(cli.app, ["check", "--json"])
    payload = json.loads(result.stdout)

    assert result.exit_code == 0
    assert "2 sessions" in next(
        row["message"] for row in payload["checks"] if row["name"] == "db"
    )
    with sqlite3.connect(db_path) as connection:
        assert connection.execute("SELECT id FROM sessions ORDER BY id").fetchall() == [
            ("a",),
            ("b",),
        ]
    assert not (config_dir / "graph.json").exists()


def test_check_db_initialization_does_not_write_rows(check_env):
    runner, config_dir, _ = check_env
    db_path = config_dir / "sessions.db"
    assert not db_path.exists()

    result = runner.invoke(cli.app, ["check", "--json"])
    payload = json.loads(result.stdout)
    db_check = next(row for row in payload["checks"] if row["name"] == "db")

    assert result.exit_code == 0
    assert db_check == {
        "name": "db",
        "ok": True,
        "status": "ok",
        "message": "sessions.db (0 sessions)",
    }
    with closing(sqlite3.connect(db_path)) as connection, connection:
        assert connection.execute("SELECT COUNT(*) FROM sessions").fetchone() == (0,)
        assert connection.execute("SELECT COUNT(*) FROM turns").fetchone() == (0,)
    assert not (config_dir / "graph.json").exists()


def test_check_db_migration_does_not_write_session_or_turn_rows(check_env):
    runner, config_dir, _ = check_env
    db_path = config_dir / "sessions.db"
    graph_path = config_dir / "graph.json"
    graph_path.write_text('{"sentinel": "unchanged"}')
    graph_before = graph_path.read_bytes()
    with sqlite3.connect(db_path) as connection:
        connection.execute(
            """CREATE TABLE sessions (
                id TEXT PRIMARY KEY, project TEXT NOT NULL, created_at TEXT NOT NULL,
                closed_at TEXT, opening_phase TEXT NOT NULL, closing_phase TEXT,
                final_summary TEXT, total_tokens INTEGER DEFAULT 0
            )"""
        )
        connection.execute(
            """INSERT INTO sessions
               (id, project, created_at, opening_phase)
               VALUES ('seeded', 'project', 'now', 'phase')"""
        )
        connection.execute(
            """CREATE TABLE turns (
                id INTEGER PRIMARY KEY AUTOINCREMENT, session_id TEXT NOT NULL,
                phase TEXT NOT NULL, role TEXT NOT NULL, content TEXT NOT NULL,
                token_estimate INTEGER NOT NULL, timestamp TEXT NOT NULL,
                compressed INTEGER NOT NULL DEFAULT 0
            )"""
        )
        connection.execute(
            """INSERT INTO turns
               (session_id, phase, role, content, token_estimate, timestamp)
               VALUES ('seeded', 'phase', 'user', 'keep this turn', 3, 'now')"""
        )
        sessions_before = connection.execute(
            "SELECT id, project, created_at, closed_at, opening_phase, closing_phase, "
            "final_summary, total_tokens FROM sessions"
        ).fetchall()
        turns_before = connection.execute(
            "SELECT id, session_id, phase, role, content, token_estimate, timestamp, "
            "compressed FROM turns"
        ).fetchall()

    result = runner.invoke(cli.app, ["check", "--json"])
    payload = json.loads(result.stdout)
    db_check = next(row for row in payload["checks"] if row["name"] == "db")

    assert result.exit_code == 0
    assert db_check["message"] == "sessions.db (1 sessions)"
    with sqlite3.connect(db_path) as connection:
        assert (
            connection.execute(
                "SELECT id, project, created_at, closed_at, opening_phase, closing_phase, "
                "final_summary, total_tokens FROM sessions"
            ).fetchall()
            == sessions_before
        )
        assert (
            connection.execute(
                "SELECT id, session_id, phase, role, content, token_estimate, timestamp, "
                "compressed FROM turns"
            ).fetchall()
            == turns_before
        )
        assert connection.execute(
            "SELECT graph_summary, graph_synced FROM sessions WHERE id = 'seeded'"
        ).fetchone() == (None, 0)
        assert connection.execute(
            "SELECT origin FROM turns WHERE session_id = 'seeded'"
        ).fetchone() == (None,)
        assert {
            row[1] for row in connection.execute("PRAGMA table_info(sessions)")
        } >= {"graph_summary", "graph_synced"}
        assert "origin" in {
            row[1] for row in connection.execute("PRAGMA table_info(turns)")
        }
    assert graph_path.read_bytes() == graph_before


def test_check_db_migration_does_not_write_rows(check_env):
    runner, config_dir, _ = check_env
    db_path = config_dir / "sessions.db"
    with closing(sqlite3.connect(db_path)) as connection, connection:
        connection.execute(
            """CREATE TABLE sessions (
                id TEXT PRIMARY KEY, project TEXT NOT NULL, created_at TEXT NOT NULL,
                closed_at TEXT, opening_phase TEXT NOT NULL, closing_phase TEXT,
                final_summary TEXT, total_tokens INTEGER DEFAULT 0
            )"""
        )
        connection.execute(
            "INSERT INTO sessions (id, project, created_at, opening_phase) "
            "VALUES (?, ?, ?, ?)",
            ("kept", "proj", "2026-01-01", "design"),
        )

    result = runner.invoke(cli.app, ["check", "--json"])
    payload = json.loads(result.stdout)
    db_check = next(row for row in payload["checks"] if row["name"] == "db")

    assert result.exit_code == 0
    assert db_check == {
        "name": "db",
        "ok": True,
        "status": "ok",
        "message": "sessions.db (1 sessions)",
    }
    with sqlite3.connect(db_path) as connection:
        assert connection.execute("SELECT COUNT(*) FROM sessions").fetchone() == (1,)
        assert connection.execute("SELECT id FROM sessions").fetchone() == ("kept",)
        assert connection.execute("SELECT COUNT(*) FROM turns").fetchone() == (0,)


def test_check_project_precedence_and_longest_matching_index(
    check_env, monkeypatch, tmp_path
):
    runner, _, _ = check_env
    root = tmp_path / "projects"
    nested = root / "nested"
    nested.mkdir(parents=True)
    config = {
        "defaults": {"project": "default"},
        "projects": {
            "short": {"index_path": str(root)},
            "long": {"index_path": str(nested)},
        },
    }
    monkeypatch.setattr(cli, "_load_config", lambda: config)
    monkeypatch.chdir(nested)

    explicit = runner.invoke(cli.app, ["check", "--json", "--project", "explicit"])
    assert json.loads(explicit.stdout)["project"] == "explicit"
    configured = runner.invoke(cli.app, ["check", "--json"])
    assert json.loads(configured.stdout)["project"] == "default"

    config["defaults"] = {}
    monkeypatch.setattr(cli, "_infer_project_from_cwd", INFER_PROJECT_FROM_CWD)
    inferred = runner.invoke(cli.app, ["check", "--json"])
    assert json.loads(inferred.stdout)["project"] == "long"
    assert next(
        row for row in json.loads(inferred.stdout)["checks"] if row["name"] == "index"
    )["message"].startswith("long →")


def test_check_unconfigured_conditions_do_not_fail(check_env, monkeypatch):
    runner, _, config_file = check_env
    config_file.unlink()
    monkeypatch.setattr(cli, "_load_config", lambda: {})
    monkeypatch.setattr(cli, "key_source", lambda: "not set")
    monkeypatch.setattr(cli, "get_index_path", lambda project, config: None)
    monkeypatch.setattr(cli, "is_git_repo", lambda path: False)
    monkeypatch.setattr(shutil, "which", lambda command: None)
    monkeypatch.setattr(cli, "_infer_project_from_cwd", lambda config: None)
    result = runner.invoke(cli.app, ["check", "--json"])
    payload = json.loads(result.stdout)
    statuses = {row["name"]: row["status"] for row in payload["checks"]}

    assert result.exit_code == 0
    assert payload["ok"] is True
    assert statuses == {
        "config": "unconfigured",
        "auth": "unconfigured",
        "db": "ok",
        "phases": "ok",
        "index": "unconfigured",
        "indexer": "unconfigured",
        "git": "unconfigured",
    }
