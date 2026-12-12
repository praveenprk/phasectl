import tomllib

import pytest
from typer.testing import CliRunner

from phasectl import cli, config


@pytest.fixture
def index_config(tmp_path, monkeypatch):
    config_dir = tmp_path / "phasectl"
    config_dir.mkdir()
    config_file = config_dir / "config.toml"
    config_file.write_text('[tools]\nindexer_command = "stub-indexer"\n')
    monkeypatch.setattr(cli, "get_config_file", lambda: config_file)
    monkeypatch.setattr(config, "get_config_file", lambda: config_file)
    return config_file


def test_inv_007_01_register_only_stores_absolute_path_without_indexing(
    index_config, monkeypatch, tmp_path
):
    project_path = tmp_path / "demo-project"
    project_path.mkdir()

    def fail_if_invoked(*args, **kwargs):
        pytest.fail("register-only must not invoke the configured indexer")

    monkeypatch.setattr(cli, "_run_index", fail_if_invoked)
    result = CliRunner().invoke(
        cli.app,
        [
            "index",
            "--register-only",
            "--project",
            "demo",
            "--path",
            str(project_path),
        ],
    )

    assert result.exit_code == 0, result.output
    assert result.stdout == f"registered: demo → {project_path.resolve()}\n"
    with index_config.open("rb") as config_file:
        config = tomllib.load(config_file)
    assert config["projects"]["demo"]["index_path"] == str(project_path.resolve())


def test_quality_missing_path_refusal_has_no_path_write_or_indexer_call(
    index_config, monkeypatch, tmp_path
):
    missing_path = tmp_path / "missing-project"

    def fail_if_invoked(*args, **kwargs):
        pytest.fail("a missing path refusal must not invoke the configured indexer")

    monkeypatch.setattr(cli, "_run_index", fail_if_invoked)
    original_config = index_config.read_text()
    result = CliRunner().invoke(
        cli.app,
        ["index", "--register-only", "--project", "demo", "--path", str(missing_path)],
    )

    assert result.exit_code == 1
    assert result.stdout == ""
    assert f"Path does not exist: {missing_path}\n" in result.stderr
    assert index_config.read_text() == original_config
