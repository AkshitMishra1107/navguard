"""Windows user-bound local secret decryption; never prints or logs credentials."""

from __future__ import annotations

import ctypes
import json
import os
from ctypes import wintypes
from pathlib import Path


class Blob(ctypes.Structure):
    _fields_ = [("size", wintypes.DWORD), ("data", ctypes.POINTER(ctypes.c_byte))]


def windows_crypt(value: bytes, *, encrypt: bool) -> bytes:
    if os.name != "nt":
        raise ValueError("Windows user encryption is only available on Windows")
    buffer = ctypes.create_string_buffer(value)
    source = Blob(len(value), ctypes.cast(buffer, ctypes.POINTER(ctypes.c_byte)))
    target = Blob()
    crypt32 = ctypes.WinDLL("crypt32", use_last_error=True)
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    operation = crypt32.CryptProtectData if encrypt else crypt32.CryptUnprotectData
    operation.argtypes = [
        ctypes.POINTER(Blob), ctypes.c_void_p, ctypes.c_void_p,
        ctypes.c_void_p, ctypes.c_void_p, wintypes.DWORD, ctypes.POINTER(Blob),
    ]
    operation.restype = wintypes.BOOL
    kernel32.LocalFree.argtypes = [ctypes.c_void_p]
    kernel32.LocalFree.restype = ctypes.c_void_p
    try:
        if not operation(ctypes.byref(source), None, None, None, None, 1, ctypes.byref(target)):
            raise ValueError("Windows user credential encryption failed")
        return ctypes.string_at(target.data, target.size)
    finally:
        ctypes.memset(buffer, 0, len(value))
        if target.data:
            ctypes.memset(target.data, 0, target.size)
            kernel32.LocalFree(target.data)


def save_windows_gemini(root: Path, key: str, model: str = ""):
    import re

    key = key.strip()
    if not 10 <= len(key) <= 4096 or (model and not re.fullmatch(r"[a-zA-Z0-9._-]+", model)):
        raise ValueError("Invalid key length or optional model identifier")
    encrypted = windows_crypt(key.encode("utf-8"), encrypt=True)
    private = root / "data/private"
    private.mkdir(parents=True, exist_ok=True)
    (private / "gemini-key.dpapi").write_bytes(encrypted)
    (private / "gemini-settings.json").write_text(
        json.dumps({"model": model, "protection": "Windows DPAPI CurrentUser"}) + "\n", encoding="utf-8"
    )


def load_windows_gemini(root: Path):
    settings = root / "data/private/gemini-settings.json"
    if settings.exists() and not os.getenv("GEMINI_MODEL"):
        model = json.loads(settings.read_text(encoding="utf-8-sig")).get("model")
        if model:
            os.environ["GEMINI_MODEL"] = model
    key_path = root / "data/private/gemini-key.dpapi"
    if os.name != "nt" or not key_path.exists() or os.getenv("GEMINI_API_KEY"):
        return
    encrypted = key_path.read_bytes()
    if not 0 < len(encrypted) <= 32768:
        raise ValueError("Encrypted Gemini key has an invalid size")

    os.environ["GEMINI_API_KEY"] = windows_crypt(encrypted, encrypt=False).decode("utf-8")
