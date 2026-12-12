import subprocess

from typer.testing import CliRunner

from phasectl import cli, tools


def query_env(monkeypatch):
    config = {
        "defaults": {"project": "sample"},
        "projects": {"sample": {"index_path": "/indexes/sample"}},
    }
    monkeypatch.setattr(cli, "_load_config", lambda: config)
    monkeypatch.setattr(cli, "_retry_unsynced_graphs", lambda *args: None)
    monkeypatch.setattr(tools.shutil, "which", lambda command: "/usr/bin/codegraph")
    return CliRunner()


def test_inv_009_05_query_refuses_unavailable_indexer(monkeypatch):
    runner = query_env(monkeypatch)
    monkeypatch.setattr(tools.shutil, "which", lambda command: None)

    def unexpected_run(*args, **kwargs):
        raise AssertionError("an unavailable indexer must not run")

    monkeypatch.setattr(tools.subprocess, "run", unexpected_run)

    result = runner.invoke(cli.app, ["query", "Alpha"])

    assert result.exit_code == 4
    assert result.stderr == "[indexer unavailable — answer from context only]\n"


def test_inv_009_06_query_refuses_subprocess_exception(monkeypatch):
    runner = query_env(monkeypatch)

    def fail_run(*args, **kwargs):
        raise OSError("launch failed")

    monkeypatch.setattr(tools.subprocess, "run", fail_run)

    result = runner.invoke(cli.app, ["query", "Alpha"])

    assert result.exit_code == 4
    assert result.stderr == "[indexer error: launch failed]\n"


def test_inv_009_07_query_refuses_timeout(monkeypatch):
    runner = query_env(monkeypatch)

    def timeout_run(argv, **kwargs):
        raise subprocess.TimeoutExpired(argv, kwargs["timeout"])

    monkeypatch.setattr(tools.subprocess, "run", timeout_run)

    result = runner.invoke(cli.app, ["query", "Alpha"])

    assert result.exit_code == 4
    assert result.stderr == "[indexer timed out]\n"


def test_inv_009_08_query_refuses_nonzero_indexer_exit(monkeypatch):
    runner = query_env(monkeypatch)
    monkeypatch.setattr(
        tools.subprocess,
        "run",
        lambda argv, **kwargs: subprocess.CompletedProcess(
            argv, 7, "", "first line\nindex build failed\n"
        ),
    )

    result = runner.invoke(cli.app, ["query", "Alpha"])

    assert result.exit_code == 4
    assert result.stderr == "[indexer error: index build failed]\n"


def test_inv_009_08_query_reports_return_code_when_stderr_empty(monkeypatch):
    runner = query_env(monkeypatch)
    monkeypatch.setattr(
        tools.subprocess,
        "run",
        lambda argv, **kwargs: subprocess.CompletedProcess(argv, 7, "", ""),
    )

    result = runner.invoke(cli.app, ["query", "Alpha"])

    assert result.exit_code == 4
    assert result.stderr == "[indexer error: 7]\n"
