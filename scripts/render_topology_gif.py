#!/usr/bin/env python3
"""Render the maruta topology animation (docs/index.html hero) to a GIF.

Output: docs/assets/topology.gif (1520x600, 30 fps, ~10 s, loops forever).
Everything is drawn at 2x supersampling then downscaled with Lanczos.
"""
import os
import math
from PIL import Image, ImageDraw, ImageFont

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FRAMES = os.path.join(BASE, "docs", "_frames")
OUT_GIF = os.path.join(BASE, "docs", "assets", "topology.gif")

VIEW_W, VIEW_H = 760.0, 300.0
OUT_W, OUT_H = 1520, 600       # final 2x resolution
SS = 2.0                        # draw at 3040x1200 then downscale to 1520x600
S = OUT_W / VIEW_W * SS         # viewBox unit -> draw unit

W, H = int(VIEW_W * S), int(VIEW_H * S)

BG = "#08090b"
PANEL = "#0b0d10"
LINE = "#1a1e23"
FG = "#d9dfe6"
DIM = "#8b95a0"
ACCENT = "#c8f269"
ACCENT_SOFT = "#14200c"
DOWN = "#ff6b6b"
PKT_GLOW = "#2b3a15"

# Same font family as the site's --mono stack (JetBrains Mono), with fallbacks.
_FONT_CANDIDATES = [
    os.path.expanduser("~/Library/Fonts/JetBrainsMono[wght].ttf"),
    "/Library/Fonts/JetBrainsMono[wght].ttf",
    "/usr/share/fonts/truetype/jetbrains-mono/JetBrainsMono-Regular.ttf",
    "/usr/share/fonts/JetBrainsMono/JetBrainsMono-Regular.ttf",
    "/System/Library/Fonts/SFNSMono.ttf",
]
MONO = next((p for p in _FONT_CANDIDATES if os.path.exists(p)), _FONT_CANDIDATES[-1])
FONT_MAIN = ImageFont.truetype(MONO, int(13 * S))
FONT_SUB = ImageFont.truetype(MONO, int(9.5 * S))

TY = [50, 104, 158, 212]        # tunnel box centers y
TUNNELS = [("t0 :1081", 32), ("t1 :1082", 86), ("t2 :1083", 140), ("t3 :1084", 194)]

DURATION = 12.0
FPS = 30
SPAWN_START = 0.12
SPAWN_EVERY = 0.56
PKT_LIFETIME = 1.6
DOWN_START = 1.9
DOWN_END = 4.5


def P(x, y):
    return (x * S, y * S)


def dashed_rect(d, x, y, w, h, color, width, dash=3.0, gap=3.0):
    def seg(x1, y1, x2, y2):
        length = math.hypot(x2 - x1, y2 - y1)
        if length <= 0:
            return
        ux, uy = (x2 - x1) / length, (y2 - y1) / length
        pos = 0.0
        while pos < length:
            end = min(pos + dash, length)
            d.line([(x1 + ux * pos, y1 + uy * pos), (x1 + ux * end, y1 + uy * end)],
                   fill=color, width=width)
            pos += dash + gap

    seg(x, y, x + w, y)
    seg(x + w, y, x + w, y + h)
    seg(x + w, y + h, x, y + h)
    seg(x, y + h, x, y)


def rounded_box(d, x, y, w, h, fill, stroke, width, radius=4.0, dashed=False):
    xy = [x, y, x + w, y + h]
    if dashed:
        # fill as plain rounded rect, dashed stroke as straight segments
        d.rounded_rectangle(xy, radius=radius, fill=fill)
        dashed_rect(d, x, y, w, h, stroke, width)
    else:
        d.rounded_rectangle(xy, radius=radius, fill=fill, outline=stroke, width=width)


def text_center(d, cx, cy, txt, font, fill):
    d.text((cx, cy), txt, font=font, fill=fill, anchor="mm")


def draw_frame(t):
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    lw = max(1, int(1.5 * S / 2))
    down = DOWN_START <= t < DOWN_END

    # stale down state? just draw
    # --- lines ---
    lines = [
        (112, 142, 168, 142),
        (318, 142, 410, TY[0]), (318, 142, 410, TY[1]),
        (318, 142, 410, TY[2]), (318, 142, 410, TY[3]),
        (540, TY[0], 600, 142), (540, TY[1], 600, 142),
        (540, TY[2], 600, 142), (540, TY[3], 600, 142),
    ]
    for x1, y1, x2, y2 in lines:
        d.line([P(x1, y1), P(x2, y2)], fill=LINE, width=lw)

    # --- clients box ---
    rounded_box(d, *P(16, 118), 96 * S, 48 * S, PANEL, LINE, lw)
    text_center(d, 64 * S, 134 * S, "clients", FONT_MAIN, FG)
    text_center(d, 64 * S, 151 * S, "curl · app", FONT_SUB, DIM)

    # --- haproxy box ---
    rounded_box(d, *P(168, 108), 150 * S, 68 * S, PANEL, LINE, lw)
    text_center(d, 243 * S, 126 * S, "haproxy :1080", FONT_MAIN, FG)
    text_center(d, 243 * S, 148 * S, "roundrobin", FONT_SUB, DIM)
    text_center(d, 243 * S, 163 * S, "t2 DOWN" if down else "4 tunnels up", FONT_SUB,
                DOWN if down else DIM)
    # --- remote box ---
    rounded_box(d, *P(600, 118), 140 * S, 48 * S, PANEL, LINE, lw)
    text_center(d, 670 * S, 134 * S, "ssh -D", FONT_MAIN, FG)
    text_center(d, 670 * S, 151 * S, "remote hosts", FONT_SUB, DIM)

    # --- tunnel boxes ---
    for i, (label, y) in enumerate(TUNNELS):
        is_down = down and i == 2
        active = active_until[i] > t
        if is_down:
            fill, stroke, txt = PANEL, DOWN, DOWN
            rounded_box(d, *P(410, y), 130 * S, 36 * S, fill, stroke, lw, dashed=True)
        elif active:
            fill, stroke, txt = ACCENT_SOFT, ACCENT, FG
            rounded_box(d, *P(410, y), 130 * S, 36 * S, fill, stroke, lw)
        else:
            fill, stroke, txt = PANEL, LINE, FG
            rounded_box(d, *P(410, y), 130 * S, 36 * S, fill, stroke, lw)
        text_center(d, 475 * S, (y + 18) * S, label, FONT_MAIN, txt)

    # --- packets ---
    for p in packets:
        age0, idx = p
        p_pos = (t - age0) / PKT_LIFETIME
        if p_pos < 0 or p_pos >= 1:
            continue
        pts = [(64, 142), (243, 142), (410, TY[idx]), (540, TY[idx]), (600, 142), (670, 142)]
        lens = [math.hypot(pts[k+1][0]-pts[k][0], pts[k+1][1]-pts[k][1]) for k in range(len(pts)-1)]
        total = sum(lens)
        acc = 0.0
        x, y = pts[0]
        for k, ln in enumerate(lens):
            frac = ln / total
            if p_pos <= acc + frac or k == len(lens) - 1:
                f = max(0.0, min(1.0, (p_pos - acc) / frac))
                x = pts[k][0] + (pts[k+1][0] - pts[k][0]) * f
                y = pts[k][1] + (pts[k+1][1] - pts[k][1]) * f
                break
            acc += frac
        cx, cy = P(x, y)
        r = 3.2 * S
        d.ellipse([cx - r * 2.6, cy - r * 2.6, cx + r * 2.6, cy + r * 2.6], fill=PKT_GLOW)
        d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=ACCENT)

    return img


def simulate():
    global packets, active_until
    packets = []          # list of (spawn_time, tunnel_idx)
    active_until = [0.0, 0.0, 0.0, 0.0]
    rr = 0
    next_spawn = SPAWN_START
    frames = []
    n = int(round(DURATION * FPS))

    def is_down_at(t):
        return DOWN_START <= t < DOWN_END

    for f in range(n + 1):
        t = f / FPS
        # spawn packets up to t
        while next_spawn <= t + 1e-9:
            down = is_down_at(next_spawn)
            # pick next tunnel not down (mirrors JS pick())
            for k in range(4):
                i = (rr + k) % 4
                if not (down and i == 2):
                    rr = (i + 1) % 4
                    packets.append((next_spawn, i))
                    active_until[i] = next_spawn + 0.38
                    break
            next_spawn += SPAWN_EVERY
        packets[:] = [p for p in packets if t - p[0] < PKT_LIFETIME]
        frames.append(draw_frame(t))

    return frames


def main():
    os.makedirs(FRAMES, exist_ok=True)
    for f in os.listdir(FRAMES):
        if f.endswith(".png"):
            os.remove(os.path.join(FRAMES, f))

    frames = simulate()
    for i, img in enumerate(frames):
        img = img.resize((OUT_W, OUT_H), Image.LANCZOS)
        img.save(os.path.join(FRAMES, f"{i:04d}.png"))
    print("frames:", len(frames))


if __name__ == "__main__":
    main()
