"""Where the model answers come from. No key is ever stored on a Sprite."""

import json
import os
import random
import subprocess
import time

import anthropic


def _find(provider: str) -> str:
    return subprocess.run(["sprite-env", "connectors", "find", provider], capture_output=True, text=True, timeout=20).stdout


def ask_connector(provider: str, find=_find) -> dict:
    """What the Sprite says about its connector for one provider.

    Fly refuses this question while the Sprite has too many requests open. That isn't an answer, so ask again.
    """
    for pause in (0.3, 0.6, 1.2, 2.4, 4.8, None):
        try:
            return json.loads(find(provider))
        except json.JSONDecodeError:
            if pause is None:
                raise ConnectionError(f"Fly didn't say whether this Sprite may use {provider}") from None
        time.sleep(pause * random.uniform(0.7, 1.3))


def connector_url(find=_find) -> str | None:
    """Ask the Sprite which model connector it may use. None if there isn't one."""
    for provider in ("claude", "anthropic"):
        try:
            answer = ask_connector(provider, find)
        except (OSError, subprocess.TimeoutExpired):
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
        raise ConnectionError("no model connector is available to this Sprite")
    return anthropic.Anthropic(base_url=url, api_key="sprites")
