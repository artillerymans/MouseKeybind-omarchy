"""End-to-end ctypes/C tests against an isolated Wayland wire peer.

Never sends input to the user's compositor. Run with:
  /usr/bin/python -m unittest discover -s tests -p test_pointer.py -v
"""
import importlib.util
import os
from pathlib import Path
import socket
import struct
import threading
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]


def pointer_class():
    path = ROOT / "mousemaster_linux" / "pointer.py"
    assert path.exists(), "Pointer implementation is missing"
    spec = importlib.util.spec_from_file_location("pointer_under_test", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.Pointer


def words(*values):
    return struct.pack("=" + "I" * len(values), *values)


def string(value):
    data = value.encode() + b"\0"
    return words(len(data)) + data + b"\0" * (-len(data) % 4)


class WaylandPeer:
    """Minimal real socket peer: registry, sync, and recorded pointer requests."""
    def __init__(self, version=2):
        self.version = version
        self.requests = []
        self.bind_versions = []
        self.errors = []
        self.objects = {1: "display"}
        self.server, client = socket.socketpair()
        self.client_fd = client.detach()
        self.thread = threading.Thread(target=self.run, daemon=True)

    def __enter__(self):
        self.env = patch.dict(os.environ, {"WAYLAND_SOCKET": str(self.client_fd)})
        self.env.start()
        self.thread.start()
        return self

    def __exit__(self, *exc):
        self.env.stop()
        self.thread.join(2)
        if self.thread.is_alive():
            self.server.shutdown(socket.SHUT_RDWR)
            self.thread.join(2)
        self.server.close()
        try:
            os.close(self.client_fd)
        except OSError:
            pass
        if self.errors and exc[0] is None:
            raise AssertionError(self.errors)

    def send(self, obj, opcode, body):
        self.server.sendall(words(obj, ((8 + len(body)) << 16) | opcode) + body)

    def receive(self, count):
        result = b""
        while len(result) < count:
            chunk = self.server.recv(count - len(result))
            if not chunk:
                return None
            result += chunk
        return result

    def run(self):
        try:
            while (header := self.receive(8)) is not None:
                obj, size_op = struct.unpack("=II", header)
                opcode, size = size_op & 65535, size_op >> 16
                body = self.receive(size - 8)
                if body is None:
                    break
                kind = self.objects[obj]
                if kind == "display" and opcode == 1:
                    registry, = struct.unpack("=I", body)
                    self.objects[registry] = "registry"
                    if self.version:
                        self.send(registry, 0, words(7) + string("zwlr_virtual_pointer_manager_v1") + words(self.version))
                elif kind == "display" and opcode == 0:
                    callback, = struct.unpack("=I", body)
                    self.send(callback, 0, words(0))
                    self.send(1, 1, words(callback))
                elif kind == "registry":
                    length, = struct.unpack_from("=I", body, 4)
                    version, manager = struct.unpack_from("=II", body, 8 + ((length + 3) & ~3))
                    self.bind_versions.append(version)
                    self.objects[manager] = "manager"
                elif kind == "manager" and opcode == 0:
                    seat, pointer = struct.unpack("=II", body)
                    assert seat == 0
                    self.objects[pointer] = "pointer"
                elif kind == "pointer":
                    self.requests.append((opcode, body))
        except (BrokenPipeError, ConnectionResetError):
            pass
        except Exception as error:
            self.errors.append(repr(error))


class PointerTests(unittest.TestCase):
    def test_buttons_emit_linux_codes_frames_and_release_on_close(self):
        Pointer = pointer_class()
        with WaylandPeer() as peer:
            with Pointer() as pointer:
                pointer.button("left", True)
                pointer.button("left", False)
                pointer.button("right", True)
                pointer.button("middle", True)
                pointer.sync()
                self.assertEqual([op for op, _ in peer.requests], [2, 4] * 4)
        buttons = [struct.unpack("=III", body)[1:] for op, body in peer.requests if op == 2]
        self.assertEqual(buttons[:4], [(272, 1), (272, 0), (273, 1), (274, 1)])
        self.assertCountEqual(buttons[4:], [(273, 0), (274, 0)])
        self.assertEqual(peer.requests[-1][0], 8)

    def test_invalid_button_input_is_rejected_without_events(self):
        with WaylandPeer() as peer:
            with pointer_class()() as pointer:
                with self.assertRaises(ValueError):
                    pointer.button("extra", True)
                with self.assertRaises(TypeError):
                    pointer.button("left", 1)
                pointer.sync()
                self.assertEqual(peer.requests, [])

    def test_closed_pointer_rejects_sync_and_buttons(self):
        with WaylandPeer():
            pointer = pointer_class()()
            pointer.close()
            # Prevent a NULL-handle C call while testing the Python guard.
            with patch.object(pointer._lib, "mm_pointer_sync", return_value=0) as sync:
                with self.assertRaisesRegex(RuntimeError, "closed"):
                    pointer.sync()
                sync.assert_not_called()
            with self.assertRaisesRegex(RuntimeError, "closed"):
                pointer.button("left", True)
            with self.assertRaisesRegex(RuntimeError, "closed"):
                pointer.__enter__()

    def test_protocol_missing_has_clear_error(self):
        with WaylandPeer(version=0):
            with self.assertRaisesRegex(RuntimeError, "zwlr_virtual_pointer_manager_v1"):
                pointer_class()()

    def test_manager_version_is_capped_and_supports_v1(self):
        for advertised, expected in [(1, 1), (7, 2)]:
            with WaylandPeer(version=advertised) as peer:
                with pointer_class()() as pointer:
                    pointer.sync()
                    self.assertEqual(peer.bind_versions, [expected])

    def test_connect_sync_and_idempotent_context_close(self):
        Pointer = pointer_class()
        with WaylandPeer() as peer:
            with Pointer() as pointer:
                pointer.sync()
                self.assertEqual(peer.bind_versions, [2])
            pointer.close()
        self.assertEqual([opcode for opcode, _ in peer.requests], [8])


if __name__ == "__main__":
    unittest.main()
