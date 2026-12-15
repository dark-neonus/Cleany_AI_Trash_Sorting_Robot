"""Cut the source clips of tools/clips.csv into build/clips/<id>.mp4 (1x, original framing) and make a
contact sheet build/clips/sheets/<id>.jpg (4x3 frames with time stamps) to check each clip by eye.

Speed, crop, grade and layout are applied later in the montage, so the clips stay lossless-ish masters.

src = showcase: recordings/<run>/showcase.mp4, times in that file's timeline.
src = front:    recordings/<run>/front.mp4 + wrist.mp4 inset; times are run time t (frames.jsonl) and are
                converted to frame indices (the file plays a ~25 fps capture at 30 fps).
src = rollout:  recordings/<run>/videos/observation.images.front/chunk-000/file-000.mp4

Usage: python3 tools/cut_clips.py [ids...]
"""
import csv
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
VIDEOS = os.path.dirname(HERE)
REPO = os.path.abspath(os.path.join(VIDEOS, "..", ".."))
OUT = os.path.join(VIDEOS, "build", "clips")
SHEETS = os.path.join(OUT, "sheets")


def run(cmd: list[str]) -> None:
    subprocess.run(cmd, check=True)


def frame_at(run_dir: str, t: float, key: str) -> int:
    best = 0
    with open(os.path.join(run_dir, "frames.jsonl")) as f:
        for line in f:
            r = json.loads(line)
            if r["t"] > t:
                break
            best = r[key]
    return best


def cut(row: dict) -> str:
    rd = os.path.join(REPO, "recordings", row["run"])
    t0, t1 = float(row["in"]), float(row["out"])
    dst = os.path.join(OUT, f"{row['id']}.mp4")
    enc = ["-c:v", "libx264", "-preset", "slow", "-crf", "14", "-pix_fmt", "yuv420p", "-an"]
    if row["src"] == "showcase":
        run(["ffmpeg", "-v", "error", "-y", "-ss", str(t0), "-i", os.path.join(rd, "showcase.mp4"),
             "-t", str(t1 - t0), *enc, dst])
    elif row["src"] == "rollout":
        src = os.path.join(rd, "videos", "observation.images.front", "chunk-000", "file-000.mp4")
        run(["ffmpeg", "-v", "error", "-y", "-ss", str(t0), "-i", src, "-t", str(t1 - t0),
             "-vf", "scale=960:720:flags=lanczos", *enc, dst])
    elif row["src"] == "front":
        f0, f1 = frame_at(rd, t0, "front"), frame_at(rd, t1, "front")
        w0, w1 = frame_at(rd, t0, "wrist"), frame_at(rd, t1, "wrist")
        # same layout as showcase.mp4: front scaled to 960x720, wrist inset 240x135 at the bottom right
        flt = (f"[0:v]trim=start_frame={f0}:end_frame={f1},setpts=PTS-STARTPTS,scale=960:720[f];"
               f"[1:v]trim=start_frame={w0}:end_frame={w1},setpts=PTS-STARTPTS,scale=240:135[w];"
               f"[f][w]overlay=705:570[v]")
        run(["ffmpeg", "-v", "error", "-y", "-i", os.path.join(rd, "front.mp4"), "-i", os.path.join(rd, "wrist.mp4"),
             "-filter_complex", flt, "-map", "[v]", "-r", "25", *enc, dst])
    else:
        raise ValueError(row["src"])
    return dst


def sheet(clip: str, cid: str) -> None:
    dur = float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                                         "-of", "csv=p=0", clip]).decode())
    step = max(dur / 12, 0.05)
    run(["ffmpeg", "-v", "error", "-y", "-i", clip, "-vf",
         f"fps=1/{step:.3f},scale=320:-1,drawtext=text='{cid} %{{pts\\:hms}}':x=5:y=5:fontsize=16:"
         f"fontcolor=yellow:box=1:boxcolor=black,tile=4x3", "-frames:v", "1",
         os.path.join(SHEETS, f"{cid}.jpg")])


def main() -> None:
    os.makedirs(SHEETS, exist_ok=True)
    want = set(sys.argv[1:])
    with open(os.path.join(HERE, "clips.csv")) as f:
        for row in csv.DictReader(f):
            if want and row["id"] not in want:
                continue
            dst = cut(row)
            sheet(dst, row["id"])
            print(row["id"], dst)


if __name__ == "__main__":
    main()
