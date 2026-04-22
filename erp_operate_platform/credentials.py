"""
Credential manager for ERP Operate.

Looks up FDI instance credentials in three places, in order:
  1. Windows Credential Manager (via `keyring` — preferred on the client VM)
  2. Local .env file in the platform directory (fallback for headless/CI)
  3. OS environment variables (final fallback)

First-run admins enter credentials through the Streamlit UI, which writes them
to the keyring. Nothing is ever written to disk in plaintext by the app.
"""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

try:
    import keyring
    _KEYRING_AVAILABLE = True
except ImportError:
    _KEYRING_AVAILABLE = False

SERVICE_NAME = "erp-operate-fdi"

FIELDS = ("FDI_INSTANCE_URL", "FDI_USERNAME", "FDI_PASSWORD", "CLIENT_NAME")

_ENV_PATH = Path(__file__).resolve().parent / ".env"


@dataclass
class FDICredentials:
    instance_url: str
    username: str
    password: str
    client_name: str

    def is_complete(self) -> bool:
        return bool(self.instance_url and self.username and self.password)


def _read_env_file() -> dict[str, str]:
    if not _ENV_PATH.exists():
        return {}
    out: dict[str, str] = {}
    for line in _ENV_PATH.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        out[k.strip()] = v.strip()
    return out


def _keyring_get(key: str) -> Optional[str]:
    if not _KEYRING_AVAILABLE:
        return None
    try:
        return keyring.get_password(SERVICE_NAME, key)
    except Exception:
        return None


def _keyring_set(key: str, value: str) -> bool:
    if not _KEYRING_AVAILABLE:
        return False
    try:
        keyring.set_password(SERVICE_NAME, key, value)
        return True
    except Exception:
        return False


def _keyring_delete(key: str) -> None:
    if not _KEYRING_AVAILABLE:
        return
    try:
        keyring.delete_password(SERVICE_NAME, key)
    except Exception:
        pass


def load() -> FDICredentials:
    """Return current credentials, preferring keyring, then .env, then OS env."""
    env = _read_env_file()

    def lookup(key: str) -> str:
        v = _keyring_get(key)
        if v:
            return v
        v = env.get(key, "")
        if v:
            return v
        return os.environ.get(key, "")

    return FDICredentials(
        instance_url=lookup("FDI_INSTANCE_URL").rstrip("/"),
        username=lookup("FDI_USERNAME"),
        password=lookup("FDI_PASSWORD"),
        client_name=lookup("CLIENT_NAME") or "Client FDI",
    )


def save(instance_url: str, username: str, password: str, client_name: str = "") -> bool:
    """Persist credentials to the OS keyring. Returns True on success."""
    if not _KEYRING_AVAILABLE:
        return False
    ok = True
    ok &= _keyring_set("FDI_INSTANCE_URL", instance_url.rstrip("/"))
    ok &= _keyring_set("FDI_USERNAME", username)
    ok &= _keyring_set("FDI_PASSWORD", password)
    if client_name:
        ok &= _keyring_set("CLIENT_NAME", client_name)
    return ok


def clear() -> None:
    for f in FIELDS:
        _keyring_delete(f)


def keyring_available() -> bool:
    return _KEYRING_AVAILABLE
