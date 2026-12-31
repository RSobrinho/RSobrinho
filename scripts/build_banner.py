"""Draws the profile banner as SVG files, one dark and one light version.

The shapes come from the social card page of sobrinho.site, so the banner and the site share the same broken name.
Text becomes outlines, so the banner looks the same everywhere and carries no font files.
Usage: python scripts/build_banner.py --site PORTFOLIO_DIST_DIR
"""

import argparse
import html
import json
import re
from dataclasses import dataclass
from pathlib import Path

from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont

ASSETS = Path(__file__).resolve().parent.parent / "assets"
WIDTH, HEIGHT, MARGIN = 1200, 390, 64
LINES = ("Backend software engineer.", "Master’s student in Computer Science.")
NAME_WIDTH, NAME_BASELINE, NAME_SIZE = 1240, 166, 176
NAME_SCALE = (WIDTH - 2 * MARGIN) / NAME_WIDTH
SEAM_SCALE, SEAM_LEFT, SEAM_TOP = 0.75, 120, -176


@dataclass(frozen=True)
class Theme:
    name: str
    background: str
    network: str
    text: str
    muted: str
    gold: tuple[str, str, str]
    spark: str


THEMES = [
    Theme("dark", "#110e0b", "#2b251f", "#efe5d6", "#c6b89f", ("#9a5a1c", "#df963a", "#f7d289"), "#fff3d6"),
    Theme("light", "#eef2ec", "#d3dbcf", "#1b1f1a", "#4b5449", ("#8f5212", "#c27e2a", "#e3ad57"), "#fff3d6"),
]


class Typeface:
    """Converts strings into SVG outlines."""

    def __init__(self, path: Path):
        self.font = TTFont(path)
        self.glyphs = self.font.getGlyphSet()
        self.cmap = self.font.getBestCmap()
        self.scale = 1 / self.font["head"].unitsPerEm

    def width(self, text: str, size: float) -> float:
        return sum(self.glyphs[self.cmap[ord(char)]].width for char in text) * self.scale * size

    def outline(self, text: str, x: float, y: float, size: float, tracking: float = 0, word_space: float = 0) -> str:
        scale = self.scale * size
        pen = SVGPathPen(self.glyphs, ntos=lambda value: f"{value:.1f}".rstrip("0").rstrip("."))
        for char in text:
            glyph = self.glyphs[self.cmap[ord(char)]]
            glyph.draw(TransformPen(pen, (scale, 0, 0, -scale, x, y)))
            x += glyph.width * scale + tracking + (word_space if char == " " else 0)
        return pen.getCommands()


@dataclass(frozen=True)
class Shapes:
    pieces: dict[str, str]
    crack: str
    fork: str
    crack_ink: str
    fork_ink: str
    network: str
    seams: list[tuple[str, str]]


def zodiak(directory: Path, weight: int) -> Typeface:
    zodiak_glyphs = 381
    for path in sorted(directory.glob("*.woff2")):
        face = Typeface(path)
        if len(face.cmap) == zodiak_glyphs and face.font["OS/2"].usWeightClass == weight and face.font["post"].italicAngle == 0:
            return face
    raise FileNotFoundError(f"Zodiak {weight} is not in {directory}")


def paths_after(marker: str, source: str) -> list[str]:
    return re.findall(marker + r'[^>]*? d="([^"]+)"', source)


def read_shapes(page: Path) -> Shapes:
    source = page.read_text(encoding="utf-8")
    pieces = dict(re.findall(r'<clipPath id="name-\w+-(right|upper|lower)"[^>]*>\s*<path d="([^"]+)"', source))
    crack, fork = paths_after('class="broken-name__draw(?: broken-name__draw--fork)?"', source)
    crack_ink, fork_ink = paths_after('class="broken-name__seam"', source)
    lines = json.loads(html.unescape(re.search(r'data-seams="([^"]+)"', source).group(1)))["lines"]
    centers = ["M" + "L".join(f"{x:.1f} {y:.1f}" for x, y in line["points"]) for line in lines]
    return Shapes(pieces, crack, fork, crack_ink, fork_ink, paths_after('class="seams__network"', source)[0], list(zip(centers, paths_after('class="seams__gold"', source))))


STYLE = """
.spark{opacity:0}
.right{transform:translate(9px,4px)}
.upper{transform:translate(-4px,-5px)}
.lower{transform:translate(-2px,8px)}
@media (prefers-reduced-motion:no-preference){
.draw{stroke-dasharray:1 1;animation:draw 1.1s cubic-bezier(.5,0,.2,1) .5s both}
.fork{animation-delay:1.15s;animation-duration:.8s}
.vein{animation-delay:1.3s;animation-duration:1.8s}
.piece{animation:settle 1.3s cubic-bezier(.22,1,.36,1) 1.05s both}
.spark{stroke-dasharray:.09 2;animation:glint 1.2s cubic-bezier(.4,0,.3,1) 2.6s both}
@keyframes draw{from{stroke-dashoffset:1}to{stroke-dashoffset:0}}
@keyframes settle{from{transform:none}}
@keyframes glint{0%{stroke-dashoffset:.09;opacity:0}15%,75%{opacity:1}100%{stroke-dashoffset:-1;opacity:0}}
}
""".replace("\n", "")


def gold(identifier: str, theme: Theme, direction: str) -> str:
    low, middle, high = theme.gold
    stops = "".join(f'<stop offset="{offset}" stop-color="{color}"/>' for offset, color in ((0, low), (0.45, middle), (0.65, high), (1, low)))
    return f'<linearGradient id="{identifier}" {direction}>{stops}</linearGradient>'


def reveal(identifier: str, kind: str, line: str, thickness: int, area: str) -> str:
    return f'<mask id="{identifier}" maskUnits="userSpaceOnUse" {area}><path class="draw {kind}" pathLength="1" fill="none" stroke="#fff" stroke-width="{thickness}" stroke-linejoin="round" d="{line}"/></mask>'


def banner(theme: Theme, light_face: Typeface, regular_face: Typeface, shapes: Shapes) -> str:
    name = "Rafael Sobrinho"
    tracking = (NAME_WIDTH - light_face.width(name, NAME_SIZE)) / len(name)
    name_area, field_area = 'x="-60" y="-60" width="1360" height="330"', 'x="0" y="0" width="1600" height="900"'
    defs = "".join(
        [
            f'<clipPath id="frame"><rect width="{WIDTH}" height="{HEIGHT}" rx="18"/></clipPath>',
            gold("gold", theme, 'x1="0" y1="1" x2="1" y2="0"'),
            gold("vein", theme, 'x1="0" y1="0" x2="1" y2=".35"'),
            '<linearGradient id="fade"><stop offset=".71" stop-color="#000"/><stop offset=".9" stop-color="#fff"/></linearGradient>',
            f'<mask id="side" maskUnits="userSpaceOnUse" x="0" y="0" width="{WIDTH}" height="{HEIGHT}"><rect width="{WIDTH}" height="{HEIGHT}" fill="url(#fade)"/></mask>',
            f'<path id="name" d="{light_face.outline(name, 0, NAME_BASELINE, NAME_SIZE, tracking)}"/>',
            *[f'<clipPath id="{piece}"><path d="{d}"/></clipPath>' for piece, d in shapes.pieces.items()],
            reveal("crack", "", shapes.crack, 34, name_area),
            reveal("fork", "fork", shapes.fork, 34, name_area),
            *[reveal(f"vein{index}", "vein", center, 40, field_area) for index, (center, _) in enumerate(shapes.seams)],
        ]
    )
    veins = "".join(f'<path fill="url(#vein)" opacity="{0.8 - index * 0.2:.1f}" mask="url(#vein{index})" d="{outline}"/>' for index, (_, outline) in enumerate(shapes.seams))
    pieces = "".join(f'<g class="piece {piece}"><g clip-path="url(#{piece})"><use href="#name" fill="{theme.text}"/></g></g>' for piece in shapes.pieces)
    body = "".join(
        [
            f'<rect width="{WIDTH}" height="{HEIGHT}" fill="{theme.background}"/>',
            f'<g mask="url(#side)"><g transform="translate({SEAM_LEFT} {SEAM_TOP}) scale({SEAM_SCALE})"><path fill="none" stroke="{theme.network}" stroke-width="1.4" d="{shapes.network}"/>{veins}</g></g>',
            f'<g transform="translate({MARGIN} 34) scale({NAME_SCALE:.4f})">{pieces}',
            f'<path fill="url(#gold)" mask="url(#fork)" d="{shapes.fork_ink}"/><path fill="url(#gold)" mask="url(#crack)" d="{shapes.crack_ink}"/>',
            f'<path class="spark" pathLength="1" fill="none" stroke="{theme.spark}" stroke-width="5" stroke-linecap="round" stroke-linejoin="round" d="{shapes.crack}"/></g>',
            f'<path fill="{theme.text}" d="{regular_face.outline(LINES[0], MARGIN, 284, 40, word_space=3)}"/>',
            f'<path fill="{theme.muted}" d="{regular_face.outline(LINES[1], MARGIN, 336, 40, word_space=3)}"/>',
        ]
    )
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {WIDTH} {HEIGHT}" width="{WIDTH}" height="{HEIGHT}" role="img">'
        f'<title>Rafael Sobrinho, backend software engineer</title><style>{STYLE}</style><defs>{defs}</defs><g clip-path="url(#frame)">{body}</g></svg>\n'
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--site", type=Path, required=True)
    site = parser.parse_args().site
    fonts = site / "_astro" / "fonts"
    light_face, regular_face = zodiak(fonts, 300), zodiak(fonts, 400)
    shapes = read_shapes(site / "og" / "en" / "index.html")
    for theme in THEMES:
        path = ASSETS / f"banner-{theme.name}.svg"
        path.write_text(banner(theme, light_face, regular_face, shapes), encoding="utf-8", newline="\n")
        print(f"{path.name} {path.stat().st_size // 1024} KB")


if __name__ == "__main__":
    main()
