"""Create the synthetic example reads (random DNA, simulated peaks - not real data)."""
import math
import random
import struct
from pathlib import Path

OUT = Path(__file__).resolve().parents[1] / "sangerforge" / "assets" / "examples"


def abif(path, seq, qual, traces, peaks):
    n = len(traces["A"])
    tags = [(b"PBAS", 2, 2, 1, len(seq), seq.encode()),
            (b"PCON", 2, 2, 1, len(qual), bytes(qual)),
            (b"PLOC", 2, 4, 2, len(peaks), struct.pack(f">{len(peaks)}h", *peaks)),
            (b"FWO_", 1, 2, 1, 4, b"GATC")]
    tags += [(b"DATA", 9 + i, 4, 2, n, struct.pack(f">{n}h", *traces[b])) for i, b in enumerate("GATC")]
    blob, entries = bytearray(), b""
    for name, num, etype, esize, count, data in tags:
        if len(data) <= 4:
            where = data.ljust(4, b"\0")
        else:
            where = struct.pack(">i", 128 + len(blob))
            blob += data
        entries += struct.pack(">4sihhii4si", name, num, etype, esize, count, len(data), where, 0)
    header = b"ABIF" + struct.pack(">H4sihhiiii", 101, b"tdir", 1, 1023, 28,
                                   len(tags), len(entries), 128 + len(blob), 0)
    path.write_bytes(header.ljust(128, b"\0") + bytes(blob) + entries)


def simulate(seq, rng, weak=()):
    qual, peaks = [], []
    for i in range(len(seq)):
        edge = min(i, len(seq) - 1 - i)
        q = 8 + edge * 2 if edge < 18 else rng.randint(38, 55)
        qual.append(14 if i in weak else min(q, 55))
        peaks.append(10 + i * 12)
    traces = {b: [rng.randint(0, 25) for _ in range(peaks[-1] + 20)] for b in "ACGT"}
    for base, q, p in zip(seq, qual, peaks):
        height = 250 + q * 14 + rng.randint(-80, 80)
        for x in range(p - 9, p + 10):
            traces[base][x] += int(height * math.exp(-((x - p) / 3.6) ** 2))
    return qual, traces, peaks


def main():
    rng = random.Random(7)
    comp = str.maketrans("ACGT", "TGCA")
    genome = "".join(rng.choice("ACGT") for _ in range(620))
    fwd = list(genome[:460])
    rev = list(genome[150:])
    swap = {"A": "G", "G": "A", "C": "T", "T": "C"}
    fwd[220] = swap[fwd[220]]            # weak miscall in the forward read
    del rev[310 - 150]                   # a dropped base in the reverse read
    rev[390 - 150] = swap[rev[390 - 150]]  # ambiguous difference
    fwd, rev = "".join(fwd), "".join(rev)
    OUT.mkdir(exist_ok=True)
    abif(OUT / "example_forward.ab1", fwd, *simulate(fwd, rng, weak={220}))
    r = rev.translate(comp)[::-1]
    abif(OUT / "example_reverse.ab1", r, *simulate(r, rng))


if __name__ == "__main__":
    main()
