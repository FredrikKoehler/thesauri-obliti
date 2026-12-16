#!/usr/bin/env python3
"""Write the library HTML, Book JSON-LD, and llms.txt from books.json.

books.json is the catalog. GitHub Pages does not run this script. It serves
the files on main as they are, so run this after editing books.json and
commit index.html and llms.txt with it.

    python3 build.py
    python3 build.py --check
"""

from __future__ import annotations

import difflib
import json
import re
import struct
import sys
import zipfile
from html import unescape
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SITE = "https://thesauriobliti.com"
ORG_ID = f"{SITE}/#organization"
NEWSLETTER_ACTION = "https://buttondown.com/api/emails/embed-subscribe/thesauriobliti"
NEWSLETTER_NOTE = (
    "Entirely optional. The EPUB is free to download without an address. "
    "Subscribers receive a future e-book edition free at launch."
)
# Sits under the download controls. "e-book" matches the newsletter note.
DOWNLOAD_NOTE = (
    "EPUB is the open e-book format, readable in Apple Books, Kobo, "
    "Kindle (via Send to Kindle), and most e-reader apps."
)
DOWNLOAD_NOTE_WITH_PDF = (
    f"{DOWNLOAD_NOTE} PDF opens directly in any browser."
)
SLUG_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
AMAZON_RE = re.compile(r"^https?://", re.IGNORECASE)
EPUB_RE = re.compile(r"^books/[a-z0-9]+(?:-[a-z0-9]+)*\.epub$")
PDF_RE = re.compile(r"^books/[a-z0-9]+(?:-[a-z0-9]+)*\.pdf$")
ITALIC_RE = re.compile(r"\*([^*]+)\*")
REQUIRED = ("title", "slug", "author", "year", "cover", "description", "amazon")
BANNED = ("isbn", "isbn13", "gtin", "gtin13", "price", "offers", "offer")
PLATE_KEYS = ("image", "imageWebp", "imageAlt", "imageKind", "imageCount")
PLATE_KINDS = {"ai", "original", "facsimile"}
AI_MARK = '<sup><a href="#ai-note">1</a></sup>'
AI_NOTE = (
    '  <aside id="ai-note">\n'
    '    <p lang="en"><sup>1</sup> These illustrations were generated with AI and edited by Thesauri Obliti.</p>\n'
    '    <p lang="sv"><sup>1</sup> Dessa illustrationer har genererats med AI och redigerats av Thesauri Obliti.</p>\n'
    "  </aside>"
)
# Plates are already sized for the web. The build refuses a larger file
# rather than scaling one up.
PLATE_MAX_EDGE = 1400
# The four books with no series name. A heading, not a series: the cards
# stay free of an in-series line, and the JSON-LD name stays "The Library".
MAIN_LIST_HEADING = "The Fantastic"


def fail(book: dict, message: str) -> None:
    name = book.get("title") or book.get("slug") or "a book"
    raise SystemExit(f"{name}: {message}")


def load_books() -> list[dict]:
    path = ROOT / "books.json"
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as err:
        raise SystemExit(f"books.json is not valid JSON: {err}") from err
    if not isinstance(data, list) or not data:
        raise SystemExit("books.json must be a non-empty array")
    return data


def language(book: dict) -> str:
    lang = str(book.get("lang") or "en").strip().lower()
    if lang not in {"en", "sv"}:
        fail(book, 'lang must be "en" or "sv"')
    return lang


def original_title(book: dict) -> str:
    value = book.get("originalTitle")
    if value is None:
        return ""
    text = str(value).strip()
    if not text:
        fail(book, "originalTitle is empty")
    return text


def illustrator_name(book: dict) -> str:
    value = book.get("illustrator")
    if value is None:
        return ""
    text = str(value).strip()
    if not text:
        fail(book, "illustrator is empty")
    return text


def year_text(book: dict) -> str:
    year = book.get("year")
    if isinstance(year, bool) or year is None:
        return ""
    if isinstance(year, int):
        return str(year)
    text = str(year).strip()
    if not re.fullmatch(r"\d{3,4}", text):
        fail(book, "year should be the original publication year, as a number")
    return text


def is_upcoming(book: dict) -> bool:
    if "upcoming" not in book:
        return False
    if book.get("upcoming") is not True:
        fail(book, "upcoming must be true, or left out")
    return True


def status_label(book: dict) -> str:
    """Unpublished titles have no buy link. They say Coming soon.

    An announced title uses the same line. The upcoming flag still keeps
    the title off sale, and llms.txt notes it as coming soon.
    """
    # The flag is still checked. It no longer changes the word on the card.
    is_upcoming(book)
    return "Coming soon"


def in_swedish_note(book: dict) -> bool:
    """A Swedish Arcana edition says so on the card, in English."""
    return language(book) == "sv" and series_name(book) == "Arcana"


def arcana_blurb_in_english(book: dict) -> bool:
    """Mark an Arcana blurb as English only while the copy itself is English.

    The card note stays "In Swedish". A description that closes like the
    other Swedish cards inherits lang="sv" from the article.
    """
    if not in_swedish_note(book):
        return False
    text = str(book.get("description") or "")
    swedish_close = (
        "En kommande utgåva i serien" in text or "En utgåva i serien" in text
    )
    return not swedish_close


def amazon_url(book: dict) -> str:
    url = str(book.get("amazon") or "").strip()
    if not url:
        return ""
    if not AMAZON_RE.match(url):
        fail(book, "amazon must be an empty string or an http(s) URL")
    return url


def epub_path(book: dict) -> str:
    """A free file on this site. It is not a sale and not a separate page."""
    if "epub" not in book:
        return ""
    path = str(book.get("epub") or "").strip()
    if not path:
        fail(book, "epub is empty")
    if not EPUB_RE.match(path):
        fail(book, "epub must be a site path such as books/after-london.epub")
    slug = str(book.get("slug") or "").strip()
    if not slug or path != f"books/{slug}.epub":
        fail(book, "epub path must be books/{slug}.epub")
    file = ROOT / path
    if not file.is_file():
        fail(book, f"{path} is missing")
    try:
        with zipfile.ZipFile(file) as archive:
            if archive.read("mimetype") != b"application/epub+zip":
                fail(book, f"{path} is not an EPUB")
    except (zipfile.BadZipFile, KeyError) as err:
        fail(book, f"{path} is not an EPUB ({err})")
    return path


def pdf_path(book: dict) -> str:
    """A free file a browser can open. It is not a sale and not a separate page."""
    if "pdf" not in book:
        return ""
    path = str(book.get("pdf") or "").strip()
    if not path:
        fail(book, "pdf is empty")
    if not PDF_RE.match(path):
        fail(book, "pdf must be a site path such as books/after-london.pdf")
    slug = str(book.get("slug") or "").strip()
    if not slug or path != f"books/{slug}.pdf":
        fail(book, "pdf path must be books/{slug}.pdf")
    file = ROOT / path
    if not file.is_file():
        fail(book, f"{path} is missing")
    with file.open("rb") as handle:
        if handle.read(5) != b"%PDF-":
            fail(book, f"{path} is not a PDF")
    return path


def plain_paragraphs(description: str) -> list[str]:
    paragraphs = []
    for part in re.split(r"\n\s*\n", description):
        text = part.strip()
        if not text:
            continue
        paragraphs.append(ITALIC_RE.sub(r"\1", text))
    return paragraphs


def validate(books: list[dict]) -> None:
    slugs: set[str] = set()
    for book in books:
        if not isinstance(book, dict):
            raise SystemExit("Each entry in books.json must be an object")
        for key in BANNED:
            if key in book:
                fail(book, f"do not put {key} in the catalog")
        for key in REQUIRED:
            if key not in book:
                fail(book, f"missing {key}")
        if not str(book.get("title") or "").strip():
            fail(book, "title is empty")
        if not str(book.get("author") or "").strip():
            fail(book, "author is empty")
        if not year_text(book):
            fail(book, "year is missing")
        if not str(book.get("cover") or "").strip():
            fail(book, "cover is empty")
        if not str(book.get("description") or "").strip():
            fail(book, "description is empty")
        slug = str(book.get("slug") or "").strip()
        if not SLUG_RE.match(slug):
            fail(book, "slug must be lowercase letters, numbers, and hyphens")
        if slug in slugs:
            fail(book, f"duplicate slug {slug}")
        slugs.add(slug)
        language(book)
        original_title(book)
        illustrator_name(book)
        if is_upcoming(book) and amazon_url(book):
            fail(book, "an upcoming book has no buy link")
        epub = epub_path(book)
        pdf = pdf_path(book)
        if is_upcoming(book) and (epub or pdf):
            fail(book, "an upcoming book has no download")
        if pdf and not epub:
            fail(book, "a pdf accompanies the epub")
        amazon_url(book)
        plate_info(book)


def esc_text(value: object) -> str:
    text = str(value)
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def esc_attr(value: object) -> str:
    return esc_text(value).replace('"', "&quot;")


def rich(text: str) -> str:
    out: list[str] = []
    last = 0
    for match in ITALIC_RE.finditer(text):
        if match.start() > last:
            out.append(esc_text(text[last : match.start()]))
        out.append(f"<em>{esc_text(match.group(1))}</em>")
        last = match.end()
    if last < len(text):
        out.append(esc_text(text[last:]))
    return "".join(out)


def strip_query(path: str) -> str:
    return path.split("?", 1)[0]


def versioned_plate_path(book: dict, value: str, suffix: str) -> str:
    slug = str(book.get("slug") or "").strip()
    prefix = f"images/plates/{slug}.{suffix}?v="
    version = value[len(prefix):] if value.startswith(prefix) else ""
    if not re.fullmatch(r"[1-9]\d*", version):
        fail(book, f"plate {suffix} must be images/plates/{{slug}}.{suffix}?v=N")
    return value


def jpeg_size(book: dict, path: Path) -> tuple[int, int]:
    data = path.read_bytes()
    if not data.startswith(b"\xff\xd8"):
        fail(book, f"{path.name} is not a JPEG")
    i = 2
    size = len(data)
    while i + 8 < size:
        if data[i] != 0xFF:
            i += 1
            continue
        marker = data[i + 1]
        if marker in (0xC0, 0xC1, 0xC2, 0xC3):
            height, width = struct.unpack(">HH", data[i + 5 : i + 9])
            return width, height
        if marker in (0xD8, 0xD9) or marker == 0x01 or 0xD0 <= marker <= 0xD7:
            i += 2
            continue
        seglen = int.from_bytes(data[i + 2 : i + 4], "big")
        if seglen < 2:
            break
        i += 2 + seglen
    fail(book, f"{path.name} is missing its pixel size")
    raise AssertionError("unreachable")


def webp_size(book: dict, path: Path) -> tuple[int, int]:
    data = path.read_bytes()
    if data[:4] != b"RIFF" or data[8:12] != b"WEBP":
        fail(book, f"{path.name} is not a WebP")
    i = 12
    size = len(data)
    while i + 8 <= size:
        four = data[i : i + 4]
        chunk = int.from_bytes(data[i + 4 : i + 8], "little")
        payload = data[i + 8 : i + 8 + chunk]
        if four == b"VP8X" and len(payload) >= 10:
            width = int.from_bytes(payload[4:7], "little") + 1
            height = int.from_bytes(payload[7:10], "little") + 1
            return width, height
        if four == b"VP8 " and len(payload) >= 10 and payload[3:6] == b"\x9d\x01\x2a":
            width = int.from_bytes(payload[6:8], "little") & 0x3FFF
            height = int.from_bytes(payload[8:10], "little") & 0x3FFF
            return width, height
        if four == b"VP8L" and len(payload) >= 5 and payload[0] == 0x2F:
            b0, b1, b2, b3 = payload[1:5]
            width = 1 + (((b1 & 0x3F) << 8) | b0)
            height = 1 + (((b3 & 0x0F) << 10) | (b2 << 2) | ((b1 & 0xC0) >> 6))
            return width, height
        i += 8 + chunk + (chunk & 1)
    fail(book, f"{path.name} is missing its pixel size")
    raise AssertionError("unreachable")


def image_count(book: dict) -> int:
    count = book.get("imageCount")
    if isinstance(count, bool) or not isinstance(count, int) or count < 1:
        fail(book, "imageCount must be a positive integer")
    return count


def plate_caption(book: dict, kind: str, count: int) -> tuple[str, bool]:
    """The visible credit. AI plates also take the note number that points at the note."""
    lang = language(book)
    if kind == "ai":
        title = str(book.get("imageTitle") or "").strip()
        if not title:
            fail(book, "an AI plate needs imageTitle")
        if "imageCaption" in book:
            fail(book, "an AI plate builds its caption; leave out imageCaption")
        if lang == "sv":
            planned = " planerade" if is_upcoming(book) else ""
            text = f"En av {count}{planned} illustrationer i denna utgåva: {title}."
        else:
            text = f"One of {count} illustrations in this edition: {title}."
        return text, True
    if "imageTitle" in book:
        fail(book, "imageTitle is only for an AI plate")
    if kind == "original":
        if "imageCaption" in book:
            fail(book, "an original plate builds its caption; leave out imageCaption")
        who = illustrator_name(book)
        if not who:
            fail(book, "an original plate needs an illustrator")
        year = year_text(book)
        if lang == "sv":
            text = (
                f"Originalteckning av {who}, {year}, rensad av Thesauri Obliti. "
                f"En av {count} i denna utgåva."
            )
        else:
            text = (
                f"Original illustration by {who}, {year}, cleaned by Thesauri Obliti. "
                f"One of {count} in this edition."
            )
        return text, False
    credit = str(book.get("imageCaption") or "").strip()
    if not credit:
        fail(book, "a facsimile plate needs imageCaption")
    if lang == "sv" and count == 1:
        return f"Bokens enda illustration: {credit}", False
    fail(book, "this facsimile caption pattern is not defined")
    raise AssertionError("unreachable")


def plate_info(book: dict) -> dict | None:
    """Optional illustration. The core fields arrive together, or not at all."""
    present = [key for key in (*PLATE_KEYS, "imageTitle", "imageCaption") if key in book]
    if not present:
        return None
    if any(key not in book for key in PLATE_KEYS):
        fail(
            book,
            "a plate needs image, imageWebp, imageAlt, imageKind, and imageCount",
        )
    image = str(book.get("image") or "").strip()
    webp = str(book.get("imageWebp") or "").strip()
    alt = str(book.get("imageAlt") or "").strip()
    kind = str(book.get("imageKind") or "").strip()
    if not image or not webp or not alt:
        fail(book, "plate image, imageWebp, and imageAlt must be set")
    if kind not in PLATE_KINDS:
        fail(book, "imageKind must be ai, original, or facsimile")
    count = image_count(book)
    caption, marker = plate_caption(book, kind, count)
    image = versioned_plate_path(book, image, "jpg")
    webp = versioned_plate_path(book, webp, "webp")
    jpg_file = ROOT / strip_query(image)
    webp_file = ROOT / strip_query(webp)
    if not jpg_file.is_file():
        fail(book, f"{strip_query(image)} is missing")
    if not webp_file.is_file():
        fail(book, f"{strip_query(webp)} is missing")
    width, height = jpeg_size(book, jpg_file)
    web_width, web_height = webp_size(book, webp_file)
    if (web_width, web_height) != (width, height):
        fail(book, "plate WebP dimensions do not match the JPEG")
    if max(width, height) > PLATE_MAX_EDGE or min(width, height) < 1:
        fail(book, f"plate image must be at most {PLATE_MAX_EDGE} px on the long side")
    return {
        "image": image,
        "webp": webp,
        "alt": alt,
        "caption": caption,
        "marker": marker,
        "kind": kind,
        "count": count,
        "width": width,
        "height": height,
    }


def cover_alt(book: dict) -> str:
    alt = book.get("coverAlt")
    if alt:
        return str(alt)
    title = str(book.get("title") or "this book")
    author = str(book.get("author") or "").strip()
    if author:
        return f"Cover of {title} by {author}"
    return f"Cover of {title}"


def series_name(book: dict) -> str:
    return str(book.get("series") or "").strip()


def series_id(name: str) -> str:
    text = name.lower()
    for src, dst in (("å", "a"), ("ä", "a"), ("ö", "o"), ("é", "e")):
        text = text.replace(src, dst)
    slug = re.sub(r"[^a-z0-9]+", "-", text).strip("-")
    if not SLUG_RE.match(slug):
        raise SystemExit(f"Series {name!r} needs a link id of lowercase letters, numbers, and hyphens")
    return slug


def group_books(books: list[dict]) -> list[dict]:
    groups: list[dict] = []
    for book in books:
        series = str(book.get("series") or "").strip()
        part = str(book.get("part") or "").strip()
        if not groups or groups[-1]["series"] != series:
            groups.append({"series": series, "parts": []})
        group = groups[-1]
        if not group["parts"] or group["parts"][-1]["name"] != part:
            group["parts"].append({"name": part, "books": []})
        group["parts"][-1]["books"].append(book)
    return groups


def render_book(book: dict, pad: int, is_first: bool, heading: str) -> str:
    p = " " * pad
    i1 = " " * (pad + 2)
    i2 = " " * (pad + 4)
    i3 = " " * (pad + 6)
    slug = str(book["slug"]).strip()
    title = str(book["title"])
    attrs = f'class="book" id="{esc_attr(slug)}"'
    if language(book) == "sv":
        attrs += ' lang="sv"'
    lines = [f"{p}<article {attrs}>", f"{i1}<figure>"]
    cover = str(book.get("cover") or "").strip()
    if cover:
        lines.append(f"{i2}<picture>")
        webp = str(book.get("coverWebp") or "").strip()
        if webp:
            lines.append(
                f'{i3}<source type="image/webp" srcset="{esc_attr(webp)}">'
            )
        priority = ' fetchpriority="high"' if is_first else ""
        lines.append(
            f'{i3}<img src="{esc_attr(cover)}" alt="{esc_attr(cover_alt(book))}" '
            f'width="840" height="1260"{priority} decoding="async">'
        )
        lines.append(f"{i2}</picture>")
    lines.append(f"{i1}</figure>")
    lines.append(f'{i1}<div class="book-body">')
    series = series_name(book)
    if series:
        lines.append(f'{i2}<p class="in-series">{esc_text(series)}</p>')
    lines.append(
        f'{i2}<{heading}><a class="permalink" href="#{esc_attr(slug)}">'
        f"{esc_text(title)}</a></{heading}>"
    )
    subtitle = str(book.get("subtitle") or "").strip()
    if subtitle:
        lines.append(f'{i2}<p class="subtitle">{esc_text(subtitle)}</p>')
    full = original_title(book)
    if full and full != title:
        # The short heading stays as the card is designed. The full original
        # title is in the HTML as its own text, clipped so the card does not
        # gain a second line. It is also alternateName in the JSON-LD.
        lines.append(
            f'{i2}<p class="full-title visually-hidden">{esc_text(full)}</p>'
        )
    author = str(book.get("author") or "").strip()
    year = year_text(book)
    bits = []
    if author:
        bits.append(f'<span class="author">{esc_text(author)}</span>')
    if author and year:
        bits.append('<span class="sep" aria-hidden="true">·</span>')
    if year:
        bits.append(f'<span class="year">{esc_text(year)}</span>')
    if in_swedish_note(book):
        if bits:
            bits.append('<span class="sep" aria-hidden="true">·</span>')
        bits.append('<span class="edition" lang="en">In Swedish</span>')
    if bits:
        lines.append(f'{i2}<p class="byline">{"".join(bits)}</p>')
    paragraphs = []
    for part in re.split(r"\n\s*\n", str(book.get("description") or "")):
        text = part.strip()
        if text:
            paragraphs.append(f"{i3}<p>{rich(text)}</p>")
    if paragraphs:
        blurb_lang = ' lang="en"' if arcana_blurb_in_english(book) else ""
        lines.append(f'{i2}<div class="blurb"{blurb_lang}>')
        lines.extend(paragraphs)
        lines.append(f"{i2}</div>")
    lines.extend(render_plate(book, pad + 4))
    url = amazon_url(book)
    epub = epub_path(book)
    if url:
        label = f"Buy {title} on Amazon" if title else "Buy on Amazon"
        lines.append(
            f'{i2}<a class="buy" href="{esc_attr(url)}" target="_blank" '
            f'rel="noopener noreferrer" aria-label="{esc_attr(label)}">'
            f"Buy on Amazon</a>"
        )
    if epub:
        lines.extend(render_download(book, pad + 4))
        # The file is already linked. The form below is voluntary and does
        # not wrap that link. Buttondown needs a normal POST navigation.
        lines.extend(render_newsletter(book, pad + 4))
    if not url and not epub:
        lines.append(f'{i2}<p class="soon">{esc_text(status_label(book))}</p>')
    lines.append(f"{i1}</div>")
    lines.append(f"{p}</article>")
    return "\n".join(lines)


def render_plate(book: dict, pad: int) -> list[str]:
    plate = plate_info(book)
    if not plate:
        return []
    p = " " * pad
    i1 = " " * (pad + 2)
    i2 = " " * (pad + 4)
    caption = esc_text(plate["caption"])
    if plate["marker"]:
        caption += AI_MARK
    return [
        (
            f'{p}<figure class="plate" style="--plate-w: {plate["width"]}; '
            f'--plate-h: {plate["height"]}">'
        ),
        f"{i1}<picture>",
        f'{i2}<source type="image/webp" srcset="{esc_attr(plate["webp"])}">',
        (
            f'{i2}<img src="{esc_attr(plate["image"])}" alt="{esc_attr(plate["alt"])}" '
            f'width="{plate["width"]}" height="{plate["height"]}" loading="lazy" '
            f'decoding="async">'
        ),
        f"{i1}</picture>",
        f"{i1}<figcaption>{caption}</figcaption>",
        f"{p}</figure>",
    ]


def render_library(books: list[dict], page_ids: set[str]) -> str:
    used: set[str] = set()
    for book in books:
        slug = str(book["slug"]).strip()
        if slug in page_ids:
            fail(book, f"slug {slug} is already used as an id on the page")
        used.add(slug)
    lines: list[str] = []
    seen_first = False
    for group in group_books(books):
        if not group["series"]:
            # Same markup as a named series, so the star rule and the
            # contents link have a heading to land on. The books themselves
            # still have no series.
            anchor = series_id(MAIN_LIST_HEADING)
            if anchor in used or anchor in page_ids:
                raise SystemExit(f"Series id {anchor} is already used on the page")
            used.add(anchor)
            lines.append(
                f'        <section class="series" id="{esc_attr(anchor)}">'
            )
            lines.append(
                '          <h2 class="series-heading"><span>'
                f"{esc_text(MAIN_LIST_HEADING)}</span></h2>"
            )
            for part in group["parts"]:
                for book in part["books"]:
                    lines.append(render_book(book, 10, not seen_first, "h3"))
                    seen_first = True
            lines.append("        </section>")
            continue
        members = [book for part in group["parts"] for book in part["books"]]
        swedish = all(language(book) == "sv" for book in members)
        anchor = series_id(group["series"])
        if anchor in used or anchor in page_ids:
            raise SystemExit(f"Series id {anchor} is already used on the page")
        used.add(anchor)
        lang_attr = ' lang="sv"' if swedish else ""
        lines.append(
            f'        <section class="series" id="{esc_attr(anchor)}"{lang_attr}>'
        )
        lines.append(
            '          <h2 class="series-heading"><span>'
            f"{esc_text(group['series'])}</span></h2>"
        )
        named = any(part["name"] for part in group["parts"])
        for part in group["parts"]:
            if named and part["name"]:
                lines.append('          <section class="part">')
                lines.append(
                    f'            <h3 class="part-heading">{esc_text(part["name"])}</h3>'
                )
                for book in part["books"]:
                    lines.append(render_book(book, 12, not seen_first, "h4"))
                    seen_first = True
                lines.append("          </section>")
            else:
                for book in part["books"]:
                    lines.append(render_book(book, 10, not seen_first, "h3"))
                    seen_first = True
        lines.append("        </section>")
    return "\n".join(lines) + "\n"


def download_note(book: dict) -> str:
    if pdf_path(book):
        return DOWNLOAD_NOTE_WITH_PDF
    return DOWNLOAD_NOTE


def render_download(book: dict, pad: int) -> list[str]:
    p = " " * pad
    i1 = " " * (pad + 2)
    epub = epub_path(book)
    title = str(book.get("title") or "").strip()
    filename = Path(epub).name
    label = f"Download {title} as a free EPUB" if title else "Download the EPUB"
    epub_link = (
        f'<a class="buy download" href="{esc_attr(epub)}" '
        f'download="{esc_attr(filename)}" '
        f'aria-label="{esc_attr(label)}">Download the EPUB</a>'
    )
    # English copy. A Swedish card marks it so the page language stays honest.
    lang = ' lang="en"' if language(book) == "sv" else ""
    note = (
        f'{p}<p class="download-note"{lang}>'
        f"{esc_text(download_note(book))}</p>"
    )
    pdf = pdf_path(book)
    lines = [f'{p}<div class="downloads">', f"{i1}{epub_link}"]
    if pdf:
        # No download attribute. A browser can open the PDF, and the reader can
        # still save it from there. The link is not inside the newsletter form.
        pdf_label = f"Read {title} as a free PDF" if title else "Read as PDF"
        pdf_link = (
            f'<a class="read-pdf" href="{esc_attr(pdf)}" '
            f'aria-label="{esc_attr(pdf_label)}">or read as PDF</a>'
        )
        lines.append(f"{i1}{pdf_link}")
    lines.append(f"{p}</div>")
    lines.append(note)
    return lines


def render_newsletter(book: dict, pad: int) -> list[str]:
    """Plain HTML POST. Do not submit this form with fetch."""
    p = " " * pad
    i1 = " " * (pad + 2)
    i2 = " " * (pad + 4)
    slug = str(book["slug"]).strip()
    field = f"{slug}-email"
    note = f"{field}-note"
    lang = ' lang="en"' if language(book) == "sv" else ""
    return [
        (
            f'{p}<form class="newsletter"{lang} '
            f'action="{NEWSLETTER_ACTION}" method="post">'
        ),
        f'{i1}<p id="{esc_attr(note)}">{esc_text(NEWSLETTER_NOTE)}</p>',
        f'{i1}<label for="{esc_attr(field)}">Email address</label>',
        f'{i1}<div class="newsletter-fields">',
        (
            f'{i2}<input id="{esc_attr(field)}" type="email" name="email" required '
            f'autocomplete="email" inputmode="email" spellcheck="false" '
            f'aria-describedby="{esc_attr(note)}">'
        ),
        f'{i2}<input type="hidden" value="1" name="embed">',
        f'{i2}<button type="submit">Subscribe</button>',
        f"{i1}</div>",
        f"{p}</form>",
    ]


def person(name: str) -> dict:
    return {"@type": "Person", "name": name}


def book_node(book: dict) -> dict:
    """The Book is this imprint's edition. The original year lives on exampleOfWork.

    Putting datePublished on the edition would say Thesauri Obliti published
    the book in that year. The edition date is not in the catalog, so it is
    omitted rather than invented. There is no ISBN and no Offer.
    """
    slug = str(book["slug"]).strip()
    title = str(book["title"]).strip()
    full = original_title(book)
    author = str(book["author"]).strip()
    lang = language(book)
    url = f"{SITE}/#{slug}"
    node: dict = {
        "@type": "Book",
        "@id": url,
        "name": title,
        "url": url,
        "author": person(author),
        "inLanguage": lang,
        "publisher": {
            "@type": "Organization",
            "@id": ORG_ID,
            "name": "Thesauri Obliti",
            "url": f"{SITE}/",
        },
    }
    if full and full != title:
        node["alternateName"] = full
    illus = illustrator_name(book)
    if illus:
        node["illustrator"] = person(illus)
    cover = str(book.get("cover") or "").strip()
    if cover:
        node["image"] = f"{SITE}/{cover.lstrip('/')}"
    series = str(book.get("series") or "").strip()
    if series:
        node["isPartOf"] = {"@type": "BookSeries", "name": series}
    description = "\n\n".join(plain_paragraphs(str(book.get("description") or "")))
    if description:
        node["description"] = description
    work: dict = {
        "@type": "Book",
        "name": full or title,
        "author": person(author),
        "inLanguage": lang,
        "datePublished": year_text(book),
    }
    if illus:
        work["illustrator"] = person(illus)
    node["exampleOfWork"] = work
    return node


def render_jsonld(books: list[dict]) -> str:
    org = {
        "@type": "Organization",
        "@id": ORG_ID,
        "name": "Thesauri Obliti",
        "url": f"{SITE}/",
        "description": (
            "A small imprint for forgotten older fantasy, science fiction, "
            "and gothic books, newly edited, with new forewords and covers."
        ),
    }
    page = {
        "@type": "WebPage",
        "@id": f"{SITE}/",
        "url": f"{SITE}/",
        "name": "Thesauri Obliti — Forgotten treasures",
        "description": (
            "Thesauri Obliti publishes forgotten older fantasy, science fiction, "
            "and gothic books, newly edited for readability, with new forewords "
            "and covers. Print-on-demand."
        ),
        "inLanguage": "en",
        "publisher": {"@id": ORG_ID},
        "mainEntity": {"@id": f"{SITE}/#library"},
    }
    item_list = {
        "@type": "ItemList",
        "@id": f"{SITE}/#library",
        "name": "The Library",
        "numberOfItems": len(books),
        "itemListElement": [
            {
                "@type": "ListItem",
                "position": index,
                "name": str(book["title"]).strip(),
                "item": {"@id": f"{SITE}/#{str(book['slug']).strip()}"},
            }
            for index, book in enumerate(books, start=1)
        ],
    }
    graph = {
        "@context": "https://schema.org",
        "@graph": [org, page, item_list, *[book_node(book) for book in books]],
    }
    payload = json.dumps(graph, indent=2, ensure_ascii=False)
    indented = "\n".join("  " + line for line in payload.splitlines())
    return (
        '  <script type="application/ld+json">\n'
        f"{indented}\n"
        "  </script>\n"
    )


def book_note(book: dict) -> str:
    notes = [f"{str(book['author']).strip()}, {year_text(book)}"]
    full = original_title(book)
    title = str(book["title"]).strip()
    if full and full != title:
        notes.append(f"Original title: {full}")
    illus = illustrator_name(book)
    if illus:
        notes.append(f"Illustrations by {illus}")
    series = str(book.get("series") or "").strip()
    part = str(book.get("part") or "").strip()
    if series:
        notes.append(f"Series: {series}")
    if part:
        notes.append(f"Part: {part}")
    if is_upcoming(book):
        notes.append("Coming soon")
    notes.append("Swedish" if language(book) == "sv" else "English")
    url = amazon_url(book)
    if url:
        notes.append(f"Listed at {url}")
    else:
        notes.append("Not listed for sale")
    epub = epub_path(book)
    if epub:
        notes.append(f"Free EPUB at /{epub}")
    pdf = pdf_path(book)
    if pdf:
        notes.append(f"Free PDF at /{pdf}")
    slug = str(book["slug"]).strip()
    return f"- [{title}](/#{slug}): " + ". ".join(notes) + "."


def render_llms(books: list[dict]) -> str:
    lines = [
        "# Thesauri Obliti",
        "",
        "> Thesauri Obliti is a small imprint for forgotten older fantasy, science fiction, and gothic books, newly edited for readability, with new forewords and covers, and sold as print-on-demand. The series Arcana brings back rare philosophical, religious, and esoteric works, chiefly older Swedish translations, alongside hard-to-find texts in English.",
        "",
        "Base URL: https://thesauriobliti.com/",
        "",
        "The catalog is the homepage. Books do not have separate pages. A link such as `/#lilith` opens that same page at the book.",
        "",
        "The year on a book is the year of original publication. The catalog does not record a publication date for the Thesauri Obliti edition, and this file does not invent one.",
        "",
        "`books.json` is the catalog: titles, subtitles, authors, years, descriptions, and cover paths. An empty `amazon` string means the book is not listed for sale. An `epub` path is a free file on this site, and it is not a sale. A `pdf` path is that same free edition, for reading on screen. There are no ISBNs.",
        "",
        "## Catalog",
        "",
        "- [Home](/): Every book, in the HTML of the homepage.",
        "- [About](/about/): The imprint, in the publisher's own words.",
        "- [books.json](/books.json): The same catalog as JSON.",
        "",
        "## Books",
        "",
        "Each link is a section of the homepage, not a separate document.",
        "",
        *[book_note(book) for book in books],
        "",
    ]
    return "\n".join(lines)


def splice(text: str, start_marker: str, end_marker: str, body: str) -> str:
    lines = text.splitlines(keepends=True)
    start = end = None
    for index, line in enumerate(lines):
        if start_marker in line and start is None:
            start = index
        elif end_marker in line and start is not None:
            end = index
            break
    if start is None or end is None or end <= start:
        raise SystemExit(f"Could not find {start_marker} ... {end_marker} in index.html")
    if not body.endswith("\n"):
        body += "\n"
    return "".join(lines[: start + 1] + [body] + lines[end:])


def ids_outside_catalog(html: str) -> set[str]:
    stripped = re.sub(
        r"<!-- catalog:start -->.*?<!-- catalog:end -->",
        "",
        html,
        count=1,
        flags=re.DOTALL,
    )
    return set(re.findall(r'\sid="([^"]+)"', stripped))


def article_html(html: str) -> list[str]:
    return re.findall(r'<article class="book".*?</article>', html, flags=re.DOTALL)


def walk(node: object):
    if isinstance(node, dict):
        for key, value in node.items():
            yield key, value
            yield from walk(value)
    elif isinstance(node, list):
        for item in node:
            yield from walk(item)


def verify(html: str, llms: str, books: list[dict]) -> None:
    if "needs JavaScript" in html:
        raise SystemExit("The noscript dead-end is still in index.html")
    if 'data-goatcounter="https://thesauriobliti.goatcounter.com/count"' not in html:
        raise SystemExit("The GoatCounter snippet was removed from index.html")
    if "history.pushState" not in html:
        raise SystemExit("The permalink counter was removed from index.html")
    if 'href="books.json"' not in html:
        raise SystemExit("index.html does not link to books.json")
    if '<a href="about/">About</a>' not in html:
        raise SystemExit("index.html is missing the footer About link")

    articles = article_html(html)
    if len(articles) != len(books):
        raise SystemExit(f"Expected {len(books)} books in the HTML, found {len(articles)}")
    article_ids = []
    for article in articles:
        match = re.search(r'<article class="book" id="([^"]+)"', article)
        if not match:
            raise SystemExit("A book is missing its id")
        article_ids.append(match.group(1))
    expected_ids = [str(book["slug"]).strip() for book in books]
    if article_ids != expected_ids:
        raise SystemExit(f"Book order does not match books.json: {article_ids}")

    soon = 0
    buys = 0
    free = 0
    for book, article in zip(books, articles):
        title = str(book["title"]).strip()
        if f">{esc_text(title)}</a>" not in article:
            raise SystemExit(f"{title}: the visible heading is missing")
        subtitle = str(book.get("subtitle") or "").strip()
        if subtitle and f'<p class="subtitle">{esc_text(subtitle)}</p>' not in article:
            raise SystemExit(f"{title}: the subtitle changed")
        author = str(book["author"]).strip()
        if f'<span class="author">{esc_text(author)}</span>' not in article:
            raise SystemExit(f"{title}: the author is missing")
        if f'<span class="year">{year_text(book)}</span>' not in article:
            raise SystemExit(f"{title}: the year is missing")
        for match in ITALIC_RE.finditer(str(book["description"])):
            em = f"<em>{esc_text(match.group(1))}</em>"
            if em not in article:
                raise SystemExit(f"{title}: missing italic {match.group(1)}")
        text = unescape(re.sub(r"<[^>]+>", "", article))
        for paragraph in re.split(r"\n\s*\n", str(book["description"])):
            plain = paragraph.strip()
            if plain and ITALIC_RE.sub(r"\1", plain) not in text:
                raise SystemExit(f"{title}: a description paragraph is missing")
        full = original_title(book)
        if full and full != title:
            hidden = f'<p class="full-title visually-hidden">{esc_text(full)}</p>'
            if hidden not in article:
                raise SystemExit(f"{title}: the full original title is not in the HTML")
        elif "full-title" in article:
            raise SystemExit(f"{title}: unexpected extra title")
        opening = article.split(">", 1)[0]
        if language(book) == "sv":
            if ' lang="sv"' not in opening:
                raise SystemExit(f'{title}: Swedish book is not marked lang="sv"')
        elif " lang=" in opening:
            raise SystemExit(f"{title}: English book is marked with a language")
        series = series_name(book)
        if series:
            if f'<p class="in-series">{esc_text(series)}</p>' not in article:
                raise SystemExit(f"{title}: the series is not shown on the card")
        elif "in-series" in article:
            raise SystemExit(f"{title}: series was invented on the card")
        if in_swedish_note(book):
            if '<span class="edition" lang="en">In Swedish</span>' not in article:
                raise SystemExit(f"{title}: missing the In Swedish note")
            english_blurb = '<div class="blurb" lang="en">' in article
            if arcana_blurb_in_english(book):
                if not english_blurb:
                    raise SystemExit(f'{title}: the English blurb is not marked lang="en"')
            elif english_blurb:
                raise SystemExit(f'{title}: the Swedish blurb is marked lang="en"')
        elif "In Swedish" in article:
            raise SystemExit(f"{title}: an In Swedish note was added in error")
        plate = plate_info(book)
        if plate:
            img_tag = (
                f'<img src="{esc_attr(plate["image"])}" alt="{esc_attr(plate["alt"])}" '
                f'width="{plate["width"]}" height="{plate["height"]}" loading="lazy" '
                f'decoding="async">'
            )
            caption = esc_text(plate["caption"])
            if plate["marker"]:
                caption += AI_MARK
            caption_tag = f"<figcaption>{caption}</figcaption>"
            source_tag = (
                f'<source type="image/webp" srcset="{esc_attr(plate["webp"])}">'
            )
            plate_open = (
                f'<figure class="plate" style="--plate-w: {plate["width"]}; '
                f'--plate-h: {plate["height"]}">'
            )
            plate_at = article.find(plate_open)
            blurb_at = article.find('<div class="blurb"')
            if plate_at < 0 or blurb_at < 0 or plate_at < blurb_at:
                raise SystemExit(f"{title}: the plate should follow the blurb")
            if source_tag not in article or img_tag not in article or caption_tag not in article:
                raise SystemExit(f"{title}: the plate markup is missing or changed")
            if "fetchpriority" in article[plate_at : article.find("</figure>", plate_at)]:
                raise SystemExit(f"{title}: the plate should not take fetch priority")
            action_at = min(
                (
                    pos
                    for marker in (
                        '<div class="downloads">',
                        '<p class="soon">',
                        '<a class="buy"',
                    )
                    if (pos := article.find(marker)) >= 0
                ),
                default=-1,
            )
            if action_at >= 0 and action_at < plate_at:
                raise SystemExit(f"{title}: the plate should come before the links")
        elif 'class="plate"' in article:
            raise SystemExit(f"{title}: a plate was added without plate fields")
        has_buy = bool(amazon_url(book))
        epub = epub_path(book)
        if has_buy:
            if "Buy on Amazon" not in article:
                raise SystemExit(f"{title}: missing the Amazon link")
            if '<p class="soon">' in article:
                raise SystemExit(f"{title}: a listed book should not say it is coming soon")
            buys += 1
        else:
            if "amazon." in article.lower() or "Buy on Amazon" in article:
                raise SystemExit(f"{title}: empty amazon was turned into a sale")
        if epub:
            filename = Path(epub).name
            opener = (
                f'<a class="buy download" href="{esc_attr(epub)}" '
                f'download="{esc_attr(filename)}"'
            )
            if opener not in article or ">Download the EPUB</a>" not in article:
                raise SystemExit(f"{title}: missing the free EPUB download")
            if '<p class="soon">' in article:
                raise SystemExit(f"{title}: a free EPUB replaces Coming soon")
            form = re.search(
                r'<form class="newsletter".*?</form>',
                article,
                flags=re.DOTALL,
            )
            if form is None:
                raise SystemExit(f"{title}: missing the optional newsletter form")
            form_html = form.group(0)
            if epub in form_html or "Download the EPUB" in form_html:
                raise SystemExit(f"{title}: the download must not sit inside the newsletter form")
            if article.find(opener) > article.find(form_html):
                raise SystemExit(f"{title}: the download should come before the newsletter form")
            pdf = pdf_path(book)
            if pdf:
                pdf_label = (
                    f"Read {title} as a free PDF" if title else "Read as PDF"
                )
                pdf_tag = (
                    f'<a class="read-pdf" href="{esc_attr(pdf)}" '
                    f'aria-label="{esc_attr(pdf_label)}">or read as PDF</a>'
                )
                if pdf_tag not in article:
                    raise SystemExit(f"{title}: missing the free PDF")
                if pdf in form_html or "or read as PDF" in form_html:
                    raise SystemExit(f"{title}: the PDF must not sit inside the newsletter form")
                if article.find(pdf_tag) > article.find(form_html):
                    raise SystemExit(f"{title}: the PDF should come before the newsletter form")
                if article.find(pdf_tag) < article.find(opener):
                    raise SystemExit(f"{title}: the EPUB download stays the primary link")
            elif "read-pdf" in article or "or read as PDF" in article:
                raise SystemExit(f"{title}: a PDF link was added without a pdf")
            note = download_note(book)
            if language(book) == "sv":
                note_markup = (
                    f'<p class="download-note" lang="en">{esc_text(note)}</p>'
                )
            else:
                note_markup = f'<p class="download-note">{esc_text(note)}</p>'
            if note_markup not in article:
                raise SystemExit(f"{title}: missing the note on how to open the download")
            if "download-note" in form_html or note in form_html:
                raise SystemExit(
                    f"{title}: the format note must not sit inside the newsletter form"
                )
            if article.find(note_markup) < article.find(opener):
                raise SystemExit(f"{title}: the format note should come after the EPUB link")
            if article.find(note_markup) > article.find(form_html):
                raise SystemExit(f"{title}: the format note should sit under the downloads")
            if pdf and article.find(note_markup) < article.find(pdf_tag):
                raise SystemExit(f"{title}: the format note should come after the PDF link")
            if f'action="{NEWSLETTER_ACTION}"' not in form_html or 'method="post"' not in form_html:
                raise SystemExit(f"{title}: the newsletter form must POST to Buttondown")
            if 'type="email"' not in form_html or 'name="email"' not in form_html:
                raise SystemExit(f"{title}: the newsletter form needs an email field")
            if not re.search(r"<input\b[^>]*\brequired\b", form_html):
                raise SystemExit(f"{title}: the email field must be required")
            if '<input type="hidden" value="1" name="embed">' not in form_html:
                raise SystemExit(f"{title}: the newsletter form is missing the embed field")
            if NEWSLETTER_NOTE not in form_html:
                raise SystemExit(f"{title}: the newsletter note should say the list is optional")
            if "fetch(" in form_html:
                raise SystemExit(f"{title}: do not intercept the newsletter form")
            if not has_buy:
                free += 1
        elif not has_buy:
            label = status_label(book)
            if f'<p class="soon">{label}</p>' not in article:
                raise SystemExit(f"{title}: an empty amazon field must say {label}")
            if (
                "newsletter" in article
                or "Download the EPUB" in article
                or "read-pdf" in article
                or "download-note" in article
            ):
                raise SystemExit(f"{title}: a download was added without an epub")
            soon += 1
        elif (
            "newsletter" in article
            or "Download the EPUB" in article
            or "read-pdf" in article
            or "download-note" in article
        ):
            raise SystemExit(f"{title}: a download was added without an epub")
    if "fetchpriority=\"high\"" not in articles[0]:
        raise SystemExit("The first cover should keep fetchpriority=\"high\"")
    if any("fetchpriority" in article for article in articles[1:]):
        raise SystemExit("Only the first cover should set fetchpriority")

    fantastic = (
        '<h2 class="series-heading"><span>'
        f"{esc_text(MAIN_LIST_HEADING)}</span></h2>"
    )
    fantastic_id = series_id(MAIN_LIST_HEADING)
    if fantastic not in html:
        raise SystemExit("The Fantastic heading is missing")
    fantastic_open = f'<section class="series" id="{fantastic_id}">'
    if fantastic_open not in html:
        raise SystemExit("The Fantastic is missing its anchor")
    if (
        f'<a class="contents-label" href="#{fantastic_id}">'
        f"{esc_text(MAIN_LIST_HEADING)}</a>"
    ) not in html:
        raise SystemExit("The contents label The Fantastic should link to its heading")
    fantastic_at = html.find(fantastic_open)
    svenska_at = html.find('<section class="series" id="svenska-samlingen"')
    after_at = html.find('id="after-london"')
    beetle_at = html.find('id="beetle"')
    if not (0 <= fantastic_at < after_at < beetle_at < svenska_at):
        raise SystemExit(
            "The Fantastic should wrap the English books and sit before Svenska samlingen"
        )
    if '<h2 id="library-heading">The Library</h2>' not in html:
        raise SystemExit("The Library heading was renamed")
    if '<a class="skip" href="#library">Skip to the library</a>' not in html:
        raise SystemExit("Skip to the library was changed")
    if '<h2 class="series-heading"><span>Svenska samlingen</span></h2>' not in html:
        raise SystemExit("Svenska samlingen heading is missing")
    if '<section class="series" id="svenska-samlingen" lang="sv">' not in html:
        raise SystemExit("Svenska samlingen should be marked lang=\"sv\"")
    if '<h2 class="series-heading"><span>Thesauri Obliti Junior</span></h2>' not in html:
        raise SystemExit("Junior heading is missing")
    if '<section class="series" id="thesauri-obliti-junior">' not in html:
        raise SystemExit("Junior series is missing its anchor")
    if '<h2 class="series-heading"><span>Arcana</span></h2>' not in html:
        raise SystemExit("Arcana heading is missing")
    if '<section class="series" id="arcana" lang="sv">' not in html:
        raise SystemExit("Arcana should be a Swedish series with an anchor")
    if 'href="#arcana"' not in html:
        raise SystemExit("The landing page does not link to Arcana")
    landing_intro = (
        "Older books that have slipped out of view, brought back into print: "
        "fantasy, science fiction, and gothic fiction, Swedish speculative fiction, "
        "children's books, and rare philosophical and esoteric works. Each volume "
        "is newly edited for readability, with a new foreword and a new cover, "
        "and sold as print-on-demand."
    )
    if landing_intro not in html:
        raise SystemExit("The landing intro was rewritten")
    if "Explore Arcana" in html or "Our Arcana series brings back" in html:
        raise SystemExit("The Arcana blurb was put back into the landing intro")
    if "Thesauri Obliti was born out of two strong drives: to explore and to preserve." not in html:
        raise SystemExit("The landing page is missing the origin sentence")
    if '<a href="about/">Read our story →</a>' not in html:
        raise SystemExit("The landing page is missing the story link")
    if '<h3 class="part-heading">English</h3>' not in html or '<h3 class="part-heading">Swedish</h3>' not in html:
        raise SystemExit("Junior part headings are missing")

    blocks = re.findall(
        r'<script type="application/ld\+json">\s*(.*?)\s*</script>',
        html,
        flags=re.DOTALL,
    )
    if len(blocks) != 1:
        raise SystemExit(f"Expected one JSON-LD script, found {len(blocks)}")
    data = json.loads(blocks[0])
    graph = data.get("@graph")
    if not isinstance(graph, list):
        raise SystemExit("JSON-LD is missing @graph")
    forbidden_keys = {"isbn", "gtin", "gtin13", "offers", "price", "priceCurrency", "availability"}
    for key, value in walk(data):
        if key in forbidden_keys or (
            isinstance(value, str) and value in {"Offer", "AggregateOffer", "InStock", "OutOfStock"}
        ):
            raise SystemExit(f"JSON-LD includes a sale or ISBN field ({key})")
    editions = [node for node in graph if node.get("@type") == "Book"]
    if len(editions) != len(books):
        raise SystemExit("JSON-LD book count does not match books.json")
    by_id = {node["@id"]: node for node in editions}
    for book in books:
        slug = str(book["slug"]).strip()
        node = by_id.get(f"{SITE}/#{slug}")
        if node is None:
            raise SystemExit(f"{book['title']}: missing Book JSON-LD")
        if node.get("name") != str(book["title"]).strip():
            raise SystemExit(f"{book['title']}: schema name does not match the short title")
        full = original_title(book)
        title = str(book["title"]).strip()
        if full and full != title:
            if node.get("alternateName") != full:
                raise SystemExit(f"{title}: alternateName is not the original title")
        elif "alternateName" in node:
            raise SystemExit(f"{title}: alternateName repeats the short title")
        if "datePublished" in node:
            raise SystemExit(f"{title}: the edition must not carry the original year as its own date")
        work = node.get("exampleOfWork") or {}
        if work.get("@type") != "Book":
            raise SystemExit(f"{title}: exampleOfWork is missing")
        if work.get("datePublished") != year_text(book):
            raise SystemExit(f"{title}: the original year is not on exampleOfWork")
        if work.get("name") != (full or title):
            raise SystemExit(f"{title}: the original work has the wrong name")
        for banned in ("publisher", "image", "url", "offers", "isbn"):
            if banned in work:
                raise SystemExit(f"{title}: the original work must not carry {banned}")
        author = node.get("author") or {}
        if author.get("@type") != "Person" or author.get("name") != str(book["author"]).strip():
            raise SystemExit(f"{title}: author is not a Person")
        if node.get("inLanguage") != language(book):
            raise SystemExit(f"{title}: inLanguage is wrong")
        publisher = node.get("publisher") or {}
        if publisher.get("name") != "Thesauri Obliti" or publisher.get("@id") != ORG_ID:
            raise SystemExit(f"{title}: publisher is not Thesauri Obliti")
        image = node.get("image")
        if image != f"{SITE}/{str(book['cover']).strip().lstrip('/')}":
            raise SystemExit(f"{title}: cover image URL is wrong")
        if node.get("url") != f"{SITE}/#{slug}":
            raise SystemExit(f"{title}: url is not the hash permalink")
        illus = illustrator_name(book)
        if illus:
            if (node.get("illustrator") or {}).get("name") != illus:
                raise SystemExit(f"{title}: illustrator is missing")
            if (work.get("illustrator") or {}).get("name") != illus:
                raise SystemExit(f"{title}: the original work is missing its illustrator")
        elif "illustrator" in node or "illustrator" in work:
            raise SystemExit(f"{title}: illustrator was invented")
        series = str(book.get("series") or "").strip()
        if series:
            if (node.get("isPartOf") or {}).get("name") != series:
                raise SystemExit(f"{title}: series was not recorded")
        elif "isPartOf" in node:
            raise SystemExit(f"{title}: series was invented")

    org = next(node for node in graph if node.get("@id") == ORG_ID)
    if org.get("name") != "Thesauri Obliti":
        raise SystemExit("The organization name changed")
    visible = html.split("<!-- books-ld:end -->", 1)[-1]
    if "/books/" in without_download_paths(llms) or "/books/" in without_download_paths(visible):
        raise SystemExit("A per-book page was invented")
    if "/books/" in without_download_paths(llms):
        raise SystemExit("llms.txt invents a per-book page")
    for book in books:
        if str(book["title"]).strip() not in llms:
            raise SystemExit(f"{book['title']}: missing from llms.txt")
        if f"/#{str(book['slug']).strip()}" not in llms:
            raise SystemExit(f"{book['title']}: llms.txt is missing the permalink")
        full = original_title(book)
        if full and full != str(book["title"]).strip() and full not in llms:
            raise SystemExit(f"{book['title']}: original title is missing from llms.txt")
        if not amazon_url(book) and "amazon" in llms.lower():
            # The word is allowed only inside the explanation of the empty field.
            pass
        note_line = next(
            (line for line in llms.splitlines() if line.startswith(f"- [{str(book['title']).strip()}](")),
            "",
        )
        epub = epub_path(book)
        if epub:
            if f"Free EPUB at /{epub}" not in note_line:
                raise SystemExit(f"{book['title']}: llms.txt is missing the free EPUB")
        elif "Free EPUB" in note_line:
            raise SystemExit(f"{book['title']}: llms.txt invents a free EPUB")
        pdf = pdf_path(book)
        if pdf:
            if f"Free PDF at /{pdf}" not in note_line:
                raise SystemExit(f"{book['title']}: llms.txt is missing the free PDF")
        elif "Free PDF" in note_line:
            raise SystemExit(f"{book['title']}: llms.txt invents a free PDF")
    if "books.json" not in llms:
        raise SystemExit("llms.txt does not point at books.json")
    if "/about/" not in llms:
        raise SystemExit("llms.txt does not point at the About page")
    if re.search(r"\bISBN\b\s*[:#]?\s*\d", llms):
        raise SystemExit("llms.txt contains an ISBN")
    if not amazon_url_any(books) and re.search(r"https?://[^)\s]*amazon", llms, re.I):
        raise SystemExit("llms.txt contains an Amazon link that is not in the data")

    robots = (ROOT / "robots.txt").read_text(encoding="utf-8")
    if "Sitemap: https://thesauriobliti.com/sitemap.xml" not in robots:
        raise SystemExit("robots.txt does not point at the sitemap")
    sitemap = (ROOT / "sitemap.xml").read_text(encoding="utf-8")
    for loc in (
        "https://thesauriobliti.com/",
        "https://thesauriobliti.com/about/",
        "https://thesauriobliti.com/books.json",
        "https://thesauriobliti.com/llms.txt",
    ):
        if f"<loc>{loc}</loc>" not in sitemap:
            raise SystemExit(f"sitemap.xml is missing {loc}")
    if "/#" in sitemap or "/books/" in sitemap:
        raise SystemExit("sitemap.xml lists a hash URL or a per-book page")
    if "fetch(" in html and "embed-subscribe" in html:
        raise SystemExit("The newsletter form must not be submitted with fetch")
    for script in re.findall(r"<script\b[^>]*>.*?</script>", html, flags=re.DOTALL | re.IGNORECASE):
        if "buttondown" in script.lower() or "embed-subscribe" in script.lower():
            raise SystemExit("The newsletter must be a normal form, not a script")
    if soon + buys + free != len(books):
        raise SystemExit("Not every book has Coming soon, a buy link, or a free EPUB")
    for article in articles:
        if (
            "generated with AI and edited by Thesauri Obliti" in article
            or "har genererats med AI" in article
        ):
            raise SystemExit("the AI disclosure belongs in the note above the closing vignette")
    if '<nav class="contents" aria-label="Contents">' not in html:
        raise SystemExit("the contents list after the intro is missing")
    if any((plate_info(book) or {}).get("marker") for book in books):
        if html.count(AI_NOTE) != 1 or html.count('id="ai-note"') != 1:
            raise SystemExit("the AI note should appear once")
        # The note stays outside the catalog, above the vignette. build.py
        # does not rewrite that region, and this check keeps the order:
        # last book, the note, the vignette and motto, then the footer.
        if f"{AI_NOTE}\n  <section class=\"colophon\" aria-label=\"Thesauri Obliti\">" not in html:
            raise SystemExit("the AI note should sit just above the closing vignette")
        if (
            '<p class="motto">Thesauri Obliti is not about expensive luxury editions, '
            "but accessible, carefully put-together editions of books you might otherwise "
            "only come across in a small secondhand bookshop, on Project Gutenberg, "
            "or in a generic print-on-demand wrapper.</p>\n"
            "  </section>\n"
            '  <footer class="site-footer">'
        ) not in html:
            raise SystemExit("the motto should sit just above the footer")
    not_found_path = ROOT / "404.html"
    if not not_found_path.is_file():
        raise SystemExit("404.html is missing")
    not_found = not_found_path.read_text(encoding="utf-8")
    if 'name="robots" content="noindex"' not in not_found:
        raise SystemExit("404.html must be noindex")
    if 'href="/styles.css"' not in not_found or 'href="/#library"' not in not_found:
        raise SystemExit("404.html must use absolute paths")


def amazon_url_any(books: list[dict]) -> bool:
    return any(amazon_url(book) for book in books)


def without_download_paths(text: str) -> str:
    """A file under books/ is a download. Anything else there is a page."""
    return re.sub(r"/books/[a-z0-9]+(?:-[a-z0-9]+)*\.(?:epub|pdf)", "", text)


def show_diff(label: str, old: str, new: str) -> None:
    diff = difflib.unified_diff(
        old.splitlines(keepends=True),
        new.splitlines(keepends=True),
        fromfile=f"{label} (on disk)",
        tofile=f"{label} (from books.json)",
    )
    sys.stdout.writelines(diff)


def main() -> None:
    check = "--check" in sys.argv
    books = load_books()
    validate(books)
    index_path = ROOT / "index.html"
    llms_path = ROOT / "llms.txt"
    original = index_path.read_text(encoding="utf-8")
    library = render_library(books, ids_outside_catalog(original))
    updated = splice(original, "<!-- catalog:start -->", "<!-- catalog:end -->", library)
    updated = splice(updated, "<!-- books-ld:start -->", "<!-- books-ld:end -->", render_jsonld(books))
    llms = render_llms(books)
    verify(updated, llms, books)
    current_llms = llms_path.read_text(encoding="utf-8") if llms_path.exists() else ""
    if check:
        stale = False
        if updated != original:
            show_diff("index.html", original, updated)
            stale = True
        if current_llms != llms:
            show_diff("llms.txt", current_llms, llms)
            stale = True
        if stale:
            raise SystemExit("Generated files are out of date. Run python3 build.py.")
        print(f"Catalog is up to date ({len(books)} books).")
        return
    index_path.write_text(updated, encoding="utf-8")
    llms_path.write_text(llms, encoding="utf-8")
    print(f"Wrote index.html and llms.txt ({len(books)} books).")


if __name__ == "__main__":
    main()
