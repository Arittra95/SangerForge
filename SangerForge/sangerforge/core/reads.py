"""Reading .ab1, .scf, FASTA and pasted text into one Read object."""
from __future__ import annotations

import struct
from dataclasses import dataclass, field
from pathlib import Path

from Bio import SeqIO

IUPAC = "ACGTRYSWKMBDHVN"
BASES = "ACGT"
MAX_LENGTH = 20000
_COMP = str.maketrans("ACGTRYSWKMBDHVN", "TGCAYRSWMKVHDBN")


class ReadError(ValueError):
    """Raised with an i18n key plus format arguments."""

    def __init__(self, key: str, **kw):
        super().__init__(key)
        self.key, self.kw = key, kw


@dataclass
class Read:
    name: str
    seq: str
    qual: list[int] | None = None
    traces: dict[str, list[int]] = field(default_factory=dict)
    peaks: list[int] = field(default_factory=list)

    @property
    def has_trace(self) -> bool:
        return bool(self.traces) and len(self.peaks) == len(self.seq)

    def reverse_complement(self) -> "Read":
        points = len(self.traces.get("A", []))
        traces = {}
        if self.traces:
            for base, other in zip("ACGT", "TGCA"):
                traces[base] = self.traces[other][::-1]
        return Read(
            self.name,
            self.seq.translate(_COMP)[::-1],
            None if self.qual is None else self.qual[::-1],
            traces,
            [points - 1 - p for p in reversed(self.peaks)],
        )


def clean_sequence(text: str) -> str:
    seq = "".join(text.split()).upper().replace("U", "T")
    seq = "".join(c for c in seq if not c.isdigit() and c not in "-.")
    bad = sorted(set(seq) - set(IUPAC))
    if bad:
        raise ReadError("err_chars", chars=" ".join(bad[:8]))
    return seq


def _checked(read: Read) -> Read:
    if not read.seq:
        raise ReadError("err_empty", name=read.name)
    if len(read.seq) > MAX_LENGTH:
        raise ReadError("err_long", limit=MAX_LENGTH)
    return read


def from_text(text: str, name: str = "pasted") -> Read:
    lines = [ln.strip() for ln in text.strip().splitlines() if ln.strip()]
    if sum(ln.startswith(">") for ln in lines) > 1:
        raise ReadError("err_multi")
    if lines and lines[0].startswith(">"):
        name = lines[0][1:].strip() or name
        lines = lines[1:]
    return _checked(Read(name, clean_sequence("".join(lines))))


def read_abif(path: Path) -> Read:
    rec = SeqIO.read(path, "abi")
    raw = rec.annotations["abif_raw"]
    seq = str(rec.seq).upper()
    qual = list(rec.letter_annotations.get("phred_quality", [])) or None
    if qual and (len(qual) != len(seq) or not any(qual)):
        qual = None
    traces, peaks = {}, []
    order = raw.get("FWO_1")
    if order:
        order = order.decode() if isinstance(order, bytes) else order
        channels = [raw.get(f"DATA{i}") for i in range(9, 13)]
        if all(channels):
            traces = {b: list(c) for b, c in zip(order.upper(), channels)}
            n = min(len(c) for c in traces.values())
            peaks = [min(max(p, 0), n - 1) for p in raw.get("PLOC2", [])[: len(seq)]]
    return Read(path.stem, seq, qual, traces, peaks)


def read_scf(path: Path) -> Read:
    data = path.read_bytes()
    if data[:4] != b".scf":
        raise ValueError("not an SCF file")
    (n_samples, samples_at, n_bases, _l, _r, bases_at, _cs, _co) = struct.unpack(">8I", data[4:36])
    version = float(data[36:40].decode("ascii"))
    size = struct.unpack(">I", data[40:44])[0] or 1
    code = "B" if size == 1 else "H"
    traces: dict[str, list[int]] = {}
    if version >= 3:
        mask = (1 << (8 * size)) - 1
        for i, base in enumerate(BASES):
            values = list(struct.unpack_from(f">{n_samples}{code}", data, samples_at + i * n_samples * size))
            for _ in range(2):  # samples are stored delta-delta encoded
                total = 0
                for j, v in enumerate(values):
                    total = (total + v) & mask
                    values[j] = total
            traces[base] = values
        peaks = list(struct.unpack_from(f">{n_bases}I", data, bases_at))
        probs = [data[bases_at + n_bases * (4 + k): bases_at + n_bases * (5 + k)] for k in range(4)]
        called = data[bases_at + n_bases * 8: bases_at + n_bases * 9].decode("ascii")
        rows = [(peaks[i], [probs[k][i] for k in range(4)], called[i]) for i in range(n_bases)]
    else:
        flat = struct.unpack_from(f">{n_samples * 4}{code}", data, samples_at)
        traces = {b: list(flat[i::4]) for i, b in enumerate(BASES)}
        rows = []
        for i in range(n_bases):
            peak, a, c, g, t, base = struct.unpack_from(">I4Bc", data, bases_at + 12 * i)
            rows.append((peak, [a, c, g, t], base.decode("ascii")))
    seq, qual, peaks = [], [], []
    for peak, prob, base in rows:
        base = base.upper()
        base = base if base in IUPAC else "N"
        seq.append(base)
        qual.append(prob[BASES.index(base)] if base in BASES else 0)
        peaks.append(min(peak, max(n_samples - 1, 0)))
    return Read(path.stem, "".join(seq), qual if any(qual) else None, traces, peaks)


def load(path: str | Path) -> Read:
    path = Path(path)
    ext = path.suffix.lower()
    try:
        if ext in (".ab1", ".abi", ".abf"):
            return _checked(read_abif(path))
        if ext == ".scf":
            return _checked(read_scf(path))
        return from_text(path.read_text(encoding="utf-8-sig"), path.stem)
    except ReadError:
        raise
    except Exception as exc:  # corrupt or unsupported file
        raise ReadError("err_file", name=path.name, detail=str(exc) or type(exc).__name__) from exc
