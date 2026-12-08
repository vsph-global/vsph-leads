"""Windows generic credentials; workspace-scoped, with no plaintext fallback."""
import ctypes
from ctypes import wintypes
from hashlib import sha256
import os
from pathlib import Path
import sys
from typing import Protocol

from .adapters import ProviderFailure

SERVICE = 'vsph-leads.openai.v1'
CRED_TYPE_GENERIC = 1
CRED_PERSIST_LOCAL_MACHINE = 2
ERROR_NOT_FOUND = 1168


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


class _Credential(ctypes.Structure):
    _fields_ = [
        ('Flags', wintypes.DWORD), ('Type', wintypes.DWORD),
        ('TargetName', wintypes.LPWSTR), ('Comment', wintypes.LPWSTR),
        ('LastWritten', wintypes.FILETIME), ('CredentialBlobSize', wintypes.DWORD),
        ('CredentialBlob', ctypes.POINTER(ctypes.c_ubyte)),
        ('Persist', wintypes.DWORD), ('AttributeCount', wintypes.DWORD),
        ('Attributes', ctypes.c_void_p), ('TargetAlias', wintypes.LPWSTR),
        ('UserName', wintypes.LPWSTR),
    ]


def _api():
    if sys.platform != 'win32':
        raise ProviderFailure('credential_store_unavailable')
    api = ctypes.WinDLL('Advapi32.dll', use_last_error=True)
    pointer = ctypes.POINTER(_Credential)
    api.CredReadW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, ctypes.POINTER(pointer)]
    api.CredReadW.restype = wintypes.BOOL
    api.CredWriteW.argtypes = [pointer, wintypes.DWORD]
    api.CredWriteW.restype = wintypes.BOOL
    api.CredDeleteW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD]
    api.CredDeleteW.restype = wintypes.BOOL
    api.CredFree.argtypes = [ctypes.c_void_p]
    api.CredFree.restype = None
    return api


class WindowsCredentialStore:
    def __init__(self, workspace: Path):
        identity = os.path.normcase(str(workspace.resolve())).encode('utf-8')
        self.target = SERVICE + ':' + sha256(identity).hexdigest()

    def get(self) -> str | None:
        try:
            api = _api()
            result = ctypes.POINTER(_Credential)()
            if not api.CredReadW(self.target, CRED_TYPE_GENERIC, 0, ctypes.byref(result)):
                if ctypes.get_last_error() == ERROR_NOT_FOUND:
                    return None
                raise ProviderFailure('credential_store_unavailable')
            try:
                item = result.contents
                if not 1 <= item.CredentialBlobSize <= 2048 or not item.CredentialBlob:
                    raise ProviderFailure('credential_store_unavailable')
                return validate_key(ctypes.string_at(item.CredentialBlob, item.CredentialBlobSize).decode('ascii'))
            finally:
                api.CredFree(result)
        except Exception:
            raise ProviderFailure('credential_store_unavailable') from None

    def set(self, value: str) -> None:
        raw = validate_key(value).encode('ascii')
        blob = (ctypes.c_ubyte * len(raw)).from_buffer_copy(raw)
        try:
            api = _api()
            item = _Credential()
            item.Type = CRED_TYPE_GENERIC
            item.TargetName = self.target
            item.CredentialBlobSize = len(raw)
            item.CredentialBlob = ctypes.cast(blob, ctypes.POINTER(ctypes.c_ubyte))
            item.Persist = CRED_PERSIST_LOCAL_MACHINE
            item.UserName = 'operator'
            if not api.CredWriteW(ctypes.byref(item), 0):
                raise ProviderFailure('credential_store_unavailable')
        except Exception:
            raise ProviderFailure('credential_store_unavailable') from None
        finally:
            ctypes.memset(blob, 0, len(raw))

    def remove(self) -> None:
        try:
            api = _api()
            if not api.CredDeleteW(self.target, CRED_TYPE_GENERIC, 0) and ctypes.get_last_error() != ERROR_NOT_FOUND:
                raise ProviderFailure('credential_store_unavailable')
        except Exception:
            raise ProviderFailure('credential_store_unavailable') from None
