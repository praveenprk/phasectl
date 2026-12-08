import json
import subprocess

import pytest
from typer.testing import CliRunner

from phasectl import cli, loose


@pytest.fixture
def loose_env(monkeypatch, tmp_path):
    repo = tmp_path / "repo"
    repo.mkdir()
    subprocess.run(
        ["git", "init", "-b", "main", str(repo)], check=True, capture_output=True
    )
    config = {"defaults": {}, "projects": {"explicit": {"index_path": str(repo)}}}
    monkeypatch.setattr(cli, "_load_config", lambda: config)
    monkeypatch.setattr(cli, "_infer_project_from_cwd", lambda config: None)
    monkeypatch.setattr(cli, "is_git_repo", lambda path: True)
    monkeypatch.setattr(
        cli,
        "loose_collect",
        lambda path, base, progress: {
            "repo": path,
            "current_branch": "topic",
            "base": base,
            "uncommitted": {"dirty": False, "files": [], "count": 0},
            "unmerged": [],
            "stashes": [],
            "unpushed": [],
            "worktrees": [],
        },
    )
    return CliRunner(), repo, config


def test_loose_help_exposes_options_and_defaults(loose_env):
    runner, _, _ = loose_env
    result = runner.invoke(cli.app, ["loose", "--help"])

    assert result.exit_code == 0
    for option in (
        "--project",
        "--path",
        "--base",
        "--json",
        "--synthesize",
        "--quiet",
    ):
        assert option in result.stdout
    assert "Base branch to compare against" in result.stdout


def test_loose_path_takes_precedence_and_json_has_contract_keys(loose_env):
    runner, repo, _ = loose_env
    other = repo.parent / "other"
    other.mkdir()
    result = runner.invoke(cli.app, ["loose", "--path", str(other), "--json"])

    assert result.exit_code == 0
    assert json.loads(result.stdout) == {
        "repo": str(other),
        "current_branch": "topic",
        "base": "main",
        "uncommitted": {"dirty": False, "files": [], "count": 0},
        "unmerged": [],
        "stashes": [],
        "unpushed": [],
        "worktrees": [],
    }


def test_loose_explicit_project_resolution_and_quiet_output(loose_env, monkeypatch):
    runner, repo, _ = loose_env
    seen = []
    original = cli.loose_collect
    monkeypatch.setattr(
        cli,
        "loose_collect",
        lambda path, base, progress: (
            seen.append((path, base))
            or {
                **original(path, base, progress),
                "uncommitted": {"dirty": True, "files": [], "count": 1},
            }
        ),
    )
    result = runner.invoke(cli.app, ["loose", "--project", "explicit", "--quiet"])

    assert result.exit_code == 0
    assert seen == [(str(repo), "main")]
    assert "In flight across" not in result.stdout
    assert "topic" in result.stdout


@pytest.mark.parametrize(
    ("args", "message"),
    [
        ([], "no repo: pass --path"),
        (["--project", "missing"], "no repo: pass --path"),
    ],
)
def test_loose_refuses_when_repo_cannot_resolve(loose_env, args, message):
    runner, _, config = loose_env
    config["projects"] = {}
    result = runner.invoke(cli.app, ["loose", *args])

    assert result.exit_code == 1
    assert message in result.stderr


def test_loose_refuses_non_git_path(loose_env, monkeypatch):
    runner, repo, _ = loose_env
    monkeypatch.setattr(cli, "is_git_repo", lambda path: False)
    result = runner.invoke(cli.app, ["loose", "--path", str(repo)])

    assert result.exit_code == 1
    assert f"not a git repository: {repo}" in result.stderr


def test_synthesis_without_loose_threads_does_not_call_provider(monkeypatch):
    monkeypatch.setattr(
        loose,
        "compress",
        lambda *args, **kwargs: pytest.fail("unexpected provider call"),
    )

    assert (
        loose.synthesize_top_line({"unmerged": [], "stashes": [], "unpushed": []}, {})
        == ""
    )


def test_synthesis_provider_error_returns_empty_line(monkeypatch):
    def provider_error(*args, **kwargs):
        raise RuntimeError("provider unavailable")

    monkeypatch.setattr(loose, "compress", provider_error)
    data = {
        "unmerged": [{"branch": "old-work", "ahead": 1, "last_rel": "3 months ago"}]
    }

    assert loose.synthesize_top_line(data, {}) == ""


def test_loose_missing_api_key_is_successful_and_quiet(loose_env, monkeypatch):
    runner, _, _ = loose_env
    monkeypatch.setattr(cli, "loose_synthesize_top_line", lambda data, config: "")
    monkeypatch.setattr(cli, "_compression_label", lambda config: "stub")
    result = runner.invoke(
        cli.app, ["loose", "--path", str(loose_env[1]), "--synthesize", "--quiet"]
    )

    assert result.exit_code == 0
    assert "In flight across" not in result.stdout
    assert "Most stale:" not in result.stdout
