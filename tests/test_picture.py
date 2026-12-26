import numpy as np
import pytest
from PIL import Image

from collect import picture
from collect.picture import Rejected, prepare


def scene(w=2400, h=1700, seed=1):
    """Big soft light and dark areas, like a landscape."""
    small = np.random.default_rng(seed).uniform(10, 235, (7, 9)).astype("uint8")
    return Image.fromarray(small).resize((w, h), Image.Resampling.BICUBIC).convert("RGB")


def on_paper(im, margin=200, color=(238, 232, 220)):
    page = Image.new("RGB", (im.width + 2 * margin, im.height + 2 * margin), color)
    page.paste(im, (margin, margin))
    return page


def test_sizes_match_each_screen():
    r = prepare(scene())
    assert (r.orientation, r.images["x"].size, r.images["og"].size) == ("landscape", (1872, 1404), (800, 480))
    r = prepare(scene(1700, 2400))
    assert (r.orientation, r.images["x"].size, r.images["og"].size) == ("portrait", (1404, 1872), (480, 800))


def test_whole_keeps_the_shape():
    whole = prepare(scene(2400, 1600)).images["whole"]
    assert whole.width <= 1872 and whole.height <= 1404
    assert whole.width / whole.height == pytest.approx(1.5, abs=0.02)


def test_paper_margins_go():
    trimmed = picture.trim(on_paper(scene()))
    assert trimmed.width <= 2410 and trimmed.height <= 1710
    assert trimmed.width > 2100 and trimmed.height > 1450


def test_uses_full_range():
    g = np.asarray(prepare(scene()).images["x"])
    assert g.min() < 10 and g.max() > 245


@pytest.mark.parametrize("im, why", [
    (Image.new("RGB", (2400, 1700), (120, 120, 120)), None),
    (scene(3000, 1300), "wrong shape"),
    (scene(1200, 850), "too small"),
    (Image.eval(scene(), lambda v: 90 + v // 3), "low contrast"),
])
def test_turns_down(im, why):
    with pytest.raises(Rejected, match=why):
        prepare(im)


def test_turns_down_noise():
    noise = np.random.default_rng(2).integers(0, 255, (850, 1200), "uint8")
    with pytest.raises(Rejected):
        prepare(Image.fromarray(noise).resize((2400, 1700), Image.Resampling.NEAREST))


def test_turns_down_an_oval_on_a_mat():
    mask = Image.new("L", (2400, 1700), 0)
    from PIL import ImageDraw
    ImageDraw.Draw(mask).ellipse((0, 0, 2400, 1700), fill=255)
    with pytest.raises(Rejected):
        prepare(Image.composite(scene(), Image.new("RGB", mask.size, (240, 238, 230)), mask))


def test_a_grainy_picture_still_fits_the_x():
    grain = np.random.default_rng(3).normal(0, 14, (1700, 2400, 1))
    r = prepare(Image.fromarray(np.clip(np.asarray(scene(), float) + grain, 0, 255).astype("uint8")))
    assert all(picture.drawn_bytes(r.images[k]) <= picture.X_BYTES for k in ("x", "whole"))


def test_a_picture_on_a_book_page():
    page = Image.new("RGB", (3000, 2200), (232, 228, 215))
    page.paste(scene(1500, 1000), (700, 200))
    page.paste((40, 40, 40), (0, 1950, 3000, 2200))  # the table, with a gray chart
    for i in range(10):
        page.paste((i * 25,) * 3, (700 + i * 150, 2000, 850 + i * 150, 2100))
    with pytest.raises(Rejected):
        prepare(page, may_be_a_page=True)
    grain = np.random.default_rng(5).normal(0, 28, (170, 240)).repeat(10, 0).repeat(10, 1)[..., None]
    real = Image.fromarray(np.clip(np.asarray(scene(), float) + grain, 0, 255).astype("uint8"))
    prepare(real, may_be_a_page=True)
