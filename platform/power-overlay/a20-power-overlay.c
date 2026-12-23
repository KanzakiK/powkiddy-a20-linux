#define _GNU_SOURCE

#include <errno.h>
#include <fcntl.h>
#include <poll.h>
#include <signal.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mman.h>
#include <sys/socket.h>
#include <sys/stat.h>
#include <sys/un.h>
#include <time.h>
#include <unistd.h>

#include <wayland-client.h>

#include "xdg-shell-client-protocol.h"

#define ASSET_SMALL_W 640
#define ASSET_SMALL_H 480
#define ASSET_LARGE_W 960
#define ASSET_LARGE_H 720
#define STATE_PATH "/run/a20/state/power.json"
#define UI_SOCKET "/run/a20/ui.sock"
#define ASSET_DIR "/usr/local/share/a20-power-overlay"
#define HEARTBEAT_MS 250
#define HEARTBEAT_LOST_MS 1100

struct shm_buffer {
    struct wl_buffer *wl;
    void *data;
    size_t size;
    int width;
    int height;
    int busy;
};

struct menu_asset {
    uint16_t *data;
    int width;
    int height;
    size_t bytes;
};

struct app {
    struct wl_display *display;
    struct wl_registry *registry;
    struct wl_compositor *compositor;
    struct wl_shm *shm;
    struct wl_seat *seat;
    struct wl_pointer *pointer;
    struct xdg_wm_base *wm_base;
    struct wl_surface *surface;
    struct xdg_surface *xdg_surface;
    struct xdg_toplevel *toplevel;
    struct shm_buffer buffers[2];
    int width;
    int height;
    int configured;
    int running;
    char host[32];
    char session[128];
    struct menu_asset assets[2][3];
    char mode[32];
    int dirty;
};

static int64_t now_ms(void)
{
    struct timespec ts;
    clock_gettime(CLOCK_MONOTONIC, &ts);
    return (int64_t)ts.tv_sec * 1000 + ts.tv_nsec / 1000000;
}

static int create_shm_file(size_t size)
{
    int fd = memfd_create("a20-power-overlay", MFD_CLOEXEC);
    if (fd < 0)
        return -1;
    if (ftruncate(fd, (off_t)size) < 0) {
        close(fd);
        return -1;
    }
    return fd;
}

static void buffer_release(void *data, struct wl_buffer *wl_buffer)
{
    struct shm_buffer *buffer = data;
    (void)wl_buffer;
    buffer->busy = 0;
}

static const struct wl_buffer_listener buffer_listener = {
    .release = buffer_release,
};

static int buffer_create(struct app *app, struct shm_buffer *buffer)
{
    int stride = app->width * 4;
    size_t size = (size_t)stride * (size_t)app->height;
    int fd = create_shm_file(size);
    if (fd < 0)
        return -1;
    void *data = mmap(NULL, size, PROT_READ | PROT_WRITE, MAP_SHARED, fd, 0);
    if (data == MAP_FAILED) {
        close(fd);
        return -1;
    }
    struct wl_shm_pool *pool = wl_shm_create_pool(app->shm, fd, (int32_t)size);
    buffer->wl = wl_shm_pool_create_buffer(
        pool, 0, app->width, app->height, stride, WL_SHM_FORMAT_XRGB8888);
    wl_shm_pool_destroy(pool);
    close(fd);
    if (!buffer->wl) {
        munmap(data, size);
        return -1;
    }
    buffer->data = data;
    buffer->size = size;
    buffer->width = app->width;
    buffer->height = app->height;
    buffer->busy = 0;
    wl_buffer_add_listener(buffer->wl, &buffer_listener, buffer);
    return 0;
}

static void buffers_recreate(struct app *app)
{
    memset(app->buffers, 0, sizeof(app->buffers));
    if (buffer_create(app, &app->buffers[0]) < 0 ||
        buffer_create(app, &app->buffers[1]) < 0) {
        fprintf(stderr, "power-overlay: failed to create shm buffers\n");
        app->running = 0;
    }
}

static int load_asset(const char *name, int small, struct menu_asset *asset)
{
    char path[256];
    int width = small ? ASSET_SMALL_W : ASSET_LARGE_W;
    int height = small ? ASSET_SMALL_H : ASSET_LARGE_H;
    size_t bytes = (size_t)width * (size_t)height * 2;
    snprintf(path, sizeof(path), "%s/menu_%s%s.rgb565",
             ASSET_DIR, name, small ? "_640x480" : "");
    int fd = open(path, O_RDONLY | O_CLOEXEC);
    if (fd < 0) {
        fprintf(stderr, "power-overlay: open %s: %s\n", path, strerror(errno));
        return -1;
    }
    struct stat st;
    if (fstat(fd, &st) != 0 || (size_t)st.st_size != bytes) {
        fprintf(stderr, "power-overlay: bad asset %s size=%lld\n",
                path, (long long)st.st_size);
        close(fd);
        return -1;
    }
    void *data = mmap(NULL, bytes, PROT_READ, MAP_PRIVATE, fd, 0);
    close(fd);
    if (data == MAP_FAILED) {
        fprintf(stderr, "power-overlay: mmap %s: %s\n", path, strerror(errno));
        return -1;
    }
    asset->data = data;
    asset->width = width;
    asset->height = height;
    asset->bytes = bytes;
    return 0;
}

static void draw_frame(struct shm_buffer *buffer, const struct menu_asset *asset)
{
    uint32_t *dst = buffer->data;
    size_t pixels = (size_t)buffer->width * (size_t)buffer->height;
    for (size_t i = 0; i < pixels; ++i)
        dst[i] = 0xff000000u;
    if (!asset || !asset->data)
        return;

    double sx = (double)buffer->width / asset->width;
    double sy = (double)buffer->height / asset->height;
    double scale = sx < sy ? sx : sy;
    int dw = (int)(asset->width * scale + 0.5);
    int dh = (int)(asset->height * scale + 0.5);
    if (dw > buffer->width)
        dw = buffer->width;
    if (dh > buffer->height)
        dh = buffer->height;
    int ox = (buffer->width - dw) / 2;
    int oy = (buffer->height - dh) / 2;
    for (int y = 0; y < dh; ++y) {
        int syi = (int)((long long)y * asset->height / dh);
        const uint16_t *src_row = asset->data + syi * asset->width;
        uint32_t *dst_row = dst + (size_t)(oy + y) * buffer->width + ox;
        for (int x = 0; x < dw; ++x) {
            int sxi = (int)((long long)x * asset->width / dw);
            uint16_t p = src_row[sxi];
            uint32_t r = ((p >> 11) & 0x1f) * 255 / 31;
            uint32_t g = ((p >> 5) & 0x3f) * 255 / 63;
            uint32_t b = (p & 0x1f) * 255 / 31;
            dst_row[x] = 0xff000000u | (r << 16) | (g << 8) | b;
        }
    }
}

static const struct menu_asset *asset_for_mode(struct app *app)
{
    int set = app->width <= 800 && app->height <= 600 ? 0 : 1;
    if (strcmp(app->mode, "continue") == 0)
        return &app->assets[set][0];
    if (strcmp(app->mode, "reboot") == 0)
        return &app->assets[set][1];
    if (strcmp(app->mode, "poweroff") == 0)
        return &app->assets[set][2];
    return NULL;
}

static void render_if_needed(struct app *app)
{
    if (!app->configured || !app->dirty)
        return;
    struct shm_buffer *buffer = NULL;
    for (int i = 0; i < 2; ++i) {
        if (!app->buffers[i].busy) {
            buffer = &app->buffers[i];
            break;
        }
    }
    if (!buffer || !buffer->wl || !buffer->data)
        return;
    draw_frame(buffer, asset_for_mode(app));
    wl_surface_attach(app->surface, buffer->wl, 0, 0);
    wl_surface_damage(app->surface, 0, 0, app->width, app->height);
    wl_surface_commit(app->surface);
    buffer->busy = 1;
    app->dirty = 0;
}

static void wm_ping(void *data, struct xdg_wm_base *wm_base, uint32_t serial)
{
    (void)data;
    xdg_wm_base_pong(wm_base, serial);
}

static const struct xdg_wm_base_listener wm_listener = {
    .ping = wm_ping,
};

static void xdg_surface_configure(
    void *data, struct xdg_surface *surface, uint32_t serial)
{
    struct app *app = data;
    fprintf(stderr, "power-overlay: xdg configure %dx%d\n",
            app->width, app->height);
    xdg_surface_ack_configure(surface, serial);
    app->configured = 1;
    app->dirty = 1;
    render_if_needed(app);
}

static const struct xdg_surface_listener xdg_surface_listener = {
    .configure = xdg_surface_configure,
};

static void toplevel_configure(
    void *data, struct xdg_toplevel *toplevel,
    int32_t width, int32_t height, struct wl_array *states)
{
    struct app *app = data;
    (void)toplevel;
    (void)states;
    fprintf(stderr, "power-overlay: toplevel configure %dx%d\n", width, height);
    if (width > 0 && height > 0 &&
        (width != app->width || height != app->height)) {
        app->width = width;
        app->height = height;
        buffers_recreate(app);
        app->dirty = 1;
    }
}

static void toplevel_close(void *data, struct xdg_toplevel *toplevel)
{
    struct app *app = data;
    (void)toplevel;
    fprintf(stderr, "power-overlay: compositor requested close\n");
    app->running = 0;
}

static void toplevel_configure_bounds(
    void *data, struct xdg_toplevel *toplevel,
    int32_t width, int32_t height)
{
    (void)data;
    (void)toplevel;
    (void)width;
    (void)height;
}

static void toplevel_wm_capabilities(
    void *data, struct xdg_toplevel *toplevel, struct wl_array *caps)
{
    (void)data;
    (void)toplevel;
    (void)caps;
}

static const struct xdg_toplevel_listener toplevel_listener = {
    .configure = toplevel_configure,
    .close = toplevel_close,
    .configure_bounds = toplevel_configure_bounds,
    .wm_capabilities = toplevel_wm_capabilities,
};

static void pointer_enter(
    void *data, struct wl_pointer *pointer, uint32_t serial,
    struct wl_surface *surface, wl_fixed_t surface_x, wl_fixed_t surface_y)
{
    (void)data;
    (void)surface;
    (void)surface_x;
    (void)surface_y;
    wl_pointer_set_cursor(pointer, serial, NULL, 0, 0);
}

static void pointer_leave(
    void *data, struct wl_pointer *pointer, uint32_t serial,
    struct wl_surface *surface)
{
    (void)data;
    (void)pointer;
    (void)serial;
    (void)surface;
}

static void pointer_motion(
    void *data, struct wl_pointer *pointer, uint32_t time,
    wl_fixed_t surface_x, wl_fixed_t surface_y)
{
    (void)data;
    (void)pointer;
    (void)time;
    (void)surface_x;
    (void)surface_y;
}

static void pointer_button(
    void *data, struct wl_pointer *pointer, uint32_t serial,
    uint32_t time, uint32_t button, uint32_t state)
{
    (void)data;
    (void)pointer;
    (void)serial;
    (void)time;
    (void)button;
    (void)state;
}

static void pointer_axis(
    void *data, struct wl_pointer *pointer, uint32_t time,
    uint32_t axis, wl_fixed_t value)
{
    (void)data;
    (void)pointer;
    (void)time;
    (void)axis;
    (void)value;
}

static const struct wl_pointer_listener pointer_listener = {
    .enter = pointer_enter,
    .leave = pointer_leave,
    .motion = pointer_motion,
    .button = pointer_button,
    .axis = pointer_axis,
};

static void seat_capabilities(
    void *data, struct wl_seat *seat, uint32_t capabilities)
{
    struct app *app = data;
    if ((capabilities & WL_SEAT_CAPABILITY_POINTER) && !app->pointer) {
        app->pointer = wl_seat_get_pointer(seat);
        wl_pointer_add_listener(app->pointer, &pointer_listener, app);
    }
}

static const struct wl_seat_listener seat_listener = {
    .capabilities = seat_capabilities,
};

static void registry_global(
    void *data, struct wl_registry *registry,
    uint32_t name, const char *interface, uint32_t version)
{
    struct app *app = data;
    if (strcmp(interface, wl_compositor_interface.name) == 0) {
        app->compositor = wl_registry_bind(
            registry, name, &wl_compositor_interface,
            version < 4 ? version : 4);
    } else if (strcmp(interface, wl_shm_interface.name) == 0) {
        app->shm = wl_registry_bind(
            registry, name, &wl_shm_interface, 1);
    } else if (strcmp(interface, xdg_wm_base_interface.name) == 0) {
        app->wm_base = wl_registry_bind(
            registry, name, &xdg_wm_base_interface,
            version < 2 ? version : 2);
        xdg_wm_base_add_listener(app->wm_base, &wm_listener, app);
    } else if (strcmp(interface, wl_seat_interface.name) == 0) {
        app->seat = wl_registry_bind(
            registry, name, &wl_seat_interface, 1);
        wl_seat_add_listener(app->seat, &seat_listener, app);
    }
}

static void registry_remove(
    void *data, struct wl_registry *registry, uint32_t name)
{
    (void)data;
    (void)registry;
    (void)name;
}

static const struct wl_registry_listener registry_listener = {
    .global = registry_global,
    .global_remove = registry_remove,
};

static int heartbeat(struct app *app)
{
    int fd = socket(AF_UNIX, SOCK_STREAM | SOCK_CLOEXEC, 0);
    if (fd < 0)
        return 0;
    struct timeval tv = { .tv_sec = 0, .tv_usec = 300000 };
    setsockopt(fd, SOL_SOCKET, SO_SNDTIMEO, &tv, sizeof(tv));
    setsockopt(fd, SOL_SOCKET, SO_RCVTIMEO, &tv, sizeof(tv));
    struct sockaddr_un addr = { .sun_family = AF_UNIX };
    strncpy(addr.sun_path, UI_SOCKET, sizeof(addr.sun_path) - 1);
    if (connect(fd, (struct sockaddr *)&addr, sizeof(addr)) != 0) {
        close(fd);
        return 0;
    }
    char request[256];
    int len = snprintf(request, sizeof(request), "HOST %s %s\n",
                       app->host, app->session);
    if (write(fd, request, (size_t)len) != len) {
        close(fd);
        return 0;
    }
    char reply[64];
    ssize_t n = read(fd, reply, sizeof(reply) - 1);
    close(fd);
    if (n <= 0)
        return 0;
    reply[n] = 0;
    return strncmp(reply, "OK", 2) == 0;
}

static char *find_between(char *start, char *end, const char *needle)
{
    char *p = strstr(start, needle);
    if (!p || (end && p >= end))
        return NULL;
    return p;
}

static int read_ui_state(struct app *app)
{
    int fd = open(STATE_PATH, O_RDONLY | O_CLOEXEC);
    if (fd < 0)
        return -1;
    char data[16384];
    ssize_t n = read(fd, data, sizeof(data) - 1);
    close(fd);
    if (n <= 0)
        return -1;
    data[n] = 0;
    if (!strstr(data, app->session))
        return -2;

    char *menu = strstr(data, "\"menu\"");
    char *overlay = strstr(data, "\"overlay\"");
    if (!menu)
        return -1;
    char *open_key = find_between(menu, overlay, "\"open\":");
    int menu_open = 0;
    if (open_key) {
        char *value = open_key + strlen("\"open\":");
        while (*value == ' ' || *value == '\t')
            value++;
        menu_open = *value == 't';
    }
    int screen_off =
        strstr(data, "\"screen_power\":\"off\"") != NULL ||
        strstr(data, "\"screen_power\": \"off\"") != NULL;
    char selected[32] = "";
    char *sel_key = find_between(menu, overlay, "\"selected\":");
    if (sel_key) {
        char *sel = sel_key + strlen("\"selected\":");
        while (*sel == ' ' || *sel == '\t')
            sel++;
        if (*sel == '"') {
            sel++;
            char *e = strchr(sel, '"');
            if (e) {
                size_t len = (size_t)(e - sel);
                if (len >= sizeof(selected))
                    len = sizeof(selected) - 1;
                memcpy(selected, sel, len);
                selected[len] = 0;
            }
        }
    }
    const char *next_mode = "black";
    if (menu_open)
        next_mode = selected[0] ? selected : "continue";
    if (strcmp(app->mode, next_mode) != 0) {
        snprintf(app->mode, sizeof(app->mode), "%s", next_mode);
        app->dirty = 1;
    }
    if (!menu_open && !screen_off)
        return 1;
    return 0;
}

int main(int argc, char **argv)
{
    struct app app = {0};
    if (argc != 3) {
        fprintf(stderr, "usage: %s HOST SESSION\n", argv[0]);
        return 2;
    }
    snprintf(app.host, sizeof(app.host), "%s", argv[1]);
    snprintf(app.session, sizeof(app.session), "%s", argv[2]);
    signal(SIGPIPE, SIG_IGN);

    static const char *const asset_names[3] = {
        "continue", "reboot", "poweroff",
    };
    for (int i = 0; i < 3; ++i) {
        if (load_asset(asset_names[i], 1, &app.assets[0][i]) < 0 ||
            load_asset(asset_names[i], 0, &app.assets[1][i]) < 0)
            return 1;
    }

    app.display = wl_display_connect(NULL);
    if (!app.display) {
        fprintf(stderr, "power-overlay: Wayland connect failed: %s\n",
                strerror(errno));
        return 1;
    }
    fprintf(stderr, "power-overlay: Wayland connected\n");
    app.registry = wl_display_get_registry(app.display);
    wl_registry_add_listener(app.registry, &registry_listener, &app);
    wl_display_roundtrip(app.display);
    if (!app.compositor || !app.shm || !app.wm_base) {
        fprintf(stderr, "power-overlay: missing Wayland globals\n");
        return 1;
    }
    fprintf(stderr, "power-overlay: globals ready compositor=%p shm=%p wm=%p\n",
            (void *)app.compositor, (void *)app.shm, (void *)app.wm_base);

    app.width = 640;
    app.height = 480;
    buffers_recreate(&app);
    if (!app.buffers[0].wl || !app.buffers[1].wl) {
        fprintf(stderr, "power-overlay: initial buffers unavailable\n");
        return 1;
    }
    app.surface = wl_compositor_create_surface(app.compositor);
    app.xdg_surface = xdg_wm_base_get_xdg_surface(
        app.wm_base, app.surface);
    xdg_surface_add_listener(app.xdg_surface, &xdg_surface_listener, &app);
    app.toplevel = xdg_surface_get_toplevel(app.xdg_surface);
    xdg_toplevel_add_listener(app.toplevel, &toplevel_listener, &app);
    xdg_toplevel_set_title(app.toplevel, "A20 Power Menu");
    xdg_toplevel_set_app_id(app.toplevel, "a20-power-overlay");
    xdg_toplevel_set_fullscreen(app.toplevel, NULL);
    app.running = 1;
    strcpy(app.mode, "unset");
    wl_surface_commit(app.surface);

    int64_t next_heartbeat = 0;
    int64_t last_heartbeat_ok = now_ms();
    int64_t state_missing_at = 0;
    while (app.running) {
        while (wl_display_prepare_read(app.display) != 0)
            wl_display_dispatch_pending(app.display);
        wl_display_flush(app.display);
        struct pollfd pfd = {
            .fd = wl_display_get_fd(app.display),
            .events = POLLIN,
        };
        poll(&pfd, 1, 50);
        if (pfd.revents & POLLIN)
            wl_display_read_events(app.display);
        else
            wl_display_cancel_read(app.display);
        wl_display_dispatch_pending(app.display);

        int64_t now = now_ms();
        if (now >= next_heartbeat) {
            if (heartbeat(&app))
                last_heartbeat_ok = now;
            next_heartbeat = now + HEARTBEAT_MS;
        }
        if (now - last_heartbeat_ok > HEARTBEAT_LOST_MS) {
            fprintf(stderr, "power-overlay: supervisor heartbeat lost\n");
            break;
        }
        int state = read_ui_state(&app);
        if (state == 1) {
            fprintf(stderr, "power-overlay: state closed\n");
            break;
        }
        if (state < 0) {
            if (!state_missing_at)
                state_missing_at = now;
            if (now - state_missing_at > 1500)
                break;
        } else {
            state_missing_at = 0;
        }
        render_if_needed(&app);
    }

    if (app.toplevel)
        xdg_toplevel_destroy(app.toplevel);
    if (app.pointer)
        wl_pointer_destroy(app.pointer);
    if (app.xdg_surface)
        xdg_surface_destroy(app.xdg_surface);
    if (app.surface)
        wl_surface_destroy(app.surface);
    if (app.seat)
        wl_seat_destroy(app.seat);
    wl_display_flush(app.display);
    wl_display_disconnect(app.display);
    fprintf(stderr, "power-overlay: exit\n");
    return 0;
}
