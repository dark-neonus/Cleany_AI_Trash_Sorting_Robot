"""Text to speech with Kokoro-82M (Apache-2.0), on the CPU.

Usage:
  build/.venv/bin/python tools/tts.py --voice am_michael --speed 0.95 --out build/audio/x.wav "Text to read."
  build/.venv/bin/python tools/tts.py --voice am_michael --sections tools/narration.txt --outdir build/audio/vo

A sections file has blocks that start with a line `## <id>`; each block becomes <outdir>/<id>.wav.
"""
import argparse
import os
import re
import sys

os.environ.setdefault("CUDA_VISIBLE_DEVICES", "")  # GTX 1070 (sm_61) is not supported by the installed torch build

import numpy as np
import soundfile as sf
from kokoro import KPipeline

SR = 24000


def speak(pipe: KPipeline, text: str, voice: str, speed: float) -> np.ndarray:
    parts = []
    for _, _, audio in pipe(text, voice=voice, speed=speed, split_pattern=r"\n+"):
        parts.append(np.asarray(audio, dtype=np.float32))
        parts.append(np.zeros(int(0.25 * SR), dtype=np.float32))  # short breath between sentences groups
    return np.concatenate(parts) if parts else np.zeros(0, dtype=np.float32)


def read_sections(path: str) -> list[tuple[str, str]]:
    blocks, cur, buf = [], None, []
    for line in open(path, encoding="utf-8"):
        m = re.match(r"^##\s+(\S+)", line)
        if m:
            if cur:
                blocks.append((cur, " ".join(buf).strip()))
            cur, buf = m.group(1), []
        elif cur is not None and line.strip() and not line.lstrip().startswith("#"):
            buf.append(line.strip())
    if cur:
        blocks.append((cur, " ".join(buf).strip()))
    return blocks


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("text", nargs="?")
    ap.add_argument("--voice", default="am_michael")
    ap.add_argument("--speed", type=float, default=0.95)
    ap.add_argument("--out")
    ap.add_argument("--sections")
    ap.add_argument("--outdir")
    a = ap.parse_args()

    pipe = KPipeline(lang_code=a.voice[0], repo_id="hexgrad/Kokoro-82M")
    if a.sections:
        os.makedirs(a.outdir, exist_ok=True)
        for sid, text in read_sections(a.sections):
            wav = speak(pipe, text, a.voice, a.speed)
            p = os.path.join(a.outdir, f"{sid}.wav")
            sf.write(p, wav, SR)
            print(f"{p}\t{len(wav) / SR:.2f}s\t{len(text.split())} words")
    else:
        if not a.text or not a.out:
            sys.exit("give text and --out, or --sections and --outdir")
        os.makedirs(os.path.dirname(a.out) or ".", exist_ok=True)
        wav = speak(pipe, a.text, a.voice, a.speed)
        sf.write(a.out, wav, SR)
        print(f"{a.out}\t{len(wav) / SR:.2f}s")


if __name__ == "__main__":
    main()
