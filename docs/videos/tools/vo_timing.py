"""Durations and subtitle chunks of the narration WAVs -> build/motion/src/vo.json.
Subtitle text comes from tools/narration.txt (what was meant), timing from faster-whisper word stamps."""
import json, os, re, sys
os.environ.setdefault("CUDA_VISIBLE_DEVICES", "")
import soundfile as sf
from faster_whisper import WhisperModel
sys.path.insert(0, os.path.dirname(__file__))
from tts import read_sections

V = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
secs = read_sections(os.path.join(V, "tools", "narration.txt"))
m = WhisperModel("small.en", device="cpu", compute_type="int8")
out = {}
for sid, text in secs:
    wav = os.path.join(V, "build", "audio", "vo", f"{sid}.wav")
    info = sf.info(wav)
    seg, _ = m.transcribe(wav, word_timestamps=True)
    stamps = [w for s in seg for w in s.words]
    # display words: the script text with the pronunciation markup removed
    disp = re.sub(r"\[([^\]]+)\]\(/[^)]+\)", r"\1", text)
    disp = disp.replace("S O one oh one", "SO-101").replace("E S P thirty-two", "ESP32").replace("A C T", "ACT") \
               .replace("R T DETR", "RT-DETR").replace("Dino v three", "DINOv3")
    words = disp.split()
    # spread display words over the whisper span proportionally to character count
    t0 = stamps[0].start if stamps else 0.0
    t1 = stamps[-1].end if stamps else info.duration
    total = sum(len(w) + 1 for w in words)
    chunks, cur, acc, start = [], [], 0, t0
    for i, w in enumerate(words):
        cur.append(w); acc += len(w) + 1
        if len(cur) >= 7 or w.endswith(('.', '?', ':')) and len(cur) >= 3 or i == len(words) - 1:
            end = t0 + (t1 - t0) * acc / total
            chunks.append({"text": " ".join(cur), "start": round(start, 2), "end": round(end, 2)})
            cur, start = [], end
    out[sid] = {"dur": round(info.duration, 3), "subs": chunks}
    print(sid, round(info.duration, 2), len(chunks))
json.dump(out, open(os.path.join(V, "build", "motion", "src", "vo.json"), "w"), indent=1)
