"""Per-session quit channel, independent of keyboard focus and GTK imports."""
from contextlib import contextmanager
import os
from pathlib import Path
import socket
import uuid


def socket_path():
    runtime = os.environ.get('XDG_RUNTIME_DIR')
    return Path(runtime) / 'mousekeybind-omarchy.control' if runtime else None


def request_stop():
    """Ask the current selector to close; False means no listener exists."""
    path = socket_path()
    if path is None:
        return False
    with socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM) as client:
        client.settimeout(2)
        # Linux abstract address needs no filesystem cleanup on interruption.
        try:
            client.bind('\0mousekeybind-quit-' + uuid.uuid4().hex)
        except OSError:
            # Some restricted sessions disable abstract UNIX datagrams. There
            # cannot be a reachable selector through this channel in that case.
            return False
        try:
            client.connect(str(path))
            client.send(b'quit')
        except (FileNotFoundError, ConnectionRefusedError):
            return False
        try:
            response = client.recv(16)
        except TimeoutError as exc:
            raise RuntimeError('选择器未响应退出请求；请结束 mousekeybind-omarchy 进程') from exc
        if response != b'ok':
            raise RuntimeError('选择器退出确认无效')
    return True


@contextmanager
def control_server():
    """Only create while holding the single-instance lock."""
    path = socket_path()
    if path is None:
        raise RuntimeError('缺少 XDG_RUNTIME_DIR')
    with socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM) as server:
        path.unlink(missing_ok=True)
        server.bind(str(path))
        try:
            path.chmod(0o600)
            server.setblocking(False)
            yield server
        finally:
            path.unlink(missing_ok=True)
