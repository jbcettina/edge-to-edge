import pytest

from collect.library_list import artist, candidate, person
from collect.museums import library

ROW = {"Resource Type": "still image", "Number of Captures": "1", "Genre": "Photographs", "Title": "Bridge over the Harlem River.",
       "Date": "1889", "Date Start": "1889", "Date End": "", "First Image": "http://images.nypl.org/index.php?id=G91F179_001F&t=g",
       "Subject Topical": "Bridges", "Description": "", "Note": "", "Collection Title": "Views of New York", "Subject Geographic": "New York (N.Y.)",
       "Contributor": "Doe, Jane (1850-1910)", "Digital Collections URL": "http://digitalcollections.nypl.org/items/1"}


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
    names = ("Hiroshige", "Bonfils, F\u00e9lix, 1831-1885", "Turner, J. M. W. (Joseph) (1775-1851)", "And\u014d, Hiroshige, 1797-1858", "", None)
    assert [person(n) for n in names] == ["Hiroshige", "F\u00e9lix Bonfils", "J. M. W. Turner", "Utagawa Hiroshige", "", ""]


@pytest.mark.parametrize("contributors, title, who", [
    ("Charrington, John, 1856-1939 | Piranesi, Giovanni Battista, 1720-1778 | Piranesi, Giovanni Battista (1720-1778) | Basilica di San Pietro", "", "Giovanni Battista Piranesi"),
    ("Fenner, Sears & Co. | Hancock, John, 1737-1793", "Hancock House, Boston", ""),
    ("Martel | Geissler, H.", "Martel's New York Central Park", ""),
    ("Ho\u0304eido\u0304 | Ando\u0304, Hiroshige, 1797-1858", "Nihonbashi", "Utagawa Hiroshige"),
    ("Woodcock, Thomas Swann (1805-1863) | Cole, Thomas (1801-1848)", "", ""),
    ("Howe, Henry (1816-1893)", "", ""), ("Yale College (1718-1887)", "", ""), (None, "", ""),
])
def test_only_the_artist_is_credited(contributors, title, who):
    assert artist(contributors, title) == who


def test_the_list_is_all_before_1900():
    works = library("print", 1) + library("photograph", 1)
    assert works and all(1400 <= w.start <= w.end < 1900 for w in works)
