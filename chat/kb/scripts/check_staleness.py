"""List knowledge-base documents whose source code changed after them.

Each document's frontmatter lists the repository files its facts came from
(``backend:``, ``frontend:`` and ``documentation:`` entries). When one of those
files has a newer commit than the document itself, the document may describe
behaviour that no longer exists and should be reviewed.

Usage:  python -m chat.kb.scripts.check_staleness [--kb chat/knowledge-base]
Exit code 1 when any document is stale (so it can gate CI), 0 otherwise.
Needs git history: run it in a full clone, not a shallow one.
"""

from __future__ import annotations

import argparse
import datetime
import re
import subprocess
import sys
from pathlib import Path
from typing import List, Optional, Tuple

_REPO_KINDS = ("backend", "frontend", "documentation")
_SOURCES = re.compile(r"^sources:\n((?:- .*\n)+)", re.M)


def _last_commit(path: str) -> Optional[int]:
    out = subprocess.run(
        ["git", "log", "-1", "--format=%ct", "--", path],
        capture_output=True,
        text=True,
        check=False,
    ).stdout.strip()
    return int(out) if out else None


def _sources(text: str) -> List[Tuple[str, str]]:
    match = _SOURCES.search(text)
    if not match:
        return []
    pairs = []
    for line in match.group(1).splitlines():
        kind, _, value = line[2:].partition(": ")
        if kind in _REPO_KINDS and value:
            pairs.append((kind, value.strip()))
    return pairs


def _day(stamp: int) -> str:
    return datetime.datetime.fromtimestamp(stamp, datetime.timezone.utc).strftime(
        "%Y-%m-%d"
    )


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--kb", default="chat/knowledge-base")
    args = parser.parse_args(argv)

    stale = 0
    missing: List[str] = []
    for doc in sorted(Path(args.kb).rglob("*.md")):
        if doc.name == "README.md":
            continue
        doc_time = _last_commit(str(doc))
        if doc_time is None:
            print(f"untracked (never committed): {doc}")
            continue
        changed = []
        for _kind, source in _sources(doc.read_text(encoding="utf-8")):
            if not Path(source).exists():
                missing.append(f"{doc}: {source}")
                continue
            source_time = _last_commit(source)
            if source_time is not None and source_time > doc_time:
                changed.append(f"{source} ({_day(source_time)})")
        if changed:
            stale += 1
            print(
                f"STALE {doc} (last updated {_day(doc_time)}); sources changed since:"
            )
            for line in changed:
                print(f"    {line}")
    for line in missing:
        print(f"missing source file: {line}")
    print(f"{stale} document(s) to review")
    return 1 if stale else 0


if __name__ == "__main__":
    sys.exit(main())
