"""Everything done to a picture: trim the paper, judge it, crop it, set its tones."""
import io
from dataclasses import dataclass

import numpy as np
from PIL import Image, ImageFilter

# Name -> (width, height), for a landscape picture. Portrait swaps them.
SCREENS = {"x": (1872, 1404), "og": (800, 480)}
MAX_CROP = 0.22  # the most of a picture a screen's shape may cut off
MAX_ENLARGE = 1.1
X_BYTES = 600_000  # TRMNL allows the X 750,000 per screen, and its drawings come out up to 17% bigger than ours.

_grays = Image.new("P", (1, 1))
_grays.putpalette([v for i in range(16) for v in (i * 17,) * 3])


class Rejected(Exception):
    """Why a picture isn't good enough. The message is a short, countable reason."""


@dataclass
class Result:
    images: dict[str, Image.Image]
    orientation: str
    score: float


def _side(gray: np.ndarray, lettering: bool = False) -> int:
    """How many rows to cut from the top: plain paper first, then up to a frame's inner edge.

    With lettering, also cuts bright paper that has a printed title or signature on it."""
    h, w = gray.shape
    mid = gray[:, w // 10 : w - w // 10]
    limit = h // 4
    cut = 0
    paper = np.median(mid[:3])
    plain = 0.8 if lettering and paper > 165 else 0.97
    while cut < limit and (np.abs(mid[cut] - paper) < 22).mean() > plain:
        cut += 1
    # A straight edge running nearly the whole width is a frame, plate mark or mount, not the scene.
    reach = min(cut + max(h // 12, 8), limit)
    if lettering:  # a printed panel under the scene can be deep, but it is bright
        while reach < limit and np.median(mid[cut : reach + 1]) > 200:
            reach += 1
    for y in range(reach, cut + 3, -1):
        step = mid[y] - mid[y - 3]
        if max((step > 14).mean(), (step < -14).mean()) > 0.8:
            return y + 3
    return cut + 3 if cut else 0


def trim(im: Image.Image) -> Image.Image:
    """Cuts away paper margins and frames, so the scene itself reaches the edge."""
    for _ in range(3):
        small = im.convert("L")
        small.thumbnail((700, 700))
        g = np.asarray(small, float)
        k = im.width / small.width
        t, b, l, r = _side(g), _side(g[::-1], lettering=True), _side(g.T), _side(g[:, ::-1].T)
        if not any((t, b, l, r)):
            break
        im = im.crop((round(l * k), round(t * k), round(im.width - r * k), round(im.height - b * k)))
        if min(im.size) < 200:
            raise Rejected("nothing left after trimming")
    shave = round(min(im.size) * 0.012)  # scans are often a hair crooked
    return im.crop((shave, shave, im.width - shave, im.height - shave))


def has_plain_edge(gray: np.ndarray) -> bool:
    """True when a side is still a strip of blank paper or backdrop."""
    h, w = gray.shape
    d = max(min(h, w) // 40, 2)
    strips = (gray[:d], gray[-d:], gray[:, :d], gray[:, -d:])
    blank = sum(s.std() < 5 for s in strips)
    return blank >= 3 or gray[-d:].mean() > 215 and strips[1].std() < 12


def has_white_side(gray: np.ndarray) -> bool:
    """True when paper still shows down a side or along the bottom. White along the top is usually sky."""
    d = max(min(gray.shape) // 50, 3)
    return any((s > 225).mean() > 0.8 for s in (gray[:, :d], gray[:, -d:], gray[-d:]))


def looks_like_a_page(gray: np.ndarray) -> bool:
    """True for a photo of a whole book page: flat paper, table or color chart around the picture.

    Strict, and skies and still water can trip it, so it's only for places that photograph their books this way.
    """
    b = 10
    h, w = (n // b * b for n in gray.shape)
    blocks = gray[:h, :w].reshape(h // b, b, w // b, b).swapaxes(1, 2).reshape(h // b, w // b, -1)
    flat = blocks.std(axis=2) < 7
    d = max(round(min(flat.shape) * 0.12), 2)
    lower = flat[len(flat) // 3 :]  # sky is flat too, so not the top
    sides = [flat[-d:].mean(), lower[:, :d].mean(), lower[:, -d:].mean()]
    # A chart along the top: flat like a sky, but with hard black and white in it.
    top = blocks.mean(axis=2)[:d][flat[:d]]
    chart = flat[:d].mean() > 0.4 and (top < 50).mean() > 0.05 and (top > 200).mean() > 0.05
    return chart or max(sides) > 0.45 or sum(sides) > 0.8


def has_blank_corners(gray: np.ndarray) -> bool:
    """True for a round or oval picture on a mat: all four corners are flat and match each other."""
    d = max(min(gray.shape) // 14, 3)
    corners = [gray[y, x] for y in (slice(d), slice(-d, None)) for x in (slice(d), slice(-d, None))]
    means = [c.mean() for c in corners]
    if all(c.std() < 9 for c in corners) and max(means) - min(means) < 22:
        return True
    # An arched top: two bright, flat corners with a much darker picture between them. Open sky has no such dip.
    middle = gray[:d, gray.shape[1] * 2 // 5 : gray.shape[1] * 3 // 5].mean()
    return all(c.std() < 9 for c in corners[:2]) and min(means[:2]) - middle > 60


def crop_box(gray: np.ndarray, shape: float) -> tuple[float, float, float, float]:
    """The part to keep for a screen's shape, as fractions. Follows the detail, but prefers the middle."""
    h, w = gray.shape
    now = w / h
    if abs(now - shape) < 0.002:
        return 0, 0, 1, 1
    along_x = now > shape
    keep = shape / now if along_x else now / shape
    gy, gx = np.gradient(gray)
    detail = (np.abs(gx) + np.abs(gy)).sum(axis=0 if along_x else 1)
    n = len(detail)
    size = round(n * keep)
    sums = np.convolve(detail, np.ones(size), "valid")
    offset = np.arange(len(sums)) - (len(sums) - 1) / 2
    best = int(np.argmax(sums / sums.max() - 0.15 * (offset / max(n - size, 1)) ** 2)) / n
    return (best, 0, best + keep, 1) if along_x else (0, best, 1, best + keep)


def tone(im: Image.Image, few_grays: bool) -> Image.Image:
    """Uses the screen's full range from black to white, with the middle lifted, since e-paper looks dark."""
    g = np.asarray(im, float)
    lo, hi = np.percentile(g, (1, 99))
    g = np.clip((g - lo) / max(hi - lo, 1), 0, 1)
    middle = float(np.clip(np.median(g), 0.05, 0.95))
    target = np.clip(middle, 0.46, 0.72)
    g = g ** float(np.clip(np.log(target) / np.log(middle), 0.55, 1.6))
    if few_grays:  # few or no grays, so push tones apart
        g = g + 0.04 * np.sin(2 * np.pi * (g - 0.5))
    out = Image.fromarray((np.clip(g, 0, 1) * 255).astype("uint8"))
    return out.filter(ImageFilter.UnsharpMask(1.2, 70 if few_grays else 50, 2))


def drawn_bytes(im: Image.Image) -> int:
    """About how big TRMNL's drawing for the X will be: a PNG in 16 grays, dithered."""
    out = io.BytesIO()
    im.convert("RGB").quantize(palette=_grays, dither=Image.Dither.FLOYDSTEINBERG).save(out, "PNG", bits=4)
    return out.tell()


def slim(im: Image.Image) -> Image.Image:
    """Softens the finest grain, only as much as it takes to fit. It's too small to see at arm's length."""
    for soft in (0, 0.5, 0.8, 1.1, 1.4, 1.7):
        softer = im.filter(ImageFilter.GaussianBlur(soft)) if soft else im
        if drawn_bytes(softer) <= X_BYTES:
            return softer
    raise Rejected("too much detail for the X")


def judge(gray: np.ndarray) -> float:
    """Scores how well a picture reads from across a room. Raises Rejected when it won't."""
    lo, hi = np.percentile(gray, (3, 97))
    spread = hi - lo
    if spread < 95:
        raise Rejected("low contrast")
    im = Image.fromarray(gray.astype("uint8"))
    big = np.asarray(im.resize((24, 18), Image.Resampling.BOX), float)
    shapes = big.std()  # large light and dark areas
    if shapes < 20:
        raise Rejected("no clear shapes")
    blurred = np.asarray(im.filter(ImageFilter.GaussianBlur(2)), float)
    fuzz = (gray - blurred).std()
    if fuzz > 34:
        raise Rejected("too much fine texture")
    dark = (gray < 45).mean()
    if dark > 0.6:
        raise Rejected("too dark")
    return float(spread / 255 + shapes / 45 - fuzz / 50 - max(dark - 0.35, 0))


def fits(width: int, height: int) -> str | None:
    """The orientation a picture suits, or None when a screen would cut off too much of it."""
    if not width or not height:
        return None
    ratio = max(width, height) / min(width, height)
    for w, h in SCREENS.values():
        if 1 - min(ratio / (w / h), (w / h) / ratio) > MAX_CROP:
            return None
    return "landscape" if width > height else "portrait"


def prepare(source: Image.Image, may_be_a_page: bool = False) -> Result:
    im = trim(source.convert("RGB")).convert("L")
    orientation = fits(*im.size)
    if not orientation:
        raise Rejected("wrong shape")
    small = im.copy()
    small.thumbnail((800, 800))
    gray = np.asarray(small, float)
    if has_plain_edge(gray) or has_blank_corners(gray):
        raise Rejected("blank edges")
    if may_be_a_page and looks_like_a_page(gray):
        raise Rejected("a whole book page")
    score = judge(gray)
    images = {}
    for name, (w, h) in SCREENS.items():
        if orientation == "portrait":
            w, h = h, w
        l, t, r, b = crop_box(gray, w / h)
        part = im.crop((round(l * im.width), round(t * im.height), round(r * im.width), round(b * im.height)))
        if w / part.width > MAX_ENLARGE:
            raise Rejected("too small")
        images[name] = tone(part.resize((w, h), Image.Resampling.LANCZOS), name == "og")
        if has_white_side(np.asarray(images[name], float)):
            raise Rejected("paper showing at a side")
    images["x"] = slim(images["x"])
    # The whole picture, for people who'd rather see borders than lose the edges.
    whole = im.copy()
    whole.thumbnail(SCREENS["x"] if orientation == "landscape" else SCREENS["x"][::-1], Image.Resampling.LANCZOS)
    images["whole"] = slim(tone(whole, False))
    return Result(images, orientation, score)
