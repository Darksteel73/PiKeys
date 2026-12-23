// One Wayland keyboard with stable evdev codes for the lifetime of the app.
#define _GNU_SOURCE
#include <stdlib.h>
#include <stdbool.h>
#include <string.h>
#include <sys/mman.h>
#include <time.h>
#include <unistd.h>
#include <xkbcommon/xkbcommon.h>
#include "vk.h"
#include "focus.h"

static struct wl_display *display;
static struct wl_seat *seat;
static struct zwp_virtual_keyboard_manager_v1 *manager;
static struct zwp_virtual_keyboard_v1 *keyboard;
static struct xkb_keymap *map;

// Keep only a generation number. No titles or application identifiers.
typedef struct zwlr_foreign_toplevel_handle_v1 Handle;
typedef struct zwlr_foreign_toplevel_manager_v1 Manager;
static Handle *active;
static unsigned generation;

static void ignore_text(void *d, Handle *h, const char *s) {
    (void)d; (void)h; (void)s;
}
static void ignore_output(void *d, Handle *h, struct wl_output *out) {
    (void)d; (void)h; (void)out;
}
static void done(void *d, Handle *h) { (void)d; (void)h; }
static void state(void *d, Handle *h, struct wl_array *states) {
    (void)d;
    uint32_t *value;
    bool focused = false;
    wl_array_for_each(value, states)
        if (*value == ZWLR_FOREIGN_TOPLEVEL_HANDLE_V1_STATE_ACTIVATED) focused = true;
    if (focused && active != h) { active = h; generation++; }
    if (!focused && active == h) { active = NULL; generation++; }
}
static void closed(void *d, Handle *h) {
    (void)d;
    if (active == h) { active = NULL; generation++; }
    zwlr_foreign_toplevel_handle_v1_destroy(h);
}
static void track(void *d, Manager *m, Handle *h) {
    (void)d; (void)m;
    static const struct zwlr_foreign_toplevel_handle_v1_listener listener = {
        .title = ignore_text, .app_id = ignore_text,
        .output_enter = ignore_output, .output_leave = ignore_output,
        .state = state, .done = done, .closed = closed,
    };
    zwlr_foreign_toplevel_handle_v1_add_listener(h, &listener, NULL);
}
static void finished(void *d, Manager *m) {
    (void)d;
    zwlr_foreign_toplevel_manager_v1_destroy(m);
    active = NULL;
    generation++;
}

static void bind_global(void *data, struct wl_registry *registry, uint32_t id,
                        const char *name, uint32_t version) {
    (void)data;
    (void)version;
    if (!strcmp(name, zwlr_foreign_toplevel_manager_v1_interface.name)) {
        static const struct zwlr_foreign_toplevel_manager_v1_listener events = {
            .toplevel = track, .finished = finished,
        };
        Manager *m = wl_registry_bind(registry, id, &zwlr_foreign_toplevel_manager_v1_interface, 1);
        zwlr_foreign_toplevel_manager_v1_add_listener(m, &events, NULL);
    }
    if (!seat && !strcmp(name, wl_seat_interface.name))
        seat = wl_registry_bind(registry, id, &wl_seat_interface, 1);
    const struct wl_interface *iface = &zwp_virtual_keyboard_manager_v1_interface;
    if (!manager && !strcmp(name, iface->name))
        manager = wl_registry_bind(registry, id, iface, 1);
}

static void removed(void *data, struct wl_registry *registry, uint32_t id) {
    (void)data;
    (void)registry;
    (void)id;
}

static int init_keyboard(void) {
    static const struct wl_registry_listener listener = {bind_global, removed};
    display = wl_display_connect(NULL);
    if (!display) return -1;
    struct wl_registry *registry = wl_display_get_registry(display);
    wl_registry_add_listener(registry, &listener, NULL);
    if (wl_display_roundtrip(display) < 0 || !seat || !manager) return -1;
    wl_registry_destroy(registry);

    struct xkb_context *ctx = xkb_context_new(XKB_CONTEXT_NO_FLAGS);
    if (!ctx) return -1;
    struct xkb_rule_names rules = {.layout = "us,ru", .options = ""};
    map = xkb_keymap_new_from_names(ctx, &rules, XKB_KEYMAP_COMPILE_NO_FLAGS);
    xkb_context_unref(ctx);
    if (!map) return -1;
    char *text = xkb_keymap_get_as_string(map, XKB_KEYMAP_FORMAT_TEXT_V1);
    if (!text) return -1;
    size_t size = strlen(text) + 1;
    int fd = memfd_create("keyboard-map", MFD_CLOEXEC);
    if (fd < 0 || write(fd, text, size) != (ssize_t)size) {
        if (fd >= 0) close(fd);
        free(text);
        return -1;
    }
    free(text);
    keyboard = zwp_virtual_keyboard_manager_v1_create_virtual_keyboard(manager, seat);
    zwp_virtual_keyboard_v1_keymap(keyboard, WL_KEYBOARD_KEYMAP_FORMAT_XKB_V1, fd, size);
    close(fd);
    return wl_display_roundtrip(display);
}

int focus_generation(void) {
    if (!keyboard && (display || init_keyboard() < 0)) return -1;
    return wl_display_roundtrip(display) < 0 ? -1 : (int)generation;
}

int tap(uint32_t symbol, uint32_t mods) {
    if (!keyboard && (display || init_keyboard() < 0)) return -1;
    // Search the base and Shift levels of both layouts, preferring normal keys.
    for (unsigned group = 0; group < 2; ++group) {
        for (unsigned code = 9; code <= 135; ++code) {
            for (unsigned level = 0; level <= 1; ++level) {
                const xkb_keysym_t *syms;
                int n = xkb_keymap_key_get_syms_by_level(map, code, group, level, &syms);
                if (n != 1 || syms[0] != symbol) continue;
                struct timespec ts;
                clock_gettime(CLOCK_MONOTONIC, &ts);
                uint32_t ms = ts.tv_sec * 1000 + ts.tv_nsec / 1000000;
                // Wayland uses evdev keycodes; XKB adds an offset of eight.
                zwp_virtual_keyboard_v1_modifiers(keyboard, mods | level, 0, 0, group);
                zwp_virtual_keyboard_v1_key(keyboard, ms, code-8, WL_KEYBOARD_KEY_STATE_PRESSED);
                zwp_virtual_keyboard_v1_key(keyboard, ms, code-8, WL_KEYBOARD_KEY_STATE_RELEASED);
                zwp_virtual_keyboard_v1_modifiers(keyboard, 0, 0, 0, group);
                return wl_display_roundtrip(display) < 0 ? -1 : 0;
            }
        }
    }
    return -2;
}
