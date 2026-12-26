"""Finds free-to-use works. Each museum gives the same thing: a list of Work."""
import json
import re
import time
import urllib.parse
import urllib.request
from dataclasses import dataclass
from pathlib import Path

from .picture import fits
from .words import allowed, tags

AGENT = {"User-Agent": "edge-to-edge-art/0.1"}


@dataclass
class Work:
    id: str
    title: str
    artist: str
    date: str
    kind: str  # print, photograph or painting
    museum: str
    link: str
    image: str
    start: int  # the years it may have been made
    end: int
    tags: str


def fetch(url: str, body: dict | None = None, tries: int = 3) -> bytes:
    data = json.dumps(body).encode() if body else None
    headers = AGENT | ({"Content-Type": "application/json"} if body else {})
    for attempt in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, data, headers), timeout=40) as r:
                return r.read()
        except OSError:
            if attempt == tries - 1:
                raise
            time.sleep(2 * (attempt + 1))
    raise AssertionError


def _plain(text: str | None) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", text or "")).strip()


def _enough(width, height) -> bool:
    width, height = int(width or 0), int(height or 0)
    # Margins get trimmed later, so the shape check here is only a first pass.
    ratio = max(width, height) / max(min(width, height), 1)
    return max(width, height) >= 1950 and min(width, height) >= 1400 and 1.2 <= ratio <= 1.85


CHICAGO_KINDS = {"Print": "print", "Drawing and Watercolor": "print", "Photograph": "photograph", "Painting": "painting"}


def chicago(kind: str, page: int) -> list[Work]:
    body = {
        "query": {"bool": {"filter": [{"term": {"is_public_domain": True}}, {"match_phrase": {"artwork_type_title": kind}}, {"exists": {"field": "image_id"}}]}},
        "sort": [{"is_boosted": "desc"}, {"id": "asc"}],
        "fields": ["id", "title", "artist_title", "date_display", "date_start", "date_end", "artwork_type_title", "image_id", "thumbnail", "subject_titles", "term_titles", "description"],
        "limit": 100,
        "page": page,
    }
    out = []
    for a in json.loads(fetch("https://api.artic.edu/api/v1/artworks/search", body))["data"]:
        size = a.get("thumbnail") or {}
        if a.get("artwork_type_title") not in CHICAGO_KINDS or not _enough(size.get("width") or 0, size.get("height") or 0):
            continue
        subject = f"{a['title']} {' '.join(a.get('subject_titles') or [])}"
        if not allowed(subject, " ".join(a.get("term_titles") or []), size.get("alt_text"), _plain(a.get("description"))):
            continue
        wide = min(size["width"], 3000)
        out.append(Work(f"aic-{a['id']}", a["title"], a.get("artist_title") or "", a.get("date_display") or "", CHICAGO_KINDS[a["artwork_type_title"]],
                        "Art Institute of Chicago", f"https://www.artic.edu/artworks/{a['id']}",
                        f"https://www.artic.edu/iiif/2/{a['image_id']}/full/{wide},/0/default.jpg",
                        a.get("date_start") or 0, a.get("date_end") or a.get("date_start") or 0, tags(subject)))
    return out


CLEVELAND_KINDS = {"Print": "print", "Drawing": "print", "Photograph": "photograph", "Painting": "painting"}


def cleveland(kind: str, page: int) -> list[Work]:
    query = urllib.parse.urlencode({"cc0": 1, "has_image": 1, "type": kind, "limit": 100, "skip": (page - 1) * 100,
                                    "fields": "id,title,creators,creation_date,creation_date_earliest,creation_date_latest,images,url,description,did_you_know,share_license_status,technique"})
    out = []
    for a in json.loads(fetch(f"https://openaccess-api.clevelandart.org/api/artworks/?{query}"))["data"]:
        image = (a.get("images") or {}).get("print") or {}
        if a.get("share_license_status") != "CC0" or not image or not _enough(image.get("width"), image.get("height")):
            continue
        if not allowed(a["title"], _plain(a.get("description")), _plain(a.get("did_you_know"))):
            continue
        artist = re.sub(r"\s*\(.*", "", (a.get("creators") or [{}])[0].get("description") or "")
        out.append(Work(f"cma-{a['id']}", a["title"], artist, a.get("creation_date") or "", CLEVELAND_KINDS[kind],
                        "Cleveland Museum of Art", a["url"], image["url"],
                        a.get("creation_date_earliest") or 0, a.get("creation_date_latest") or 0, tags(a["title"])))
    return out


LIBRARY_IMAGE = "https://images.nypl.org/index.php?id={}&t=g"


def library(kind: str, page: int) -> list[Work]:
    """The New York Public Library, from the list library_list.py makes. Only the picture itself comes from their site."""
    listed = json.loads((Path(__file__).parent / "library.json").read_text())
    some = [c for c in listed if c["kind"] == kind][(page - 1) * 100 : page * 100]
    return [Work(f"nypl-{c['id']}", c["title"], c["artist"], str(c["start"]) if c["start"] == c["end"] else f"{c['start']}-{c['end']}", kind,
                 "New York Public Library", c["link"], LIBRARY_IMAGE.format(c["id"]), c["start"], c["end"], c["tags"])
            for c in some]


SOURCES = [(chicago, k) for k in CHICAGO_KINDS] + [(cleveland, k) for k in CLEVELAND_KINDS] + [(library, "print"), (library, "photograph")]
