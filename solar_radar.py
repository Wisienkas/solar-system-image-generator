#!/usr/bin/env python3
"""Render a fictional solar system as a tilted radar chart."""

import argparse
import json
import math
import random
from pathlib import Path

from PIL import Image, ImageColor, ImageDraw, ImageFilter, ImageFont


DEFAULT_SYSTEM = {
    "name": "VESPER REACH",
    "sector": "07 / 41",
    "tilt": 17,
    "flattening": 0.48,
    "star": {"name": "VESPER", "size": 38, "color": "#f4d197"},
    "planets": [
        {"name": "CINDER", "orbit": 130, "angle": 140, "size": 12, "color": "#dd9c7e", "style": "rocky"},
        {"name": "NIX", "orbit": 205, "angle": -53, "size": 17, "color": "#a4d8d1", "style": "rocky"},
        {"name": "PELAGOS", "orbit": 278, "angle": 30, "size": 26, "color": "#79ced1", "style": "rocky"},
        {"name": "ORISON", "orbit": 446, "angle": 150, "size": 37, "color": "#bdcd9c", "style": "gas", "rings": True},
        {"name": "THULE", "orbit": 549, "angle": -25, "size": 22, "color": "#92c4df", "style": "gas"},
        {"name": "UMBRA", "orbit": 618, "angle": 73, "size": 14, "color": "#927fa9", "style": "rocky"},
    ],
    "belts": [{"inner": 331, "outer": 389, "count": 690}],
    "clusters": [
        {"orbit": 510, "angle": 252, "spread": 22, "count": 76},
        {"orbit": 576, "angle": 12, "spread": 18, "count": 51},
    ],
    "ships": [
        {"name": "MOTH", "orbit": 500, "angle": 208, "heading": -26},
        {"name": "KESTREL", "orbit": 410, "angle": 66, "heading": 32},
    ],
}

GENERATION_DEFAULTS = {
    "planets": [4, 8],
    "ships": [1, 4],
    "belts": [1, 2],
    "clusters": [1, 3],
    "orbit_range": [110, 640],
}
NAME_STEMS = (
    "Ael Alth An Arv Astr Aven Bel Cadr Cel Cor Cyr Dar Dren El Erid Ev Fen Hal Ily Ion Ith Kael Kest Kor "
    "Leth Lor Lys Mer Mir Naev Ner Nox Or Os Pyr Quar Rhy Ser Sol Tal Thal Tor Ul Val Var Vey Xer Zen"
).split()
NAME_ENDINGS = "a ae ara ard aria ea eda en eos eth ia ion ira is on ora oris um un us yra".split()
SECTOR_ENDINGS = "Reach Expanse Deep Verge Drift Span Passage".split()
PLANET_COLORS = (
    "#a4d8d1", "#dd9c7e", "#79ced1", "#bdcd9c", "#92c4df", "#aa92c7", "#dbb477", "#a1bb91", "#d596a4",
)
STAR_COLORS = ("#f4d197", "#f4a87c", "#ebdfa5", "#c2e6ec")

BACKGROUND = (5, 15, 20)
TEAL = (117, 230, 207)
MUTED = (86, 146, 141)
AMBER = (241, 183, 114)
BAYER = ((0, 8, 2, 10), (12, 4, 14, 6), (3, 11, 1, 9), (15, 7, 13, 5))


def generation_range(options, key, low, high, *, integer=False):
    value = options.get(key, GENERATION_DEFAULTS[key])
    if integer and type(value) is int:
        value = [value, value]
    number_types = (int,) if integer else (int, float)
    if (not isinstance(value, list) or len(value) != 2
            or any(type(bound) not in number_types for bound in value)
            or not low <= value[0] <= value[1] <= high
            or (not integer and value[0] == value[1])):
        kind = "an integer or an inclusive range" if integer else "an increasing [min, max] range"
        raise ValueError(f"generation.{key} must be {kind} between {low} and {high}")
    return value


def generate_system(seed, options):
    if not isinstance(options, dict):
        raise ValueError("generation must be a JSON object")
    unknown = options.keys() - GENERATION_DEFAULTS.keys() - {"names"}
    if unknown:
        raise ValueError(f"unknown generation settings: {', '.join(sorted(unknown))}")

    rng = random.Random(seed)
    counts = {
        key: rng.randint(*generation_range(options, key, 0, maximum, integer=True))
        for key, maximum in (("planets", 20), ("ships", 20), ("belts", 6), ("clusters", 20))
    }
    inner, outer = generation_range(options, "orbit_range", 0, 10000)
    preferred = options.get("names", [])
    if not isinstance(preferred, list) or any(
        not isinstance(name, str) or not name.strip() or not name.isprintable() for name in preferred
    ):
        raise ValueError("generation.names must be an array of non-empty, printable names")
    preferred = list(dict.fromkeys(name.strip().upper() for name in preferred))
    names = [stem.upper() + ending.upper() for stem in NAME_STEMS for ending in NAME_ENDINGS]
    preferred_set = set(preferred)
    names = [name for name in dict.fromkeys(names) if name not in preferred_set]
    rng.shuffle(preferred)
    rng.shuffle(names)
    names.extend(preferred)
    primary = names.pop()
    system = {
        "name": f"{primary} {rng.choice(SECTOR_ENDINGS).upper()}",
        "sector": f"{rng.randint(1, 99):02d} / {rng.randint(1, 99):02d}",
        "tilt": rng.choice((-1, 1)) * rng.randint(12, 23),
        "flattening": round(rng.uniform(0.42, 0.53), 2),
        "star": {"name": primary, "size": rng.randint(30, 43), "color": rng.choice(STAR_COLORS)},
        "planets": [], "ships": [], "belts": [], "clusters": [],
    }

    # Give planets and belts separate bands, with jitter inside each band.
    bands = ["planets"] * counts["planets"] + ["belts"] * counts["belts"]
    rng.shuffle(bands)
    width = (outer - inner) / max(1, len(bands))
    phase = rng.uniform(0, 360)
    for index, kind in enumerate(bands):
        center = inner + (index + rng.uniform(0.40, 0.60)) * width
        if kind == "belts":
            half_width = width * rng.uniform(0.22, 0.36)
            system[kind].append({"inner": center - half_width, "outer": center + half_width,
                                 "count": rng.randint(330, 780)})
            continue
        gas = rng.random() < 0.34
        system[kind].append({
            "name": names.pop(), "orbit": center,
            "angle": (phase + index * 137.508 + rng.uniform(-17, 17)) % 360,
            "size": rng.randint(24, 39) if gas else rng.randint(10, 25),
            "color": rng.choice(PLANET_COLORS), "style": "gas" if gas else "rocky",
            "rings": rng.random() < (0.62 if gas else 0.07),
        })

    for key in ("ships", "clusters"):
        phase = rng.uniform(0, 360)
        for index in range(counts[key]):
            obj = {"orbit": rng.uniform(inner, outer),
                   "angle": (phase + index * 137.508 + rng.uniform(-17, 17)) % 360}
            if key == "ships":
                obj.update(name=names.pop(), heading=rng.randint(-180, 180))
            else:
                obj.update(spread=rng.randint(10, 29), count=rng.randint(40, 120))
            system[key].append(obj)
    return system


def mix(start, end, amount):
    return tuple(round(a + (b - a) * amount) for a, b in zip(start, end))


def validate(system):
    def number(obj, key, low, high, default=None):
        value = obj.get(key, default)
        if type(value) not in (int, float) or not low <= value <= high:
            raise ValueError(f"{key} must be a number between {low} and {high}")

    def name(obj, key="name"):
        if not isinstance(obj.get(key), str) or not obj[key].strip() or not obj[key].isprintable():
            raise ValueError(f"{key} must be a non-empty, printable string")

    def body(obj):
        name(obj)
        number(obj, "size", 1, 120)
        if len(ImageColor.getrgb(obj["color"])) != 3:
            raise ValueError("body colors must be opaque RGB colors")

    name(system)
    name(system, "sector")
    number(system, "tilt", -180, 180)
    number(system, "flattening", 0.1, 1)
    body(system["star"])
    for key in ("planets", "ships", "belts", "clusters"):
        if not isinstance(system[key], list):
            raise ValueError(f"{key} must be an array")
    for obj in system["planets"] + system["ships"] + system["clusters"]:
        number(obj, "orbit", 0, 10000)
        number(obj, "angle", -360, 360)
    for planet in system["planets"]:
        body(planet)
        if planet.get("style", "rocky") not in ("rocky", "gas"):
            raise ValueError("planet style must be rocky or gas")
        if type(planet.get("rings", False)) is not bool:
            raise ValueError("rings must be true or false")
    for ship in system["ships"]:
        name(ship)
        number(ship, "heading", -360, 360, 0)
    for belt in system["belts"]:
        number(belt, "inner", 0, 10000)
        number(belt, "outer", belt["inner"], 10000)
    for cluster in system["clusters"]:
        number(cluster, "spread", 0, 1000)
    for swarm in system["belts"] + system["clusters"]:
        number(swarm, "count", 0, 20000)
        if type(swarm["count"]) is not int:
            raise ValueError("count must be an integer")


class Radar:
    def __init__(self, width, height, system, seed):
        self.width, self.height = width, height
        self.system = system
        self.seed = seed
        self.random = random.Random(seed)
        self.scale = min(width / 1600, height / 1000)
        self.cx, self.cy = width / 2, height * 0.515
        tilt = math.radians(system["tilt"])
        self.cos, self.sin = math.cos(tilt), math.sin(tilt)
        self.flat = system["flattening"]
        radii = [620]
        radii.extend(belt["outer"] for belt in system["belts"])
        radii.extend(planet["orbit"] for planet in system["planets"])
        self.grid_radius = max(radii)
        extents = [self.grid_radius * 1.075, system["star"]["size"] + 45]
        extents.extend(p["orbit"] + p["size"] * (1.8 if p.get("rings") else 1) for p in system["planets"])
        extents.extend(s["orbit"] + 20 for s in system["ships"])
        extents.extend(c["orbit"] + 3 * c["spread"] for c in system["clusters"])
        extent = max(extents)
        self.depth_scale = 0.26 * math.sqrt(1 - self.flat ** 2) / extent
        outline = [self.project_offset(extent * math.cos(angle), extent * math.sin(angle))
                   for angle in (math.tau * index / 120 for index in range(120))]
        half_width = max(abs(x) for x, _ in outline)
        half_height = max(abs(y) for _, y in outline)
        self.map_scale = self.scale * min(690 / half_width, 385 / half_height)
        self.image = Image.new("RGB", (width, height), BACKGROUND)
        self.pen = ImageDraw.Draw(self.image)
        self.fonts = {}
        self.occupied = []

    def project(self, radius, angle, elevation=0):
        return self.project_xy(radius * math.cos(angle), radius * math.sin(angle), elevation)

    def magnification(self, depth):
        # Positive depth is the near side of the orbital plane. Cap outliers from debris scatter.
        return 1 / (1 - min(0.5, depth * self.depth_scale))

    def project_offset(self, x, y, elevation=0):
        scale = self.magnification(y)
        return (scale * (x * self.cos + y * self.flat * self.sin),
                scale * (-x * self.sin + y * self.flat * self.cos - elevation))

    def project_xy(self, x, y, elevation=0):
        dx, dy = self.project_offset(x, y, elevation)
        return self.cx + self.map_scale * dx, self.cy + self.map_scale * dy

    def font(self, size):
        pixels = max(1, round(size * self.scale))
        if pixels not in self.fonts:
            for family in ("DejaVuSansMono.ttf", "LiberationMono-Regular.ttf"):
                try:
                    self.fonts[pixels] = ImageFont.truetype(family, pixels)
                    break
                except OSError:
                    pass
            else:
                self.fonts[pixels] = ImageFont.load_default(size=pixels)
        return self.fonts[pixels]

    def text(self, xy, value, size, color, anchor="lt"):
        self.pen.text(xy, value, font=self.font(size), fill=color, anchor=anchor)

    def orbit(self, radius, color, dashed=False):
        points = [self.project(radius, math.tau * i / 240) for i in range(241)]
        far_color = mix(BACKGROUND, color, 1 - 0.24 * math.sqrt(1 - self.flat ** 2))
        for start, end, tone in ((120, 240, far_color), (0, 120, color)):
            if dashed:
                for index in range(start, end, 6):
                    self.pen.line(points[index:index + 4], fill=tone)
            else:
                self.pen.line(points[start:end + 1], fill=tone)

    def background(self):
        # Paint the CRT falloff on a small image before scaling it up.
        field = Image.new("RGB", (128, 80))
        values = []
        for y in range(field.height):
            for x in range(field.width):
                distance = ((x / 127 - 0.5) * 1.65) ** 2 + ((y / 79 - 0.52) * 1.75) ** 2
                values.append(mix((3, 9, 14), (9, 26, 31), math.exp(-3 * distance)))
        field.putdata(values)
        self.image.paste(field.resize(self.image.size, Image.Resampling.BILINEAR))
        step = max(6, round(48 * self.scale))
        for x in range(round(self.cx) % step, self.width, step):
            self.pen.line((x, 0, x, self.height), fill=(12, 31, 36))
        for y in range(round(self.cy) % step, self.height, step):
            self.pen.line((0, y, self.width, y), fill=(12, 31, 36))
        for _ in range(460):
            x, y = self.random.randrange(self.width), self.random.randrange(self.height)
            strength = self.random.random() ** 3
            color = mix((14, 31, 35), (77, 117, 120), strength)
            self.pen.point((x, y), fill=color)
            if strength > 0.85 and self.scale >= 0.55:
                arm = max(1, round(2 * self.scale))
                self.pen.line((x - arm, y, x + arm, y), fill=color)
                self.pen.line((x, y - arm, x, y + arm), fill=color)

    def grid(self):
        radius = self.grid_radius
        self.orbit(radius * 1.045, (33, 75, 76), dashed=True)
        for index in range(24):
            angle = index * math.tau / 24
            self.pen.line((self.project(40, angle), self.project(radius * 1.045, angle)), fill=(16, 43, 47))
            self.pen.line((self.project(radius * 1.055, angle), self.project(radius * 1.075, angle)), fill=(42, 84, 83))
        for planet in self.system["planets"]:
            self.orbit(planet["orbit"], (37, 89, 87))
        for belt in self.system["belts"]:
            for key in ("inner", "outer"):
                self.orbit(belt[key], (43, 85, 78), dashed=True)

    def asteroid(self, xy, nearby):
        strength = self.random.random()
        color = mix((30, 61, 59), (130, 170, 143), strength ** 1.8)
        if strength < 0.92 or self.scale < 0.45:
            self.pen.point(xy, fill=color)
            return
        x, y = xy
        r = (2.6 if nearby else 1.7) * self.scale
        self.pen.polygon([(x - r, y), (x, y - r), (x + r, y - r / 3), (x + r / 2, y + r)], fill=color)

    def debris(self):
        for belt in self.system["belts"]:
            for _ in range(belt["count"]):
                r = self.random.uniform(belt["inner"], belt["outer"])
                angle = self.random.uniform(0, math.tau)
                self.asteroid(self.project(r, angle, self.random.gauss(0, 3.2)), False)
        for cluster in self.system["clusters"]:
            angle = math.radians(cluster["angle"])
            x, y = cluster["orbit"] * math.cos(angle), cluster["orbit"] * math.sin(angle)
            spread = cluster["spread"]
            for _ in range(cluster["count"]):
                self.asteroid(self.project_xy(x + self.random.gauss(0, spread), y + self.random.gauss(0, spread),
                                              self.random.gauss(0, spread / 3)), True)

    def rings(self, x, y, radius, color, foreground):
        start = 0 if foreground else 180
        for factor, strength in ((1.24, 0.44), (1.35, 0.65), (1.48, 0.81), (1.64, 0.58), (1.76, 0.37)):
            points = []
            for degree in range(start, start + 181, 3):
                angle = math.radians(degree)
                dx = factor * radius * math.cos(angle)
                dy = factor * radius * 0.36 * math.sin(angle)
                points.append((x + dx * self.cos + dy * self.sin, y - dx * self.sin + dy * self.cos))
            self.pen.line(points, fill=mix(BACKGROUND, color, strength), width=max(1, round(self.scale)))

    def globe(self, xy, obj, light, *, depth=0, star=False):
        x, y = xy
        color = ImageColor.getrgb(obj["color"])
        radius = max(0.65, obj["size"] * self.map_scale * self.magnification(depth))
        if obj.get("rings"):
            self.rings(x, y, radius, color, False)
        size = 2 * math.ceil(radius) + 1
        center = size // 2
        sphere = Image.new("RGBA", (size, size))
        pixels = sphere.load()
        phase = self.random.uniform(0, math.tau)
        gas = obj.get("style") == "gas"
        for i in range(size):
            nx = (i - center) / radius
            for j in range(size):
                ny = (j - center) / radius
                distance = nx * nx + ny * ny
                if distance > 1:
                    continue
                z = math.sqrt(1 - distance)
                dither = (BAYER[j % 4][i % 4] - 7.5) / 80
                turbulence = math.sin(7 * nx + 5 * ny + phase) * math.cos(9 * ny - 2 * z)
                if star:
                    strength = 0.64 + 0.27 * z + 0.08 * turbulence
                    base = mix((112, 52, 32), color, min(1, strength + dither))
                    tone = mix(base, (255, 242, 197), z * 0.37)
                else:
                    lit = max(0, nx * light[0] + ny * light[1] + z * 0.57)
                    texture = math.sin(ny * 33 + turbulence) if gas else turbulence
                    strength = min(1, max(0.08, 0.17 + 0.73 * lit + 0.12 * texture + dither))
                    tone = mix((8, 22, 28), color, strength)
                pixels[i, j] = (*tone, round(255 * min(1, (1 - math.sqrt(distance)) * radius + 0.35)))
        self.image.paste(sphere, (round(x) - center, round(y) - center), sphere)
        if obj.get("rings"):
            self.rings(x, y, radius, color, True)
        return radius

    def beacon(self, star):
        radius = star["size"] * self.map_scale
        for multiple in (1.32, 1.71):
            r = radius * multiple
            bounds = (self.cx - r, self.cy - r, self.cx + r, self.cy + r)
            for angle in (18, 108, 198, 288):
                self.pen.arc(bounds, angle, angle + 52, fill=(93, 88, 59))
        glow = Image.new("L", self.image.size)
        ImageDraw.Draw(glow).ellipse((self.cx - radius, self.cy - radius, self.cx + radius, self.cy + radius), fill=130)
        glow = glow.filter(ImageFilter.GaussianBlur(max(0.5, radius * 0.67)))
        self.image.paste((175, 103, 55), mask=glow)

    def ship(self, xy, heading):
        x, y = xy
        s = self.scale
        r = 13 * s
        self.pen.rectangle((x - r, y - r, x + r, y + r), outline=(115, 86, 58))
        angle = math.radians(heading)
        cos, sin = math.cos(angle), math.sin(angle)
        outline = [(9, 0), (1, -3), (-3, -7), (-6, -7), (-4, -2), (-9, 0),
                   (-4, 2), (-6, 7), (-3, 7), (1, 3)]
        points = [(x + s * (dx * cos - dy * sin), y + s * (dx * sin + dy * cos)) for dx, dy in outline]
        self.pen.polygon(points, fill=(46, 37, 30), outline=AMBER)
        return r

    def label(self, xy, radius, name, info, color, side, vertical):
        if self.scale < 0.35:
            return
        x, y = xy
        s = self.scale
        width = max(self.font(14).getlength(name), self.font(10).getlength(info))
        for direction, rise in ((side, vertical), (side, -vertical), (-side, vertical), (-side, -vertical)):
            elbow = x + direction * (radius + 18 * s)
            end = elbow + direction * 13 * s
            ly = y + rise * (radius * 0.55 + 9 * s)
            tx = end + direction * 5 * s
            left = tx if direction > 0 else tx - width
            bound = (left - 3 * s, ly - 13 * s, left + width + 3 * s, ly + 14 * s)
            if bound[0] < 30 * s or bound[2] > self.width - 30 * s or bound[1] < 130 * s or bound[3] > self.height - 70 * s:
                continue
            if any(bound[0] < b[2] and bound[2] > b[0] and bound[1] < b[3] and bound[3] > b[1] for b in self.occupied):
                continue
            self.pen.line([(x + direction * (radius + 4 * s), y), (elbow, ly), (end, ly)], fill=mix(BACKGROUND, color, 0.55))
            anchor = "lt" if direction > 0 else "rt"
            self.text((tx, ly - 11 * s), name, 14, color, anchor)
            self.text((tx, ly + 6 * s), info, 10, mix(BACKGROUND, color, 0.64), anchor)
            self.occupied.append(bound)
            break

    def objects(self):
        star = self.system["star"]
        self.beacon(star)
        positions = [(0, "star", star, (self.cx, self.cy))]
        for key in ("planets", "ships"):
            for obj in self.system[key]:
                angle = math.radians(obj["angle"])
                positions.append((math.sin(angle) * obj["orbit"], key, obj, self.project(obj["orbit"], angle)))
        labels = []
        for depth, kind, obj, xy in sorted(positions, key=lambda item: item[0]):
            x, y = xy
            dx, dy = self.cx - x, self.cy - y
            distance = math.hypot(dx, dy) or 1
            side, vertical = (1 if dx <= 0 else -1), (1 if dy <= 0 else -1)
            if kind == "ships":
                radius = self.ship(xy, obj.get("heading", 0))
                labels.append((xy, radius, obj["name"], "DERELICT", AMBER, side, vertical))
            elif kind == "star":
                radius = self.globe(xy, obj, (0, 0), star=True)
                labels.append((xy, radius * 1.28, obj["name"], "PRIMARY STAR", AMBER, 1, -1))
            else:
                radius = self.globe(xy, obj, (0.8 * dx / distance, 0.8 * dy / distance), depth=depth)
                info = "GAS GIANT" if obj.get("style") == "gas" else "ROCKY PLANET"
                labels.append((xy, radius * (1.7 if obj.get("rings") else 1), obj["name"], info, TEAL, side, vertical))
        for (x, y), radius, *_ in labels:
            self.occupied.append((x - radius, y - radius, x + radius, y + radius))
        for label in labels:
            self.label(*label)

    def frame(self):
        s = self.scale
        inset = max(3, 29 * s)
        right, bottom = self.width - inset - 1, self.height - inset - 1
        edge = (39, 81, 80)
        self.pen.rectangle((inset, inset, right, bottom), outline=edge)
        for x, xsign in ((inset, 1), (right, -1)):
            for y, ysign in ((inset, 1), (bottom, -1)):
                self.pen.line([(x, y + ysign * 19 * s), (x, y), (x + xsign * 19 * s, y)], fill=TEAL, width=max(1, round(2 * s)))
        if s < 0.30:
            return
        left = inset + 26 * s
        top = inset + 19 * s
        size = 47
        title = self.system["name"].upper()
        limit = self.width - 2 * left - 230 * s
        while size > 12 and self.font(size).getlength(title) > limit:
            size -= 1
        if self.font(size).getlength(title) > limit:
            while title and self.font(size).getlength(title + "…") > limit:
                title = title[:-1]
            title += "…"
        self.text((left, top), "ORBITAL SURVEY", 13, MUTED)
        self.text((left - s, top + 23 * s), title, size, TEAL)
        self.text((right - 26 * s, top), "SECTOR " + self.system["sector"], 13, TEAL, "rt")
        self.text((right - 26 * s, top + 22 * s), "SYSTEM CHART", 11, MUTED, "rt")
        y = bottom - 45 * s
        self.pen.line((left, y, right - 26 * s, y), fill=edge)
        self.text((left, y + 14 * s), "○ PLANET     ◇ DERELICT     · ASTEROIDS", 12, MUTED)
        self.text((right - 26 * s, y + 14 * s), f"SEED {self.seed}", 12, MUTED, "rt")

    def render(self):
        self.background()
        self.grid()
        self.debris()
        self.objects()
        self.frame()
        if self.scale >= 0.55:
            scanlines = Image.new("L", self.image.size)
            draw = ImageDraw.Draw(scanlines)
            for y in range(0, self.height, max(2, round(4 * self.scale))):
                draw.line((0, y, self.width, y), fill=32)
            self.image.paste((0, 2, 5), mask=scanlines)
        return self.image


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--width", type=int, default=1600, help="image width in pixels (default: 1600)")
    parser.add_argument("--height", type=int, default=1000, help="image height in pixels (default: 1000)")
    parser.add_argument("--seed", type=int, help="generate a reproducible system and textures from this integer")
    parser.add_argument("--config", type=Path, help="JSON system definition")
    parser.add_argument("--output", "-o", type=Path, default=Path("solar-system.png"), help="output PNG path")
    parser.add_argument("--print-config", action="store_true", help="print the resolved JSON config and exit")
    args = parser.parse_args()

    if not args.print_config and (args.width < 16 or args.height < 16):
        parser.error("width and height must each be at least 16 pixels")
    try:
        custom = {}
        if args.config:
            custom = json.loads(args.config.read_text(encoding="utf-8"))
            if not isinstance(custom, dict):
                raise ValueError("the JSON system definition must be an object")
        generate = args.seed is not None or "generation" in custom or "seed" in custom
        config_seed = custom.pop("seed", 41)
        if type(config_seed) is not int:
            raise ValueError("seed in the JSON config must be an integer")
        seed = config_seed if args.seed is None else args.seed
        options = custom.pop("generation", {})
        base = generate_system(seed, options) if generate else DEFAULT_SYSTEM
        system = {**base, **custom}
        validate(system)
        if args.print_config:
            print(json.dumps(system, indent=2))
            return
        Radar(args.width, args.height, system, seed).render().save(args.output, format="PNG")
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as error:
        parser.error(str(error))
    print(f"Rendered {args.width} × {args.height} to {args.output}")


if __name__ == "__main__":
    main()
