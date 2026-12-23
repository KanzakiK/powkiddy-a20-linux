#include <drm/drm.h>
#include <drm/drm_mode.h>
#include <errno.h>
#include <fcntl.h>
#include <math.h>
#include <signal.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/ioctl.h>
#include <sys/prctl.h>
#include <sys/mman.h>
#include <sys/stat.h>
#include <time.h>
#include <unistd.h>

#define BG 0x0010141au
#define BAR_TRACK 0x00223852u
#define BAR_FILL 0x006fa8e8u
#define CACHE_LINE 64u

static volatile sig_atomic_t stop_requested;

static void on_signal(int sig)
{
    (void)sig;
    stop_requested = 1;
}

static double now_seconds(void)
{
    struct timespec ts;
    clock_gettime(CLOCK_MONOTONIC, &ts);
    return (double)ts.tv_sec + (double)ts.tv_nsec / 1000000000.0;
}

static void flush_range(void *addr, size_t len)
{
    uintptr_t start = (uintptr_t)addr & ~(uintptr_t)(CACHE_LINE - 1);
    uintptr_t end = (uintptr_t)addr + len;
    for (uintptr_t p = start; p < end; p += CACHE_LINE) {
        __asm__ volatile("dc civac, %0" : : "r"(p) : "memory");
    }
    __asm__ volatile("dsb ish" : : : "memory");
}

static void fill_rect(uint32_t *pix, uint32_t stride, int x0, int y0,
                      int x1, int y1, uint32_t color)
{
    if (x0 < 0)
        x0 = 0;
    if (y0 < 0)
        y0 = 0;
    if (x1 > (int)stride)
        x1 = (int)stride;
    for (int y = y0; y < y1; y++) {
        uint32_t *row = pix + (size_t)y * stride;
        for (int x = x0; x < x1; x++)
            row[x] = color;
    }
}

struct dumb_fb {
    uint32_t handle;
    uint32_t fb_id;
    uint32_t pitch;
    uint64_t size;
    uint8_t *map;
};

static int create_dumb(int fd, int width, int height, struct dumb_fb *out)
{
    struct drm_mode_create_dumb create = {0};
    struct drm_mode_map_dumb map = {0};
    struct drm_mode_fb_cmd fb = {0};

    create.width = (uint32_t)width;
    create.height = (uint32_t)height;
    create.bpp = 32;
    if (ioctl(fd, DRM_IOCTL_MODE_CREATE_DUMB, &create) < 0)
        return -1;
    map.handle = create.handle;
    if (ioctl(fd, DRM_IOCTL_MODE_MAP_DUMB, &map) < 0)
        return -1;
    out->handle = create.handle;
    out->pitch = create.pitch;
    out->size = create.size;
    out->map = mmap(NULL, create.size, PROT_READ | PROT_WRITE, MAP_SHARED,
                    fd, (off_t)map.offset);
    if (out->map == MAP_FAILED)
        return -1;
    fb.width = (uint32_t)width;
    fb.height = (uint32_t)height;
    fb.pitch = create.pitch;
    fb.bpp = 32;
    fb.depth = 24;
    fb.handle = create.handle;
    if (ioctl(fd, DRM_IOCTL_MODE_ADDFB, &fb) < 0)
        return -1;
    out->fb_id = fb.fb_id;
    return 0;
}

static int get_resources(int fd, struct drm_mode_card_res *res,
                         uint32_t **crtcs, uint32_t **connectors)
{
    uint32_t *crtc_ids = NULL;
    uint32_t *conn_ids = NULL;
    uint32_t *fb_ids = NULL;
    uint32_t *enc_ids = NULL;

    memset(res, 0, sizeof(*res));
    if (ioctl(fd, DRM_IOCTL_MODE_GETRESOURCES, res) < 0)
        return -1;
    crtc_ids = calloc(res->count_crtcs, sizeof(uint32_t));
    conn_ids = calloc(res->count_connectors, sizeof(uint32_t));
    fb_ids = calloc(res->count_fbs, sizeof(uint32_t));
    enc_ids = calloc(res->count_encoders, sizeof(uint32_t));
    if ((!crtc_ids && res->count_crtcs) ||
        (!conn_ids && res->count_connectors) ||
        (!fb_ids && res->count_fbs) ||
        (!enc_ids && res->count_encoders)) {
        free(crtc_ids);
        free(conn_ids);
        free(fb_ids);
        free(enc_ids);
        return -1;
    }
    res->fb_id_ptr = (uint64_t)(uintptr_t)fb_ids;
    res->encoder_id_ptr = (uint64_t)(uintptr_t)enc_ids;
    res->crtc_id_ptr = (uint64_t)(uintptr_t)crtc_ids;
    res->connector_id_ptr = (uint64_t)(uintptr_t)conn_ids;
    if (ioctl(fd, DRM_IOCTL_MODE_GETRESOURCES, res) < 0) {
        free(crtc_ids);
        free(conn_ids);
        free(fb_ids);
        free(enc_ids);
        return -1;
    }
    free(fb_ids);
    free(enc_ids);
    *crtcs = crtc_ids;
    *connectors = conn_ids;
    return 0;
}

static int get_connector(int fd, uint32_t id,
                         struct drm_mode_get_connector *conn,
                         struct drm_mode_modeinfo **modes)
{
    uint32_t *encoders = NULL;
    uint32_t *props = NULL;
    uint64_t *prop_values = NULL;
    struct drm_mode_modeinfo *mode_buf = NULL;

    memset(conn, 0, sizeof(*conn));
    conn->connector_id = id;
    if (ioctl(fd, DRM_IOCTL_MODE_GETCONNECTOR, conn) < 0)
        return -1;
    encoders = calloc(conn->count_encoders, sizeof(uint32_t));
    mode_buf = calloc(conn->count_modes, sizeof(*mode_buf));
    props = calloc(conn->count_props, sizeof(uint32_t));
    prop_values = calloc(conn->count_props, sizeof(uint64_t));
    if ((!encoders && conn->count_encoders) ||
        (!mode_buf && conn->count_modes) ||
        (!props && conn->count_props) ||
        (!prop_values && conn->count_props)) {
        free(encoders);
        free(mode_buf);
        free(props);
        free(prop_values);
        return -1;
    }
    conn->encoders_ptr = (uint64_t)(uintptr_t)encoders;
    conn->modes_ptr = (uint64_t)(uintptr_t)mode_buf;
    conn->props_ptr = (uint64_t)(uintptr_t)props;
    conn->prop_values_ptr = (uint64_t)(uintptr_t)prop_values;
    if (ioctl(fd, DRM_IOCTL_MODE_GETCONNECTOR, conn) < 0) {
        free(encoders);
        free(mode_buf);
        free(props);
        free(prop_values);
        return -1;
    }
    free(encoders);
    free(props);
    free(prop_values);
    *modes = mode_buf;
    return 0;
}

static void draw_frame(uint32_t *pix, int width, int height, uint32_t stride,
                       double elapsed, double duration, int *flush_y0,
                       int *flush_y1)
{
    int cx = width / 2;
    int cy = height / 2;
    int gap = width >= 1200 ? 36 : 22;
    int bar_w = width >= 1200 ? 10 : 7;
    int max_h = width >= 1200 ? 44 : 26;
    double phase = elapsed * 4.2;
    int y0 = cy - (max_h + 4);
    int y1 = cy + (max_h + 4);
    int bar_half = width >= 1200 ? 170 : 100;
    int bar_y = cy + (height >= 700 ? 70 : 46);

    fill_rect(pix, stride, cx - 5 * gap, y0, cx + 5 * gap, y1, BG);
    for (int i = 0; i < 5; i++) {
        double pulse = 0.5 + 0.5 * sin(phase - (double)i * 0.95);
        int h = (int)(max_h * (0.35 + 0.65 * pulse) + 0.5);
        int x = cx + (i - 2) * gap - bar_w / 2;
        int top = cy - h / 2;
        int r = (int)(48 + 184 * pulse);
        int g = (int)(74 + 154 * pulse);
        int blue = (int)(106 + 149 * pulse);
        fill_rect(pix, stride, x, top, x + bar_w, top + h,
                  (uint32_t)((r << 16) | (g << 8) | blue));
    }
    fill_rect(pix, stride, cx - bar_half - 2, bar_y - 1,
              cx + bar_half + 2, bar_y + 4, BG);
    fill_rect(pix, stride, cx - bar_half, bar_y, cx + bar_half, bar_y + 3,
              BAR_TRACK);
    double p = duration <= 0.0 ? 1.0 : elapsed / duration;
    if (p < 0.0)
        p = 0.0;
    if (p > 1.0)
        p = 1.0;
    int fill = (int)(bar_half * 2.0 * p + 0.5);
    if (fill > 0)
        fill_rect(pix, stride, cx - bar_half, bar_y,
                  cx - bar_half + fill, bar_y + 3, BAR_FILL);
    *flush_y0 = y0;
    *flush_y1 = bar_y + 4;
}

static void flush_rows(uint8_t *map, uint32_t pitch, int y0, int y1)
{
    if (y0 < 0)
        y0 = 0;
    for (int y = y0; y < y1; y++)
        flush_range(map + (size_t)y * pitch, pitch);
}

int main(int argc, char **argv)
{
    const char *route_arg;
    const char *ready_path = NULL;
    int hold_ms = 700;
    int bridge_mode = 0;
    int fd;
    uint32_t crtc_id = 0;
    uint32_t conn_id = 0;
    uint32_t *crtcs = NULL;
    uint32_t *connectors = NULL;
    struct drm_mode_card_res res;
    struct drm_mode_modeinfo mode;
    struct dumb_fb fb;
    uint32_t stride;
    double start;
    double duration;

    if (argc < 2 || (strcmp(argv[1], "hdmi") != 0 &&
                     strcmp(argv[1], "dsi") != 0)) {
        fprintf(stderr,
                "usage: %s hdmi|dsi [hold_ms] [bridge [ready_path]]\n",
                argv[0]);
        return 2;
    }
    route_arg = argv[1];
    if (argc >= 3)
        hold_ms = atoi(argv[2]);
    if (argc >= 4 && strcmp(argv[3], "bridge") == 0) {
        bridge_mode = 1;
        if (argc >= 5)
            ready_path = argv[4];
    }
    if (hold_ms < 200)
        hold_ms = 200;
    if (hold_ms > 5000)
        hold_ms = 5000;

    signal(SIGTERM, on_signal);
    signal(SIGINT, on_signal);
    if (bridge_mode)
        prctl(PR_SET_PDEATHSIG, SIGTERM);
    fd = open("/dev/dri/card0", O_RDWR | O_CLOEXEC);
    if (fd < 0) {
        perror("open /dev/dri/card0");
        return 1;
    }
    if (ioctl(fd, DRM_IOCTL_SET_MASTER, 0) < 0) {
        fprintf(stderr, "DRM SET_MASTER failed: %s\n", strerror(errno));
        close(fd);
        return 1;
    }
    if (get_resources(fd, &res, &crtcs, &connectors) < 0 ||
        res.count_crtcs == 0) {
        fprintf(stderr, "DRM resources failed\n");
        close(fd);
        return 1;
    }
    crtc_id = crtcs[0];
    memset(&mode, 0, sizeof(mode));
    for (uint32_t i = 0; i < res.count_connectors; i++) {
        struct drm_mode_get_connector conn;
        struct drm_mode_modeinfo *modes = NULL;
        uint32_t wanted_type = strcmp(route_arg, "hdmi") == 0
                                  ? DRM_MODE_CONNECTOR_HDMIA
                                  : DRM_MODE_CONNECTOR_DSI;
        if (get_connector(fd, connectors[i], &conn, &modes) < 0)
            continue;
        if (conn.connector_type != wanted_type ||
            conn.connection != 1 || conn.count_modes == 0) {
            free(modes);
            continue;
        }
        int chosen = -1;
        for (uint32_t m = 0; m < conn.count_modes; m++) {
            if (chosen < 0)
                chosen = (int)m;
            if (modes[m].type & DRM_MODE_TYPE_PREFERRED) {
                chosen = (int)m;
                break;
            }
        }
        if (chosen >= 0) {
            conn_id = conn.connector_id;
            mode = modes[chosen];
        }
        free(modes);
        if (conn_id)
            break;
    }
    free(crtcs);
    free(connectors);
    if (!conn_id) {
        fprintf(stderr, "target connector not found: %s\n", route_arg);
        close(fd);
        return 1;
    }
    int width = (int)mode.hdisplay;
    int height = (int)mode.vdisplay;
    if (width <= 0 || height <= 0 ||
        create_dumb(fd, width, height, &fb) < 0) {
        fprintf(stderr, "dumb framebuffer failed: %s\n", strerror(errno));
        close(fd);
        return 1;
    }
    stride = fb.pitch / 4;
    fill_rect((uint32_t *)fb.map, stride, 0, 0, width, height, BG);
    flush_range(fb.map, fb.size);

    struct drm_mode_crtc crtc;
    memset(&crtc, 0, sizeof(crtc));
    crtc.crtc_id = crtc_id;
    crtc.fb_id = fb.fb_id;
    crtc.set_connectors_ptr = (uint64_t)(uintptr_t)&conn_id;
    crtc.count_connectors = 1;
    crtc.mode = mode;
    crtc.mode_valid = 1;
    if (ioctl(fd, DRM_IOCTL_MODE_SETCRTC, &crtc) < 0) {
        fprintf(stderr, "SETCRTC failed: %s\n", strerror(errno));
        close(fd);
        return 1;
    }
    fprintf(stderr, "splash route=%s mode=%dx%d\n", route_arg, width, height);

    start = now_seconds();
    duration = (double)hold_ms / 1000.0;
    double next_draw = start;
    while (!stop_requested) {
        double now = now_seconds();
        double elapsed = now - start;
        if (elapsed >= duration)
            break;
        if (now >= next_draw) {
            int y0 = 0;
            int y1 = 0;
            draw_frame((uint32_t *)fb.map, width, height, stride, elapsed,
                       duration, &y0, &y1);
            flush_rows(fb.map, fb.pitch, y0, y1);
            next_draw = now + 0.025;
        }
        struct timespec ts = {0, 8000000};
        nanosleep(&ts, NULL);
    }
    if (bridge_mode && !stop_requested) {
        if (ioctl(fd, DRM_IOCTL_DROP_MASTER, 0) < 0) {
            fprintf(stderr, "DRM DROP_MASTER failed: %s\n", strerror(errno));
            close(fd);
            return 1;
        }
        if (ready_path) {
            int ready_fd = open(
                ready_path,
                O_WRONLY | O_CREAT | O_TRUNC | O_CLOEXEC | O_NOFOLLOW,
                0600
            );
            if (ready_fd >= 0) {
                const char marker[] = "ready\n";
                ssize_t written = write(ready_fd, marker, sizeof(marker) - 1);
                if (written != (ssize_t)(sizeof(marker) - 1))
                    fprintf(stderr, "splash ready marker write failed\n");
                close(ready_fd);
            }
        }
        fprintf(stderr, "splash bridge_ready route=%s\n", route_arg);
        double deadline = now_seconds() + 60.0;
        while (!stop_requested && now_seconds() < deadline) {
            struct timespec ts = {0, 50000000};
            nanosleep(&ts, NULL);
        }
    }
    return 0;
}
