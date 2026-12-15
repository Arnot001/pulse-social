"""Opt-in, current-Windows-user DPAPI storage for the YouTube Data API key."""
import os
from pathlib import Path
import re
import sys
import tempfile

_MAGIC = b'PulseSocial.YouTube.DPAPI\x01'
_MAX_BLOB = 16_384
_ENTROPY = b'Pulse Social / YouTube Data API / key vault v1'
_KEY = re.compile(r'[A-Za-z0-9_-]{1,256}\Z')


class KeyVaultError(RuntimeError):
    """A safe error suitable for display; never includes credentials or paths."""


def _dpapi(data: bytes, *, decrypt: bool) -> bytes:
    import ctypes as c
    from ctypes import wintypes as w

    class Blob(c.Structure):
        _fields_ = [('size', w.DWORD), ('data', c.POINTER(c.c_ubyte))]

    def blob(raw):
        buffer = (c.c_ubyte * len(raw)).from_buffer_copy(raw)
        return Blob(len(raw), buffer), buffer

    source, source_buffer = blob(data)
    purpose, _ = blob(_ENTROPY)
    target = Blob()
    blob_pointer = c.POINTER(Blob)
    crypt32 = c.WinDLL('crypt32', use_last_error=True)
    local_free = c.WinDLL('kernel32').LocalFree
    local_free.argtypes = [c.c_void_p]
    local_free.restype = c.c_void_p
    # UI forbidden, default scope is the current user (no LOCAL_MACHINE flag).
    if decrypt:
        invoke = crypt32.CryptUnprotectData
        invoke.argtypes = [blob_pointer, c.c_void_p, blob_pointer, c.c_void_p,
                           c.c_void_p, w.DWORD, blob_pointer]
    else:
        invoke = crypt32.CryptProtectData
        invoke.argtypes = [blob_pointer, w.LPCWSTR, blob_pointer, c.c_void_p,
                           c.c_void_p, w.DWORD, blob_pointer]
    invoke.restype = w.BOOL
    try:
        if not invoke(c.byref(source), None, c.byref(purpose), None, None, 1, c.byref(target)):
            raise OSError('Windows DPAPI failed.')
        if not 1 <= target.size <= _MAX_BLOB or not target.data:
            raise ValueError('Unexpected Windows DPAPI output size.')
        return c.string_at(target.data, target.size)
    finally:
        c.memset(source_buffer, 0, len(source_buffer))
        if target.data:
            if target.size:
                c.memset(target.data, 0, target.size)
            local_free(c.cast(target.data, c.c_void_p))


class KeyVault:
    def __init__(self, path=None):
        local = os.environ.get('LOCALAPPDATA', '')
        self.path = Path(path) if path is not None else (
            Path(local) / 'Pulse Social' / 'youtube-api-key.dpapi'
            if local and Path(local).is_absolute() else None
        )

    def _path(self):
        if sys.platform != 'win32' or self.path is None:
            raise KeyVaultError('Secure key storage is available only in a Windows user profile.')
        return self.path

    def load(self) -> str | None:
        path = self._path()
        try:
            with path.open('rb') as handle:
                encrypted = handle.read(_MAX_BLOB + len(_MAGIC) + 1)
        except FileNotFoundError:
            return None
        except OSError:
            raise KeyVaultError('Could not read the saved YouTube API key.') from None
        try:
            if not encrypted.startswith(_MAGIC) or not len(_MAGIC) < len(encrypted) <= _MAX_BLOB + len(_MAGIC):
                raise ValueError
            key = _dpapi(encrypted[len(_MAGIC):], decrypt=True).decode('ascii')
            if not _KEY.fullmatch(key):
                raise ValueError
            return key
        except (OSError, ValueError):
            raise KeyVaultError('Windows could not unlock the saved YouTube API key. Re-enter it or forget it.') from None

    def save(self, key: str) -> None:
        path = self._path()
        if not isinstance(key, str) or not _KEY.fullmatch(key):
            raise KeyVaultError('Enter a valid YouTube API key before saving.')
        temp = None
        try:
            encrypted = _MAGIC + _dpapi(key.encode('ascii'), decrypt=False)
            path.parent.mkdir(parents=True, exist_ok=True)
            with tempfile.NamedTemporaryFile(dir=path.parent, prefix='youtube-api-key-', delete=False) as file:
                temp = Path(file.name)
                file.write(encrypted)
                file.flush()
                os.fsync(file.fileno())
            os.replace(temp, path)
            temp = None
        except (OSError, ValueError):
            raise KeyVaultError('Could not securely save the YouTube API key.') from None
        finally:
            if temp is not None:
                try:
                    temp.unlink(missing_ok=True)
                except OSError:
                    pass  # A temporary file contains only DPAPI ciphertext.

    def forget(self) -> None:
        try:
            self._path().unlink(missing_ok=True)
        except OSError:
            raise KeyVaultError('Could not remove the saved YouTube API key.') from None
