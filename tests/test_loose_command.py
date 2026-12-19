import json
import re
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


@pytest.fixture
def loose_git_repo(tmp_path):
    repo = tmp_path / "repo"
    repo.mkdir()
    subprocess.run(
        ["git", "init", "-b", "topic", str(repo)], check=True, capture_output=True
    )
    subprocess.run(
        ["git", "-C", str(repo), "config", "user.email", "test@example.com"],
        check=True,
        capture_output=True,
    )
    subprocess.run(
        ["git", "-C", str(repo), "config", "user.name", "Test"],
        check=True,
        capture_output=True,
    )
    (repo / "tracked").write_text("content")
    subprocess.run(
        ["git", "-C", str(repo), "add", "tracked"], check=True, capture_output=True
    )
    subprocess.run(
        ["git", "-C", str(repo), "commit", "-m", "initial"],
        check=True,
        capture_output=True,
    )
    return repo


def test_loose_collect_requested_base_falls_back_to_master(loose_git_repo):
    repo = loose_git_repo
    subprocess.run(
        ["git", "-C", str(repo), "branch", "master"],
        check=True,
        capture_output=True,
    )

    result = loose.collect(str(repo), base="missing")

    assert result["base"] == "master"


def test_loose_collect_default_base_prefers_main_to_master(loose_git_repo):
    repo = loose_git_repo
    subprocess.run(
        ["git", "-C", str(repo), "branch", "main"],
        check=True,
        capture_output=True,
    )
    (repo / "master-only").write_text("distinct commit")
    subprocess.run(
        ["git", "-C", str(repo), "add", "master-only"],
        check=True,
        capture_output=True,
    )
    subprocess.run(
        ["git", "-C", str(repo), "commit", "-m", "master commit"],
        check=True,
        capture_output=True,
    )
    subprocess.run(
        ["git", "-C", str(repo), "branch", "master"],
        check=True,
        capture_output=True,
    )

    result = loose.collect(str(repo))

    assert result["base"] == "main"


def test_loose_collect_uses_requested_base_when_available(loose_git_repo):
    repo = loose_git_repo
    subprocess.run(
        ["git", "-C", str(repo), "branch", "requested-base"],
        check=True,
        capture_output=True,
    )
    subprocess.run(
        ["git", "-C", str(repo), "checkout", "requested-base"],
        check=True,
        capture_output=True,
    )
    (repo / "requested-base-only").write_text("distinct commit")
    subprocess.run(
        ["git", "-C", str(repo), "add", "requested-base-only"],
        check=True,
        capture_output=True,
    )
    subprocess.run(
        ["git", "-C", str(repo), "commit", "-m", "requested base"],
        check=True,
        capture_output=True,
    )
    subprocess.run(
        ["git", "-C", str(repo), "checkout", "topic"],
        check=True,
        capture_output=True,
    )
    (repo / "topic-only").write_text("commit not in requested base")
    subprocess.run(
        ["git", "-C", str(repo), "add", "topic-only"],
        check=True,
        capture_output=True,
    )
    subprocess.run(
        ["git", "-C", str(repo), "commit", "-m", "topic commit"],
        check=True,
        capture_output=True,
    )

    result = loose.collect(str(repo), base="requested-base")

    assert result["base"] == "requested-base"
    assert [branch["branch"] for branch in result["unmerged"]] == ["topic"]


def test_loose_collect_master_falls_back_to_origin_head(loose_git_repo):
    repo = loose_git_repo
    subprocess.run(
        ["git", "-C", str(repo), "update-ref", "refs/remotes/origin/main", "HEAD"],
        check=True,
        capture_output=True,
    )
    subprocess.run(
        [
            "git",
            "-C",
            str(repo),
            "symbolic-ref",
            "refs/remotes/origin/HEAD",
            "refs/remotes/origin/main",
        ],
        check=True,
        capture_output=True,
    )

    result = loose.collect(str(repo), base="missing")

    assert result["base"] == "origin/main"


def test_loose_collect_without_any_base_has_no_unmerged_branches(loose_git_repo):
    result = loose.collect(str(loose_git_repo), base="missing")

    assert result["base"] is None
    assert result["unmerged"] == []


def test_loose_help_exposes_options_and_base_description(loose_env):
    runner, _, _ = loose_env
    result = runner.invoke(cli.app, ["loose", "--help"])
    help_text = re.sub(r"\x1b\[[0-?]*[ -/]*[@-~]", "", result.stdout)

    assert result.exit_code == 0
    for option in (
        "--project",
        "--path",
        "--base",
        "--json",
        "--synthesize",
        "--quiet",
    ):
        assert option in help_text
    assert "Base branch to compare against" in help_text


def test_loose_path_takes_precedence_and_json_has_contract_keys(loose_env, monkeypatch):
    runner, repo, _ = loose_env
    other = repo.parent / "other"
    other.mkdir()
    seen = []
    monkeypatch.setattr(
        cli,
        "loose_collect",
        lambda path, base, progress: (
            seen.append((path, base))
            or {
                "repo": path,
                "current_branch": "topic",
                "base": base,
                "uncommitted": {"dirty": False, "files": [], "count": 0},
                "unmerged": [],
                "stashes": [],
                "unpushed": [],
                "worktrees": [],
            }
        ),
    )
    result = runner.invoke(
        cli.app, ["loose", "--path", str(other), "--project", "explicit", "--json"]
    )

    assert result.exit_code == 0
    assert seen == [(str(other), "main")]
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


def test_loose_option_defaults_use_main_and_human_output(loose_env, monkeypatch):
    runner, repo, _ = loose_env
    seen = []
    original = cli.loose_collect
    monkeypatch.setattr(
        cli,
        "loose_collect",
        lambda path, base, progress: (
            seen.append((path, base)) or original(path, base, progress)
        ),
    )

    result = runner.invoke(cli.app, ["loose", "--project", "explicit"])

    assert result.exit_code == 0
    assert seen == [(str(repo), "main")]
    assert "nothing loose in explicit" in result.stdout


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
    from phasectl import auth, provider

    monkeypatch.delenv("PHASECTL_API_KEY", raising=False)
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.setattr(provider, "get_api_key", lambda: None)
    monkeypatch.setattr(auth, "_has_security_cli", lambda: False)
    monkeypatch.setattr(auth, "_has_secret_tool", lambda: False)
    monkeypatch.setattr(auth, "_read_credentials_file", lambda: "")
    monkeypatch.setattr(
        cli,
        "loose_collect",
        lambda path, base, progress: {
            "repo": path,
            "current_branch": "topic",
            "base": base,
            "uncommitted": {"dirty": False, "files": [], "count": 0},
            "unmerged": [
                {"branch": "old-work", "ahead": 1, "last_rel": "3 months ago"}
            ],
            "stashes": [],
            "unpushed": [],
            "worktrees": [],
        },
    )
    monkeypatch.setattr(cli, "_compression_label", lambda config: "stub")
    result = runner.invoke(
        cli.app, ["loose", "--path", str(loose_env[1]), "--synthesize", "--quiet"]
    )

    assert result.exit_code == 0
    assert "In flight across" not in result.stdout
    assert "Most stale:" not in result.stdout


def test_get_uncommitted_reports_numstat_for_modified_file(monkeypatch):
    outputs = iter(
        [
            " M tracked.txt\n",
            "3\t2\ttracked.txt\n",
        ]
    )
    monkeypatch.setattr(loose, "_run_git", lambda *args: next(outputs))

    result = loose.get_uncommitted("/repo")

    assert result == {
        "dirty": True,
        "count": 1,
        "files": [{"path": "tracked.txt", "added": 3, "removed": 2}],
    }


def test_get_uncommitted_rename_uses_destination_path_with_git_numstat(tmp_path):
    import subprocess

    def git(*args):
        subprocess.run(
            ["git", "-C", str(tmp_path), *args],
            check=True,
            capture_output=True,
            text=True,
        )

    git("init", "-q")
    git("config", "user.email", "test@example.com")
    git("config", "user.name", "Test")
    (tmp_path / "old.txt").write_text("one\ntwo\nthree\nfour\nfive\n")
    git("add", "old.txt")
    git("commit", "-qm", "initial")
    git("mv", "old.txt", "new => name.txt")
    (tmp_path / "new => name.txt").write_text("one\ntwo\nchanged\nfour\nfive\nsix\n")

    result = loose.get_uncommitted(str(tmp_path))

    assert result == {
        "dirty": True,
        "count": 1,
        "files": [{"path": "new => name.txt", "added": 2, "removed": 1}],
    }


def test_get_stashes_returns_only_formatted_rows_and_preserves_subject(monkeypatch):
    monkeypatch.setattr(
        loose,
        "_run_git",
        lambda *args: (
            "stash@{0}|2 days ago|WIP: first change\n"
            "malformed row\n"
            "stash@{1}|3 weeks ago|WIP: second | with remainder\n"
        ),
    )

    result = loose.get_stashes("/repo")

    assert result == [
        {
            "ref": "stash@{0}",
            "age_rel": "2 days ago",
            "subject": "WIP: first change",
        },
        {
            "ref": "stash@{1}",
            "age_rel": "3 weeks ago",
            "subject": "WIP: second | with remainder",
        },
    ]


def test_get_unpushed_reports_no_upstream_and_ahead_branches_only(monkeypatch):
    calls = []

    def run_git(repo, args):
        calls.append((repo, args))
        if args[0] == "for-each-ref":
            return (
                "no-upstream\t\n"
                "ahead-branch\torigin/ahead-branch\n"
                "synced-branch\torigin/synced-branch\n"
            )
        if args[-1] == "origin/ahead-branch..ahead-branch":
            return "3\n"
        if args[-1] == "origin/synced-branch..synced-branch":
            return "0\n"
        raise AssertionError(f"unexpected git arguments: {args}")

    monkeypatch.setattr(loose, "_run_git", run_git)

    result = loose.get_unpushed("/repo")

    assert result == [
        {"branch": "no-upstream", "ahead": 0, "has_upstream": False},
        {"branch": "ahead-branch", "ahead": 3, "has_upstream": True},
    ]
    assert len(calls) == 3
    assert all(repo == "/repo" for repo, _ in calls)


def test_get_worktrees_parses_current_detached_and_additional_entries(
    monkeypatch, tmp_path
):
    current_path = tmp_path / "current"
    additional_path = tmp_path / "additional"
    output = (
        f"worktree {current_path}\n"
        "HEAD abc123\n"
        "branch refs/heads/main\n"
        "\n"
        "worktree /repo/detached\n"
        "HEAD def456\n"
        "detached\n"
        "\n"
        f"worktree {additional_path}\n"
        "HEAD ghi789\n"
        "branch refs/heads/topic\n"
    )
    calls = []

    def run_git(repo, args):
        calls.append((repo, args))
        return output

    monkeypatch.setattr(loose, "_run_git", run_git)

    result = loose.get_worktrees(str(current_path))

    assert result == [
        {"path": str(current_path), "branch": "main", "is_current": True},
        {"path": "/repo/detached", "detached": True, "is_current": False},
        {"path": str(additional_path), "branch": "topic", "is_current": False},
    ]
    assert calls == [(str(current_path), ["worktree", "list", "--porcelain"])]
