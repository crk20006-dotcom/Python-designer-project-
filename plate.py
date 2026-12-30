"""PlateSketch • Generate 2D layouts from a small JSON design. All lengths in mm."""
from __future__ import annotations

import argparse
import csv
import io
import json
import math
from dataclasses import dataclass
from itertools import combinations
from pathlib import Path


@dataclass(frozen=True)
class Hole:
    label: str
    x: float
    y: float
    diameter: float


def layout(spec):
    """Check a rectangular plate and return holes in bottom-left coordinates."""
    if not isinstance(spec, dict) or spec.get("pattern") not in ("circle", "corners"):
        raise ValueError("Choose pattern circle or corners.")
    circular = spec["pattern"] == "circle"
    keys = {"pattern", "width", "height", "hole", "bore", "gap"}
    keys |= {"pcd", "count", "angle"} if circular else {"pitch_x", "pitch_y"}
    if set(spec) != keys:
        raise ValueError("Check missing or extra fields: " + ", ".join(sorted(keys ^ set(spec))))
    for key in sorted(keys - {"pattern"}):
        value = spec[key]
        if type(value) not in (int, float) or not -10000 <= value <= 10000:
            raise ValueError(f"{key} must be a finite number within ±10000.")
        if key not in ("angle", "count") and value != round(value, 3):
            raise ValueError(f"Use at most three decimal places for {key}.")
        if key != "angle" and value < (0 if key in ("bore", "gap") else 0.01):
            raise ValueError(f"Invalid dimension: {key}.")
    w, h, d = spec["width"], spec["height"], spec["hole"]
    cx, cy = w / 2, h / 2
    if circular:
        n = spec["count"]
        if type(n) is not int or not 2 <= n <= 48:
            raise ValueError("count must be an integer between 2 and 48.")
        r = spec["pcd"] / 2
        angles = [math.radians(spec["angle"] + i * 360 / n) for i in range(n)]
        offsets = [(r * math.cos(a), r * math.sin(a)) for a in angles]
    else:
        x, y = spec["pitch_x"] / 2, spec["pitch_y"] / 2
        offsets = [(-x, -y), (x, -y), (x, y), (-x, y)]
    holes = [Hole(f"H{i:02}", round(cx+x, 6), round(cy+y, 6), d)
             for i, (x, y) in enumerate(offsets, 1)]
    if spec["bore"]:
        holes.append(Hole("B", cx, cy, spec["bore"]))

    margins = []
    for a in holes:
        edge = min(a.x, w-a.x, a.y, h-a.y) - a.diameter / 2
        margins.append((edge, a.label + " to plate edge"))
    for a, b in combinations(holes, 2):
        gap = math.hypot(a.x-b.x, a.y-b.y) - (a.diameter + b.diameter) / 2
        margins.append((gap, f"{a.label} to {b.label}"))
    minimum, where = min(margins)
    if minimum <= 0 or minimum + 1e-9 < spec["gap"]:
        raise ValueError(f"Insufficient clearance ({where}): {minimum:.6f} mm. "
                         "Increase spacing or reduce the diameter.")
    return holes, minimum


def number(x):
    return f"{x:.6f}".rstrip("0").rstrip(".")


def coordinates(holes):
    buffer = io.StringIO()
    rows = csv.writer(buffer, lineterminator="\n")
    rows.writerow(["id", "x_mm", "y_mm", "diameter_mm"])
    for a in holes:
        rows.writerow([a.label, number(a.x), number(a.y), number(a.diameter)])
    return buffer.getvalue()


def outline(w, h, holes):
    """SVG's y axis points down. Reflect once to match the table."""
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}mm" height="{h}mm" viewBox="0 0 {w} {h}">',
             '<g fill="none" stroke="#111" stroke-width="0.1">',
             f'<rect width="{w}" height="{h}"/>']
    for a in holes:
        parts.append(f'<circle id="{a.label}" cx="{number(a.x)}" cy="{number(h-a.y)}" r="{number(a.diameter/2)}"/>')
    return "\n".join(parts + ["</g>", "</svg>", ""])


def dxf(w, h, holes):
    """ASCII DXF R12 with only LINE and CIRCLE entities. Select mm on import."""
    rows = ["0", "SECTION", "2", "HEADER", "9", "$ACADVER", "1", "AC1009",
            "0", "ENDSEC", "0", "SECTION", "2", "ENTITIES"]
    corners = [(0, 0), (w, 0), (w, h), (0, h), (0, 0)]
    for (x1, y1), (x2, y2) in zip(corners, corners[1:]):
        rows.extend(["0", "LINE", "8", "PLATE", "10", number(x1), "20", number(y1),
                     "30", "0", "11", number(x2), "21", number(y2), "31", "0"])
    for a in holes:
        rows.extend(["0", "CIRCLE", "8", "HOLES", "10", number(a.x), "20", number(a.y),
                     "30", "0", "40", number(a.diameter/2)])
    return "\n".join(rows + ["0", "ENDSEC", "0", "EOF", ""])


def preview(spec, holes, clearance):
    w, h = spec["width"], spec["height"]
    s = min(605/w, 348/h)
    left, top = 390 - w*s/2, 311 - h*s/2
    bottom = top + h*s
    circle = spec["pattern"] == "circle"
    pitch = ("PCD " + number(spec["pcd"]) if circle else
             f'{number(spec["pitch_x"])} × {number(spec["pitch_y"])} pitch')
    part = "Bolt circle" if circle else "Four corners"
    count = len(holes) - bool(spec["bore"])
    svg = [f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1080 598" width="1080" height="598">
<title>{part} / {w} × {h} mm</title>
<defs><pattern id="grid" width="22" height="22" patternUnits="userSpaceOnUse">
<path d="M0 22V0H22" stroke="#dce4e5" fill="none"/></pattern></defs>
<rect width="1080" height="598" fill="#f5f8f7"/>
<rect x="0" y="82" width="750" height="515" fill="url(#grid)"/>
<path d="M0 82H1080M750 82V600" stroke="#c8d5d3"/>
<g font-family="DejaVu Sans, sans-serif" fill="#142c39">
<path d="M36 26h30v30H36z" fill="#ec622a"/><circle cx="51" cy="41" r="7" fill="#f5f8f7"/>
<text x="82" y="50" font-size="26" font-weight="bold">PlateSketch</text>
<text x="1038" y="48" text-anchor="end" font-size="16" letter-spacing="2">PLAN VIEW   /   MM</text>
<rect x="{left}" y="{top}" width="{s*w}" height="{s*h}" stroke="#1a4754" stroke-width="2.4" fill="#d1e6e6"/>
<path d="M{left-14} 311h{s*w+28}M390 {top-14}v{s*h+28}" stroke="#6e9299" stroke-dasharray="12 5 2 5"/>
<path d="M{left} {bottom+7}v32m0 -9h{s*w}m0 9v-32 M{left-7} {top}h-32m9 0v{s*h}m9 0h-18" fill="none" stroke="#395568"/>
<text x="390" y="{bottom+54}" text-anchor="middle" font-size="18">{number(w)} mm</text>
<text transform="translate({left-40} 311) rotate(-90)" text-anchor="middle" font-size="18">{number(h)} mm</text>"""]
    if circle:
        svg.append(f'<circle cx="390" cy="311" r="{spec["pcd"]*s/2}" stroke="#397785" stroke-dasharray="6 4" fill="none"/>')
    for a in holes:
        x, y, radius = left+a.x*s, bottom-a.y*s, s*a.diameter/2
        svg.append(f'<circle cx="{x}" cy="{y}" r="{radius}" fill="#f5f8f7" stroke="#164758" stroke-width="2"/>')
        svg.append(f'<path d="M{x-6} {y}h12M{x} {y-6}v12" stroke="#de521d" stroke-width="1.5"/>')
    svg.append(f'<circle cx="{left}" cy="{bottom}" r="5" fill="#e55c24"/>')
    data = [("PATTERN", part), ("HOLES", f'{count} × Ø{number(spec["hole"])}'),
            ("SPACING", pitch), ("CENTRE BORE", "Ø"+number(spec["bore"]) if spec["bore"] else "None"),
            ("MIN. CLEARANCE", f"{clearance:.3f} mm")]
    for i, (label, value) in enumerate(data):
        y = 136 + i*88
        svg.append(f'<text x="786" y="{y}" fill="#476775" font-size="14" letter-spacing="1.6">{label}</text>')
        size = min(23, 390/len(value))
        svg.append(f'<text x="786" y="{y+32}" font-size="{size}" font-weight="bold">{value}</text>')
    svg.append('<text x="786" y="558" font-size="15" fill="#476775">Origin at bottom left · X →   Y ↑</text></g></svg>\n')
    return "\n".join(svg)


def generate(spec, directory):
    holes, clear = layout(spec)
    w, h = spec["width"], spec["height"]
    files = {"holes.csv": coordinates(holes), "outline.svg": outline(w, h, holes),
             "plate.dxf": dxf(w, h, holes), "preview.svg": preview(spec, holes, clear),
             "design.json": json.dumps(spec, indent=2) + "\n"}
    directory.mkdir(parents=True, exist_ok=False)
    for name, data in files.items():
        with (directory / name).open("x", encoding="utf-8", newline="\n") as dest:
            dest.write(data)
    return len(holes), clear


def unique_keys(pairs):
    result = {}
    for name, value in pairs:
        if name in result:
            raise ValueError(f"Repeated field: {name}")
        result[name] = value
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("design", type=Path)
    parser.add_argument("--out", type=Path, default=Path("out"))
    args = parser.parse_args()
    try:
        spec = json.loads(args.design.read_text(encoding="utf-8-sig"), object_pairs_hook=unique_keys)
        n, gap = generate(spec, args.out)
    except FileExistsError:
        parser.error("Output directory already exists. Use --out with a new directory.")
    except (OSError, ValueError, RecursionError) as exc:
        parser.error(str(exc))
    print(f"{n} holes | minimum clearance {gap:.3f} mm | {args.out / 'preview.svg'}")


if __name__ == "__main__":
    main()
