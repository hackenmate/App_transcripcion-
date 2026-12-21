from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import json
import os
import tempfile


@dataclass(frozen=True)
class Segment:
    start: float
    end: float
    text: str


def timestamp(seconds: float) -> str:
    ms = max(0, round(seconds * 1000))
    h, ms = divmod(ms, 3600000)
    m, ms = divmod(ms, 60000)
    s, ms = divmod(ms, 1000)
    return f"{h:02}:{m:02}:{s:02},{ms:03}"


def srt_text(segments: list[Segment]) -> str:
    blocks = []
    for seg in segments:
        text = seg.text.strip()
        if not text:
            continue
        start = max(0, seg.start)
        end = max(start + .001, seg.end)
        blocks.append(f"{len(blocks)+1}\n{timestamp(start)} --> {timestamp(end)}\n{text}")
    return "\n\n".join(blocks) + ("\n" if blocks else "")


def segments_json(segments: list[Segment]) -> str:
    return json.dumps([{"start": s.start, "end": s.end, "text": s.text} for s in segments], ensure_ascii=False)


def segments_from_json(raw: str) -> list[Segment]:
    return [Segment(float(s["start"]), float(s["end"]), str(s["text"])) for s in json.loads(raw or "[]")]


def write_text(path: Path, content: str) -> None:
    path = Path(path)
    # Replace atomically; do not leave a partially written export.
    fd, name = tempfile.mkstemp(prefix=".vozlocal-", suffix=".tmp", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as file:
            file.write(content)
        os.replace(name, path)
    finally:
        Path(name).unlink(missing_ok=True)
