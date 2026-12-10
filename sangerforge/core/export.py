"""FASTA and plain-text alignment report."""
from __future__ import annotations

from .. import __app_name__, __version__
from .assemble import Result, Settings


def clean_name(name: str) -> str:
    return " ".join(name.split()) or "contig"


def to_fasta(name: str, seq: str, width: int = 70) -> str:
    body = "\n".join(seq[i:i + width] for i in range(0, len(seq), width))
    return f">{clean_name(name)}\n{body}\n"


def report(name: str, result: Result, settings: Settings, width: int = 60) -> str:
    seq = result.sequence
    out = [f"{__app_name__} {__version__} - alignment report",
           f"Contig: {clean_name(name)}",
           f"Length: {len(seq)} bp",
           f"Trim error limit: {settings.error_limit}",
           f"Forward read: {result.forward.name}, kept bases {result.forward_trim[0] + 1}-{result.forward_trim[1]}"]
    if result.reverse is not None:
        rs, re_ = result.reverse_trim
        out += [f"Reverse read: {result.reverse.name}, kept bases {rs + 1}-{re_} (oriented coordinates)",
                f"Overlap: {result.overlap} bp, identity {result.identity:.1%}",
                f"Double-stranded region only: {'yes' if settings.double_stranded_only else 'no'}"]
    out += ["", "Position\tForward\tReverse\tConsensus\tFlag\tEdited"]
    for i, c in enumerate(result.columns):
        if c.flag or c.edited:
            out.append(f"{result.position(i)}\t{c.fbase}\t{c.rbase or '.'}\t{c.cons}\t{c.flag or '-'}\t"
                       f"{'manual (was ' + c.auto + ')' if c.edited else ''}")
    out.append("")
    for i in range(0, len(result.columns), width):
        chunk = result.columns[i:i + width]
        out.append("F  " + "".join(c.fbase for c in chunk))
        if result.reverse is not None:
            out.append("R  " + "".join(c.rbase for c in chunk))
        out.append("C  " + "".join(c.cons for c in chunk))
        out.append("")
    out += ["Consensus FASTA:", to_fasta(name, seq)]
    return "\n".join(out)
