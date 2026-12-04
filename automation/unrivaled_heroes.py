#!/usr/bin/env python3
"""Hero and share images for the three /unrivaled/ pages.

The real Unrivaled shield (data/unrivaled/brand/unrivaled-shield.svg, the
league's own SVG) is rasterized at the exact size it is pasted at, so it is
sharp and never redrawn. Everything else is flat line art drawn with Pillow:
no photos, no people, no text on the artwork, so no third-party photo rights.

Per page, under images/unrivaled/<slug>/:
  hero-1200.webp  1200x675 (16:9, the lead image on the page)
  hero-2x.webp    2400x1350 (srcset 2x)
  og-1200.jpg     1200x630 (og:image and twitter:image)
optimize_images.py leaves hero-*.webp and og-1200.jpg alone.

Run: python automation/unrivaled_heroes.py
"""
from __future__ import annotations

import io
import json
import math
from pathlib import Path

import cairosvg
import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parents[1]
LOGO_SVG = ROOT / 'data' / 'unrivaled' / 'brand' / 'unrivaled-shield.svg'
SCHEDULE = ROOT / 'data' / 'unrivaled' / 'schedule.json'
OUT = ROOT / 'images' / 'unrivaled'
SLUGS = ('hub', 'schedule', 'who-is-not-playing')

HERO = (2400, 1350)
OG = (2400, 1260)
SS = 2  # supersampling for the line art
SHIELD_RATIO = 275 / 386  # width / height of the official SVG

NAVY = (12, 9, 30)
PLUM = (44, 19, 84)
SKY = (96, 190, 236)
VIOLET = (120, 70, 200)
LINE = (150, 205, 245)


def background(size, glow_at, glow=PLUM, spread=0.75):
    w, h = size
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    gx, gy = glow_at[0] * w, glow_at[1] * h
    d = np.sqrt(((xx - gx) / (w * spread)) ** 2 + ((yy - gy) / (h * spread * 1.4)) ** 2)
    t = np.clip(1 - d, 0, 1) ** 1.6
    base = np.array(NAVY, np.float32)
    top = np.array(glow, np.float32)
    rgb = base[None, None, :] * (1 - t[..., None]) + top[None, None, :] * t[..., None]
    # a faint diagonal sheen so the flat area is not banded
    sheen = (np.sin((xx + yy) / (0.6 * w)) * 0.5 + 0.5)[..., None] * 3
    return Image.fromarray(np.clip(rgb + sheen, 0, 255).astype(np.uint8), 'RGB').convert('RGBA')


def shield(height: int) -> Image.Image:
    """The official shield, rasterized at its pasted size."""
    png = cairosvg.svg2png(url=str(LOGO_SVG), output_height=height)
    return Image.open(io.BytesIO(png)).convert('RGBA')


def paste_shield(canvas: Image.Image, cx: int, cy: int, height: int) -> None:
    logo = shield(height)
    x, y = cx - logo.width // 2, cy - logo.height // 2
    glow = Image.new('RGBA', canvas.size, (0, 0, 0, 0))
    halo = Image.new('RGBA', logo.size, (*SKY, 0))
    halo.putalpha(logo.getchannel('A').point(lambda a: int(a * 0.55)))
    glow.paste(halo, (x, y))
    glow = glow.filter(ImageFilter.GaussianBlur(height * 0.07))
    shadow = Image.new('RGBA', canvas.size, (0, 0, 0, 0))
    dark = Image.new('RGBA', logo.size, (0, 0, 0, 0))
    dark.putalpha(logo.getchannel('A').point(lambda a: int(a * 0.5)))
    shadow.paste(dark, (x, y + int(height * 0.025)))
    shadow = shadow.filter(ImageFilter.GaussianBlur(height * 0.03))
    canvas.alpha_composite(glow)
    canvas.alpha_composite(shadow)
    canvas.alpha_composite(logo, (x, y))


class Lines:
    """Anti-aliased line art: draw at SS times the size, then reduce."""

    def __init__(self, size):
        self.size = size
        self.im = Image.new('RGBA', (size[0] * SS, size[1] * SS), (0, 0, 0, 0))
        self.d = ImageDraw.Draw(self.im)

    def line(self, pts, width, color):
        pts = [(x * SS, y * SS) for x, y in pts]
        self.d.line(pts, fill=color, width=int(width * SS), joint='curve')

    def ring(self, cx, cy, r, width, color, a0=0, a1=360):
        box = [(cx - r) * SS, (cy - r) * SS, (cx + r) * SS, (cy + r) * SS]
        self.d.arc(box, a0, a1, fill=color, width=int(width * SS))

    def dashed_ring(self, cx, cy, r, width, color, dashes=28, fill=0.55):
        step = 360 / dashes
        for i in range(dashes):
            self.ring(cx, cy, r, width, color, i * step, i * step + step * fill)

    def box(self, x0, y0, x1, y1, width, color, radius, filled=None):
        b = [x0 * SS, y0 * SS, x1 * SS, y1 * SS]
        self.d.rounded_rectangle(b, radius=radius * SS, outline=color, width=int(width * SS), fill=filled)

    def done(self) -> Image.Image:
        return self.im.resize(self.size, Image.Resampling.LANCZOS)


def fade_left(layer: Image.Image, start: float, end: float) -> Image.Image:
    """Fade a layer's alpha in from the left (start..end as fractions of width)."""
    w, h = layer.size
    ramp = np.clip((np.arange(w, dtype=np.float32) / w - start) / (end - start), 0, 1)
    mask = Image.fromarray((np.tile(ramp, (h, 1)) * 255).astype(np.uint8), 'L')
    alpha = ImageChops.multiply(layer.getchannel('A'), mask)
    layer.putalpha(alpha)
    return layer


def half_court(size, baseline_x, center_y, scale, color, width):
    """Half court in plan view, basket at the right. Distances are feet."""
    art = Lines(size)

    def P(u, v):
        return (baseline_x - u * scale, center_y + v * scale)

    art.line([P(0, -25), P(0, 25)], width, color)  # baseline
    art.line([P(0, -8), P(19, -8), P(19, 8), P(0, 8)], width, color)  # key
    art.ring(*P(19, 0), 6 * scale, width, color, 90, 270)  # free-throw circle, top half
    bx, by = P(5.25, 0)
    art.ring(bx, by, 0.75 * scale, width, color)  # rim
    art.line([P(4, -3), P(4, 3)], width * 1.4, color)  # backboard
    art.line([P(4, 0), P(4.75, 0)], width, color)
    art.ring(bx, by, 4 * scale, width, color, 90, 270)  # restricted area
    phi = math.asin(22 / 23.75)
    pts = [P(5.25 + 23.75 * math.cos(a), 23.75 * math.sin(a)) for a in np.linspace(-phi, phi, 140)]
    art.line([P(0, -22), P(5.25 + 23.75 * math.cos(phi), -22)], width, color)
    art.line([P(0, 22), P(5.25 + 23.75 * math.cos(phi), 22)], width, color)
    art.line(pts, width, color)  # three-point arc
    for u in (7, 8.9, 11.8, 14.7):  # lane marks
        art.line([P(u, -8), P(u, -9)], width, color)
        art.line([P(u, 8), P(u, 9)], width, color)
    return art.done()


def hub(size):
    w, h = size
    canvas = background(size, (0.78, 0.5))
    court = half_court(size, baseline_x=w * 0.935, center_y=h * 0.5, scale=h * 0.0215, color=(*LINE, 150), width=h * 0.0046)
    canvas.alpha_composite(fade_left(court, 0.34, 0.62))
    paste_shield(canvas, int(w * 0.255), int(h * 0.5), int(h * 0.80))
    return canvas


def schedule(size):
    w, h = size
    canvas = background(size, (0.7, 0.5), glow=(36, 24, 96))
    games = json.loads(SCHEDULE.read_text(encoding='utf-8'))['games']
    lit = [bool(g.get('tv')) for g in games]
    cols, rows = 8, 7
    tile = h * 0.085
    gap = tile * 0.30
    gw = cols * tile + (cols - 1) * gap
    gh = rows * tile + (rows - 1) * gap
    x0 = w * 0.955 - gw
    y0 = h * 0.5 - gh / 2
    art = Lines(size)
    fills = Image.new('RGBA', size, (0, 0, 0, 0))
    grad = np.zeros((size[1], size[0], 4), np.uint8)
    # one diagonal blue to violet gradient shared by the lit tiles
    yy, xx = np.mgrid[0:size[1], 0:size[0]].astype(np.float32)
    t = np.clip((xx - x0) / gw * 0.7 + (yy - y0) / gh * 0.3, 0, 1)
    for i, c in enumerate(SKY):
        grad[..., i] = (SKY[i] * (1 - t) + (92, 40, 150)[i] * t).astype(np.uint8)
    grad[..., 3] = 255
    mask = Image.new('L', (size[0] * SS, size[1] * SS), 0)
    md = ImageDraw.Draw(mask)
    for i in range(cols * rows):
        r, c = divmod(i, cols)
        tx, ty = x0 + c * (tile + gap), y0 + r * (tile + gap)
        if i < len(lit) and lit[i]:
            md.rounded_rectangle([tx * SS, ty * SS, (tx + tile) * SS, (ty + tile) * SS], radius=tile * 0.2 * SS, fill=255)
        else:
            art.box(tx, ty, tx + tile, ty + tile, h * 0.0034, (*LINE, 120), tile * 0.2)
    fills = Image.fromarray(grad, 'RGBA')
    fills.putalpha(mask.resize(size, Image.Resampling.LANCZOS))
    canvas.alpha_composite(fills)
    canvas.alpha_composite(art.done())
    paste_shield(canvas, int(w * 0.245), int(h * 0.5), int(h * 0.80))
    return canvas


def who_is_not_playing(size):
    w, h = size
    canvas = background(size, (0.5, 0.18), glow=(52, 24, 104), spread=0.8)
    # a cone of light from above, falling on an empty spot
    cone = Image.new('RGBA', size, (0, 0, 0, 0))
    cd = ImageDraw.Draw(cone)
    cd.polygon([(w * 0.46, 0), (w * 0.54, 0), (w * 0.80, h), (w * 0.20, h)], fill=(*SKY, 70))
    cone = cone.filter(ImageFilter.GaussianBlur(h * 0.03))
    yy = np.linspace(1.0, 0.25, size[1], dtype=np.float32)[:, None]
    cone.putalpha(Image.fromarray((np.array(cone.getchannel('A'), np.float32) * yy).astype(np.uint8), 'L'))
    canvas.alpha_composite(cone)
    paste_shield(canvas, w // 2, int(h * 0.415), int(h * 0.62))
    art = Lines(size)
    n, r = 12, h * 0.043
    pitch = r * 3.0
    x_start = w / 2 - (n - 1) * pitch / 2
    cy = h * 0.865
    for i in range(n):
        cx = x_start + i * pitch
        if i == 0:
            art.dashed_ring(cx, cy, r * 1.12, h * 0.0062, (255, 255, 255, 235), dashes=18, fill=0.6)
        else:
            art.ring(cx, cy, r, h * 0.0042, (*LINE, 150))
    art.line([(x_start - r, cy + r * 1.9), (x_start + (n - 1) * pitch + r, cy + r * 1.9)], h * 0.0026, (*LINE, 70))
    canvas.alpha_composite(art.done())
    return canvas


MAKERS = {'hub': hub, 'schedule': schedule, 'who-is-not-playing': who_is_not_playing}


def build(root: Path = ROOT, out: Path | None = None) -> dict[str, dict]:
    out = out or (root / 'images' / 'unrivaled')
    report = {}
    for slug, make in MAKERS.items():
        folder = out / slug
        folder.mkdir(parents=True, exist_ok=True)
        big = make(HERO).convert('RGB')
        big.save(folder / 'hero-2x.webp', 'WEBP', quality=90, method=6)
        big.resize((1200, 675), Image.Resampling.LANCZOS).save(folder / 'hero-1200.webp', 'WEBP', quality=90, method=6)
        og = make(OG).convert('RGB').resize((1200, 630), Image.Resampling.LANCZOS)
        og.save(folder / 'og-1200.jpg', 'JPEG', quality=92, optimize=True, subsampling=0)
        report[slug] = {n: (folder / n).stat().st_size for n in ('hero-1200.webp', 'hero-2x.webp', 'og-1200.jpg')}
    return report


if __name__ == '__main__':
    for slug, files in build().items():
        print(slug, files)
