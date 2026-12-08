"""Explicit credential source; never use a plaintext fallback or auto-select a backend."""
import os
import sys
from typing import Protocol

from .adapters import ProviderFailure

SERVICE = 'vsph-leads.openai'
ACCOUNT = 'operator'


class CredentialStore(Protocol):
    def get(self) -> str | None: ...
    def set(self, value: str) -> None: ...
    def remove(self) -> None: ...


def validate_key(value: str) -> str:
    if not 1 <= len(value) <= 2048 or not value.isascii() or any(not 33 <= ord(c) <= 126 for c in value):
        raise ProviderFailure('request_rejected')
    return value


def environment_key() -> str | None:
    value = os.environ.get('OPENAI_API_KEY')
    return validate_key(value) if value else None


class WindowsCredentialStore:
    def _backend(self):
        if sys.platform != 'win32':
            raise ProviderFailure('credential_store_unavailable')
        try:
            from keyring.backends.Windows import WinVaultKeyring
            return WinVaultKeyring()
        except Exception:
            raise ProviderFailure('credential_store_unavailable') from None

    def get(self) -> str | None:
        try:
            return self._backend().get_password(SERVICE, ACCOUNT)
        except Exception:
            raise ProviderFailure('credential_store_unavailable') from None

    def set(self, value: str) -> None:
        validate_key(value)
        try:
            self._backend().set_password(SERVICE, ACCOUNT, value)
        except Exception:
            raise ProviderFailure('credential_store_unavailable') from None

    def remove(self) -> None:
        try:
            backend = self._backend()
            if backend.get_password(SERVICE, ACCOUNT) is not None:
                backend.delete_password(SERVICE, ACCOUNT)
        except Exception:
            raise ProviderFailure('credential_store_unavailable') from None
