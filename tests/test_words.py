import pytest

from collect.words import allowed, tags


@pytest.mark.parametrize("title", ["Under the Wave off Kanagawa", "Bridge with House", "Mount Fuji in Snow"])
def test_scenes_are_allowed(title):
    assert allowed(title)


@pytest.mark.parametrize("words", [
    ("Adam and Eve in a Garden",), ("Woman at the River",), ("After the Hurricane, by the Sea",), ("Czech Grandmother, Ellis Island",),
    ("The River", "A nude bather by the water"), ("Bench", "There is a tree behind it"), ("Tree", None, "The scene of a battle"),
])
def test_these_are_not(words):
    assert not allowed(*words)


def test_only_whole_words_count():
    assert allowed("Warwick Castle") and not allowed("Seated Figure")


def test_tags():
    assert tags("Boats on the River, with Boats") == "boats river"
