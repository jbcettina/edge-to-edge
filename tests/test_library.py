import pytest

from collect.library_list import candidate, person
from collect.museums import library

ROW = {"Resource Type": "still image", "Number of Captures": "1", "Genre": "Photographs", "Title": "Bridge over the Harlem River.",
       "Date": "1889", "Date Start": "1889", "Date End": "", "First Image": "http://images.nypl.org/index.php?id=G91F179_001F&t=g",
       "Subject Topical": "Bridges", "Description": "", "Note": "", "Collection Title": "Views of New York", "Subject Geographic": "New York (N.Y.)",
       "Contributor": "Doe, Jane (1850-1910) | Someone", "Digital Collections URL": "http://digitalcollections.nypl.org/items/1"}


def test_a_good_one():
    c = candidate(ROW)
    assert (c["id"], c["title"], c["artist"], c["start"], c["kind"]) == ("G91F179_001F", "Bridge over the Harlem River", "Jane Doe", 1889, "photograph")


@pytest.mark.parametrize("change", [
    {"Date Start": "1900", "Date": "1900"}, {"Date End": "1912"}, {"Date Start": "", "Date": ""}, {"Genre": "Stereoscopic photographs"},
    {"Genre": "Maps | Prints"}, {"Number of Captures": "3"}, {"Title": "Portrait of a man"}, {"Note": "A battle"}, {"First Image": ""},
])
def test_left_out(change):
    assert candidate(ROW | change) is None


def test_names():
    assert [person(n) for n in ("Hiroshige", "Currier & Ives", "", None)] == ["Hiroshige", "Currier & Ives", "", ""]


def test_the_list_is_all_before_1900():
    works = library("print", 1) + library("photograph", 1)
    assert works and all(1400 <= w.start <= w.end < 1900 for w in works)
