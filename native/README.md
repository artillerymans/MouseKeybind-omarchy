# Click-only Wayland backend

Build from the repository root:

```sh
make -C native
/usr/bin/python -m unittest discover -s tests -p test_pointer.py -v
```

Requires a C compiler, make, pkg-config, wayland-client development files and
wayland-scanner. No root, uinput, keyboard hooks, or system configuration changes.

Public Python API:

```python
from mousemaster_linux.pointer import Pointer

with Pointer() as pointer:            # connects and checks compositor protocol
    pointer.button("left", True)     # "left", "right", or "middle"
    pointer.button("left", False)    # pressed must be bool
    pointer.sync()                   # wait for processing of preceding requests
# close() releases held buttons and disconnects; repeat close() is harmless
```

The library is loaded lazily by Pointer(), relative to pointer.py, and is never
built automatically. Importing the module does not open a display. A missing
library, unavailable display, missing protocol, or failed operation raises
RuntimeError. Invalid button names raise ValueError; non-bool states raise
TypeError. Calls other than close() on a closed Pointer raise RuntimeError.

The C client performs initial registry and pointer-creation roundtrips, binds
zwlr_virtual_pointer_manager_v1 at min(advertised_version, 2), uses the
compositor's default seat, and frames/flushes every button event. It tracks held
buttons natively so close releases them before destroying the device. Releases
are best-effort if the compositor disconnects or the socket remains blocked.

Limitations: single-threaded synchronous API, no reconnection, no movement or
scrolling (current scope is click-only). sync() and initial roundtrips can block
if the compositor stops responding. Explicitly close or use a context manager;
there is no finalizer. Abrupt process termination cannot guarantee releases.
Absolute cursor positioning belongs to the caller (hyprctl dispatch movecursor).
No capability API is needed: successful construction confirms protocol support.

Tests exercise the real compiled C library over an isolated Wayland socket peer,
including wire button codes, frames, cleanup, version negotiation and missing
protocol. They never send input to the user's compositor. A separate live
Hyprland connect/sync/close smoke test was run without any click or movement;
actual on-screen click behavior remains for supervised GUI integration testing.
