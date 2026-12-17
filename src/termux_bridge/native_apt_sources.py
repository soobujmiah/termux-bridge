"""Read-only parsing of Native Termux APT sources and index targets."""
from __future__ import annotations

import re
import shlex
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Iterable


@dataclass(frozen=True)
class AptSource:
    source_file: str
    source_type: str
    uri: str
    suite: str
    components: tuple[str, ...]
    architectures: tuple[str, ...]
    signed_by: str | None


@dataclass(frozen=True)
class AptIndexTarget:
    uri: str
    suite: str
    component: str
    architecture: str
    filename: str
    meta_key: str
    identifier: str


def _deb822(text: str) -> list[dict[str, str]]:
    records = []
    for paragraph in re.split(r"\n\s*\n", text.replace("\r\n", "\n")):
        fields: dict[str, str] = {}
        current = None
        for line in paragraph.splitlines():
            if line.startswith((" ", "\t")) and current:
                fields[current] += "\n" + line.strip()
                continue
            if ":" not in line:
                continue
            key, value = line.split(":", 1)
            current = key.strip().lower()
            fields[current] = value.strip()
        if fields:
            records.append(fields)
    return records


def parse_sources_text(text: str, *, source_file: str = "<memory>") -> tuple[AptSource, ...]:
    """Parse one-line .list and Deb822 .sources entries; ignore disabled lines."""
    found: list[AptSource] = []
    if source_file.endswith(".sources"):
        for row in _deb822(text):
            if row.get("enabled", "yes").lower() in {"no", "false", "0"}:
                continue
            types = row.get("types", "").split()
            uris, suites = row.get("uris", "").split(), row.get("suites", "").split()
            components = tuple(row.get("components", "").split())
            if len(types) != 1 or len(uris) != 1 or len(suites) != 1:
                continue
            if types[0] not in {"deb", "deb-src"} or not uris[0].startswith("https://"):
                continue
            found.append(AptSource(source_file, types[0], uris[0], suites[0], components,
                                   tuple(row.get("architectures", "").split()),
                                   row.get("signed-by")))
        return tuple(found)

    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        try:
            tokens = shlex.split(line, comments=True)
        except ValueError:
            continue
        if not tokens or tokens[0] not in {"deb", "deb-src"}:
            continue
        i = 1
        if i < len(tokens) and tokens[i].startswith("["):
            while i < len(tokens) and not tokens[i].endswith("]"):
                i += 1
            i += 1
        if len(tokens) < i + 2:
            continue
        uri, suite, *components = tokens[i:]
        if not uri.startswith("https://") or not components:
            continue
        found.append(AptSource(source_file, tokens[0], uri, suite, tuple(components), (), None))
    return tuple(found)


def read_source_files(paths: Iterable[str | Path]) -> tuple[AptSource, ...]:
    """Read explicitly supplied source files; never recurse or follow symlinks."""
    result: list[AptSource] = []
    for raw in paths:
        path = Path(raw)
        if path.is_symlink() or not path.is_file() or path.suffix not in {".list", ".sources"}:
            continue
        try:
            result.extend(parse_sources_text(path.read_text(encoding="utf-8"), source_file=str(path)))
        except (OSError, UnicodeError):
            continue
    return tuple(result)


def parse_index_targets(text: str) -> tuple[AptIndexTarget, ...]:
    targets = []
    for row in _deb822(text):
        required = ("uri", "suite", "component", "architecture", "filename", "metakey")
        if not all(row.get(k) for k in required):
            continue
        targets.append(AptIndexTarget(
            row["uri"], row["suite"], row["component"], row["architecture"],
            row["filename"], row["metakey"], row.get("identifier", ""),
        ))
    return tuple(targets)


def map_source_to_index(source: AptSource, targets: Iterable[AptIndexTarget], *,
                        component: str, architecture: str) -> dict[str, object]:
    """Return a mapping only when exactly one APT-reported target matches."""
    matches = [t for t in targets if
               t.uri.rstrip("/") == source.uri.rstrip("/") and
               t.suite == source.suite and t.component == component and
               t.architecture == architecture]
    if len(matches) != 1:
        return {"status": "blocked", "blockers": [
            "apt_index_target_missing" if not matches else "apt_index_target_ambiguous"
        ], "matches": [asdict(x) for x in matches]}
    target = matches[0]
    path = Path(target.filename)
    if not path.is_absolute() or ".." in path.parts or path.is_symlink():
        return {"status": "blocked", "blockers": ["apt_index_target_path_unsafe"]}
    return {"status": "mapped", "blockers": [], "target": asdict(target)}
