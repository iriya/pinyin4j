#!/usr/bin/env python3
"""Update the pinyin4j Chinese-to-Pinyin dictionary from Unicode Unihan data.

Workflow: download Unihan.zip -> extract Unihan_Readings.txt -> read Date / Unicode Version
          from the file header -> if newer than the saved record (or no record exists),
          generate the pinyin4j dictionary format -> back up and overwrite the original dictionary.

Usage:
    python scripts/update_pinyin_db.py
    python scripts/update_pinyin_db.py --dry-run
    python scripts/update_pinyin_db.py --readings path/to/Unihan_Readings.txt --dry-run
"""

from __future__ import annotations

import argparse
import datetime as dt
import re
import shutil
import sys
import unicodedata
import urllib.request
import zipfile
from pathlib import Path
from typing import Dict, List, Optional, Tuple

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_DICTIONARY = ROOT / "src/main/resources/pinyindb/unicode_to_hanyu_pinyin.txt"
DEFAULT_CACHE_DIR = ROOT / "scripts/.cache"

INDEX_URL = "https://www.unicode.org/Public/UCD/latest/ucd/"
ZIP_NAME = "Unihan.zip"
READINGS_NAME = "Unihan_Readings.txt"
META_NAME = "unihan_readings_meta.txt"
ZIP_URL = INDEX_URL + ZIP_NAME
HEADER_TIME_FORMAT = "%Y-%m-%d %H:%M:%S"

# Unihan fields that record modern Standard Mandarin readings
READING_FIELDS = ("kMandarin", "kXHC1983", "kTGHZ2013")

# Special entries not covered by Unihan_Readings.txt
EXTRA_ENTRIES: Dict[str, List[str]] = {"3007": ["ling2"]}

COMBINING_TONES = {
    "\u0304": 1,  # macron
    "\u0301": 2,  # acute
    "\u030c": 3,  # caron
    "\u0300": 4,  # grave
}


def download_zip(cache_dir: Path) -> None:
    target = cache_dir / ZIP_NAME
    temporary = target.with_suffix(".zip.part")
    print(f"Downloading {ZIP_URL} ...")
    with urllib.request.urlopen(ZIP_URL, timeout=180) as response, temporary.open("wb") as output:
        shutil.copyfileobj(response, output, length=1024 * 1024)
    temporary.replace(target)


def extract_readings(cache_dir: Path) -> Path:
    readings_path = cache_dir / READINGS_NAME
    with zipfile.ZipFile(cache_dir / ZIP_NAME) as archive:
        matches = [
            name for name in archive.namelist()
            if name == READINGS_NAME or name.endswith("/" + READINGS_NAME)
        ]
        if not matches:
            raise RuntimeError(f"{READINGS_NAME} not found in Unihan.zip")
        readings_path.write_bytes(archive.read(matches[0]))
    print(f"Extracted {matches[0]} -> {readings_path}")
    return readings_path


def parse_header(path: Path) -> Tuple[str, str]:
    """Extract Date and Unicode Version from the header of Unihan_Readings.txt."""
    date = version = None
    with path.open(encoding="utf-8") as source:
        for line in source:
            if not line.startswith("#"):
                break
            if date is None:
                match = re.search(
                    r"#\s*Date:\s*(\d{4}-\d{2}-\d{2}\s+\d{2}:\d{2}:\d{2})", line
                )
                if match:
                    date = match.group(1)
            if version is None:
                match = re.search(r"#\s*Unicode Version:?\s*(\S+)", line)
                if match:
                    version = match.group(1)
    if not date or not version:
        raise RuntimeError(f"Missing Date or Unicode Version in the header of {path}")
    return date, version


def read_saved_meta(cache_dir: Path) -> Optional[Tuple[str, str]]:
    meta_file = cache_dir / META_NAME
    if not meta_file.exists():
        return None
    lines = [line.strip() for line in meta_file.read_text(encoding="utf-8").splitlines() if line.strip()]
    if len(lines) < 2:
        return None
    return lines[0], lines[1]


def is_newer(remote: Tuple[str, str], saved: Optional[Tuple[str, str]]) -> bool:
    if not saved:
        return True
    try:
        remote_date = dt.datetime.strptime(remote[0], HEADER_TIME_FORMAT)
        saved_date = dt.datetime.strptime(saved[0], HEADER_TIME_FORMAT)
    except ValueError:
        return True
    return remote_date > saved_date or remote[1] != saved[1]


def to_tone_number(token: str) -> Optional[str]:
    """Convert a tone-marked pinyin syllable to pinyin4j tone-number form, e.g. lǜ -> lu:4."""
    token = token.strip().strip("#").strip()
    if not token:
        return None

    tone = 5  # No tone mark means a neutral tone
    characters: List[str] = []
    for char in unicodedata.normalize("NFD", token):
        if char in COMBINING_TONES:
            tone = COMBINING_TONES[char]
        else:
            characters.append(char)

    text = unicodedata.normalize("NFC", "".join(characters))
    text = text.replace("ü", "u:").replace("Ü", "U:")
    text = text.replace("ê", "e^").replace("Ê", "E^")
    if not re.fullmatch(r"[A-Za-z:^]+", text):
        return None
    if re.search(r"\d$", text):
        return text
    return text + str(tone)


def readings_from_field(field: str, value: str) -> List[str]:
    value = value.split("#", 1)[0].strip()
    if not value:
        return []

    if field == "kMandarin":
        tokens = value.split()
    else:  # kXHC1983 / kTGHZ2013, e.g. 0252.010:dīng
        tokens = [chunk.split(":", 1)[-1].strip() for chunk in value.split()]

    result: List[str] = []
    for token in tokens:
        converted = to_tone_number(token)
        if converted and converted not in result:
            result.append(converted)
    return result


def load_unihan_readings(path: Path) -> Dict[str, List[str]]:
    data: Dict[str, List[str]] = {}
    with path.open(encoding="utf-8") as source:
        for line in source:
            if line.startswith("#"):
                continue
            fields = line.rstrip("\r\n").split("\t")
            if len(fields) < 3 or fields[1] not in READING_FIELDS:
                continue
            code = fields[0][2:].upper() if fields[0].startswith("U+") else ""
            if not re.fullmatch(r"[0-9A-F]{4,6}", code):
                continue
            values = data.setdefault(code, [])
            for reading in readings_from_field(fields[1], "\t".join(fields[2:])):
                if reading not in values:
                    values.append(reading)
    return {code: values for code, values in data.items() if values}


def backup_dictionary(path: Path) -> Path:
    stamp = dt.datetime.now().strftime("%Y%m%d-%H%M%S")
    candidate = path.with_name(f"{path.name}.bak.{stamp}")
    counter = 1
    while candidate.exists():
        candidate = path.with_name(f"{path.name}.bak.{stamp}-{counter}")
        counter += 1
    shutil.copy2(path, candidate)
    return candidate


def write_dictionary(path: Path, entries: Dict[str, List[str]]) -> None:
    with path.open("w", encoding="utf-8", newline="") as output:
        for code, values in sorted(entries.items(), key=lambda item: int(item[0], 16)):
            output.write(f'{code} ({",".join(values)})\r\n')


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Update the Chinese pinyin dictionary from Unihan data")
    parser.add_argument("--force", action="store_true", help="regenerate the dictionary even if the header is unchanged")
    parser.add_argument("--readings", type=Path, help="use a local Unihan_Readings.txt without downloading")
    parser.add_argument("--dictionary", type=Path, default=DEFAULT_DICTIONARY, help="dictionary file to update")
    parser.add_argument("--cache-dir", type=Path, default=DEFAULT_CACHE_DIR, help="cache directory for downloads and extraction")
    parser.add_argument("--dry-run", action="store_true", help="preview changes without backup or write")
    args = parser.parse_args(argv)

    dictionary = args.dictionary.resolve()
    if not dictionary.is_file():
        parser.error(f"Dictionary file not found: {dictionary}")

    cache_dir = args.cache_dir.resolve()
    cache_dir.mkdir(parents=True, exist_ok=True)

    if args.readings:
        readings_path = args.readings.resolve()
        if not readings_path.is_file():
            parser.error(f"Unihan_Readings.txt not found: {readings_path}")
        print(f"Using local file: {readings_path}")
    else:
        download_zip(cache_dir)
        readings_path = extract_readings(cache_dir)

    header = parse_header(readings_path)
    saved = read_saved_meta(cache_dir)
    print(f"Unihan_Readings.txt header: Date={header[0]}, Unicode Version={header[1]}")
    if not args.force and not is_newer(header, saved):
        print("The local dictionary is already up to date (based on Unihan_Readings.txt header); nothing to do")
        return 0

    entries = load_unihan_readings(readings_path)
    entries.update(EXTRA_ENTRIES)
    print(f"Generated {len(entries)} pinyin entries from Unihan")

    if args.dry_run:
        print("dry-run: dictionary file was not modified")
        return 0

    backup = backup_dictionary(dictionary)
    print(f"Backup created: {backup}")
    write_dictionary(dictionary, entries)
    (cache_dir / META_NAME).write_text(f"{header[0]}\n{header[1]}\n", encoding="utf-8")
    print(f"Updated: {dictionary}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
