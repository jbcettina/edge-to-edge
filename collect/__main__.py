"""Adds pictures to the collection:  python -m collect --add 40"""
import argparse
import hashlib
import io
import json
import re
import time
import urllib.error
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict
from pathlib import Path

from PIL import Image, UnidentifiedImageError

from .museums import SOURCES, Work, fetch
from .picture import Rejected, prepare

ROOT = Path(__file__).parent.parent
SITE = ROOT / "site"
CATALOG = ROOT / "catalog.json"
MOST_FROM_ONE = 0.5  # of the collection, from any one museum
BASE = "https://jbcettina.github.io/edge-to-edge/"


def find(source, pages: int) -> list[Work]:
    museum, kind = source
    found = []
    for page in range(1, pages + 1):
        try:
            found += museum(kind, page)
        except (OSError, ValueError, KeyError) as e:
            print(f"  {museum.__name__} {kind}, page {page}: {e!r}")
            break
        time.sleep(0.5)
    return found


def name(work) -> str:
    """The same scene often comes in several printings. One is enough."""
    w = work if isinstance(work, dict) else asdict(work)
    title = re.sub(r"\W+", " ", re.sub(r"\(.*?\)", "", w["title"])).strip().lower()
    return title if len(title.split()) > 2 else f"{title}|{w['artist'].lower()}"


def look(work: Work):
    try:
        im = Image.open(io.BytesIO(fetch(work.image, tries=2)))
        im.draft("RGB", (2800, 2800))  # reads a huge JPEG at a half or a quarter, never below this
        return work, prepare(im, may_be_a_page=work.id.startswith("nypl-"))
    except Rejected as e:
        return work, str(e)
    except (UnidentifiedImageError, urllib.error.HTTPError) as e:
        # Gone or never there is an answer. Busy or refused may be different next month.
        if isinstance(e, UnidentifiedImageError) or e.code in (400, 404, 410):
            return work, "no full-size picture"
        return work, f"couldn't load ({e.code})"
    except (OSError, ValueError) as e:
        return work, f"couldn't load ({type(e).__name__})"


def feed(works: list[dict]) -> dict:
    """What TRMNL reads. Small on purpose: every install downloads it. The order is fixed but mixed up."""
    mixed = sorted(works, key=lambda w: hashlib.sha256(w["id"].encode()).hexdigest())
    keep = ("id", "title", "artist", "date", "kind", "orientation", "museum", "start", "end", "tags")
    return {"version": 1, "base": BASE, "works": [{k: w[k] for k in keep} for w in mixed]}


def save(catalog: dict) -> None:
    CATALOG.write_text(json.dumps(catalog, indent=1, ensure_ascii=False) + "\n")
    (SITE / "feed.json").write_text(json.dumps(feed(catalog["works"]), ensure_ascii=False, separators=(",", ":")))


def main() -> None:
    args = argparse.ArgumentParser()
    args.add_argument("--add", type=int, default=40)
    args.add_argument("--pages", type=int, default=3)
    args.add_argument("--most", type=int, default=300, help="stop growing here, so free hosting stays free")
    args.add_argument("--minutes", type=float, default=10, help="stop looking after this long")
    args.add_argument("--only", choices=sorted({m.__name__ for m, _ in SOURCES}), help="look in one place")
    args.add_argument("--remove", metavar="ID", help="take a picture out for good")
    a = args.parse_args()

    catalog = json.loads(CATALOG.read_text()) if CATALOG.exists() else {"works": [], "seen": {}}
    works, seen = catalog["works"], catalog["seen"]

    if a.remove:
        works[:] = [w for w in works if w["id"] != a.remove]
        seen[a.remove] = "removed"
        for old in (SITE / "art").glob(f"{a.remove}-*.jpg"):
            old.unlink()
        return save(catalog)

    room = min(a.add, a.most - len(works))

    sources = [s for s in SOURCES if a.only in (None, s[0].__name__)]
    with ThreadPoolExecutor(len(sources)) as pool:
        lists = list(pool.map(lambda s: find(s, a.pages), sources))
    # Take turns between museums and kinds, so one doesn't fill the collection.
    queues = [[w for w in found if w.id not in seen] for found in lists]
    print("candidates:", {f"{m.__name__} {k}": len(q) for (m, k), q in zip(sources, queues)})
    turns = [q[i] for i in range(max(map(len, queues), default=0)) for q in queues if i < len(q)]

    names = {name(w) for w in works}
    why, artists, added = Counter(), Counter(w["artist"] for w in works), 0
    places = Counter(w["museum"] for w in works)
    stop = time.monotonic() + a.minutes * 60
    share = MOST_FROM_ONE * (len(works) + room)
    (SITE / "art").mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(4) as pool:
        for start in range(0, len(turns), 12):
            if added >= room or time.monotonic() > stop:
                break
            for work, result in pool.map(look, turns[start : start + 12]):
                if added >= room:
                    break
                if isinstance(result, str):
                    why[result] += 1
                    if not result.startswith("couldn't"):
                        seen[work.id] = result
                    continue
                if name(work) in names:
                    why["already have this one"] += 1
                    continue
                if places[work.museum] >= share:
                    why["enough from this museum"] += 1
                    continue
                if work.artist and artists[work.artist] >= max(6, len(works) // 12):
                    why["enough by this artist"] += 1
                    continue
                for screen, image in result.images.items():
                    image.save(SITE / "art" / f"{work.id}-{screen}.jpg", quality=78, optimize=True)
                works.append(asdict(work) | {"orientation": result.orientation, "score": round(result.score, 2)})
                seen[work.id] = "added"
                artists[work.artist] += 1
                places[work.museum] += 1
                names.add(name(work))
                added += 1
            save(catalog)

    save(catalog)
    print(f"added {added}, now {len(works)}. Turned down:", dict(why.most_common()))


if __name__ == "__main__":
    main()
