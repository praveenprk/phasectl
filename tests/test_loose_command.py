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


@pytest.mark.parametrize(
    ("refs", "expected_base"),
    [
        (("requested", "master", "origin/main"), "requested"),
        ((None, "master", "origin/main"), "master"),
        ((None, None, "origin/main"), "origin/main"),
        ((None, None, None), None),
    ],
    ids=("requested-base", "master-fallback", "origin-head-fallback", "no-candidate"),
)
def test_loose_json_resolves_base_in_fallback_order(
    loose_env, monkeypatch, refs, expected_base
):
    runner, repo, _ = loose_env
    subprocess.run(
        ["git", "-C", str(repo), "config", "user.email", "test@example.com"],
        check=True,
    )
    subprocess.run(
        ["git", "-C", str(repo), "config", "user.name", "Test"],
        check=True,
    )
    (repo / "tracked").write_text("fixture\n")
    subprocess.run(
        ["git", "-C", str(repo), "add", "tracked"],
        check=True,
    )
    subprocess.run(
        ["git", "-C", str(repo), "commit", "-m", "fixture"],
        check=True,
        capture_output=True,
    )
    subprocess.run(
        ["git", "-C", str(repo), "switch", "-c", "loose-work"],
        check=True,
        capture_output=True,
    )
    (repo / "loose-work").write_text("unmerged\n")
    subprocess.run(["git", "-C", str(repo), "add", "loose-work"], check=True)
    subprocess.run(
        ["git", "-C", str(repo), "commit", "-m", "loose work"],
        check=True,
        capture_output=True,
    )
    requested_ref, master_ref, origin_head = refs
    if requested_ref:
        subprocess.run(
            ["git", "-C", str(repo), "branch", requested_ref, "main"],
            check=True,
            capture_output=True,
        )
    for ref in (requested_ref, master_ref, origin_head):
        if ref and ref.startswith("origin/"):
            subprocess.run(
                [
                    "git",
                    "-C",
                    str(repo),
                    "update-ref",
                    f"refs/remotes/{ref}",
                    "main",
                ],
                check=True,
            )
        elif ref and ref != requested_ref:
            subprocess.run(
                [
                    "git",
                    "-C",
                    str(repo),
                    "branch",
                    ref,
                    "loose-work" if ref == "master" else "main",
                ],
                check=True,
                capture_output=True,
            )
    if origin_head:
        subprocess.run(
            [
                "git",
                "-C",
                str(repo),
                "symbolic-ref",
                "refs/remotes/origin/HEAD",
                f"refs/remotes/{origin_head}",
            ],
            check=True,
        )
    monkeypatch.setattr(cli, "loose_collect", loose.collect)

    result = runner.invoke(
        cli.app, ["loose", "--path", str(repo), "--base", "requested", "--json"]
    )

    assert result.exit_code == 0
    data = json.loads(result.stdout)
    assert data["base"] == expected_base
    if expected_base is None:
        assert data["unmerged"] == []
    elif expected_base == "master":
        assert data["unmerged"] == []
    elif expected_base == "requested":
        assert "loose-work" in [branch["branch"] for branch in data["unmerged"]]
    else:
        assert [branch["branch"] for branch in data["unmerged"]] == ["loose-work"]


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
