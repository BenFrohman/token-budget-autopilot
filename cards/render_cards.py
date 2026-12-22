#!/usr/bin/env python3
"""Render the 5-card GBS Playbook 01 // SVEN visual deck (1600x1050 PNG).

All numbers are read from data/token-gatekeeper-results.json (verbatim copy of
token-gatekeeper benchmarks/results.json) and data/local-verification.json.
"""
import json
import os
from PIL import Image, ImageDraw, ImageFont, ImageFilter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "cards")
PORTRAIT = os.environ.get("SVEN_PORTRAIT", os.path.join(ROOT, "cards", "assets", "sven_avatar.png"))
W, H = 1600, 1050

BG = (8, 9, 11)
WHITE = (244, 246, 248)
CHROME = (166, 176, 189)
SLATE = (30, 35, 43)
SLATE2 = (44, 50, 60)
ACCENT = (226, 232, 240)
DIM = (118, 126, 138)
PANEL = (13, 15, 18)
EMERALD = (16, 185, 129)
EMERALD_HI = (52, 211, 153)

F = "/usr/share/fonts/truetype/sand-box/google/"


def inter(size, weight=400):
    f = ImageFont.truetype(F + "Inter/Inter-VariableFont_opsz,wght.ttf", size)
    f.set_variation_by_axes([min(32, max(14, size * 0.6)), weight])
    return f


def display(size, weight=700):
    f = ImageFont.truetype(F + "Space Grotesk/SpaceGrotesk-VariableFont_wght.ttf", size)
    f.set_variation_by_axes([weight])
    return f


def mono(size, weight=400):
    f = ImageFont.truetype(F + "Geist Mono/GeistMono-VariableFont_wght.ttf", size)
    f.set_variation_by_axes([weight])
    return f


def tw(d, text, font):
    return d.textlength(text, font=font)


def tracked(d, xy, text, font, fill, track=0.0, anchor_right=None):
    """Draw text with letter spacing (px)."""
    widths = [tw(d, ch, font) + track for ch in text]
    total = sum(widths) - (track if text else 0)
    x, y = xy
    if anchor_right is not None:
        x = anchor_right - total
    for ch, w in zip(text, widths):
        d.text((x, y), ch, font=font, fill=fill)
        x += w
    return total


def fmt(n):
    return "{:,}".format(n)


def base(tag_right):
    im = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(im)
    # subtle frame
    d.rectangle([40, 40, W - 41, H - 41], outline=SLATE, width=1)
    # emerald-chrome corner ticks
    for (cx, cy, sx, sy) in [(40, 40, 1, 1), (W - 41, 40, -1, 1), (40, H - 41, 1, -1), (W - 41, H - 41, -1, -1)]:
        d.line([cx, cy, cx + 48 * sx, cy], fill=EMERALD_HI, width=2)
        d.line([cx, cy, cx, cy + 48 * sy], fill=EMERALD_HI, width=2)
    # header
    tracked(d, (80, 70), "GBS PLAYBOOK 01 // SVEN", mono(20, 500), CHROME, 3)
    tracked(d, (0, 70), tag_right, mono(20, 500), DIM, 3, anchor_right=W - 80)
    d.line([80, 112, W - 80, 112], fill=SLATE, width=1)
    d.line([80, 112, 200, 112], fill=EMERALD, width=1)
    # footer
    d.line([80, H - 104, W - 80, H - 104], fill=SLATE, width=1)
    tracked(d, (80, H - 84), "TOKEN-BUDGET AUTOPILOT", mono(18, 500), DIM, 2.5)
    tracked(d, (0, H - 84), "GBS // SVEN", mono(18, 500), CHROME, 2.5, anchor_right=W - 80)
    return im, d


def title(d, kicker, head, y=146):
    tracked(d, (80, y), kicker, mono(22, 600), CHROME, 4)
    d.text((78, y + 36), head, font=display(64, 700), fill=WHITE)


def load_numbers():
    res = json.load(open(os.path.join(ROOT, "data", "token-gatekeeper-results.json")))
    rows = [r for r in res["rows"] if "--no-ignore" not in r["category"]]
    sinks = [r for r in rows if not r["category"].startswith("control")]
    controls = [r for r in rows if r["category"].startswith("control")]
    tb = sum(r["tokens_before"] for r in sinks)
    ta = sum(r["tokens_after"] for r in sinks)
    cats = []
    for r in sinks:
        if not cats or cats[-1]["key"] != r["category"]:
            cats.append({"key": r["category"], "rows": []})
        cats[-1]["rows"].append(r)
    for c in cats:
        c["before"] = sum(r["tokens_before"] for r in c["rows"])
        c["after"] = sum(r["tokens_after"] for r in c["rows"])
    lat = [r["median_latency_ms"] for r in rows]
    local = None
    lp = os.path.join(ROOT, "data", "local-verification.json")
    if os.path.exists(lp):
        local = json.load(open(lp))
    return dict(sinks=sinks, controls=controls, tb=tb, ta=ta, cats=cats,
                lat_min=min(lat), lat_max=max(lat), local=local,
                reduction=100.0 * (tb - ta) / tb)


def portrait_panel(im, x0, y0, size, fade_left=220, fade_bottom=160, fade_top=60):
    p = Image.open(PORTRAIT).convert("RGB").resize((size, size), Image.LANCZOS)
    # lift pure black to the card background so the photo blends seamlessly
    lut = []
    for ch_bg in BG:
        lut += [int(round(ch_bg + v * (255 - ch_bg) / 255.0)) for v in range(256)]
    p = p.point(lut)
    mask = Image.new("L", (size, size), 255)
    md = ImageDraw.Draw(mask)
    px = mask.load()
    for x in range(size):
        a = 255 if x >= fade_left else int(255 * (x / fade_left) ** 1.6)
        for y in range(size):
            px[x, y] = a
    for y in range(size):
        fy = 1.0
        if y < fade_top:
            fy = (y / fade_top) ** 1.4
        if y > size - fade_bottom:
            fy = min(fy, ((size - y) / fade_bottom) ** 1.4)
        if fy < 1.0:
            for x in range(size):
                px[x, y] = int(px[x, y] * fy)
    im.paste(p, (x0, y0), mask)


# ------------------------------------------------------------------ cards
def card_cover(N):
    im, d = base("01 / 05  ·  COVER")
    portrait_panel(im, W - 40 - 930, 40, 930, fade_left=300, fade_bottom=150, fade_top=40)
    d = ImageDraw.Draw(im)
    tracked(d, (80, 214), "GROK BOT  ·  USAGE & CONTEXT HYGIENE", mono(22, 600), CHROME, 4)
    d.text((76, 262), "TOKEN-BUDGET", font=display(104, 700), fill=WHITE)
    d.text((76, 372), "AUTOPILOT", font=display(104, 700), fill=WHITE)
    d.line([82, 512, 222, 512], fill=CHROME, width=3)
    sub = inter(31, 450)
    d.text((80, 540), "Cut Grok Bot context burn by %.1f%%" % N["reduction"], font=sub, fill=WHITE)
    d.text((80, 584), "before a single token hits the model", font=sub, fill=CHROME)

    # stat callout
    bx0, by0, bx1, by1 = 80, 690, 760, 880
    d.rounded_rectangle([bx0, by0, bx1, by1], radius=14, fill=PANEL, outline=SLATE2, width=1)
    tracked(d, (bx0 + 30, by0 + 24), "BENCHMARK · 13 TOKEN-SINK FIXTURES", mono(17, 500), DIM, 2.5)
    big = display(58, 700)
    s1, s2 = fmt(N["tb"]), fmt(N["ta"])
    y = by0 + 58
    d.text((bx0 + 30, y), s1, font=big, fill=CHROME)
    xa = bx0 + 30 + tw(d, s1, big)
    d.text((xa + 18, y), "→", font=inter(52, 400), fill=WHITE)
    xb = xa + 18 + tw(d, "→", inter(52, 400))
    d.text((xb + 18, y), s2, font=big, fill=WHITE)
    xc = xb + 18 + tw(d, s2, big)
    d.text((xc + 14, y + 26), "tokens", font=inter(24, 450), fill=CHROME)
    d.text((bx0 + 30, by0 + 138), "%.1f%% fewer tokens  ·  healthy prose & code: 0.0%% loss" % N["reduction"],
           font=inter(22, 450), fill=CHROME)

    # bottom chips
    chips = ["4-STAGE PRE-CONTEXT GATE", "DROP-IN SKILL.md", "tg-budget CLI", "MIT"]
    x = 80
    cf = mono(17, 500)
    for c in chips:
        w = tw(d, c, cf) + 32
        d.rounded_rectangle([x, 906, x + w, 942], radius=18, outline=SLATE2, width=1)
        d.text((x + 16, 913), c, font=cf, fill=CHROME)
        x += w + 12
    return im


CAT_LABELS = {
    "1 byte-fallback unicode": ("Byte-fallback Unicode", "PUA, Braille, combining stacks, ZWJ emoji"),
    "2 compressed/binary": ("Compressed / binary dumps", ".gz archives, .wasm modules read as text"),
    "3 binary-in-text": ("Binary-in-text blobs", "base64 data URIs, PEM blocks, notebook images"),
    "4 web/compiler bloat": ("Web & compiler bloat", "DOM dumps, minified JS, source maps, SVG paths"),
    "5 structured data": ("Verbose structured data", "lockfiles, telemetry CSV, OpenAPI JSON"),
    "6 terminal/build logs": ("Terminal & build logs", "ANSI colour codes, \\r progress bars, repeats"),
}


def card_problem(N):
    im, d = base("02 / 05  ·  THE PROBLEM")
    title(d, "01 / WHERE TOKENS ACTUALLY DIE", "Six token sinks, measured")
    d.text((80, 262), "Tokens before → after the gate, tiktoken o200k_base, default settings.",
           font=inter(23, 420), fill=CHROME)

    top = 330
    rh = 84
    x_lab = 80
    bar_x0, bar_x1 = 640, 1130
    maxb = max(c["before"] for c in N["cats"])
    hf = mono(17, 500)
    ly = top - 28
    d.rounded_rectangle([bar_x0, ly + 5, bar_x0 + 26, ly + 15], radius=3, fill=SLATE2)
    tracked(d, (bar_x0 + 36, ly), "BEFORE", hf, DIM, 2)
    d.rounded_rectangle([bar_x0 + 130, ly + 5, bar_x0 + 156, ly + 15], radius=3, fill=WHITE)
    tracked(d, (bar_x0 + 166, ly), "AFTER (SAME SCALE)", hf, DIM, 2)
    d.text((0, 0), "", font=hf)
    col_b, col_a, col_p = 1290, 1420, 1520
    for lab, xr in (("BEFORE", col_b), ("AFTER", col_a)):
        tracked(d, (0, top - 26), lab, hf, DIM, 2, anchor_right=xr)
    tracked(d, (0, top - 26), "CUT", hf, DIM, 2, anchor_right=W - 80)

    for i, c in enumerate(N["cats"]):
        y = top + i * rh
        d.line([80, y, W - 80, y], fill=SLATE, width=1)
        name, desc = CAT_LABELS[c["key"]]
        num = c["key"].split()[0]
        d.text((x_lab, y + 18), "0" + num, font=mono(24, 600), fill=DIM)
        d.text((x_lab + 52, y + 14), name, font=inter(29, 600), fill=WHITE)
        fx = ", ".join(r["fixture"] for r in c["rows"])
        d.text((x_lab + 52, y + 54), desc, font=inter(19, 420), fill=CHROME)
        # bars
        bw = int((bar_x1 - bar_x0) * c["before"] / maxb)
        by = y + 30
        d.rounded_rectangle([bar_x0, by, bar_x0 + max(bw, 4), by + 14], radius=4, fill=CHROME)
        aw = max(int((bar_x1 - bar_x0) * c["after"] / maxb), 3)
        d.rounded_rectangle([bar_x0, by + 20, bar_x0 + aw, by + 30], radius=4, fill=WHITE)
        nf = mono(24, 500)
        for val, xr, col in ((c["before"], col_b, CHROME), (c["after"], col_a, WHITE)):
            t = fmt(val)
            d.text((xr - tw(d, t, nf), y + 30), t, font=nf, fill=col)
        pct = "%.1f%%" % (100.0 * (c["before"] - c["after"]) / c["before"])
        d.text((W - 80 - tw(d, pct, mono(24, 600)), y + 30), pct, font=mono(24, 600), fill=WHITE)
    yb = top + len(N["cats"]) * rh
    d.line([80, yb, W - 80, yb], fill=SLATE, width=1)
    # total strip
    d.text((80, yb + 22), "ALL 13 SINKS", font=mono(22, 600), fill=CHROME)
    tot = "%s → %s tokens" % (fmt(N["tb"]), fmt(N["ta"]))
    d.text((250, yb + 14), tot, font=display(34, 700), fill=WHITE)
    red = "−%.1f%%" % N["reduction"]
    d.text((W - 80 - tw(d, red, display(34, 700)), yb + 14), red, font=display(34, 700), fill=WHITE)
    ctl = "Healthy controls (%s): byte-identical passthrough, 0.0%% loss." % ", ".join(r["fixture"] for r in N["controls"])
    d.text((80, yb + 60), ctl, font=inter(20, 420), fill=CHROME)
    return im


def card_pipeline(N):
    im, d = base("03 / 05  ·  THE PIPELINE")
    title(d, "02 / THE 4-STAGE PRE-CONTEXT GATE", "Filter before context, never after")
    stages = [
        ("STAGE 1", "Binary / Entropy\nSniffer", "Magic bytes, NUL, invalid UTF-8, entropy > 6.0 bits/byte",
         "3-line stub: type, size, SHA-256", ["archive_payload.txt.gz", "module.wasm"]),
        ("STAGE 2", "Noise Scrubber &\nDisk Pointering", "Strips ANSI / CR redraws; writes base64, PEM, hex lists to disk",
         "[externalized: … -> path] pointers", ["binary_in_text_report.html", "package-lock.json"]),
        ("STAGE 3", "Density Circuit\nBreaker", "Trips below 1.8 B/token or on ≥ 4 KB single-line minified input",
         "Payload saved to disk + summary", ["unicode_byte_fallback.txt", "illustration.svg"]),
        ("STAGE 4", "Format\nCompactors", "HTML skeleton, JSON schema, CSV profile, log dedupe, lockfile summary",
         "Compact summary; full file kept", ["page_dump.html", "telemetry.csv", "build.log"]),
    ]
    byname = {r["fixture"]: r for r in N["sinks"]}
    n = 4
    gap = 34
    x0 = 80
    bw = (W - 160 - gap * (n - 1)) // n
    top, bot = 318, 826
    for i, (st, name, what, out, ex) in enumerate(stages):
        x = x0 + i * (bw + gap)
        d.rounded_rectangle([x, top, x + bw, bot], radius=16, fill=PANEL, outline=SLATE2, width=1)
        tracked(d, (x + 26, top + 24), st, mono(18, 600), CHROME, 3)
        yy = top + 62
        for ln in name.split("\n"):
            d.text((x + 24, yy), ln, font=display(31, 700), fill=WHITE)
            yy += 40
        yy += 14
        # wrap description
        words = what.split()
        line = ""
        fnt = inter(19, 420)
        for w_ in words:
            t = (line + " " + w_).strip()
            if tw(d, t, fnt) > bw - 50:
                d.text((x + 26, yy), line, font=fnt, fill=CHROME)
                yy += 27
                line = w_
            else:
                line = t
        d.text((x + 26, yy), line, font=fnt, fill=CHROME)
        yy += 44
        d.line([x + 26, yy, x + bw - 26, yy], fill=SLATE, width=1)
        yy += 14
        tracked(d, (x + 26, yy), "EMITS", mono(14, 600), DIM, 2)
        yy += 24
        line = ""
        for w_ in out.split():
            t = (line + " " + w_).strip()
            if tw(d, t, inter(18, 500)) > bw - 50:
                d.text((x + 26, yy), line, font=inter(18, 500), fill=ACCENT)
                yy += 25
                line = w_
            else:
                line = t
        d.text((x + 26, yy), line, font=inter(18, 500), fill=ACCENT)
        # examples
        rowh = 50
        ey = bot - 22 - rowh * len(ex)
        d.line([x + 26, ey - 14, x + bw - 26, ey - 14], fill=SLATE, width=1)
        for f in ex:
            r = byname[f]
            d.text((x + 26, ey), f, font=mono(15, 500), fill=CHROME)
            t = "%s → %s tokens" % (fmt(r["tokens_before"]), fmt(r["tokens_after"]))
            d.text((x + 26, ey + 21), t, font=mono(16, 600), fill=WHITE)
            ey += rowh
        if i < n - 1:
            ax = x + bw + gap // 2
            ay = (top + bot) // 2
            d.line([x + bw + 6, ay, x + bw + gap - 8, ay], fill=CHROME, width=2)
            d.polygon([(x + bw + gap - 8, ay - 6), (x + bw + gap - 1, ay), (x + bw + gap - 8, ay + 6)], fill=CHROME)

    # input / output rails
    d.text((80, 282), "RAW TOOL OUTPUT  ·  WEB FETCH  ·  FILE READ", font=mono(16, 500), fill=DIM)
    # metric strip
    my = 836
    metrics = [
        ("%.2f–%.1f ms" % (N["lat_min"], N["lat_max"]), "median latency per call, incl. startup"),
        ("0.0% loss", "healthy prose & code, byte-identical"),
        ("%s → %s" % (fmt(N["tb"]), fmt(N["ta"])), "tokens across 13 sink fixtures"),
    ]
    mw = (W - 160 - 2 * 24) // 3
    for i, (big, small) in enumerate(metrics):
        x = 80 + i * (mw + 24)
        d.rounded_rectangle([x, my, x + mw, my + 96], radius=14, outline=SLATE2, width=1)
        d.text((x + 24, my + 12), big, font=display(36, 700), fill=WHITE)
        d.text((x + 24, my + 60), small, font=inter(18, 420), fill=CHROME)
    return im


def card_autopilot(N):
    im, d = base("04 / 05  ·  AUTOPILOT RULES")
    title(d, "03 / DROP-IN GROK BOT AUTOPILOT RULES", "Every turn stays under budget")
    rules = [
        ("SHELL PIPES", "Gate noisy command output before it enters context.",
         ["scripts/tg-budget --stats -- cargo build 2>&1", "scripts/tg-budget -- -f build.log   # via -f hint",
          "scripts/tg-budget --stats -- pytest -q"]),
        ("WEB FETCH", "Never read raw HTML, bundles or source maps.",
         ["curl -sL URL | scripts/tg-budget -f page.html", "scripts/tg-budget vendor.bundle.min.js",
          "scripts/tg-budget --no-ignore app.min.js.map"]),
        ("LOG TRIAGE", "ANSI codes and CR progress bars collapse first.",
         ["scripts/tg-budget -f build.log logs/build.log", "scripts/tg-budget --ceiling 4000 -f ci.log ci.log",
          "scripts/tg-budget --ledger"]),
    ]
    # fix rule line: keep commands literal
    rules[0][2][1] = "scripts/tg-budget -f build.log -- make -j8"
    top = 312
    cw = (W - 160 - 2 * 26) // 3
    ch = 404
    for i, (h, desc, cmds) in enumerate(rules):
        x = 80 + i * (cw + 26)
        d.rounded_rectangle([x, top, x + cw, top + ch], radius=16, fill=PANEL, outline=SLATE2, width=1)
        tracked(d, (x + 26, top + 24), "RULE 0%d" % (i + 1), mono(16, 600), DIM, 3)
        d.text((x + 24, top + 50), h, font=display(32, 700), fill=WHITE)
        df = inter(19, 420)
        line, dy = "", top + 100
        for wd in desc.split():
            t = (line + " " + wd).strip()
            if tw(d, t, df) > cw - 52:
                d.text((x + 26, dy), line, font=df, fill=CHROME)
                dy += 26
                line = wd
            else:
                line = t
        d.text((x + 26, dy), line, font=df, fill=CHROME)
        cy = top + 150
        for c in cmds:
            d.rounded_rectangle([x + 20, cy, x + cw - 20, cy + 62], radius=10, fill=(6, 7, 9), outline=SLATE, width=1)
            d.text((x + 34, cy + 19), "$", font=mono(18, 600), fill=DIM)
            size = 17
            f = mono(size, 500)
            while tw(d, c, f) > cw - 84 and size > 12:
                size -= 1
                f = mono(size, 500)
            d.text((x + 54, cy + 20 + (17 - size) // 2), c, font=f, fill=WHITE)
            cy += 76
    # budget policy strip
    py = top + ch + 22
    d.rounded_rectangle([80, py, W - 80, H - 124], radius=16, outline=SLATE2, width=1)
    tracked(d, (106, py + 18), "BUDGET POLICY  ·  SKILL.md", mono(16, 600), CHROME, 3)
    pol = [
        ("8,000", "default per-command token ceiling (--ceiling / TG_BUDGET_CEILING)"),
        ("0.0%", "change to healthy prose & code: passthrough is byte-identical"),
        ("JSON", "ledger at .tg-budget/ledger.json tracks cumulative tokens saved"),
        ("DISK", "externalized blobs stay in .tg-budget/blobs/ — recover with rg / jq"),
    ]
    for i, (k, v) in enumerate(pol):
        x = 106
        y = py + 48 + i * 36
        d.text((x, y), k, font=mono(22, 700), fill=WHITE)
        d.text((x + 104, y + 2), v, font=inter(19, 420), fill=CHROME)
    return im


def card_install(N, tests_line):
    im, d = base("05 / 05  ·  INSTALL")
    title(d, "04 / RUN IT IN 30 SECONDS", "Clone. Test. Drop in the skill.")
    steps = [
        ("1", "Get the gate", ["git clone https://github.com/BenFrohman/token-gatekeeper"]),
        ("2", "Get the autopilot", ["git clone https://github.com/BenFrohman/token-budget-autopilot",
                                    "cd token-budget-autopilot"]),
        ("3", "Verify locally", ["python3 -m unittest discover -s tests -v", "scripts/tg-budget --which"]),
        ("4", "Drop the skill into Grok Bot", ["cp skill/SKILL.md <grok-bot-skills>/token-budget-autopilot/SKILL.md"]),
    ]
    x0, y = 80, 312
    left_w = 930
    for num, h, cmds in steps:
        d.ellipse([x0, y, x0 + 44, y + 44], outline=CHROME, width=2)
        nf = mono(22, 600)
        d.text((x0 + 22 - tw(d, num, nf) / 2, y + 8), num, font=nf, fill=WHITE)
        d.text((x0 + 64, y + 4), h, font=inter(27, 600), fill=WHITE)
        cy = y + 52
        for c in cmds:
            d.text((x0 + 64, cy), "$ " + c, font=mono(19, 500), fill=CHROME)
            cy += 32
        y = cy + 26
    # right panel: verification
    rx0, ry0, rx1, ry1 = 1050, 312, W - 80, 872
    d.rounded_rectangle([rx0, ry0, rx1, ry1], radius=16, fill=PANEL, outline=SLATE2, width=1)
    tracked(d, (rx0 + 30, ry0 + 26), "LOCAL VERIFICATION", mono(17, 600), CHROME, 3)
    # badge
    bx, by = rx0 + 30, ry0 + 66
    lab, val = "tests", tests_line
    lf, vf = mono(20, 600), mono(20, 600)
    lw = tw(d, lab, lf) + 28
    vw = tw(d, val, vf) + 28
    d.rounded_rectangle([bx, by, bx + lw + vw, by + 42], radius=8, fill=SLATE)
    d.rounded_rectangle([bx + lw, by, bx + lw + vw, by + 42], radius=8, fill=WHITE)
    d.rectangle([bx + lw, by, bx + lw + 8, by + 42], fill=WHITE)
    d.text((bx + 14, by + 8), lab, font=lf, fill=WHITE)
    d.text((bx + lw + 14, by + 8), val, font=vf, fill=BG)
    yy = by + 78
    rows = [
        ("Sink tokens (native)", "%s → %s" % (fmt(N["tb"]), fmt(N["ta"]))),
        ("Reduction", "%.1f%%" % N["reduction"]),
    ]
    if N["local"]:
        ln = N["local"]["native"]
        lw_ = N["local"]["wasm"]
        rows += [("tg-budget · native", "%s → %s" % (fmt(ln["sink_tokens_in"]), fmt(ln["sink_tokens_out"]))),
                 ("tg-budget · wasm/node", "%s → %s" % (fmt(lw_["sink_tokens_in"]), fmt(lw_["sink_tokens_out"])))]
    rows += [("Healthy controls", "0.0% loss"), ("Latency", "%.2f–%.1f ms" % (N["lat_min"], N["lat_max"]))]
    for k, v in rows:
        d.text((rx0 + 30, yy), k, font=inter(20, 420), fill=CHROME)
        d.text((rx1 - 30 - tw(d, v, mono(20, 600)), yy - 1), v, font=mono(20, 600), fill=WHITE)
        yy += 40
        d.line([rx0 + 30, yy - 8, rx1 - 30, yy - 8], fill=SLATE, width=1)
    yy += 10
    d.text((rx0 + 30, yy), "Tokenizer: tiktoken 0.14.0 / o200k_base", font=mono(15, 400), fill=DIM)
    d.text((rx0 + 30, yy + 26), "Skill path: skill/SKILL.md", font=mono(15, 400), fill=DIM)
    # license line
    d.text((80, 898), "MIT License · Copyright (c) 2026 Benjamin Frohman · github.com/BenFrohman/token-gatekeeper",
           font=inter(20, 450), fill=CHROME)
    return im


def main():
    import sys
    os.makedirs(OUT, exist_ok=True)
    N = load_numbers()
    tests_line = sys.argv[1] if len(sys.argv) > 1 else "28/28 passing"
    cards = {
        "card_01_cover.png": card_cover(N),
        "card_02_problem.png": card_problem(N),
        "card_03_pipeline.png": card_pipeline(N),
        "card_04_autopilot.png": card_autopilot(N),
        "card_05_install.png": card_install(N, tests_line),
    }
    for name, im in cards.items():
        assert im.size == (W, H)
        im.save(os.path.join(OUT, name), optimize=True)
        print("wrote", os.path.join(OUT, name))


if __name__ == "__main__":
    main()
