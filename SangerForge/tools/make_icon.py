"""Draw the app icon (four chromatogram peaks) and export png / ico / icns."""
import math
from pathlib import Path

from PIL import Image, ImageDraw

OUT = Path(__file__).resolve().parents[1] / "sangerforge" / "assets"
S = 1024


def main():
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((32, 32, S - 32, S - 32), radius=210, fill="#16273b")
    for centre, height, colour in ((270, 330, "#35c48a"), (430, 500, "#4a90f0"),
                                   (590, 390, "#e5a91f"), (750, 560, "#ee4f6b")):
        pts = [(x, 760 - height * math.exp(-((x - centre) / 62) ** 2)) for x in range(150, S - 140, 3)]
        d.line(pts, fill=colour, width=34, joint="curve")
    d.rounded_rectangle((150, 792, S - 150, 840), radius=24, fill="#dbe7f5")
    img.save(OUT / "icon.png")
    img.save(OUT / "icon.ico", sizes=[(n, n) for n in (16, 24, 32, 48, 64, 128, 256)])
    img.save(OUT / "icon.icns")


if __name__ == "__main__":
    main()
