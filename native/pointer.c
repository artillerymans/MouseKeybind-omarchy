/* MouseKeybind-omarchy: no-root Wayland virtual pointer client. */
#define _POSIX_C_SOURCE 200809L
#include <errno.h>
#include <poll.h>
#include <time.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <wayland-client.h>
#include "wlr-virtual-pointer-unstable-v1-client-protocol.h"

struct mm_pointer {
    struct wl_display *display;
    struct wl_registry *registry;
    struct zwlr_virtual_pointer_manager_v1 *manager;
    struct zwlr_virtual_pointer_v1 *pointer;
    unsigned held;
};

static uint32_t timestamp(void) {
    struct timespec now;
    clock_gettime(CLOCK_MONOTONIC, &now);
    return (uint32_t)((uint64_t)now.tv_sec * 1000 + now.tv_nsec / 1000000);
}

static int flush(struct mm_pointer *p) {
    while (wl_display_flush(p->display) < 0) {
        if (errno == EINTR) continue;
        if (errno != EAGAIN) return -1;
        struct pollfd fd = {wl_display_get_fd(p->display), POLLOUT, 0};
        int result;
        do { result = poll(&fd, 1, 1000); } while (result < 0 && errno == EINTR);
        if (result <= 0 || (fd.revents & (POLLERR | POLLHUP | POLLNVAL))) return -1;
    }
    return 0;
}

int mm_pointer_button(struct mm_pointer *p, uint32_t button, int pressed) {
    if (!p || button < 272 || button > 274 || (pressed != 0 && pressed != 1)) return -1;
    unsigned mask = 1u << (button - 272);
    if (pressed) p->held |= mask;
    else p->held &= ~mask;
    zwlr_virtual_pointer_v1_button(p->pointer, timestamp(), button,
        pressed ? WL_POINTER_BUTTON_STATE_PRESSED : WL_POINTER_BUTTON_STATE_RELEASED);
    zwlr_virtual_pointer_v1_frame(p->pointer);
    return flush(p);
}

static void global(void *data, struct wl_registry *registry, uint32_t name,
                   const char *interface, uint32_t version) {
    struct mm_pointer *p = data;
    if (!p->manager && strcmp(interface, "zwlr_virtual_pointer_manager_v1") == 0)
        p->manager = wl_registry_bind(registry, name,
            &zwlr_virtual_pointer_manager_v1_interface, version < 2 ? version : 2);
}
static void global_remove(void *data, struct wl_registry *registry, uint32_t name) {
    (void)data; (void)registry; (void)name;
}
static const struct wl_registry_listener listener = {global, global_remove};

void mm_pointer_close(struct mm_pointer *p) {
    if (!p) return;
    if (p->pointer) {
        for (unsigned i = 0; i < 3; ++i)
            if (p->held & (1u << i)) mm_pointer_button(p, 272 + i, 0);
        zwlr_virtual_pointer_v1_destroy(p->pointer);
    }
    if (p->manager) zwlr_virtual_pointer_manager_v1_destroy(p->manager);
    if (p->registry) wl_registry_destroy(p->registry);
    if (p->display) {
        wl_display_flush(p->display);
        wl_display_disconnect(p->display);
    }
    free(p);
}

struct mm_pointer *mm_pointer_open(char *error, size_t size) {
    const char *message = "Unable to allocate Wayland pointer";
    struct mm_pointer *p = calloc(1, sizeof(*p));
    if (!p) goto fail;
    message = "Unable to connect to Wayland display";
    p->display = wl_display_connect(NULL);
    if (!p->display) goto fail;
    message = "Unable to read Wayland registry";
    p->registry = wl_display_get_registry(p->display);
    if (!p->registry || wl_registry_add_listener(p->registry, &listener, p) < 0 ||
        wl_display_roundtrip(p->display) < 0) goto fail;
    message = "Compositor does not advertise zwlr_virtual_pointer_manager_v1";
    if (!p->manager) goto fail;
    message = "Unable to create Wayland virtual pointer";
    p->pointer = zwlr_virtual_pointer_manager_v1_create_virtual_pointer(p->manager, NULL);
    if (!p->pointer || wl_display_roundtrip(p->display) < 0) goto fail;
    return p;
fail:
    if (error && size) snprintf(error, size, "%s", message);
    mm_pointer_close(p);
    return NULL;
}

int mm_pointer_sync(struct mm_pointer *p) {
    return wl_display_roundtrip(p->display) < 0 ? -1 : 0;
}
