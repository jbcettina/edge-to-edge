# Edge to Edge Art

Museum art that fills a TRMNL screen, for the OG and the X.

## How it works

1. **The finder** (`collect/`) runs on GitHub on the 1st of each month. It searches the open collections of the Art Institute of Chicago, the Cleveland Museum of Art and the New York Public Library, and adds up to 25 pictures. Nobody picks them.
2. **The site** (`site/`) is the finished pictures and `feed.json`, the list of them. GitHub Pages hosts it for free.
3. **The plugin** (`plugin/`) reads the list, picks a picture that fits the owner's settings, and shows the file made for that screen.

A museum's site is never contacted when a screen refreshes, so its outages can't blank a wall.

## What gets in

| Check | Where |
|---|---|
| Free to use, a wanted subject, nothing unwanted in the museum's words | `collect/words.py`, `collect/museums.py` |
| The right shape: a screen may cut off 22% at most | `collect/picture.py` |
| Contrast, clear shapes, no paper edges, ovals, lettering or whole book pages | `collect/picture.py` |
| Under TRMNL's 750 KB limit for the X | `slim` in `collect/picture.py` |
| No scene twice, no artist too often, and at most half from one museum | `collect/__main__.py` |

The checks go by words and light, not by what's in the picture, so an odd one will get through now and then. To take one out for good:

```sh
uv run python -m collect --remove aic-12345
```

The library's works come from `collect/library.json`, a list made once from its [2015 public domain release](https://github.com/NYPL-publicdomain/data-and-utilities) by `collect/library_list.py`. It only has works from before 1900, because the library speaks for US copyright and the plugin can be installed anywhere.

The collection stops at 300 pictures, to stay inside GitHub Pages' 1 GB.

## Working on it

Needs [uv](https://docs.astral.sh/uv/), Node and Docker.

```sh
uv run pytest -q                      # the finder
node --test tests/*.test.js           # the picking script
bin/plugin lint                       # TRMNL's own rules
bin/plugin test --report report       # draws it on an OG and an X, into plugin/report
uv run python tests/sheet.py x sheet.jpg   # one page of every picture
```
