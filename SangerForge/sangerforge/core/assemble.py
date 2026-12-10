"""Quality trimming, pairwise assembly and consensus calling."""
from __future__ import annotations

from dataclasses import dataclass, field

from Bio.Align import PairwiseAligner

from .reads import BASES, Read, ReadError

PRESETS = {"lenient": 0.10, "standard": 0.05, "strict": 0.01}
LOW_QUALITY = 20      # below this a call is flagged
CLEAR_MARGIN = 10     # quality difference needed to prefer one read in a disagreement
GAP_KEEP = 25         # a base opposite a gap is kept only at or above this quality
MIN_IDENTITY = 0.80

_PAIR = {frozenset("AG"): "R", frozenset("CT"): "Y", frozenset("CG"): "S",
         frozenset("AT"): "W", frozenset("GT"): "K", frozenset("AC"): "M"}


@dataclass
class Settings:
    error_limit: float = PRESETS["standard"]
    min_overlap: int = 20
    double_stranded_only: bool = True


@dataclass
class Column:
    fi: int | None          # index into the forward read
    ri: int | None          # index into the (oriented) reverse read
    fbase: str
    rbase: str
    cons: str               # consensus base, "-" if nothing is emitted
    flag: str = ""          # "", "disagreement", "gap", "low"
    auto: str = ""          # original call, kept so an override can be undone

    @property
    def edited(self) -> bool:
        return self.cons != self.auto


@dataclass
class Result:
    forward: Read
    reverse: Read | None            # already in forward orientation
    columns: list[Column]
    forward_trim: tuple[int, int]
    reverse_trim: tuple[int, int] | None = None
    overlap: int = 0
    identity: float = 0.0
    notes: list[str] = field(default_factory=list)

    @property
    def sequence(self) -> str:
        return "".join(c.cons for c in self.columns if c.cons != "-")

    def position(self, index: int) -> int:
        """1-based consensus position of column `index`."""
        return sum(c.cons != "-" for c in self.columns[:index]) + 1

    def flagged(self) -> list[int]:
        return [i for i, c in enumerate(self.columns) if c.flag]

    def override(self, index: int, base: str | None) -> None:
        col = self.columns[index]
        col.cons = col.auto if base is None else base


def trim_bounds(read: Read, error_limit: float) -> tuple[int, int]:
    """Modified Mott trimming: the segment maximising sum(limit - P(error))."""
    # Without quality values (old instruments, pasted text) treat each N as a poor
    # call, so that N-rich ends are still removed.
    qual = read.qual or [30 if base != "N" else 3 for base in read.seq]
    best, best_bounds, run, run_start = 0.0, (0, 0), 0.0, 0
    for i, q in enumerate(qual):
        run += error_limit - 10 ** (-q / 10)
        if run <= 0:
            run, run_start = 0.0, i + 1
        elif run > best:
            best, best_bounds = run, (run_start, i + 1)
    return best_bounds


def _aligner() -> PairwiseAligner:
    a = PairwiseAligner()
    a.mode = "global"
    a.match_score, a.mismatch_score = 2, -3
    a.open_gap_score, a.extend_gap_score = -6, -2
    a.end_gap_score = 0  # reads only need to overlap
    return a


def _q(read: Read, i: int) -> int | None:
    return None if read.qual is None else read.qual[i]


def _single_call(base: str, q: int | None) -> tuple[str, str]:
    low = base not in BASES or (q is not None and q < LOW_QUALITY)
    return base, "low" if low else ""


def _call(fb: str, fq, rb: str, rq) -> tuple[str, str]:
    if fb == rb:
        low = fb not in BASES or (fq is not None and rq is not None and max(fq, rq) < LOW_QUALITY)
        return fb, "low" if low else ""
    if fb == "N":
        return rb, "low"
    if rb == "N":
        return fb, "low"
    if fq is not None and rq is not None and abs(fq - rq) >= CLEAR_MARGIN:
        return (fb if fq > rq else rb), "disagreement"
    return _PAIR.get(frozenset((fb, rb)), "N"), "disagreement"


def process_single(read: Read, settings: Settings) -> Result:
    start, end = trim_bounds(read, settings.error_limit)
    if end <= start:
        raise ReadError("err_quality", name=read.name)
    columns = []
    for i in range(start, end):
        base, flag = _single_call(read.seq[i], _q(read, i))
        columns.append(Column(i, None, base, "", base, flag, base))
    return Result(read, None, columns, (start, end))


def assemble(forward: Read, reverse: Read, settings: Settings) -> Result:
    fs, fe = trim_bounds(forward, settings.error_limit)
    if fe <= fs:
        raise ReadError("err_quality", name=forward.name)

    aligner = _aligner()
    f_seq = forward.seq[fs:fe]
    candidates = []
    # Normally the reverse read must be reverse-complemented, but beginners often
    # load one that already was, so try both orientations and keep the better one.
    for flipped, oriented in ((True, reverse.reverse_complement()), (False, reverse)):
        rs, re_ = trim_bounds(oriented, settings.error_limit)
        if re_ <= rs:
            raise ReadError("err_quality", name=reverse.name)
        score = aligner.score(f_seq, oriented.seq[rs:re_])
        candidates.append((score, flipped, oriented, rs, re_))
    _, flipped, rev, rs, re_ = max(candidates, key=lambda c: c[0])
    r_seq = rev.seq[rs:re_]

    alignment = aligner.align(f_seq, r_seq)[0]
    coords = alignment.coordinates
    pairs: list[tuple[int | None, int | None]] = []
    for k in range(coords.shape[1] - 1):
        a0, a1, b0, b1 = int(coords[0, k]), int(coords[0, k + 1]), int(coords[1, k]), int(coords[1, k + 1])
        for step in range(max(a1 - a0, b1 - b0)):
            pairs.append((fs + a0 + step if a1 > a0 else None,
                          rs + b0 + step if b1 > b0 else None))

    both = [i for i, (f, r) in enumerate(pairs) if f is not None and r is not None]
    if not both:
        raise ReadError("err_overlap", found=0, need=settings.min_overlap)
    first, last = both[0], both[-1]
    overlap = len(both)
    matches = sum(forward.seq[pairs[i][0]] == rev.seq[pairs[i][1]] for i in both)
    identity = matches / (last - first + 1)
    if overlap < settings.min_overlap:
        raise ReadError("err_overlap", found=overlap, need=settings.min_overlap)
    if identity < MIN_IDENTITY:
        raise ReadError("err_identity", identity=round(identity * 100))

    columns = []
    for i, (fi, ri) in enumerate(pairs):
        inside = first <= i <= last
        if settings.double_stranded_only and not inside:
            continue
        fb = forward.seq[fi] if fi is not None else "-"
        rb = rev.seq[ri] if ri is not None else "-"
        if fi is not None and ri is not None:
            cons, flag = _call(fb, _q(forward, fi), rb, _q(rev, ri))
        else:
            read, idx, base = (forward, fi, fb) if fi is not None else (rev, ri, rb)
            q = _q(read, idx)
            if inside:  # a real indel between the two reads
                cons, flag = (base if q is None or q >= GAP_KEEP else "-"), "gap"
            else:
                cons, flag = _single_call(base, q)
        columns.append(Column(fi, ri, fb, rb, cons, flag, cons))

    notes = [] if flipped else ["note_not_flipped"]
    return Result(forward, rev, columns, (fs, fe), (rs, re_), overlap, identity, notes)
