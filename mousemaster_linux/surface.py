"""Commit layer-shell state immediately without pumping GTK or dropping key events.

GTK4's wl_surface getter is not GI-introspectable. This small binding mirrors
wl_surface_commit from wayland-client-protocol.h (opcode 6, no arguments).
Only call with a live GdkWayland surface, on the GTK thread.
"""
import ctypes
import ctypes.util


class SurfaceCommit:
    def __init__(self):
        self.gtk = ctypes.CDLL(ctypes.util.find_library('gtk-4'))
        self.wayland = ctypes.CDLL(ctypes.util.find_library('wayland-client'))
        self.capsule = ctypes.pythonapi.PyCapsule_GetPointer
        self.capsule.argtypes = [ctypes.py_object, ctypes.c_char_p]
        self.capsule.restype = ctypes.c_void_p
        self.gtk.gdk_wayland_surface_get_wl_surface.argtypes = [ctypes.c_void_p]
        self.gtk.gdk_wayland_surface_get_wl_surface.restype = ctypes.c_void_p
        self.wayland.wl_proxy_get_version.argtypes = [ctypes.c_void_p]
        self.wayland.wl_proxy_get_version.restype = ctypes.c_uint32
        self.wayland.wl_proxy_marshal_flags.argtypes = [ctypes.c_void_p, ctypes.c_uint32, ctypes.c_void_p, ctypes.c_uint32, ctypes.c_uint32]
        self.wayland.wl_proxy_marshal_flags.restype = ctypes.c_void_p

    def __call__(self, surface):
        if surface is None or surface.is_destroyed():
            raise RuntimeError('Cannot commit a missing or destroyed Wayland surface')
        gdk = self.capsule(surface.__gpointer__, None)
        native = self.gtk.gdk_wayland_surface_get_wl_surface(gdk)
        if not native:
            raise RuntimeError('No live Wayland surface')
        version = self.wayland.wl_proxy_get_version(native)
        self.wayland.wl_proxy_marshal_flags(native, 6, None, version, 0)
