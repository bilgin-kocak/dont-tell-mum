"""Where the model answers come from. No key is ever stored on a Sprite."""

import json
import os
import subprocess

import anthropic


def connector_url(find=None) -> str | None:
    """Ask the Sprite which model connector it may use. None if there isn't one."""
    find = find or (lambda provider: subprocess.run(
        ["sprite-env", "connectors", "find", provider], capture_output=True, text=True, timeout=20
    ).stdout)
    for provider in ("claude", "anthropic"):
        try:
            answer = json.loads(find(provider))
        except (OSError, subprocess.TimeoutExpired, json.JSONDecodeError):
            continue
        connector = answer.get("connector") or {}
        if answer.get("match") == "connected" and connector.get("provider") in ("claude", "anthropic"):
            return connector["gateway_base_url"]
    return None


def model_client() -> anthropic.Anthropic:
    """A credential in the environment wins. Otherwise use the Sprite's own connector.

    The connector holds the credential. The SDK insists on a key, so it gets a placeholder,
    which the gateway drops.
    """
    if os.environ.get("ANTHROPIC_API_KEY") or os.environ.get("ANTHROPIC_AUTH_TOKEN"):
        return anthropic.Anthropic()
    url = connector_url()
    if url is None:
        raise RuntimeError("no model connector is available to this Sprite")
    return anthropic.Anthropic(base_url=url, api_key="sprites")
