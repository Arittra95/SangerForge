# SangerForge: plan

## Goal
A simple offline program that anyone at NIB can use to turn Sanger reads into a checked
sequence, delivered as a standalone application for Windows, macOS and Linux.

## Decisions
| Question | Choice | Reason |
|---|---|---|
| Language and GUI | Python + PySide6 (Qt) | One code base, native window, resizable splitters, Bangla text shaping |
| Biology | Biopython (ABIF reading, pairwise alignment), own SCF reader | Small and well tested |
| Chromatograms | Drawn directly with Qt | No plotting library to bundle |
| Packaging | PyInstaller | Users need no Python or conda |
| Network | None, except the optional BLAST button | Works offline |

## Phases
| # | Phase | Done when | Status |
|---|---|---|---|
| 1 | Engine: read, trim, align, consensus, flags | Tests pass, including real instrument files | Done |
| 2 | Interface from the mockup | Every button works in both modes, themes and languages | Done |
| 3 | Packaging | Linux binary passes its smoke test | Done for Linux |
| 4 | Build Windows and macOS | Smoke test passes on each | To do (GitHub Actions) |
| 5 | Validation with NIB data | Consensus agrees with a trusted tool on about 20 real pairs | To do |
| 6 | Pilot and release | Two or three beginners finish a task without help | To do |

## Rules the consensus follows
- Trimming: modified Mott; error limit 0.10 (lenient), 0.05 (standard), 0.01 (strict).
- Both orientations of the reverse read are tried; the better one is used.
- Assembly needs the minimum overlap (default 20 bp) and at least 80% identity.
- Disagreement: if quality differs by 10 or more, the better base wins; otherwise an IUPAC code.
- Gap inside the overlap: the base is kept only if its quality is 25 or higher.
- Low confidence: quality below 20, or N.
