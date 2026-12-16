"""Recreate benchmark inputs from the pinned public-domain chapter archives."""
from hashlib import sha256
from pathlib import Path
from random import Random
import re
from urllib.request import urlretrieve
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / "data/cache"
SOURCES = {
    "Arabic": ("arb-vd", "48a7267f2ee97a05381e6a8d5c153b5b72c7083a30994e189e80da041a74d1f6"),
    "English": ("eng-kjv2006", "617eef445fe64f19bc8477c1036f69fa1637bf47945bc287b87a43d411d2d1a5"),
}
BOOKS = ("EXO", "LEV", "NUM", "DEU", "JOS", "JDG", "1SA", "2SA", "MAT", "MRK", "LUK", "JHN")
SIZES = (2048, 8192, 16384, 65536, 131072)
SEED = 1502026

def get_books(language):
    code, expected = SOURCES[language]
    CACHE.mkdir(parents=True, exist_ok=True)
    archive = CACHE / f"{code}.zip"
    if not archive.exists():
        partial = archive.with_suffix(".part")
        urlretrieve(f"https://ebible.org/Scriptures/{code}_readaloud.zip", partial)
        if sha256(partial.read_bytes()).hexdigest() != expected:
            raise ValueError(f"Upstream archive hash changed for {code}")
        partial.replace(archive)
    if sha256(archive.read_bytes()).hexdigest() != expected:
        raise ValueError(f"Archive hash mismatch: {archive}")
    chapters = {book: [] for book in (*BOOKS, "GEN")}
    with ZipFile(archive) as source:
        for name in source.namelist():
            match = re.fullmatch(r".*_\d{3}_([A-Z0-9]{3})_(\d+)_read\.txt", name)
            if match and match[1] in chapters and int(match[2]) > 0:
                chapter = source.read(name).decode("utf-8-sig")
                chapters[match[1]].append((int(match[2]), chapter))
    return {book: "\n".join(text for _, text in sorted(parts)) for book, parts in chapters.items()}

def draws(text, n, length, present, rng, used):
    result = []
    while len(result) < n:
        start = rng.randrange(len(text) - length + 1)
        pattern = text[start:start + length]
        if not (pattern[0].isalpha() and not any(c in pattern for c in "\r\n")):
            continue
        if not present:
            # Replace an interior code point with a commonly observed letter of the same script.
            letters = "ابتسمنلك" if any("\u0600" <= c <= "\u06ff" for c in pattern) else "etaoinshrdlu"
            index = rng.randrange(1, length)
            pattern = pattern[:index] + rng.choice(letters) + pattern[index + 1:]
            if pattern in text:
                continue
        if pattern not in used:
            result.append(pattern)
            used.add(pattern)
    return result

def cases():
    for language in SOURCES:
        books = get_books(language)
        for book_index, book in enumerate(BOOKS):
            text = books[book][:16384]
            if len(text) != 16384:
                raise ValueError(f"{book} is too short in {language}")
            rng = Random(SEED + book_index)
            used = set()
            for length in (4, 12):
                for present in (True, False):
                    label = f"{'present' if present else 'absent'}_{length}"
                    yield language, book, "evaluation", label, text, draws(text, 1, length, present, rng, used)
            patterns = []
            for length in (4, 12):
                for present in (True, False):
                    patterns.extend(draws(text, 4, length, present, rng, used))
            yield language, book, "evaluation", "multi_16", text, patterns
        full = books["GEN"]
        if len(full) < max(SIZES):
            raise ValueError(f"Genesis in {language} is too short")
        rng = Random(SEED)
        used = set()
        anchor = full[:min(SIZES)]
        single = draws(anchor, 1, 12, True, rng, used)
        multi = []
        for length in (4, 12):
            multi.extend(draws(anchor, 8, length, True, rng, used))
        for size in SIZES:
            for label, patterns in (("present_12", single), ("multi_16", multi)):
                yield language, "GEN", "scaling", label, full[:size], patterns

def write_instance(path, text, patterns):
    def blob(value):
        data = value.encode("utf-8")
        return f"{len(data)}\n".encode("ascii") + data
    path.write_bytes(blob(text) + f"{len(patterns)}\n".encode("ascii") +
                     b"".join(blob(p) for p in patterns))

