from collect.__main__ import feed, name

WORK = dict(id="aic-1", title="T", artist="A", date="1890", kind="print", orientation="landscape", museum="M", start=1890, end=1890, tags="sea", link="l", image="i", score=1)


def test_feed_is_small_and_steady():
    works = [WORK | {"id": f"aic-{i}"} for i in range(20)]
    one, two = feed(works), feed(works[::-1])
    assert one == two
    assert "image" not in one["works"][0] and "tags" in one["works"][0]


def test_the_same_scene_counts_once():
    a = WORK | {"title": "Bunker Hill Monument", "artist": "One"}
    assert name(a) == name(a | {"artist": "Two"})
    assert name(a | {"title": "Landscape"}) != name(a | {"title": "Landscape", "artist": "Two"})
