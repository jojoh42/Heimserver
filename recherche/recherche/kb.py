"""Lokale Wissensdatenbank: Volltextsuche (BM25) über Markdown- und Textdateien.

Bewusst ohne zusätzliche Abhängigkeiten. Für ein paar tausend Seiten Doku reicht das völlig;
später lässt sich das durch eine Vektor-Suche ergänzen.
"""

from __future__ import annotations

import math
import re
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

EXTENSIONS = {".md", ".txt", ".rst", ".abap"}
CHUNK_CHARS = 1200
_WORD = re.compile(r"[a-zäöüß0-9_]+", re.I)
STOP = {"der", "die", "das", "und", "oder", "ein", "eine", "ist", "zu", "in", "mit", "von", "für", "auf",
        "the", "a", "an", "and", "or", "of", "to", "in", "is", "for", "on", "with", "be", "it", "this"}


def tokenize(text: str) -> list[str]:
    return [w for w in (m.group(0).lower() for m in _WORD.finditer(text)) if w not in STOP and len(w) > 1]


@dataclass
class Chunk:
    source: str
    heading: str
    text: str


def _chunks(path: Path, root: Path) -> list[Chunk]:
    text = path.read_text(encoding="utf-8", errors="replace")
    rel = str(path.relative_to(root))
    out, heading, buf = [], "", []

    def flush():
        body = "\n".join(buf).strip()
        if body:
            for i in range(0, len(body), CHUNK_CHARS):
                out.append(Chunk(rel, heading, body[i:i + CHUNK_CHARS]))

    for line in text.splitlines():
        if line.startswith("#"):
            flush()
            buf = []
            heading = line.lstrip("#").strip()
        buf.append(line)
    flush()
    return out


class KnowledgeBase:
    def __init__(self, root: str | Path, k1: float = 1.5, b: float = 0.75):
        self.root = Path(root)
        self.k1, self.b = k1, b
        self.chunks: list[Chunk] = []
        if self.root.is_dir():
            for path in sorted(self.root.rglob("*")):
                if path.is_file() and path.suffix.lower() in EXTENSIONS:
                    self.chunks.extend(_chunks(path, self.root))
        self._tf = [Counter(tokenize(c.heading + " " + c.text)) for c in self.chunks]
        self._len = [sum(tf.values()) for tf in self._tf]
        self._avg = (sum(self._len) / len(self._len)) if self._len else 0.0
        df: Counter = Counter()
        for tf in self._tf:
            df.update(tf.keys())
        n = len(self.chunks)
        self._idf = {t: math.log(1 + (n - d + 0.5) / (d + 0.5)) for t, d in df.items()}

    def search(self, query: str, k: int = 5) -> list[dict]:
        terms = tokenize(query)
        scored = []
        for i, tf in enumerate(self._tf):
            score = 0.0
            for t in terms:
                f = tf.get(t)
                if not f:
                    continue
                denom = f + self.k1 * (1 - self.b + self.b * self._len[i] / (self._avg or 1))
                score += self._idf.get(t, 0.0) * f * (self.k1 + 1) / denom
            if score > 0:
                scored.append((score, i))
        scored.sort(reverse=True)
        return [{"source": self.chunks[i].source, "heading": self.chunks[i].heading,
                 "score": round(s, 3), "text": self.chunks[i].text} for s, i in scored[:k]]
