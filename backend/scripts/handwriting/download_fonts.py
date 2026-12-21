"""Download free Urdu-capable fonts (Google Fonts, SIL Open Font License) for synthetic data.

    python scripts/handwriting/download_fonts.py ../datasets/raw/fonts

Only font files are downloaded (no AI service). Fonts that miss Urdu letters are skipped.
"""

import re
import sys
import urllib.request
from pathlib import Path

FAMILIES = [
    "Gulzar", "Noto Nastaliq Urdu", "Noto Naskh Arabic", "Noto Naskh Arabic:wght@700", "Amiri",
    "Amiri:wght@700", "Lateef", "Lateef:wght@700", "Scheherazade New", "Scheherazade New:wght@700",
    "Aref Ruqaa", "Aref Ruqaa:wght@700", "Aref Ruqaa Ink", "Mirza", "Mirza:wght@700", "Harmattan",
    "Harmattan:wght@700", "Markazi Text", "El Messiri", "Rakkas", "Lalezar", "Katibeh", "Reem Kufi",
    "Noto Sans Arabic", "Marhey", "Changa", "Cairo", "Almarai", "Mada", "Baloo Bhaijaan 2", "Kufam",
    "Qahiri", "Vazirmatn", "Noto Kufi Arabic", "Jomhuria", "IBM Plex Sans Arabic", "Lemonada",
    "Playpen Sans Arabic", "Badeen Display",
]
NEEDED = "ٹڈڑںےہھیکگپچآؤئ۰۱۲۳۴۵۶۷۸۹"


def main() -> None:
    out = Path(sys.argv[1] if len(sys.argv) > 1 else "../datasets/raw/fonts")
    out.mkdir(parents=True, exist_ok=True)
    from fontTools.ttLib import TTFont

    for fam in FAMILIES:
        css = urllib.request.urlopen(
            "https://fonts.googleapis.com/css2?family=" + fam.replace(" ", "+")).read().decode()
        for n, url in enumerate(re.findall(r"url\((https://fonts\.gstatic\.com[^)]+\.ttf)\)", css)):
            path = out / f"{re.sub(r'[^A-Za-z0-9]+', '_', fam)}_{n}.ttf"
            path.write_bytes(urllib.request.urlopen(url).read())
            cmap = TTFont(path).getBestCmap()
            if any(ord(c) not in cmap for c in NEEDED):
                path.unlink()
                print(f"skip {fam}: missing Urdu letters")
            else:
                print(f"ok   {fam}")


if __name__ == "__main__":
    main()
