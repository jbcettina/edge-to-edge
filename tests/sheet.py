"""One page of every picture, to look over a batch:  python tests/sheet.py x out.jpg"""
import json
import sys
from pathlib import Path

from PIL import Image, ImageDraw

root = Path(__file__).parent.parent
screen, out = sys.argv[1], sys.argv[2]
works = json.loads((root / "catalog.json").read_text())["works"]
start = int(sys.argv[3]) if len(sys.argv) > 3 else 0
works = works[start : start + 48]
size, across = (300, 250), 6
page = Image.new("L", (size[0] * across, size[1] * -(-len(works) // across)), 255)
for i, w in enumerate(works):
    im = Image.open(root / "site/art" / f"{w['id']}-{screen}.jpg")
    im.thumbnail((290, 222))
    x, y = i % across * size[0], i // across * size[1]
    page.paste(im, (x, y))
    ImageDraw.Draw(page).text((x, y + 225), f"{start + i} {w['title'][:42]}", fill=0)
page.save(out, quality=85)
