import subprocess
import tomllib

from typer.testing import CliRunner

from phasectl import cli


def test_inv_007_01_register_only_stores_path_without_indexer(tmp_path, monkeypatch):
    repo = tmp_path / "project"
    repo.mkdir()
    config_dir = tmp_path / "config" / "phasectl"
    config_dir.mkdir(parents=True)
    config_file = config_dir / "config.toml"
    config_file.write_text('[tools]\nindexer_command = "fake-indexer"\n')
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "config"))
    monkeypatch.setattr(
        cli, "_load_config", lambda: {"tools": {"indexer_command": "fake-indexer"}}
    )
    monkeypatch.setattr(cli, "_retry_unsynced_graphs", lambda: None)
    calls = []
    monkeypatch.setattr(cli, "_run_index", lambda *args: calls.append(args))

    result = CliRunner().invoke(
        cli.app,
        ["index", "--project", "sample", "--path", str(repo), "--register-only"],
    )

    assert result.exit_code == 0
    assert result.stdout == f"registered: sample → {repo}\n"
    assert result.stderr == ""
    assert tomllib.loads(config_file.read_text())["projects"]["sample"][
        "index_path"
    ] == str(repo)
    assert calls == []


def test_inv_007_02_reindex_uses_stored_path_and_exact_subprocess_argv(
    tmp_path, monkeypatch
):
    repo = tmp_path / "project"
    repo.mkdir()
    config_dir = tmp_path / "config" / "phasectl"
    config_dir.mkdir(parents=True)
    config_file = config_dir / "config.toml"
    config_file.write_text(
        '[tools]\nindexer_command = "fake-indexer --option"\n'
        f'[projects.sample]\nindex_path = "{repo}"\n'
    )
    config = {
        "tools": {"indexer_command": "fake-indexer --option"},
        "projects": {"sample": {"index_path": str(repo)}},
    }
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "config"))
    monkeypatch.setattr(cli, "_load_config", lambda: config)
    monkeypatch.setattr(cli, "_retry_unsynced_graphs", lambda: None)
    calls = []

    def run(argv, **kwargs):
        calls.append(argv)
        if argv[1] == "index":
            return subprocess.CompletedProcess(
                argv, 0, stdout="indexed successfully", stderr=""
            )
        return subprocess.CompletedProcess(argv, 1, stdout="", stderr="")

    monkeypatch.setattr(cli.subprocess, "run", run)

    result = CliRunner().invoke(cli.app, ["index", "--project", "sample"])

    assert result.exit_code == 0
    assert result.stdout == "indexed: indexed successfully\n"
    assert result.stderr == (
        f"indexing {repo} via fake-indexer...\nstoring index path in config...\n"
    )
    assert tomllib.loads(config_file.read_text())["projects"]["sample"][
        "index_path"
    ] == str(repo)
    assert calls == [
        ["fake-indexer", "index", str(repo)],
        ["fake-indexer", "status", str(repo), "--json"],
    ]


def test_inv_007_02_uses_successful_status_json_summary(tmp_path, monkeypatch):
    repo = tmp_path / "project"
    repo.mkdir()
    config = {
        "tools": {"indexer_command": "fake-indexer"},
        "projects": {"sample": {"index_path": str(repo)}},
    }
    monkeypatch.setattr(cli, "_load_config", lambda: config)
    monkeypatch.setattr(cli, "_retry_unsynced_graphs", lambda: None)
    calls = []

    def run(argv, **kwargs):
        calls.append(argv)
        if argv[1] == "index":
            return subprocess.CompletedProcess(argv, 0, stdout="fallback", stderr="")
        return subprocess.CompletedProcess(
            argv, 0, stdout='{"nodeCount": 12, "fileCount": 3}', stderr=""
        )

    monkeypatch.setattr(cli.subprocess, "run", run)

    result = CliRunner().invoke(cli.app, ["index", "--project", "sample"])

    assert result.exit_code == 0
    assert result.stdout == "indexed: 12 nodes across 3 files\n"
    assert calls == [
        ["fake-indexer", "index", str(repo)],
        ["fake-indexer", "status", str(repo), "--json"],
    ]
