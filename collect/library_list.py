"""Makes collect/library.json from the New York Public Library's public domain release.

The release is a snapshot from the end of 2015 and doesn't change, so this only needs running again
when the word rules do. Give it the two CSV files from
https://github.com/NYPL-publicdomain/data-and-utilities/tree/master/items

    python -m collect.library_list pd_items_1.csv pd_items_2.csv
"""
import csv
import hashlib
import json
import re
import sys
import time
import unicodedata
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from PIL import ImageFile

from .museums import AGENT, LIBRARY_IMAGE, _enough
from .words import allowed, tags

LIST = Path(__file__).parent / "library.json"
BEFORE = 1900  # the library only speaks for US copyright, and the plugin can be installed anywhere
KINDS = re.compile(r"photo|print|etching|engraving|lithograph|drawing|watercolor|woodcut", re.I)
NOT = re.compile(r"stereo|cigarette|postcard|clipping|portrait|map|poster|cartoon|caricature|sheet music|menu|plate|costume|fashion|\bfig\b|haustrum|antlia|trochlea|chambre|salle|paroi|crypte|zoolog|"
                 r"collection de|scenes in|jamaican|hieroglyph|inscription|section|elevation|ornament|specimen|panorama of the world", re.I)


def year(text: str | None) -> int:
    found = re.match(r"\s*(1[4-9]\d\d)", text or "")
    return int(found[1]) if found else 0


# The library lists everyone connected with a picture and doesn't say who did what. These are collectors
# and book authors, then publishers, printers and places.
NOT_THE_ARTIST = re.compile(
    r"^(Charrington, John|Eno, |Howe, Henry|Hunt, Charles Havens|Lossing, Benson|Mansfield, Howard|Stone, William L|Colden, Cad|Mariette, Aug|"
    r"Letronne|Lepsius|Kircher|Stephens, John Lloyd|Croly|Wilson, Charles William|Dumont d'Urville|Janssonius|H\u014deid\u014d|Sayer, Robert)|"
    r"&|\b(firm|co\.|company|sons?|lith\.?|imprimerie|brothers|college|museum|commission|society|library|temple|basilica|church|house|tower|hotel)\b", re.I)
KNOWN_AS = {"Hiroshige And\u014d": "Utagawa Hiroshige"}


def person(text: str | None) -> str:
    """'Jansson, Jan (1588-1664)' becomes 'Jan Jansson'."""
    name = re.sub(r"\s*\(.*|,\s*(b\. |ca\. |fl\. )?\d{4}.*", "", text or "").strip()
    last, comma, rest = name.partition(", ")
    name = f"{rest} {last}" if comma else name
    return KNOWN_AS.get(name, name)


def artist(contributors: str | None, title: str = "") -> str:
    """The artist, when only one person is left who could be. No name is better than the wrong one."""
    names = {person(n) for n in unicodedata.normalize("NFC", contributors or "").split(" | ") if n.strip() and not NOT_THE_ARTIST.search(n)}
    # Someone named in the title may be the subject or the maker, so that settles nothing.
    unclear = len(names) != 1 or any(n.split()[-1].lower() in title.lower() for n in names)
    return "" if unclear else names.pop()


def candidate(row: dict) -> dict | None:
    genre = row["Genre"] or ""
    start = year(row["Date Start"]) or year(row["Date"])
    end = max(year(row["Date End"]), start)
    image = re.search(r"\bid=(\w+)", row["First Image"] or "")
    if row["Resource Type"] != "still image" or row["Number of Captures"] != "1" or not image:
        return None
    if not start or end >= BEFORE or not KINDS.search(genre) or NOT.search(f"{genre} {row['Title']}"):
        return None
    subject = f"{row['Title']} {row['Subject Topical'] or ''}"
    if not allowed(subject, row["Description"], row["Note"], row["Collection Title"], row["Subject Geographic"]):
        return None
    return {"id": image[1], "title": row["Title"].strip().rstrip("."), "artist": artist(row["Contributor"], row["Title"]), "start": start, "end": end,
            "kind": "photograph" if re.search("photo", genre, re.I) else "print",
            "link": row["Digital Collections URL"].replace("http:", "https:"), "tags": tags(subject)}


def big_enough(c: dict) -> bool | None:
    """Reads only the start of a picture, where its size is. None means the site didn't answer."""
    try:
        with urllib.request.urlopen(urllib.request.Request(LIBRARY_IMAGE.format(c["id"]), headers=AGENT), timeout=20) as r:
            reader = ImageFile.Parser()
            for _ in range(40):
                reader.feed(r.read(8192))
                if reader.image:
                    return _enough(*reader.image.size)
            return False
    except urllib.error.HTTPError as e:
        return False if e.code in (400, 404, 410) else None
    except OSError:
        return None


def main() -> None:
    csv.field_size_limit(10**8)
    found = {}
    for name in sys.argv[1:]:
        with open(name, encoding="utf-8", errors="replace", newline="") as f:
            for row in csv.DictReader(f):
                if c := candidate(row):
                    found[c["id"]] = c
    # Mixed up, so one big album doesn't come through all at once.
    mixed = sorted(found.values(), key=lambda c: hashlib.sha256(c["id"].encode()).hexdigest())
    print(len(mixed), "candidates by their records. Checking sizes for up to 4 minutes.")
    # Photographs first: there are far fewer of them.
    mixed.sort(key=lambda c: c["kind"])
    stop, fit, asked, silent = time.monotonic() + 240, [], 0, 0
    with ThreadPoolExecutor(6) as pool:
        for i in range(0, len(mixed), 60):
            if time.monotonic() > stop or silent > 100:
                break
            some = mixed[i : i + 60]
            for c, ok in zip(some, pool.map(big_enough, some)):
                asked += 1
                silent += ok is None
                if ok:
                    fit.append(c)
    print(f"asked about {asked}, no answer for {silent}")
    mixed = fit
    LIST.write_text("[\n" + ",\n".join(json.dumps(c, ensure_ascii=False) for c in mixed) + "\n]\n")
    print(len(mixed), "kept")


if __name__ == "__main__":
    main()
