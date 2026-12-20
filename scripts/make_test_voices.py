"""Make synthetic voice orders for the evaluation set (needs internet once).

    pip install edge-tts
    python scripts/make_test_voices.py

Reads datasets/evaluation/voice/cases.json and writes one .mp3 per case next to it.
Cases with "noise" get background noise mixed in (needs ffmpeg).
"""

import asyncio
import json
import subprocess
from pathlib import Path

import os

import edge_tts

HERE = Path(__file__).resolve().parents[1] / "datasets" / "evaluation" / "voice"


async def make(case: dict) -> None:
    out = HERE / f"{case['id']}.mp3"
    if out.exists():
        return
    tmp = HERE / f"{case['id']}.clean.mp3"
    await edge_tts.Communicate(case["text"], case["voice"], rate=case.get("rate", "+0%"),
                                 proxy=os.environ.get("HTTPS_PROXY") or os.environ.get("https_proxy")).save(str(tmp))
    if case.get("noise"):
        subprocess.run(
            ["ffmpeg", "-loglevel", "error", "-y", "-i", str(tmp), "-filter_complex",
             f"anoisesrc=color=pink:amplitude={case['noise']}[n];[0:a][n]amix=inputs=2:duration=first",
             "-b:a", "64k", str(out)],
            check=True,
        )
        tmp.unlink()
    else:
        tmp.rename(out)
    print("made", out.name)


async def main() -> None:
    cases = json.loads((HERE / "cases.json").read_text(encoding="utf-8"))["cases"]
    for case in cases:
        await make(case)


if __name__ == "__main__":
    asyncio.run(main())
