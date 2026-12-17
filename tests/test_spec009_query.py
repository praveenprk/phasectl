import subprocess

from typer.testing import CliRunner

from phasectl import cli, tools


def query_env(monkeypatch):
    calls = []
    config = {
        "defaults": {"project": "sample"},
        "projects": {"sample": {"index_path": "/indexes/sample"}},
    }
    monkeypatch.setattr(cli, "_load_config", lambda: config)
    monkeypatch.setattr(cli, "_retry_unsynced_graphs", lambda *args: None)
    monkeypatch.setattr(tools.shutil, "which", lambda command: "/usr/bin/codegraph")

    def fake_run(argv, **kwargs):
        calls.append((argv, kwargs))
        return subprocess.CompletedProcess(argv, 0, "Alpha\n\nBeta\n", "")

    monkeypatch.setattr(tools.subprocess, "run", fake_run)
    return CliRunner(), calls


def test_inv_009_01_query_prints_human_matches(monkeypatch):
    runner, calls = query_env(monkeypatch)

    result = runner.invoke(cli.app, ["query", "Alpha"])

    assert result.exit_code == 0
    assert result.stdout == "Alpha\nBeta\n"
    assert calls[0][0] == [
        "codegraph",
        "query",
        "Alpha",
        "--path",
        "/indexes/sample",
    ]


def test_inv_009_02_query_json_passes_flag_and_prints_raw_result(monkeypatch):
    runner, calls = query_env(monkeypatch)

    result = runner.invoke(cli.app, ["query", "Alpha", "--json"])

    assert result.exit_code == 0
    assert result.stdout == "Alpha\n\nBeta\n"
    assert calls[0][0][-1] == "--json"


def test_inv_009_03_query_refuses_missing_stored_index(monkeypatch):
    runner, calls = query_env(monkeypatch)
    config = {
        "defaults": {"project": "sample"},
        "projects": {"sample": {}},
    }
    monkeypatch.setattr(cli, "_load_config", lambda: config)

    result = runner.invoke(cli.app, ["query", "Alpha"])

    assert result.exit_code == 4
    assert (
        result.stderr
        == "no index for sample. run: phasectl index --project sample --path <path>\n"
    )
    assert calls == []


def test_inv_009_03_query_refuses_empty_stored_index(monkeypatch):
    runner, calls = query_env(monkeypatch)
    config = {
        "defaults": {"project": "sample"},
        "projects": {"sample": {"index_path": ""}},
    }
    monkeypatch.setattr(cli, "_load_config", lambda: config)

    result = runner.invoke(cli.app, ["query", "Alpha"])

    assert result.exit_code == 4
    assert result.stderr == (
        "no index for sample. run: phasectl index --project sample --path <path>\n"
    )
    assert calls == []


def test_inv_009_04_query_refuses_nonzero_indexer_result(monkeypatch):
    runner, _ = query_env(monkeypatch)

    monkeypatch.setattr(
        tools.subprocess,
        "run",
        lambda argv, **kwargs: subprocess.CompletedProcess(
            argv, 7, "", "unavailable\n"
        ),
    )
    result = runner.invoke(cli.app, ["query", "Alpha"])

    assert result.exit_code == 4
    assert result.stderr == "[indexer error: unavailable]\n"


def test_inv_009_09_query_refuses_success_output_with_indexer_error_prefix(
    monkeypatch,
):
    runner, _ = query_env(monkeypatch)
    monkeypatch.setattr(
        tools.subprocess,
        "run",
        lambda argv, **kwargs: subprocess.CompletedProcess(
            argv, 0, "[indexer custom result]\n", ""
        ),
    )

    result = runner.invoke(cli.app, ["query", "Alpha"])

    assert result.exit_code == 4
    assert result.stderr == "[indexer custom result]\n"
    assert result.stdout == ""
