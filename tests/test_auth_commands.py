"""Focused command tests for SPEC-011 — `auth` key management."""

import getpass
import os

import pytest
from typer.testing import CliRunner

from phasectl import auth
from phasectl.cli import app


@pytest.fixture(autouse=True)
def avoid_startup_graph_retries(monkeypatch):
    monkeypatch.setattr("phasectl.cli._retry_unsynced_graphs", lambda: None)


@pytest.fixture
def auth_env(tmp_path, monkeypatch):
    config_dir = tmp_path / "config"
    monkeypatch.setenv("XDG_CONFIG_HOME", str(config_dir))
    monkeypatch.delenv("PHASECTL_API_KEY", raising=False)
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    return config_dir / "phasectl"


def _invoke(command):
    return CliRunner().invoke(app, ["auth", *command])


def test_environment_key_precedence_over_environment_and_stored_keys(
    monkeypatch,
):
    monkeypatch.setenv("PHASECTL_API_KEY", "phasectl-environment-key")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "anthropic-environment-key")
    monkeypatch.setattr(auth, "_has_security_cli", lambda: False)
    monkeypatch.setattr(auth, "_has_secret_tool", lambda: False)
    monkeypatch.setattr(auth, "_read_credentials_file", lambda: None)

    assert auth.get_api_key() == "phasectl-environment-key"
    assert auth.key_source() == "environment ($PHASECTL_API_KEY)"

    monkeypatch.delenv("PHASECTL_API_KEY")
    assert auth.get_api_key() == "anthropic-environment-key"
    assert auth.key_source() == "environment ($ANTHROPIC_API_KEY)"

    monkeypatch.delenv("ANTHROPIC_API_KEY")
    assert auth.get_api_key() is None
    assert auth.key_source() == "not set"

    monkeypatch.setenv("ANTHROPIC_API_KEY", "anthropic-environment-key")
    monkeypatch.setenv("PHASECTL_API_KEY", "phasectl-environment-key")
    monkeypatch.setattr(auth, "_has_security_cli", lambda: True)
    monkeypatch.setattr(auth, "_keychain_get", lambda: "stored-key")
    assert auth.get_api_key() == "phasectl-environment-key"
    assert auth.key_source() == "environment ($PHASECTL_API_KEY)"


@pytest.mark.parametrize(
    ("platform", "secret_tool_available"),
    [
        ("linux", True),
        ("darwin", False),
    ],
)
def test_environment_key_precedence_over_other_stored_backends(
    monkeypatch, platform, secret_tool_available
):
    monkeypatch.setenv("PHASECTL_API_KEY", "environment-test-key")
    monkeypatch.setattr(auth.sys, "platform", platform)
    monkeypatch.setattr(auth, "_has_security_cli", lambda: False)
    monkeypatch.setattr(auth, "_has_secret_tool", lambda: secret_tool_available)
    monkeypatch.setattr(auth, "_keychain_get", lambda: None)
    monkeypatch.setattr(auth, "_secret_service_get", lambda: "stored-test-key")
    monkeypatch.setattr(auth, "_read_credentials_file", lambda: "stored-test-key")

    assert auth.get_api_key() == "environment-test-key"
    assert auth.key_source() == "environment ($PHASECTL_API_KEY)"


def test_auth_set_uses_hidden_prompt_and_stores_without_echoing(auth_env, monkeypatch):
    prompted = []
    stored = []
    monkeypatch.setattr(
        getpass, "getpass", lambda prompt: prompted.append(prompt) or "dummy-test-key"
    )
    monkeypatch.setattr(
        "phasectl.cli.save_api_key",
        lambda key: stored.append(key) or str(auth_env / "credentials"),
    )

    result = _invoke(["set"])

    assert result.exit_code == 0
    assert prompted == ["API key: "]
    assert stored == ["dummy-test-key"]
    assert result.stdout == f"key stored at {auth_env / 'credentials'}\n"
    assert "dummy-test-key" not in result.stdout + result.stderr


def test_secret_service_store_passes_key_on_stdin_and_auth_set_does_not_echo(
    auth_env, monkeypatch
):
    monkeypatch.setattr(auth.sys, "platform", "linux")
    monkeypatch.setattr(auth, "_has_security_cli", lambda: False)
    monkeypatch.setattr(auth, "_has_secret_tool", lambda: True)
    monkeypatch.setattr(getpass, "getpass", lambda _: "  secret-test-key \n")
    calls = []
    subprocess_output = []

    def run(argv, **kwargs):
        calls.append((argv, kwargs))
        result = auth.subprocess.CompletedProcess(argv, 0, stdout="", stderr="")
        subprocess_output.append(result.stdout + result.stderr)
        return result

    monkeypatch.setattr(auth.subprocess, "run", run)

    result = _invoke(["set"])

    assert result.exit_code == 0
    assert result.stdout == "key stored in freedesktop secret-service\n"
    assert result.stderr == ""
    assert "secret-test-key" not in result.stdout + result.stderr
    assert len(calls) == 1
    argv, kwargs = calls[0]
    assert argv == [
        "secret-tool",
        "store",
        "--label",
        "phasectl API key",
        "service",
        "phasectl",
        "key",
        "api_key",
    ]
    assert kwargs["input"] == "secret-test-key"
    assert kwargs["capture_output"] is True
    assert kwargs["text"] is True
    assert "secret-test-key" not in " ".join(argv)
    assert "secret-test-key" not in "".join(subprocess_output)


@pytest.mark.parametrize(
    ("prompt_result", "expected_stderr"),
    [
        ("", "phasectl: no key entered.\n"),
        (EOFError, "\n"),
        (KeyboardInterrupt, "\n"),
    ],
)
def test_auth_set_refuses_empty_or_cancelled_input(
    monkeypatch, prompt_result, expected_stderr
):
    def prompt(_):
        if isinstance(prompt_result, type) and issubclass(prompt_result, BaseException):
            raise prompt_result
        return prompt_result

    monkeypatch.setattr(getpass, "getpass", prompt)
    monkeypatch.setattr(
        "phasectl.cli.save_api_key",
        lambda _: pytest.fail("must not store a refused key"),
    )

    result = _invoke(["set"])

    assert result.exit_code == 1
    assert result.stdout == ""
    assert result.stderr == expected_stderr


@pytest.mark.parametrize(
    "source",
    [
        "environment ($PHASECTL_API_KEY)",
        "environment ($ANTHROPIC_API_KEY)",
        "macOS Keychain",
        "freedesktop secret-service",
        "credentials file",
    ],
)
def test_auth_status_reports_key_source_without_api_calls(monkeypatch, source):
    monkeypatch.setattr(
        "phasectl.cli._load_config", lambda: {"provider": {"backend": "anthropic"}}
    )
    monkeypatch.setattr("phasectl.cli.key_source", lambda: source)
    monkeypatch.setattr(
        "phasectl.cli.api_chat", lambda *args, **kwargs: pytest.fail("API call")
    )
    monkeypatch.setattr(
        "phasectl.cli.api_compress", lambda *args, **kwargs: pytest.fail("API call")
    )

    result = _invoke(["status"])

    assert result.exit_code == 0
    assert result.stdout == f"key: from {source}\n"
    assert result.stderr == ""


def test_auth_status_reports_missing_and_keyless_sources(monkeypatch):
    monkeypatch.setattr(
        "phasectl.cli._load_config", lambda: {"provider": {"backend": "anthropic"}}
    )
    monkeypatch.setattr("phasectl.cli.key_source", lambda: "not set")

    missing = _invoke(["status"])
    monkeypatch.setattr(
        "phasectl.cli._load_config", lambda: {"provider": {"backend": "ollama"}}
    )
    keyless = _invoke(["status"])

    assert (missing.exit_code, missing.stdout, missing.stderr) == (
        0,
        "key: not set\n",
        "",
    )
    assert (keyless.exit_code, keyless.stdout, keyless.stderr) == (
        0,
        "key: not needed (backend=ollama)\n",
        "",
    )


def test_auth_remove_deletes_present_backends_but_preserves_environment(
    auth_env, monkeypatch
):
    (auth_env / "credentials").parent.mkdir(parents=True)
    (auth_env / "credentials").write_text("dummy-test-key\n")
    monkeypatch.setenv("PHASECTL_API_KEY", "environment-test-value")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "another-environment-test-value")
    events = []
    monkeypatch.setattr(auth, "_has_security_cli", lambda: True)
    monkeypatch.setattr(auth, "_keychain_get", lambda: "keychain-test-value")
    monkeypatch.setattr(
        auth, "_keychain_delete", lambda: events.append("keychain") or True
    )
    monkeypatch.setattr(auth, "_has_secret_tool", lambda: True)
    monkeypatch.setattr(auth, "_secret_service_get", lambda: None)
    monkeypatch.setattr(
        auth,
        "_secret_service_delete",
        lambda: pytest.fail("must not delete an absent backend"),
    )

    result = _invoke(["remove"])

    assert result.exit_code == 0
    assert result.stdout == "key removed from macOS Keychain, credentials file\n"
    assert result.stderr == ""
    assert events == ["keychain"]
    assert not (auth_env / "credentials").exists()
    assert auth_env.exists()
    assert auth_env.parent.exists()
    assert os.environ["PHASECTL_API_KEY"] == "environment-test-value"
    assert os.environ["ANTHROPIC_API_KEY"] == "another-environment-test-value"


def test_auth_remove_with_no_stored_key(auth_env, monkeypatch):
    monkeypatch.setattr(auth, "_has_security_cli", lambda: True)
    monkeypatch.setattr(auth, "_keychain_get", lambda: None)
    monkeypatch.setattr(auth, "_has_secret_tool", lambda: True)
    monkeypatch.setattr(auth, "_secret_service_get", lambda: None)
    monkeypatch.setattr(auth, "_read_credentials_file", lambda: None)
    monkeypatch.setattr(
        auth,
        "_keychain_delete",
        lambda: pytest.fail("must not delete an absent Keychain key"),
    )
    monkeypatch.setattr(
        auth,
        "_secret_service_delete",
        lambda: pytest.fail("must not delete an absent secret-service key"),
    )
    monkeypatch.setattr(
        auth,
        "_delete_credentials_file",
        lambda: pytest.fail("must not delete an absent credentials-file key"),
    )

    result = _invoke(["remove"])

    assert result.exit_code == 0
    assert result.stdout == "key: nothing to remove\n"
    assert result.stderr == ""
    assert "dummy-test-key" not in result.stdout + result.stderr
