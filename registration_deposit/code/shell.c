#include "shell.h"

#include <inttypes.h>
#include <stdio.h>
#include <string.h>

#include "codec.h"

static void out_kv_u(shell_out_fn out, void *ctx, const char *key, uint64_t v)
{
    char l[80];
    snprintf(l, sizeof(l), "INFO,%s,%" PRIu64, key, v);
    out(ctx, l);
}

/* MON,<result for this reading>,<latch>,<largest fall rate required by any pair>,<rate in use> */
static void out_monitor(const authority_t *a, shell_out_fn out, void *ctx)
{
    if (a->cfg.watch.mode == WATCH_OFF && !a->latched) {
        return;
    }
    char l[80];
    snprintf(l, sizeof(l), "MON,%s,%d,%" PRIu32 ",%" PRIu32, ratemon_result_name(a->watched), a->latched ? 1 : 0,
             a->watch.need_fall, authority_working_fall(a));
    out(ctx, l);
}

static void cmd_req(authority_t *a, int argc, char **argv, shell_out_fn out, void *ctx)
{
    authority_request_t q;
    memset(&q, 0, sizeof(q));
    q.cmd_body = argc > 1 ? argv[1] : NULL;
    q.cmd_tag = argc > 2 ? argv[2] : NULL;
    if (a->cfg.arch == ARCH_GATEWAY && argc == 4) {
        q.value = argv[3];
    } else if (a->cfg.arch == ARCH_SIGNED_NODE && argc == 5) {
        q.ev_body = argv[3];
        q.ev_tag = argv[4];
    } else if (!(a->cfg.arch == ARCH_DIRECT && argc == 3)) {
        q.cmd_body = NULL; /* wrong argument count for this architecture: BAD_FORM */
    }
    const authority_decision_t d = authority_request(a, &q);

    char l[256];
    static const auth_stage_t SHOWN[] = { STAGE_CMD_AUTH, STAGE_SENSOR, STAGE_POLICY, STAGE_COMMITTED, STAGE_ACTED };
    int w = snprintf(l, sizeof(l), "TIM");
    for (size_t i = 0; i < sizeof(SHOWN) / sizeof(SHOWN[0]); i++) {
        w += snprintf(l + w, sizeof(l) - (size_t)w, ",%" PRId64, d.stage_us[SHOWN[i]]);
    }
    out(ctx, l);
    snprintf(l, sizeof(l), "RES,%s,%s,%" PRId64 ",%d,%" PRId64, d.reason == EV_OK ? "ACCEPT" : "REJECT",
             ev_reason_name(d.reason), d.total_us, d.value, d.store_us);
    out(ctx, l);
    if (a->cfg.guard.on) {
        snprintf(l, sizeof(l), "CERT,%" PRId64, d.age_ms);
        out(ctx, l);
    }
    out_monitor(a, out, ctx);
    if (a->screen != NULL && a->screen->mode != SCREEN_OFF) {
        const screen_result_t *s = &a->screen->last;
        const float tau = a->screen->model != NULL ? a->screen->model->tau : 0.0f;
        int n = snprintf(l, sizeof(l), "SCR,%.4f,%.4f,%d,%d,", (double)s->score, (double)tau, s->cls, s->vetoed);
        for (int i = 0; i < SCREEN_FEATURES && n > 0 && (size_t)n < sizeof(l); i++) {
            n += snprintf(l + n, sizeof(l) - (size_t)n, i ? ";%.0f" : "%.0f", (double)s->f[i]);
        }
        out(ctx, l);
    }
    out(ctx, "#OK");
}

static void cmd_info(const authority_t *a, shell_out_fn out, void *ctx)
{
    char l[80];
    out(ctx, "INFO,role,authority");
    snprintf(l, sizeof(l), "INFO,arch,%c", (char)a->cfg.arch);
    out(ctx, l);
    out_kv_u(out, ctx, "fresh", (uint64_t)a->cfg.fresh);
    out(ctx, a->cfg.order == ORDER_ACT_FIRST ? "INFO,order,after" : "INFO,order,before");
    out_kv_u(out, ctx, "journal", a->cfg.journal ? 1 : 0);
    out_kv_u(out, ctx, "window_ms", a->cfg.window_ms);
    out_kv_u(out, ctx, "hard_max_pulse_ms", a->cfg.limits.hard_max_pulse_ms);
    out_kv_u(out, ctx, "cooldown_ms", a->cfg.limits.cooldown_ms);
    out_kv_u(out, ctx, "sensor_samples", (uint64_t)a->cfg.sensor_samples);
    out_kv_u(out, ctx, "ready", a->ready ? 1 : 0);
    out_kv_u(out, ctx, "boot", a->boot);
    out_kv_u(out, ctx, "ram_cmd", a->ram_cmd);
    out_kv_u(out, ctx, "ram_ev", a->ram_ev);
    out_kv_u(out, ctx, "stored_cmd", a->stored.cmd_ctr);
    out_kv_u(out, ctx, "stored_ev", a->stored.ev_ctr);
    out_kv_u(out, ctx, "stored_phase", a->stored.phase);
    out_kv_u(out, ctx, "guard", a->cfg.guard.on ? 1 : 0);
    out_kv_u(out, ctx, "anchored", a->cert.have ? 1 : 0);
    out_kv_u(out, ctx, "monitor", (uint64_t)a->cfg.watch.mode);
    out_kv_u(out, ctx, "sample_ms", a->cfg.watch.sample_ms);
    out_kv_u(out, ctx, "latched", a->latched ? 1 : 0);
    out_kv_u(out, ctx, "mon_observed", a->watch.observed);
    out_kv_u(out, ctx, "mon_pairs", a->watch.pairs);
    out_kv_u(out, ctx, "mon_contradictions", a->watch.contradictions);
    out_kv_u(out, ctx, "mon_need_fall", a->watch.need_fall);
}

/* monitor off | observe|failsafe|adaptive <sample ms> | reset */
static const char *set_monitor(authority_t *a, int argc, char **argv)
{
    static const char *const MODES[] = { "off", "observe", "failsafe", "adaptive", "persist" };
    if (argc == 2 && strcmp(argv[1], "reset") == 0) {
        return authority_monitor_reset(a) ? "#OK" : "#ERR,monitor reset failed";
    }
    authority_config_t c = a->cfg;
    for (int m = WATCH_OFF; argc >= 2 && m <= WATCH_PERSIST; m++) {
        uint64_t v = 0;
        if (strcmp(argv[1], MODES[m]) != 0 || argc != (m == WATCH_OFF ? 2 : (m == WATCH_PERSIST && argc == 4) ? 4 : 3) ||
            (m != WATCH_OFF && !codec_parse_u64(argv[2], 1000000, &v))) {
            continue;
        }
        c.watch.mode = (watch_mode_t)m;
        c.watch.sample_ms = (uint32_t)v;
        uint64_t pct = 100;
        if (argc == 4 && (m != WATCH_PERSIST || !codec_parse_u64(argv[3], 1000, &pct))) {
            continue;
        }
        c.watch.headroom_pct = (uint32_t)pct;
        return authority_configure(a, &c) ? "#OK" : "#ERR,bad monitor";
    }
    return "#ERR,bad monitor";
}

/* guard off | guard <fall/s> <rise/s> <noise> <drift ppm> <tail ms> [max age ms] */
static bool set_guard(authority_t *a, int argc, char **argv)
{
    authority_config_t c = a->cfg;
    if (argc == 2 && strcmp(argv[1], "off") == 0) {
        memset(&c.guard, 0, sizeof(c.guard));
        return authority_configure(a, &c);
    }
    uint64_t v[6] = { 0 };
    if (argc != 6 && argc != 7) {
        return false;
    }
    for (int i = 0; i < argc - 1; i++) {
        if (!codec_parse_u64(argv[i + 1], 1000000, &v[i])) {
            return false;
        }
    }
    c.guard.on = true;
    c.guard.fall_per_s = (uint32_t)v[0];
    c.guard.rise_per_s = (uint32_t)v[1];
    c.guard.noise = (uint32_t)v[2];
    c.guard.drift_ppm = (uint32_t)v[3];
    c.guard.tail_ms = (uint32_t)v[4];
    c.guard.max_age_ms = (uint32_t)v[5];
    return authority_configure(a, &c);
}

/* One-argument settings: window, cooldown, samples, order, journal. */
static bool set_option(authority_t *a, const char *name, const char *arg)
{
    authority_config_t c = a->cfg;
    uint64_t v = 0;
    const bool number = codec_parse_u64(arg, 600000, &v);
    if (strcmp(name, "window") == 0 && number) {
        c.window_ms = (uint32_t)v;
    } else if (strcmp(name, "cooldown") == 0 && number) {
        c.limits.cooldown_ms = (uint32_t)v;
    } else if (strcmp(name, "samples") == 0 && number && v <= 31) {
        c.sensor_samples = (int)v;
    } else if (strcmp(name, "order") == 0 && strcmp(arg, "before") == 0) {
        c.order = ORDER_COMMIT_FIRST;
    } else if (strcmp(name, "order") == 0 && strcmp(arg, "after") == 0) {
        c.order = ORDER_ACT_FIRST;
    } else if (strcmp(name, "journal") == 0 && number && v <= 1) {
        c.journal = v == 1;
    } else {
        return false;
    }
    return authority_configure(a, &c);
}

static bool is_option(const char *s)
{
    return strcmp(s, "window") == 0 || strcmp(s, "cooldown") == 0 || strcmp(s, "samples") == 0 ||
           strcmp(s, "order") == 0 || strcmp(s, "journal") == 0;
}

bool shell_authority(authority_t *a, char *line, shell_out_fn out, void *ctx)
{
    char *argv[SHELL_MAX_ARGS];
    /* Peek at the first word without disturbing the line, so unknown commands stay intact. */
    const size_t head = strcspn(line, " ");
    char name[12] = { 0 };
    if (head == 0 || head >= sizeof(name)) {
        return false;
    }
    memcpy(name, line, head);
    if (strcmp(name, "req") != 0 && strcmp(name, "chal") != 0 && strcmp(name, "receipt") != 0 &&
        strcmp(name, "mode") != 0 && strcmp(name, "clear") != 0 && strcmp(name, "info") != 0 &&
        strcmp(name, "screen") != 0 && strcmp(name, "guard") != 0 && strcmp(name, "anchor") != 0 &&
        strcmp(name, "monitor") != 0 &&
        !is_option(name)) {
        return false;
    }
    const int argc = codec_split_args(line, argv, SHELL_MAX_ARGS);
    if (argc <= 0) {
        out(ctx, "#ERR,bad arguments");
    } else if (strcmp(name, "req") == 0) {
        cmd_req(a, argc, argv, out, ctx);
    } else if (strcmp(name, "chal") == 0 && argc == 1) {
        char nonce[EV_NONCE_HEX + 1], l[48];
        if (authority_challenge(a, nonce)) {
            snprintf(l, sizeof(l), "CHAL,%s", nonce);
            out(ctx, l);
            out(ctx, "#OK");
        } else {
            out(ctx, "#ERR,no challenge");
        }
    } else if (strcmp(name, "receipt") == 0 && argc == 2) {
        char body[EV_BODY_MAX + 1], tag[EV_TAG_MAX + 1], l[EV_BODY_MAX + EV_TAG_MAX + 16];
        if (authority_receipt(a, argv[1], body, sizeof(body), tag, sizeof(tag))) {
            snprintf(l, sizeof(l), "RCPT,%s,%s", body, tag);
            out(ctx, l);
            out(ctx, "#OK");
        } else {
            out(ctx, "#ERR,no receipt");
        }
    } else if (strcmp(name, "mode") == 0 && argc == 3 && strlen(argv[1]) == 1 && strlen(argv[2]) == 1) {
        authority_config_t c = a->cfg;
        c.arch = (auth_arch_t)argv[1][0];
        c.fresh = (fresh_mode_t)(argv[2][0] - '0');
        out(ctx, argv[2][0] >= '0' && authority_configure(a, &c) ? "#OK" : "#ERR,bad mode");
    } else if (strcmp(name, "screen") == 0 && argc == 2) { /* 0 off, 1 observe, 2 enforce */
        uint64_t v = 0;
        if (a->screen != NULL && codec_parse_u64(argv[1], SCREEN_ENFORCE, &v)) {
            a->screen->mode = (screen_mode_t)v;
            screen_reset(a->screen);
            out(ctx, "#OK");
        } else {
            out(ctx, "#ERR,no screen");
        }
    } else if (strcmp(name, "guard") == 0) {
        out(ctx, set_guard(a, argc, argv) ? "#OK" : "#ERR,bad guard");
    } else if (strcmp(name, "anchor") == 0 && argc == 3) {
        char l[48];
        const ev_reason_t why = authority_anchor(a, argv[1], argv[2]);
        snprintf(l, sizeof(l), "ANC,%s,%s", why == EV_OK ? "ACCEPT" : "REJECT", ev_reason_name(why));
        out(ctx, l);
        out_monitor(a, out, ctx);
        out(ctx, "#OK");
    } else if (strcmp(name, "monitor") == 0) {
        out(ctx, set_monitor(a, argc, argv));
    } else if (strcmp(name, "clear") == 0 && argc == 1) {
        out(ctx, authority_clear(a) ? "#OK" : "#ERR,clear failed");
    } else if (strcmp(name, "info") == 0 && argc == 1) {
        cmd_info(a, out, ctx);
        out(ctx, "#OK");
    } else if (is_option(name) && argc == 2) {
        out(ctx, set_option(a, name, argv[1]) ? "#OK" : "#ERR,bad value");
    } else {
        out(ctx, "#ERR,bad arguments");
    }
    return true;
}

bool shell_sensor(sensor_node_t *s, char *line, shell_out_fn out, void *ctx)
{
    if (strcmp(line, "timed 0") == 0 || strcmp(line, "timed 1") == 0) { /* instrumentation */
        s->timed = line[6] == '1';
        out(ctx, "#OK");
        return true;
    }
    if (strncmp(line, "read", 4) != 0 || (line[4] != ' ' && line[4] != '\0')) {
        return false;
    }
    char *argv[SHELL_MAX_ARGS];
    if (codec_split_args(line, argv, SHELL_MAX_ARGS) != 2) {
        out(ctx, "#ERR,bad arguments");
        return true;
    }
    char body[EV_BODY_MAX + 1], tag[EV_TAG_MAX + 1], l[EV_BODY_MAX + EV_TAG_MAX + 40];
    int64_t sign_us = 0;
    const sensor_status_t st = sensor_read(s, argv[1], body, sizeof(body), tag, sizeof(tag), &sign_us);
    if (st != SENSOR_OK) {
        snprintf(l, sizeof(l), "#ERR,%s", sensor_status_text(st));
        out(ctx, l);
    } else {
        snprintf(l, sizeof(l), "EV,%s,%s,%" PRId64, body, tag, sign_us);
        out(ctx, l);
        out(ctx, "#OK");
    }
    return true;
}
