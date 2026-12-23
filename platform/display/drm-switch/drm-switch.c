#define _GNU_SOURCE
// drm-switch: 在单 CRTC 的 meson-drm 上切换 HDMI / DSI 输出
// 交叉编译: aarch64-linux-gnu-gcc -O2 -static -Wall -I. -D__user= -o drm-switch drm-switch.c
// 不依赖 libdrm，直接 ioctl(DRM_IOCTL_*)；connector/crtc 用遍历 id 发现（绕过 GETRESOURCES 数组错位）

#include <stdio.h>
#include <stdarg.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#include <fcntl.h>
#include <errno.h>
#include <stdint.h>
#include <signal.h>
#include <time.h>
#include <poll.h>
#include <sys/socket.h>
#include <sys/ioctl.h>
#include <sys/mman.h>
#include <linux/netlink.h>

#include "uapi/drm.h"
#include "uapi/drm_mode.h"
#include "uapi/drm_fourcc.h"

#define DRM_DEV     "/dev/dri/card0"
#define MAX_CONN    256
#define MAX_CRTC    64
#define MAX_MODES   64

static int fd = -1;
static volatile sig_atomic_t stop = 0;

struct conn_info {
    uint32_t id;
    uint32_t type;          /* 1=HDMI-A 类型名不可靠，用 type+type_id */
    uint32_t type_id;
    uint32_t encoder_id;
    int      connected;
    uint32_t nmodes;
    struct drm_mode_modeinfo modes[MAX_MODES];
};

/* DRM connector_type 枚举值（drm_mode.h 的 DRM_MODE_CONNECTOR_*） */
static const char *conn_type_name(uint32_t t)
{
    switch (t) {
    case 1:  return "VGA";
    case 2:  return "DVI-I";
    case 3:  return "DVI-D";
    case 4:  return "DVI-A";
    case 5:  return "Composite";
    case 6:  return "SVIDEO";
    case 7:  return "LVDS";
    case 8:  return "Component";
    case 9:  return "DIN";
    case 10: return "DP";
    case 11: return "HDMI-A";
    case 12: return "HDMI-B";
    case 13: return "TV";
    case 14: return "eDP";
    case 15: return "Virtual";
    case 16: return "DSI";
    case 17: return "DPI";
    default: return "?";
    }
}

/* 填充 conn 结构；成功返回 0 */
static int probe_conn(uint32_t id, struct conn_info *out)
{
    struct drm_mode_get_connector c;
    memset(&c, 0, sizeof(c));
    c.connector_id = id;
    if (ioctl(fd, DRM_IOCTL_MODE_GETCONNECTOR, &c) < 0)
        return -1;

    memset(out, 0, sizeof(*out));
    out->id = id;
    out->type = c.connector_type;
    out->type_id = c.connector_type_id;
    out->encoder_id = c.encoder_id;
    out->connected = (c.connection == 1);
    uint32_t want = c.count_modes;
    out->nmodes = want;            /* 先如实记录 */

    if (want) {
        uint32_t n = want > MAX_MODES ? MAX_MODES : want;
        memset(out->modes, 0, sizeof(out->modes));
        memset(&c, 0, sizeof(c));
        c.connector_id = id;
        c.count_modes = n;
        c.modes_ptr = (uint64_t)(uintptr_t)out->modes;
        if (ioctl(fd, DRM_IOCTL_MODE_GETCONNECTOR, &c) < 0) {
            out->nmodes = 0;
            return 0;
        }
        out->nmodes = c.count_modes < n ? c.count_modes : n;
        out->encoder_id = c.encoder_id;
        out->connected = (c.connection == 1);
    }
    return 0;
}

static int find_conn_by_type(uint32_t want_type, struct conn_info *out)
{
    for (uint32_t id = 1; id < MAX_CONN; id++) {
        struct conn_info ci;
        if (probe_conn(id, &ci) == 0) {
            if (ci.type == want_type) { *out = ci; return 0; }
        }
    }
    return -1;
}

static int find_crtc(uint32_t *out, int *w, int *h, uint32_t *fb)
{
    for (uint32_t id = 1; id < MAX_CRTC; id++) {
        struct drm_mode_crtc c;
        memset(&c, 0, sizeof(c));
        c.crtc_id = id;
        if (ioctl(fd, DRM_IOCTL_MODE_GETCRTC, &c) == 0 && c.mode_valid) {
            *out = id;
            *w = c.mode.hdisplay;
            *h = c.mode.vdisplay;
            *fb = c.fb_id;
            return 0;
        }
    }
    return -1;
}

/* ---------- list ---------- */
static int cmd_list(void)
{
    printf("=== Connectors ===\n");
    int nconn = 0;
    for (uint32_t id = 1; id < MAX_CONN; id++) {
        struct conn_info ci;
        if (probe_conn(id, &ci) < 0) continue;
        nconn++;
        printf("  conn %-3u  %s-%u  connected=%d  encoder=%u  modes=%u\n",
               ci.id, conn_type_name(ci.type), ci.type_id,
               ci.connected, ci.encoder_id, ci.nmodes);
        for (uint32_t m = 0; m < ci.nmodes; m++)
            printf("       [%u] %-12s %ux%u  clock=%u\n", m, ci.modes[m].name,
                   ci.modes[m].hdisplay, ci.modes[m].vdisplay, ci.modes[m].clock);
    }
    if (!nconn) printf("  (none)\n");

    printf("=== CRTCs ===\n");
    for (uint32_t id = 1; id < MAX_CRTC; id++) {
        struct drm_mode_crtc c;
        memset(&c, 0, sizeof(c));
        c.crtc_id = id;
        if (ioctl(fd, DRM_IOCTL_MODE_GETCRTC, &c) == 0) {
            printf("  crtc %-3u  valid=%d  fb=%u  %ux%u\n",
                   id, c.mode_valid, c.fb_id, c.mode.hdisplay, c.mode.vdisplay);
        }
    }

    /* 谁占着 master */
    printf("=== master 探测(只读，不抢) ===\n");
    printf("  (若 SETCRTC 报 EACCES 说明桌面正持有 master)\n");
    return 0;
}

/* ---------- 建 dumb fb 并填测试图案 ---------- */
struct dumb_fb {
    uint32_t handle, pitch, size, fb_id;
    void *ptr;
};

static int create_dumb_fb(int w, int h, struct dumb_fb *d, const char *pattern)
{
    struct drm_mode_create_dumb cd;
    memset(&cd, 0, sizeof(cd));
    cd.width = w; cd.height = h; cd.bpp = 32;
    if (ioctl(fd, DRM_IOCTL_MODE_CREATE_DUMB, &cd) < 0) {
        perror("CREATE_DUMB"); return -1;
    }
    d->handle = cd.handle; d->pitch = cd.pitch; d->size = cd.size;

    struct drm_mode_map_dumb md;
    memset(&md, 0, sizeof(md));
    md.handle = d->handle;
    if (ioctl(fd, DRM_IOCTL_MODE_MAP_DUMB, &md) < 0) {
        perror("MAP_DUMB"); return -1;
    }
    d->ptr = mmap(0, d->size, PROT_READ | PROT_WRITE, MAP_SHARED, fd, md.offset);
    if (d->ptr == MAP_FAILED) { perror("mmap"); d->ptr = NULL; return -1; }

    /* 填图案：
       stripes = 竖直色条（能一眼看出屏是否在工作、方向和刷新）
       solid   = 纯色
       bars    = 横向三色条 + 底部灰阶
    */
    uint8_t *p = (uint8_t *)d->ptr;
    for (int y = 0; y < h; y++) {
        uint32_t *row = (uint32_t *)(p + (size_t)y * d->pitch);
        for (int x = 0; x < w; x++) {
            uint32_t v;
            if (!strcmp(pattern, "solid")) {
                v = 0x3020c0;  /* 蓝紫 */
            } else if (!strcmp(pattern, "bars")) {
                int band = y * 4 / h;
                if      (band == 0) v = 0xff0000;   /* 红 */
                else if (band == 1) v = 0x00ff00;   /* 绿 */
                else if (band == 2) v = 0x0000ff;   /* 蓝 */
                else                v = ((x * 32 / w) * 8) << 16 |
                                        ((x * 32 / w) * 8) << 8  |
                                        ((x * 32 / w) * 8);
            } else { /* stripes 默认 */
                int col = x * 8 / w;
                switch (col) {
                case 0: v = 0xff0000; break;
                case 1: v = 0x00ff00; break;
                case 2: v = 0x0000ff; break;
                case 3: v = 0xffffff; break;
                case 4: v = 0x000000; break;
                case 5: v = 0xffff00; break;
                case 6: v = 0x00ffff; break;
                default: v = 0xff00ff; break;
                }
                /* 顶部加一条纯白横线，确认原点方向 */
                if (y < 4) v = 0xffffff;
            }
            /* XRGB8888: 高8位保留，0x00RRGGBB */
            row[x] = v;
        }
    }

    struct drm_mode_fb_cmd2 fc;
    memset(&fc, 0, sizeof(fc));
    fc.width = w; fc.height = h;
    fc.pixel_format = DRM_FORMAT_XRGB8888;
    fc.handles[0] = d->handle;
    fc.pitches[0] = d->pitch;
    if (ioctl(fd, DRM_IOCTL_MODE_ADDFB2, &fc) < 0) {
        perror("ADDFB2"); return -1;
    }
    d->fb_id = fc.fb_id;
    return 0;
}

static void on_stop(int s) { (void)s; stop = 1; }

static int hdmi_edid_valid(void);

/* ---------- switch ---------- */
static int cmd_switch(uint32_t want_type, const char *pattern, int hold)
{
    struct conn_info ci;

    if (ioctl(fd, DRM_IOCTL_SET_MASTER, 0) == 0) {
        printf("SET_MASTER: OK\n");
    } else {
        printf("SET_MASTER: 失败 %s (errno=%d) —— 桌面正持有 master，需先停桌面\n",
               strerror(errno), errno);
        return 2;
    }

    if (find_conn_by_type(want_type, &ci) < 0) {
        fprintf(stderr, "找不到 type=%u 的 connector\n", want_type);
        ioctl(fd, DRM_IOCTL_DROP_MASTER, 0);
        return 1;
    }
    printf("目标 connector: %u (%s-%u) connected=%d modes=%u\n",
           ci.id, conn_type_name(ci.type), ci.type_id, ci.connected, ci.nmodes);
    if (!ci.nmodes) {
        fprintf(stderr, "该 connector 无可用模式\n");
        ioctl(fd, DRM_IOCTL_DROP_MASTER, 0);
        return 1;
    }
    if (want_type == 11 && !hdmi_edid_valid()) {
        fprintf(stderr, "HDMI EDID 无效，拒绝使用内核 fallback 模式\n");
        ioctl(fd, DRM_IOCTL_DROP_MASTER, 0);
        return 1;
    }

    struct drm_mode_modeinfo mode = ci.modes[0];
    for (uint32_t i = 0; i < ci.nmodes; i++) {
        if (!strcmp(ci.modes[i].name, "640x480") ||
            (ci.modes[i].hdisplay == 640 && ci.modes[i].vdisplay == 480)) {
            mode = ci.modes[i]; break;
        }
    }
    printf("使用模式: %s %ux%u clock=%u\n", mode.name, mode.hdisplay, mode.vdisplay, mode.clock);

    uint32_t crtc_id; int cw, ch; uint32_t oldfb;
    if (find_crtc(&crtc_id, &cw, &ch, &oldfb) < 0) {
        fprintf(stderr, "找不到有效 CRTC\n");
        ioctl(fd, DRM_IOCTL_DROP_MASTER, 0);
        return 1;
    }
    printf("CRTC: %u (当前 %dx%d fb=%u)\n", crtc_id, cw, ch, oldfb);

    struct dumb_fb d;
    memset(&d, 0, sizeof(d));
    if (create_dumb_fb(mode.hdisplay, mode.vdisplay, &d, pattern) < 0) {
        ioctl(fd, DRM_IOCTL_DROP_MASTER, 0);
        return 1;
    }
    printf("dumb fb: id=%u %ux%u pitch=%u size=%u\n",
           d.fb_id, mode.hdisplay, mode.vdisplay, d.pitch, d.size);

    uint32_t conns[1] = { ci.id };

    /* 关键：先 disable CRTC，强制内核走完整 modeset（否则只做 plane 更新，
       mode_changed/connectors_changed 全 0，bridge 链不 enable，
       panel prepare 不调用，ST7701 收不到 GIP 初始化序列） */
    struct drm_mode_crtc off;
    memset(&off, 0, sizeof(off));
    off.crtc_id = crtc_id;
    off.fb_id = 0;
    off.set_connectors_ptr = 0;
    off.count_connectors = 0;
    off.mode_valid = 0;
    if (ioctl(fd, DRM_IOCTL_MODE_SETCRTC, &off) < 0)
        printf("先 disable 失败（继续尝试）: %s\n", strerror(errno));
    else
        printf("已 disable CRTC（强制完整 modeset）\n");
    usleep(120000);

    struct drm_mode_crtc set;
    memset(&set, 0, sizeof(set));
    set.crtc_id = crtc_id;
    set.fb_id = d.fb_id;
    set.set_connectors_ptr = (uint64_t)(uintptr_t)conns;
    set.count_connectors = 1;
    set.mode = mode;
    set.mode_valid = 1;
    if (ioctl(fd, DRM_IOCTL_MODE_SETCRTC, &set) < 0) {
        printf("SETCRTC 失败: %s (errno=%d)\n", strerror(errno), errno);
        ioctl(fd, DRM_IOCTL_DROP_MASTER, 0);
        return 1;
    }
    printf("SETCRTC: 成功！画面已切到 %s\n", conn_type_name(ci.type));
    fflush(stdout);

    if (hold) {
        if (hold < 0)
            printf("持续保持（SIGINT/SIGTERM 退出）...\n");
        else
            printf("保持 %d 秒（Ctrl-C 提前退出）...\n", hold);
        fflush(stdout);
        signal(SIGINT, on_stop);
        signal(SIGTERM, on_stop);
        for (int elapsed = 0; !stop && (hold < 0 || elapsed < hold); elapsed++)
            sleep(1);
    }

    ioctl(fd, DRM_IOCTL_DROP_MASTER, 0);
    if (d.ptr) munmap(d.ptr, d.size);
    return 0;
}

/* ---------- stage 1 HPD policy prototype ---------- */

enum watch_route {
    W_NONE = 0,
    W_DSI,
    W_HDMI,
};

struct watch_output {
    int route;
    uint32_t crtc_id;
    uint32_t conn_id;
    struct drm_mode_modeinfo mode;
    struct dumb_fb fb;
};

static const char *watch_route_name(int route)
{
    switch (route) {
    case W_DSI:  return "dsi";
    case W_HDMI: return "hdmi";
    default:     return "none";
    }
}

static long long mono_ms(void)
{
    struct timespec ts;
    clock_gettime(CLOCK_MONOTONIC, &ts);
    return (long long)ts.tv_sec * 1000 + ts.tv_nsec / 1000000;
}

static void watch_log(const char *fmt, ...)
{
    char tbuf[32];
    time_t t = time(NULL);
    struct tm *tm = localtime(&t);
    va_list ap;

    strftime(tbuf, sizeof tbuf, "%Y-%m-%dT%H:%M:%S%z", tm);
    printf("%s ", tbuf);
    va_start(ap, fmt);
    vprintf(fmt, ap);
    va_end(ap);
    putchar('\n');
    fflush(stdout);
}

static int read_text_file(const char *path, char *buf, size_t size)
{
    int f = open(path, O_RDONLY | O_CLOEXEC);
    ssize_t n;

    if (f < 0)
        return -1;
    n = read(f, buf, size - 1);
    close(f);
    if (n < 0)
        return -1;
    buf[n] = 0;
    while (n > 0 && (buf[n - 1] == '\n' || buf[n - 1] == '\r'))
        buf[--n] = 0;
    return 0;
}

static int hdmi_edid_valid(void)
{
    unsigned char buf[512];
    static const unsigned char header[8] = {
        0x00, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0x00
    };
    int f = open("/sys/class/drm/card0-HDMI-A-1/edid",
                 O_RDONLY | O_CLOEXEC);
    ssize_t n;

    if (f < 0)
        return 0;
    n = read(f, buf, sizeof(buf));
    close(f);
    if (n < 128)
        return 0;
    return memcmp(buf, header, sizeof(header)) == 0;
}

static void watch_cleanup_fb(struct dumb_fb *d)
{
    if (d->fb_id) {
        uint32_t id = d->fb_id;
        ioctl(fd, DRM_IOCTL_MODE_RMFB, &id);
    }
    if (d->handle) {
        struct drm_mode_destroy_dumb dd = { .handle = d->handle };
        ioctl(fd, DRM_IOCTL_MODE_DESTROY_DUMB, &dd);
    }
    if (d->ptr && d->ptr != MAP_FAILED)
        munmap(d->ptr, d->size);
    memset(d, 0, sizeof(*d));
}

static int watch_probe_all(struct conn_info *hdmi, struct conn_info *dsi)
{
    int have_hdmi = 0, have_dsi = 0;

    memset(hdmi, 0, sizeof(*hdmi));
    memset(dsi, 0, sizeof(*dsi));
    for (uint32_t id = 1; id < MAX_CONN && !(have_hdmi && have_dsi); id++) {
        struct conn_info ci;
        if (probe_conn(id, &ci) < 0)
            continue;
        if (ci.type == 11 && !have_hdmi) {
            *hdmi = ci;
            have_hdmi = 1;
        } else if (ci.type == 16 && !have_dsi) {
            *dsi = ci;
            have_dsi = 1;
        }
    }
    return have_hdmi || have_dsi ? 0 : -1;
}

static void watch_choose_mode(const struct conn_info *ci,
                              struct drm_mode_modeinfo *mode)
{
    *mode = ci->modes[0];
    for (uint32_t i = 0; i < ci->nmodes; i++) {
        if (!strcmp(ci->modes[i].name, "640x480") ||
            (ci->modes[i].hdisplay == 640 &&
             ci->modes[i].vdisplay == 480)) {
            *mode = ci->modes[i];
            return;
        }
    }
}

static void watch_state_file(int active, int candidate,
                             long long candidate_since,
                             unsigned ok, unsigned fail,
                             const char *last_error,
                             const struct conn_info *hdmi,
                             const struct conn_info *dsi)
{
    char tmp[256] = "/run/a20-video-policy.json.tmp";
    char path[256] = "/run/a20-video-policy.json";
    char tbuf[32], hen[32] = "", hdpms[32] = "", den[32] = "", ddpms[32] = "";
    char edid[4096];
    int edid_len = 0, f;
    ssize_t n;
    time_t t = time(NULL);
    struct tm *tm = localtime(&t);
    long long age = mono_ms() - candidate_since;

    if (age < 0)
        age = 0;
    strftime(tbuf, sizeof tbuf, "%Y-%m-%dT%H:%M:%S%z", tm);
    read_text_file("/sys/class/drm/card0-HDMI-A-1/enabled",
                   hen, sizeof hen);
    read_text_file("/sys/class/drm/card0-HDMI-A-1/dpms",
                   hdpms, sizeof hdpms);
    read_text_file("/sys/class/drm/card0-DSI-1/enabled",
                   den, sizeof den);
    read_text_file("/sys/class/drm/card0-DSI-1/dpms",
                   ddpms, sizeof ddpms);
    f = open("/sys/class/drm/card0-HDMI-A-1/edid", O_RDONLY | O_CLOEXEC);
    if (f >= 0) {
        edid_len = (int)read(f, edid, sizeof(edid));
        close(f);
        if (edid_len < 0)
            edid_len = 0;
    }

    f = open(tmp, O_WRONLY | O_CREAT | O_TRUNC | O_CLOEXEC, 0644);
    if (f < 0)
        return;
    n = dprintf(f,
        "{\"time\":\"%s\",\"pid\":%d,\"active_route\":\"%s\","
        "\"candidate\":\"%s\",\"candidate_age_ms\":%lld,"
        "\"successful_switches\":%u,\"failed_switches\":%u,"
        "\"last_error\":\"%s\","
        "\"hdmi\":{\"connected\":%d,\"modes\":%u,\"edid_bytes\":%d,"
        "\"enabled\":\"%s\",\"dpms\":\"%s\"},"
        "\"dsi\":{\"connected\":%d,\"modes\":%u,"
        "\"enabled\":\"%s\",\"dpms\":\"%s\"}}\n",
        tbuf, (int)getpid(), watch_route_name(active),
        watch_route_name(candidate), age, ok, fail,
        last_error ? last_error : "",
        hdmi ? hdmi->connected : 0, hdmi ? hdmi->nmodes : 0, edid_len,
        hen, hdpms,
        dsi ? dsi->connected : 0, dsi ? dsi->nmodes : 0,
        den, ddpms);
    if (n > 0 && fsync(f) == 0) {
        close(f);
        rename(tmp, path);
    } else {
        close(f);
        unlink(tmp);
    }
}

static int watch_apply_route(int route, const struct conn_info *hdmi,
                             const struct conn_info *dsi,
                             struct watch_output *active)
{
    const struct conn_info *ci = route == W_HDMI ? hdmi : dsi;
    struct drm_mode_modeinfo mode;
    struct dumb_fb new_fb;
    uint32_t crtc_id, oldfb, conns[1];
    int cw, ch;
    struct drm_mode_crtc off, set;

    if (!ci->connected || !ci->nmodes) {
        watch_log("route_unavailable route=%s connected=%d modes=%u",
                  watch_route_name(route), ci->connected, ci->nmodes);
        return -1;
    }
    if (route == W_HDMI && !hdmi_edid_valid()) {
        watch_log("route_unavailable route=hdmi reason=no_edid");
        return -1;
    }
    watch_choose_mode(ci, &mode);
    if (find_crtc(&crtc_id, &cw, &ch, &oldfb) < 0) {
        watch_log("route_failed route=%s reason=no_valid_crtc",
                  watch_route_name(route));
        return -1;
    }
    memset(&new_fb, 0, sizeof(new_fb));
    if (create_dumb_fb(mode.hdisplay, mode.vdisplay, &new_fb,
                       route == W_HDMI ? "bars" : "solid") < 0) {
        watch_log("route_failed route=%s reason=create_dumb_fb",
                  watch_route_name(route));
        return -1;
    }

    conns[0] = ci->id;
    memset(&off, 0, sizeof(off));
    off.crtc_id = crtc_id;
    if (ioctl(fd, DRM_IOCTL_MODE_SETCRTC, &off) < 0)
        watch_log("crtc_disable_warn errno=%d", errno);
    usleep(120000);

    memset(&set, 0, sizeof(set));
    set.crtc_id = crtc_id;
    set.fb_id = new_fb.fb_id;
    set.set_connectors_ptr = (uint64_t)(uintptr_t)conns;
    set.count_connectors = 1;
    set.mode = mode;
    set.mode_valid = 1;
    if (ioctl(fd, DRM_IOCTL_MODE_SETCRTC, &set) < 0) {
        watch_log("route_failed route=%s reason=setcrtc errno=%d",
                  watch_route_name(route), errno);
        watch_cleanup_fb(&new_fb);
        if (active->route != W_NONE && active->fb.fb_id) {
            struct drm_mode_crtc restore;
            memset(&restore, 0, sizeof(restore));
            restore.crtc_id = active->crtc_id;
            restore.fb_id = active->fb.fb_id;
            restore.set_connectors_ptr =
                (uint64_t)(uintptr_t)&active->conn_id;
            restore.count_connectors = 1;
            restore.mode = active->mode;
            restore.mode_valid = 1;
            if (ioctl(fd, DRM_IOCTL_MODE_SETCRTC, &restore) == 0)
                watch_log("rollback route=%s",
                          watch_route_name(active->route));
            else
                watch_log("rollback_failed errno=%d", errno);
        }
        return -1;
    }

    watch_log("route_applied route=%s connector=%u mode=%s %ux%u",
              watch_route_name(route), ci->id, mode.name,
              mode.hdisplay, mode.vdisplay);
    if (active->route != W_NONE)
        watch_cleanup_fb(&active->fb);
    active->route = route;
    active->crtc_id = crtc_id;
    active->conn_id = ci->id;
    active->mode = mode;
    active->fb = new_fb;
    return 0;
}

static int watch_open_uevent(void)
{
    int s = socket(AF_NETLINK, SOCK_DGRAM, NETLINK_KOBJECT_UEVENT);
    struct sockaddr_nl sa;

    if (s < 0)
        return -1;
    memset(&sa, 0, sizeof(sa));
    sa.nl_family = AF_NETLINK;
    sa.nl_groups = 1;
    if (bind(s, (struct sockaddr *)&sa, sizeof(sa)) < 0) {
        close(s);
        return -1;
    }
    fcntl(s, F_SETFL, fcntl(s, F_GETFL, 0) | O_NONBLOCK);
    return s;
}

static int watch_drain_uevents(int nl)
{
    char buf[8192];
    int got_drm = 0;

    if (nl < 0)
        return 0;
    for (;;) {
        ssize_t n = recv(nl, buf, sizeof(buf) - 1, MSG_DONTWAIT);
        if (n <= 0)
            break;
        if (memmem(buf, (size_t)n, "SUBSYSTEM=drm", 13))
            got_drm = 1;
    }
    return got_drm;
}

static int cmd_watch(int debounce_ms, int poll_ms)
{
    int nl, force_refresh = 1, next_poll = 0;
    struct conn_info hdmi, dsi;
    struct watch_output active;
    int candidate = W_NONE;
    long long candidate_since = mono_ms();
    long long retry_after = 0;
    unsigned ok = 0, fail = 0;
    char last_error[128] = "";
    char last_hdmi[32] = "", last_dsi[32] = "";

    memset(&hdmi, 0, sizeof(hdmi));
    memset(&dsi, 0, sizeof(dsi));
    memset(&active, 0, sizeof(active));

    if (ioctl(fd, DRM_IOCTL_SET_MASTER, 0) < 0) {
        fprintf(stderr, "SET_MASTER failed: %s (%d); stop LordOS first\n",
                strerror(errno), errno);
        return 2;
    }
    nl = watch_open_uevent();
    watch_log("policy_start uevent=%s debounce_ms=%d poll_ms=%d",
              nl >= 0 ? "netlink" : "poll-only", debounce_ms, poll_ms);

    while (!stop) {
        struct pollfd pfd;
        int pr, drm_event;
        long long now;
        char hs[32] = "", ds[32] = "";

        pfd.fd = nl;
        pfd.events = POLLIN;
        pfd.revents = 0;
        pr = poll(&pfd, nl >= 0 ? 1 : 0, 200);
        drm_event = 0;
        if (pr > 0 && (pfd.revents & POLLIN))
            drm_event = watch_drain_uevents(nl);

        now = mono_ms();
        if (now >= next_poll) {
            next_poll = (int)(now + poll_ms);
            if (read_text_file("/sys/class/drm/card0-HDMI-A-1/status",
                               hs, sizeof(hs)) < 0)
                hs[0] = 0;
            if (read_text_file("/sys/class/drm/card0-DSI-1/status",
                               ds, sizeof(ds)) < 0)
                ds[0] = 0;
            if (strcmp(hs, last_hdmi) || strcmp(ds, last_dsi)) {
                watch_log("poll_change hdmi=%s dsi=%s", hs, ds);
                force_refresh = 1;
            }
            snprintf(last_hdmi, sizeof(last_hdmi), "%s", hs);
            snprintf(last_dsi, sizeof(last_dsi), "%s", ds);
        }

        if (drm_event)
            watch_log("uevent subsystem=drm");
        if (drm_event || force_refresh) {
            int desired;
            if (watch_probe_all(&hdmi, &dsi) < 0) {
                last_error[0] = 0;
                snprintf(last_error, sizeof(last_error),
                         "no DRM connector found");
                watch_state_file(active.route, candidate,
                                 candidate_since, ok, fail, last_error,
                                 &hdmi, &dsi);
                continue;
            }
            if (hdmi.connected && hdmi.nmodes && hdmi_edid_valid())
                desired = W_HDMI;
            else if (dsi.connected && dsi.nmodes)
                desired = W_DSI;
            else
                desired = W_NONE;
            snprintf(last_hdmi, sizeof(last_hdmi), "%s",
                     hdmi.connected ? "connected" : "disconnected");
            snprintf(last_dsi, sizeof(last_dsi), "%s",
                     dsi.connected ? "connected" : "disconnected");
            if (desired != candidate) {
                candidate = desired;
                candidate_since = mono_ms();
                watch_log("candidate route=%s hdmi=%d/%u dsi=%d/%u",
                          watch_route_name(candidate), hdmi.connected,
                          hdmi.nmodes, dsi.connected, dsi.nmodes);
            }
            watch_state_file(active.route, candidate, candidate_since,
                             ok, fail, last_error, &hdmi, &dsi);
            force_refresh = 0;
        }

        now = mono_ms();
        if (candidate != W_NONE && candidate != active.route &&
            now - candidate_since >= debounce_ms &&
            now >= retry_after) {
            watch_log("transition from=%s to=%s stable_ms=%lld",
                      watch_route_name(active.route),
                      watch_route_name(candidate),
                      now - candidate_since);
            if (watch_apply_route(candidate, &hdmi, &dsi, &active) == 0) {
                ok++;
                last_error[0] = 0;
                retry_after = 0;
            } else {
                fail++;
                snprintf(last_error, sizeof(last_error),
                         "failed to apply %s", watch_route_name(candidate));
                retry_after = now + 3000;
                candidate_since = now;
            }
            watch_state_file(active.route, candidate, candidate_since,
                             ok, fail, last_error, &hdmi, &dsi);
        } else if (now >= next_poll - 50) {
            watch_state_file(active.route, candidate, candidate_since,
                             ok, fail, last_error, &hdmi, &dsi);
        }
    }

    watch_log("policy_stopped");
    watch_cleanup_fb(&active.fb);
    ioctl(fd, DRM_IOCTL_DROP_MASTER, 0);
    if (nl >= 0)
        close(nl);
    return 0;
}

static void usage(const char *p)
{
    fprintf(stderr,
        "用法: %s <命令>\n"
        "  list                          列出 connector / CRTC\n"
        "  dsi   [图案] [保持秒数]       切到内置屏(DSI)，默认 stripes 保持30；负数持续\n"
        "  hdmi  [图案] [保持秒数]       切到 HDMI-A；负数持续\n"
        "  watch [去抖ms] [轮询ms]       阶段1 HPD策略（默认500/1000）\n"
        "  图案: stripes|bars|solid\n", p);
}

int main(int argc, char **argv)
{
    if (argc < 2) { usage(argv[0]); return 2; }

    fd = open(DRM_DEV, O_RDWR | O_CLOEXEC);
    if (fd < 0) { perror("open " DRM_DEV); return 1; }
    signal(SIGINT, on_stop);
    signal(SIGTERM, on_stop);

    int rc;
    if (!strcmp(argv[1], "list")) {
        rc = cmd_list();
    } else if (!strcmp(argv[1], "dsi")) {
        const char *pat = argc > 2 ? argv[2] : "stripes";
        int hold = argc > 3 ? atoi(argv[3]) : 30;
        rc = cmd_switch(16 /* DSI */, pat, hold);
    } else if (!strcmp(argv[1], "hdmi")) {
        const char *pat = argc > 2 ? argv[2] : "stripes";
        int hold = argc > 3 ? atoi(argv[3]) : 30;
        rc = cmd_switch(11 /* HDMI-A */, pat, hold);
    } else if (!strcmp(argv[1], "watch")) {
        int debounce_ms = argc > 2 ? atoi(argv[2]) : 500;
        int poll_ms = argc > 3 ? atoi(argv[3]) : 1000;
        if (debounce_ms < 0)
            debounce_ms = 0;
        if (poll_ms < 100)
            poll_ms = 100;
        rc = cmd_watch(debounce_ms, poll_ms);
    } else {
        usage(argv[0]); rc = 2;
    }
    close(fd);
    return rc;
}
