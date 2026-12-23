//go:build linux && cgo

package desktop

/*
#cgo pkg-config: gtk+-3.0 gtk-layer-shell-0
#include <stdlib.h>
#include <string.h>
#include <gtk/gtk.h>
#include <gtk-layer-shell/gtk-layer-shell.h>

static int configure_overlay_layer(const char *title) {
	GList *windows = gtk_window_list_toplevels();
	for (GList *entry = windows; entry != NULL; entry = entry->next) {
		GtkWindow *window = GTK_WINDOW(entry->data);
		const char *window_title = gtk_window_get_title(window);
		if (window_title == NULL || strcmp(window_title, title) != 0) {
			continue;
		}

		gtk_layer_set_anchor(window, GTK_LAYER_SHELL_EDGE_TOP, TRUE);
		gtk_layer_set_anchor(window, GTK_LAYER_SHELL_EDGE_BOTTOM, TRUE);
		gtk_layer_set_anchor(window, GTK_LAYER_SHELL_EDGE_LEFT, TRUE);
		gtk_layer_set_anchor(window, GTK_LAYER_SHELL_EDGE_RIGHT, TRUE);
		gtk_layer_set_exclusive_zone(window, -1);
		g_list_free(windows);
		return 1;
	}
	g_list_free(windows);
	return 0;
}
*/
import "C"

import (
	"unsafe"
)

// ConfigureOverlayLayer anchors the selector to all four output edges. MyGo
// initializes the layer surface, while this fills in the layer-shell options
// that are not exposed by its public Window API.
func ConfigureOverlayLayer(title string) bool {
	ctitle := C.CString(title)
	defer C.free(unsafe.Pointer(ctitle))
	return C.configure_overlay_layer(ctitle) != 0
}
