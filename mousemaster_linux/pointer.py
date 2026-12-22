"""No-root virtual-pointer backend. Build first with ``make -C native``.

Import is side-effect free. Pointer() connects to the current Wayland display;
use a context manager or close() to release its resources. Single-threaded API.
"""
from __future__ import annotations

import ctypes
from pathlib import Path


class Pointer:
    """A compositor-owned virtual pointer; requires the wlr pointer protocol."""

    def __init__(self) -> None:
        self._handle = None
        path = Path(__file__).resolve().parent.parent / "native" / "libmousekeybind-pointer.so"
        try:
            self._lib = ctypes.CDLL(str(path))
        except OSError as error:
            raise RuntimeError(f"Cannot load {path}; run make -C native: {error}") from error
        self._lib.mm_pointer_open.argtypes = [ctypes.c_char_p, ctypes.c_size_t]
        self._lib.mm_pointer_open.restype = ctypes.c_void_p
        self._lib.mm_pointer_close.argtypes = [ctypes.c_void_p]
        self._lib.mm_pointer_close.restype = None
        self._lib.mm_pointer_sync.argtypes = [ctypes.c_void_p]
        self._lib.mm_pointer_sync.restype = ctypes.c_int
        self._lib.mm_pointer_button.argtypes = [ctypes.c_void_p, ctypes.c_uint32, ctypes.c_int]
        self._lib.mm_pointer_button.restype = ctypes.c_int
        error = ctypes.create_string_buffer(512)
        self._handle = self._lib.mm_pointer_open(error, len(error))
        if not self._handle:
            raise RuntimeError(error.value.decode("utf-8", "replace"))

    def button(self, button: str, pressed: bool) -> None:
        """Press/release left, right, or middle; each event is framed and flushed."""
        self._require_open()
        if not isinstance(button, str) or button not in ("left", "right", "middle"):
            raise ValueError("button must be left, right, or middle")
        if not isinstance(pressed, bool):
            raise TypeError("pressed must be bool")
        code = {"left": 272, "right": 273, "middle": 274}[button]
        if self._lib.mm_pointer_button(self._handle, code, pressed) < 0:
            raise RuntimeError("Wayland pointer button failed")

    def _require_open(self) -> None:
        if not self._handle:
            raise RuntimeError("Pointer is closed")

    def sync(self) -> None:
        """Roundtrip: wait until the compositor processes preceding requests."""
        self._require_open()
        if self._lib.mm_pointer_sync(self._handle) < 0:
            raise RuntimeError("Wayland pointer synchronization failed")

    def close(self) -> None:
        """Disconnect; repeated calls are harmless."""
        if self._handle:
            self._lib.mm_pointer_close(self._handle)
            self._handle = None

    def __enter__(self) -> Pointer:
        self._require_open()
        return self

    def __exit__(self, exc_type, exc_value, traceback) -> None:
        self.close()
