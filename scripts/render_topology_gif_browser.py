#!/usr/bin/env python3
"""Render docs/assets/topology.gif from the real page animation.

Why this exists: redrawing the topology with PIL drifted from the site
(packet paths, positions, colours). This script instead loads docs/index.html
in headless Chrome, drives the page's own animation with a virtual clock
(performance.now / rAF / timers), screenshots each frame at 2x, and packs the
frames into a looping GIF with ffmpeg.

Output: 1520x600 (760x300 viewBox at deviceScaleFactor 2), 30 fps, 11.2 s
(20 spawn intervals = 7 packet lifetimes = seamless loop), 336 frames.

Requires: playwright (pip), Google Chrome, ffmpeg, Pillow.
Usage: python3 scripts/render_topology_gif_browser.py
"""
import os
import shutil
import subprocess
import sys
import tempfile

from playwright.sync_api import sync_playwright

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
INDEX = os.path.join(BASE, "docs", "index.html")
OUT_GIF = os.path.join(BASE, "docs", "assets", "topology.gif")

FPS = 30
DURATION = 11.2                 # 20 * 560 ms = 7 * 1600 ms
SCALE = 2                       # deviceScaleFactor -> 1520x600 output

ISOLATE_CSS = """
* { animation: none !important; transition: none !important; }
header, footer, .hero .kicker, .hero h1, .hero .lede, .hero .actions,
#why, #links { display: none !important; }
html, body { margin: 0 !important; padding: 0 !important;
             background: #08090b !important; overflow: hidden !important; }
.wrap { max-width: none !important; padding: 0 !important; }
.hero { padding: 0 !important; }
.topo { margin: 0 !important; padding: 0 !important; border: 0 !important;
        border-radius: 0 !important; width: 760px !important; }
.topo svg { width: 760px !important; height: 300px !important; display: block !important; }
"""

VIRTUAL_CLOCK = r"""
(() => {
  let vt = 0;
  const timers = [];
  let nextId = 1;
  const rafs = [];
  const baseDate = Date.now();
  Object.defineProperty(performance, 'now', { value: () => vt, configurable: true });
  Date.now = () => baseDate + vt;
  window.setTimeout = (fn, delay, ...args) => {
    const id = nextId++;
    timers.push({ id, time: vt + (Number(delay) || 0), fn, args, interval: null });
    return id;
  };
  window.setInterval = (fn, delay, ...args) => {
    const id = nextId++;
    timers.push({ id, time: vt + (Number(delay) || 0), fn, args,
                  interval: Math.max(1, Number(delay) || 0) });
    return id;
  };
  window.clearTimeout = window.clearInterval = (id) => {
    const i = timers.findIndex(t => t.id === id);
    if (i >= 0) timers.splice(i, 1);
  };
  window.requestAnimationFrame = (cb) => {
    const id = nextId++;
    rafs.push({ id, cb });
    return id;
  };
  window.cancelAnimationFrame = (id) => {
    const i = rafs.findIndex(r => r.id === id);
    if (i >= 0) rafs.splice(i, 1);
  };
  window.__marutaTick = (ms) => {
    const target = vt + ms;
    for (;;) {
      let next = target;
      for (const t of timers) if (t.time < next && t.time >= vt) next = t.time;
      vt = next;
      for (;;) {
        let dueIdx = -1;
        for (let i = 0; i < timers.length; i++) {
          if (timers[i].time <= vt + 1e-9) {
            if (dueIdx === -1 || timers[i].time < timers[dueIdx].time) dueIdx = i;
          }
        }
        if (dueIdx === -1) break;
        const due = timers[dueIdx];
        if (due.interval != null) due.time += due.interval;
        else timers.splice(dueIdx, 1);
        try { due.fn.apply(window, due.args); } catch (e) { console.error(e); }
      }
      for (const r of rafs.splice(0)) {
        try { r.cb(vt); } catch (e) { console.error(e); }
      }
      if (vt >= target - 1e-9) break;
    }
    vt = target;
  };
})();
"""


def main() -> int:
    tmp = tempfile.mkdtemp(prefix="maruta-gif-")
    frames_dir = os.path.join(tmp, "frames")
    os.makedirs(frames_dir, exist_ok=True)
    n_frames = int(round(DURATION * FPS))

    with sync_playwright() as p:
        browser = p.chromium.launch(channel="chrome", headless=True)
        ctx = browser.new_context(
            viewport={"width": 800, "height": 340},
            device_scale_factor=SCALE,
        )
        page = ctx.new_page()
        page.add_init_script(VIRTUAL_CLOCK)
        page.goto("file://" + INDEX, wait_until="load")
        page.evaluate("() => document.fonts && document.fonts.ready")
        page.add_style_tag(content=ISOLATE_CSS)
        box = page.locator("#topo svg").bounding_box()
        clip = {"x": box["x"], "y": box["y"], "width": box["width"], "height": box["height"]}

        # prime: let init run at t=0
        page.evaluate("() => window.__marutaTick(0)")
        page.screenshot(path=os.path.join(frames_dir, "0000.png"), clip=clip)

        step = 1000.0 / FPS
        for i in range(1, n_frames):
            page.evaluate("(ms) => window.__marutaTick(ms)", step)
            # tick lands on non-integer ms; accumulate exact times instead
            page.screenshot(path=os.path.join(frames_dir, f"{i:04d}.png"), clip=clip)

        ctx.close()
        browser.close()

    palette = os.path.join(tmp, "palette.png")
    subprocess.run(
        ["ffmpeg", "-y", "-v", "error", "-framerate", str(FPS),
         "-i", os.path.join(frames_dir, "%04d.png"),
         "-vf", "palettegen=stats_mode=diff", palette],
        check=True,
    )
    subprocess.run(
        ["ffmpeg", "-y", "-v", "error", "-framerate", str(FPS),
         "-i", os.path.join(frames_dir, "%04d.png"), "-i", palette,
         "-lavfi", "paletteuse=dither=bayer:bayer_scale=5:diff_mode=rectangle",
         "-loop", "0", OUT_GIF],
        check=True,
    )
    shutil.rmtree(tmp, ignore_errors=True)
    print(f"wrote {OUT_GIF} ({os.path.getsize(OUT_GIF)} bytes, {n_frames} frames)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
