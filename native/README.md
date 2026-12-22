# Click-only Wayland backend

`pointer.c` implements the `zwlr_virtual_pointer_manager_v1` client used by
the Go application. Build it through the project target:

```sh
make -C native
```

The Go wrapper in `internal/pointer` links `libmousekeybind-pointer.a`, opens
the compositor connection lazily, sends framed button events, and releases any
held buttons during close. The backend does not require root or read
`/dev/input`.

The C client binds the advertised virtual-pointer manager at version 2 or
lower, uses the compositor's default seat, and flushes every button frame.
Absolute cursor movement remains the responsibility of the Hyprland IPC
adapter.
