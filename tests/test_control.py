"""Real local quit-channel tests, with no desktop or input injection."""
import os
from pathlib import Path
import socket
import tempfile
import threading
import unittest
from unittest.mock import Mock, patch

from mousemaster_linux.app import ClickApp
from mousemaster_linux.control import control_server, request_stop, socket_path


class ControlTests(unittest.TestCase):
    def setUp(self):
        directory = self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(patch.dict(os.environ, XDG_RUNTIME_DIR=directory))

    def test_no_listener_does_not_create_a_socket(self):
        self.assertFalse(request_stop())
        self.assertFalse(socket_path().exists())

    def test_stale_socket_is_not_a_running_instance(self):
        with socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM) as stale:
            stale.bind(str(socket_path()))
        self.assertFalse(request_stop())
        with control_server():
            self.assertEqual(socket_path().stat().st_mode & 0o777, 0o600)
        self.assertFalse(socket_path().exists())

    def test_quit_acknowledges_after_cancelling_and_cleans_up(self):
        app = ClickApp.__new__(ClickApp)
        app.cancel = Mock()
        with control_server() as server:
            server.settimeout(2)
            worker = threading.Thread(target=app._control_ready, args=(server, None))
            worker.start()
            try:
                self.assertTrue(request_stop())
                app.cancel.assert_called_once()
            finally:
                worker.join(timeout=3)
            self.assertFalse(worker.is_alive())
        self.assertFalse(socket_path().exists())

    def test_requester_disappearing_does_not_prevent_cancel(self):
        app = ClickApp.__new__(ClickApp)
        app.cancel = Mock()
        with control_server() as server:
            with socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM) as client:
                client.bind(str(Path(os.environ['XDG_RUNTIME_DIR']) / 'client'))
                client.sendto(b'quit', str(socket_path()))
            app._control_ready(server, None)
        app.cancel.assert_called_once()

    def test_unknown_message_does_not_cancel(self):
        app = ClickApp.__new__(ClickApp)
        app.cancel = Mock()
        with control_server() as server:
            with socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM) as client:
                client.sendto(b'unknown', str(socket_path()))
            app._control_ready(server, None)
        app.cancel.assert_not_called()


if __name__ == '__main__':
    unittest.main()
