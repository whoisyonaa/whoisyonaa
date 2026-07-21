from __future__ import annotations

import argparse
from pathlib import Path
import xml.etree.ElementTree as ET

from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont


SVG_NS = "http://www.w3.org/2000/svg"
SVG = f"{{{SVG_NS}}}"
ET.register_namespace("", SVG_NS)


def number(value: str | None, fallback: float = 0.0) -> float:
    if value is None:
        return fallback
    return float(value.removesuffix("px"))


def vectorize(svg_path: Path, font_path: Path) -> int:
    font = TTFont(font_path)
    glyph_set = font.getGlyphSet()
    cmap = font.getBestCmap()
    metrics = font["hmtx"].metrics
    units_per_em = font["head"].unitsPerEm

    tree = ET.parse(svg_path)
    root = tree.getroot()
    parent_by_child = {child: parent for parent in root.iter() for child in parent}

    for style in list(root.iter(f"{SVG}style")):
        if "OCRAKEmbedded" in (style.text or ""):
            parent_by_child[style].remove(style)

    converted = 0
    for text_node in list(root.iter(f"{SVG}text")):
        parent = parent_by_child[text_node]
        text = "".join(text_node.itertext())
        x = number(text_node.get("x"))
        y = number(text_node.get("y"))
        font_size = number(text_node.get("font-size"), 16.0)
        letter_spacing = number(text_node.get("letter-spacing"))
        scale = font_size / units_per_em

        pen = SVGPathPen(glyph_set)
        cursor = 0.0
        for character in text:
            glyph_name = cmap.get(ord(character))
            if glyph_name is None:
                continue
            glyph_set[glyph_name].draw(TransformPen(pen, (1, 0, 0, 1, cursor, 0)))
            advance, _ = metrics[glyph_name]
            cursor += advance + (letter_spacing / scale if scale else 0)

        path_node = ET.Element(f"{SVG}path")
        path_node.set("d", pen.getCommands())
        path_node.set("transform", f"translate({x:g} {y:g}) scale({scale:.9g} {-scale:.9g})")
        for key, value in text_node.attrib.items():
            if key not in {"x", "y", "font-size", "letter-spacing", "font-family", "transform"}:
                path_node.set(key, value)
        path_node.tail = text_node.tail

        index = list(parent).index(text_node)
        parent.remove(text_node)
        parent.insert(index, path_node)
        converted += 1

    tree.write(svg_path, encoding="utf-8", xml_declaration=False)
    return converted


def main() -> None:
    parser = argparse.ArgumentParser(description="Convert SVG text into OCR-AK vector paths.")
    parser.add_argument("font", type=Path)
    parser.add_argument("assets", type=Path)
    args = parser.parse_args()

    total = 0
    for svg_path in sorted(args.assets.glob("*.svg")):
        count = vectorize(svg_path, args.font)
        print(f"{svg_path.name}: {count} text nodes")
        total += count
    print(f"Converted: {total} text nodes")


if __name__ == "__main__":
    main()
