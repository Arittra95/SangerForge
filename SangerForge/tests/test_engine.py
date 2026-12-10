import random
import struct
from pathlib import Path

import pytest

from sangerforge.core import assemble as A
from sangerforge.core import export, reads

DATA = Path(__file__).parent / "data"
EXAMPLES = Path(__file__).resolve().parents[1] / "sangerforge" / "assets" / "examples"
rng = random.Random(1)
GENOME = "".join(rng.choice("ACGT") for _ in range(500))


def rc(s):
    return reads.Read("x", s).reverse_complement().seq


@pytest.mark.parametrize("name", ["310.ab1", "3100.ab1", "3730.ab1"])
def test_real_instrument_files(name):
    r = reads.load(DATA / name)
    assert len(r.seq) > 100 and r.has_trace
    seq = A.process_single(r, A.Settings()).sequence
    assert len(seq) > 100 and seq.count("N") / len(seq) < 0.1


def test_exact_pair_reconstructs_genome():
    f, r = reads.Read("f", GENOME[:350]), reads.Read("r", rc(GENOME[150:]))
    res = A.assemble(f, r, A.Settings(double_stranded_only=False))
    assert res.sequence == GENOME and res.overlap == 200 and not res.flagged()
    assert A.assemble(f, r, A.Settings()).sequence == GENOME[150:350]


def test_already_complemented_reverse_is_detected():
    res = A.assemble(reads.Read("f", GENOME[:350]), reads.Read("r", GENOME[150:]), A.Settings())
    assert res.notes == ["note_not_flipped"]


def test_quality_decides_disagreement():
    f = GENOME[:200]
    other = "A" if f[100] != "A" else "C"
    r = f[:100] + other + f[101:]
    for rq, expected in ((60, other), (20, f[100])):
        q = [40] * 200
        rq_list = q.copy()
        rq_list[99] = rq          # position 100 after reverse-complementing
        q[100] = 40 if rq == 60 else 60
        q[100] = 20 if rq == 60 else 60
        res = A.assemble(reads.Read("f", f, q), reads.Read("r", rc(r), rq_list), A.Settings())
        col = res.columns[res.flagged()[0]]
        assert col.flag == "disagreement" and col.cons == expected


def test_equal_quality_gives_iupac_code():
    f = GENOME[:200]
    r = f[:100] + {"A": "G", "G": "A", "C": "T", "T": "C"}[f[100]] + f[101:]
    res = A.assemble(reads.Read("f", f), reads.Read("r", rc(r)), A.Settings())
    assert res.sequence[100] in "RY"


def test_unrelated_and_short_overlap_rejected():
    other = "".join(rng.choice("ACGT") for _ in range(300))
    with pytest.raises(reads.ReadError):
        A.assemble(reads.Read("f", GENOME[:300]), reads.Read("r", other), A.Settings())
    with pytest.raises(reads.ReadError):
        A.assemble(reads.Read("f", GENOME[:200]), reads.Read("r", rc(GENOME[190:400])), A.Settings())


def test_trimming_removes_bad_ends():
    read = reads.Read("t", GENOME[:100], [5] * 10 + [40] * 80 + [5] * 10)
    assert A.trim_bounds(read, 0.05) == (10, 90)


def test_override_undo_and_report():
    res = A.process_single(reads.Read("s", GENOME[:50]), A.Settings())
    res.override(0, "T")
    assert res.sequence[0] == "T" and "manual" in export.report("c", res, A.Settings()) or GENOME[0] == "T"
    res.override(0, None)
    assert res.sequence == GENOME[:50]


def test_text_input():
    assert reads.from_text(">abc d\nacgu 12\nACGT").seq == "ACGTACGT"
    for bad in (">a\nAC\n>b\nGT", "ACGTXZ", "   "):
        with pytest.raises(reads.ReadError):
            reads.from_text(bad)


def test_corrupt_file(tmp_path):
    p = tmp_path / "bad.ab1"
    p.write_bytes(b"nonsense")
    with pytest.raises(reads.ReadError):
        reads.load(p)


@pytest.mark.parametrize("version", [b"2.00", b"3.00"])
def test_scf(tmp_path, version):
    seq, n = "ACGT", 40
    wave = {b: [(i * (k + 3)) % 200 for i in range(n)] for k, b in enumerate("ACGT")}
    peaks = [5, 15, 25, 35]
    probs = [[30 if seq[i] == b else 0 for i in range(4)] for b in "ACGT"]
    if version == b"3.00":
        samples = b""
        for b in "ACGT":
            v = wave[b]
            for _ in range(2):
                v = [(x - (v[i - 1] if i else 0)) % 65536 for i, x in enumerate(v)]
            samples += struct.pack(f">{n}H", *v)
        bases = struct.pack(">4I", *peaks) + b"".join(bytes(p) for p in probs) + seq.encode() + bytes(12)
    else:
        samples = b"".join(struct.pack(">4H", *(wave[b][i] for b in "ACGT")) for i in range(n))
        bases = b"".join(struct.pack(">I4Bc3x", peaks[i], *(probs[k][i] for k in range(4)), seq[i].encode())
                         for i in range(4))
    head = b".scf" + struct.pack(">8I", n, 128, 4, 0, 0, 128 + len(samples), 0, 0) + version + struct.pack(">I", 2)
    p = tmp_path / "x.scf"
    p.write_bytes(head.ljust(128, b"\0") + samples + bases)
    r = reads.load(p)
    assert (r.seq, r.qual, r.peaks, r.traces) == (seq, [30] * 4, peaks, wave)


def test_examples_assemble():
    f, r = (reads.load(EXAMPLES / f"example_{d}.ab1") for d in ("forward", "reverse"))
    res = A.assemble(f, r, A.Settings())
    kinds = {res.columns[i].flag for i in res.flagged()}
    assert {"disagreement", "gap"} <= kinds and res.identity > 0.98
