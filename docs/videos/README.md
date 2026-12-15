# docs/videos/: promo and explainer video production

Two videos for the final defence and for social media:

| | [Promo](promo_script.md) | [Explainer](explainer_script.md) |
|---|---|---|
| Goal | show off, be shared | introduce and explain the project at a high level |
| Where | Instagram Reels, TikTok | defence, YouTube / repo README |
| Length | **45 s** (24 bars at ~128 BPM) | **~6:45** (narration ~6:00 + breathing room) |
| Frame | **9:16**, 1080×1920, 30 fps | **16:9**, 1920×1080, 30 fps |
| Language | English on-screen text | English voice-over + English subtitles |
| Audio | one energetic royalty-free track + a few SFX | TTS narration + quiet underscore music |
| Footage | mostly sped up 2×–8× | mostly 1×–2×, longer holds |

Decisions so far (2026-12-15): English for both; free local TTS for the voice; music is CC0 / royalty-free by
default, generated locally only when a stock track cannot do the job (see [Music](#music)); promo is vertical, explainer is horizontal.

## Visual style: dark, cold, robotics startup

Both videos share one look, so they read as one brand. Think "hardware startup launch film": near-black
backgrounds, cold light, thin precise lines, mono numbers, nothing cute.

| Element | Spec |
|---|---|
| Background | near-black blue `#07090D` → `#0D131B` vertical gradient; faint 40 px grid `#FFFFFF` at 4 % opacity; slight film grain (2 %) |
| Primary text | ice white `#E8F1FA`; secondary `#8A9BB0` (steel) |
| Accent | cold cyan `#3BE3FF` (lines, highlights, progress bars, cursor), used sparingly with a soft glow (8 px, 40 %) |
| Material colours | **metal** `#4C9BFF` (cold blue), **plastic** `#3DF5B0` (mint), **other / mixed bin** `#FFB547` (amber, the only warm colour = "doubt"), **fail** `#FF4D6A` |
| Fonts (free, OFL) | headings **Space Grotesk** SemiBold, tight tracking; body **Inter**; numbers, labels, timestamps **JetBrains Mono** |
| Graphic language | HUD corner brackets around the subject, thin 1 px cyan rules, monospace tags like `[ METAL · 0.98 ]`, `SYS://CLEANY`, `T+00:53.2`, scan line that wipes in new elements, numbers that count up digit by digit |
| Footage grade | cool white balance (−300 K), lift blacks to `#06080B` not grey, +10 % contrast, slight teal in shadows, vignette 20 %; footage sits in a rounded 12 px frame with a 1 px `#3BE3FF33` border when it is not full-screen |
| Existing overlays | the showcase label (top right) is in the footage; keep it (it is real telemetry) but crop or cover it where it clashes, and add our own HUD tag instead |
| 3D renders | dark studio: black backdrop with a floor reflection, cyan rim light + cool key light, LED strip emissive white-blue; slow precise camera moves (ease-in-out), no bounce |
| Motion | fast and precise: 6–10 frame transitions, hard cuts on beats, glitch / RGB-split only on 2–3 accents per video (promo), never in the explainer |
| Sound design | soft servo whirrs, UI ticks for counters, low sub-boom on hard cuts; music cold electronic (synth arps, dark pads), no happy ukulele |

The memes in `assets/memes/` are off-style and stay out.

## Folder layout

```
docs/videos/
├── README.md               this file: tools, pipeline, asset index
├── promo_script.md         45 s vertical promo, beat-by-beat
├── explainer_script.md     ~6:45 explainer, narration + shots + diagrams
├── stills/                 frames pulled from the run videos (small, in git)
└── build/                  everything generated: clips, renders, audio, projects, exports (git-ignored)
    ├── clips/              cut and retimed source clips (ffmpeg)
    ├── renders/            3D renders and PNG sequences (SolidCraft / Blender)
    ├── motion/             Remotion project and its renders (titles, counters, diagrams)
    ├── audio/              music, SFX, TTS narration, captions (.srt)
    ├── project/            promo.kdenlive, explainer.kdenlive
    └── export/             final MP4s
```

`build/` can hold several GB, so it stays out of git (see `docs/videos/.gitignore`). Everything in it can be
regenerated from the scripts, the repo and the Hub.

## 0. Tools, MCP servers and requirements

All tools are free. Licence notes are for a student project that is not sold.

| Job | Tool | Why this one | Licence | Status on this machine |
|---|---|---|---|---|
| Cut, retime, crop, encode clips | **ffmpeg** | scriptable, exact, already used by the repo | LGPL/GPL | installed (`/usr/bin/ffmpeg`) |
| Montage, timeline, final render | **Kdenlive 26.12** + its renderer **melt** | the editor you suggested; free, and its project file is plain MLT XML | GPL | installed (flatpak `org.kde.kdenlive`) |
| Drive Kdenlive from Claude | **generate the `.kdenlive` (MLT XML) file from the script tables**, render headless with `melt` | deterministic, needs no patched Kdenlive, you can still open the project in the GUI and fix by hand | – | nothing to install |
| 3D: fix, colour, render, animate the box | **SolidCraft MCP** | already connected; imports `3d_models/Main_Assembly.step`, ray-traced stills, **exploded-view animation to PNG frames**, motion studies (door opening), GLB/OBJ export | – | connected (`solidcraft`) |
| 3D: optional higher-quality animation | **Blender 4.x** + **blender-mcp** | camera moves, motion blur, EEVEE/Cycles; gets the model as GLB from SolidCraft | GPL / MIT | not installed (only if the SolidCraft renders are not enough) |
| Animated titles, counters, diagrams, charts | **Remotion** (React to MP4) | number counters, the pipeline diagram building step by step, bar charts, all as code, frame-exact with the beat grid | free for individuals and teams of ≤3 | node is installed; `npx create-video` when needed |
| Voice-over | **Kokoro-82M** (`pip install kokoro soundfile`) | best free English TTS that runs locally; on the GTX 1070 or CPU; fast to regenerate when the script changes | Apache-2.0 | to install (separate venv in `build/.venv`; also `sudo apt install espeak-ng`) |
| Subtitles / word timing | **faster-whisper** (`small.en`) | word timestamps of the TTS audio, which give the subtitle file and exact cut points | MIT | to install |
| Music (default) | **stock CC0 / royalty-free track** | known licence, a real producer's mix | per track, see [Music](#music) | to download |
| Music / SFX (only when justified) | **Stable Audio Open 1.0** (local, `stable-audio-tools`) | generates up to 47 s, so a whole 45 s promo bed or an exact riser/sting; runs on 8 GB | Stability AI Community Licence (free under $1 M revenue; gated on Hugging Face) | to install if needed |
| Loudness, ducking | ffmpeg `loudnorm`, `sidechaincompress` | −14 LUFS for social, music ducked under the voice | – | installed |
| Frame QC | ffmpeg contact sheets + Claude reading images | check that every clip shows what the script says before it goes on the timeline | – | installed |

### About a Kdenlive MCP server

Several exist (checked 2026-12-15), none clearly maintained:
[kdenlive-mcp on PyPI](https://pypi.org/project/kdenlive-mcp/) (needs a Kdenlive websocket fork),
[D-Ogi/mcp-kdenlive](https://glama.ai/mcp/servers/D-Ogi/mcp-kdenlive) (needs Kdenlive patched with a D-Bus scripting API),
[Va1bhav512/kdenlive-mcp-server](https://glama.ai/mcp/servers/Va1bhav512/kdenlive-mcp-server) (wraps a CLI) and a few
others ([list](https://glama.ai/mcp/servers/integrations/kdenlive)). The ones that drive the live app need a patched
build, and the ones that edit project files do what a short Python script can do itself. **Proposal:** a small
`build_project.py` turns each script's timeline table into a `.kdenlive` file. Kdenlive opens it for hand edits and
`melt` renders it headless. If you would rather have an MCP, the file-editing kind fits best, and the scripts do not
change.

### About 3D: SolidCraft first, Blender optional

`3d_models/Main_Assembly.step` (70 parts: SO-101 arm, 2020 profile frame, panels, LED lamp, Logitech C270
cameras, drop-door mechanism, bins, a water bottle) loads into SolidCraft. Planned work before rendering:

1. Colour it like the real box (`stills/` and `assets/setup_v3_workspace_labeled.png`): white panels, teal arm
   (#1FA3B5-ish, PLA), black servos, dark bins, aluminium profile, warm-white LED strip emissive.
2. Check it against the photo: bin positions (metal left, plastic right seen from the top camera), the trap doors,
   the cameras. Fix or hide parts that differ (e.g. a mock-up part, the front wall for the cut-away shot).
3. Shots: **R1** turntable hero, **R2** exploded view coming together, **R3** cut-away with highlighted parts for
   call-outs, **R4** trap doors opening (motion study on the door hinge), **R5** top-camera view that cross-fades into
   real footage. Details in each script.
4. If the SolidCraft stills or frame sequences look too flat or too slow (ray-traced frames on a GTX 1070), export
   GLB and animate in Blender instead.

**Start the SolidCraft app before this work**, so you can watch and correct the model live (otherwise it runs
headless and you see only the renders).

## Music

Rules for both videos:

- Only tracks whose licence allows use in social video, with the licence page saved (screenshot or URL) in
  `build/audio/LICENCES.md`.
- Prefer **CC0** (no credit needed) or **CC BY** (credit in the caption / end card). Avoid tracks that are also
  sold on stock sites with Content ID (they get false claims on Instagram and TikTok).
- Promo: 120–130 BPM, cold electronic (dark synthwave / tech-house / cinematic electronic with arpeggios), a
  clear **drop around 28 s**, clean ending (or a cut on a downbeat). Explainer: dark ambient / minimal electronic
  pad without vocals, −22 to −26 dB under the voice.
- Sources to audition, in this order: [Free Music Archive](https://freemusicarchive.org/) filtered to CC0 / CC BY,
  [incompetech (Kevin MacLeod)](https://incompetech.com/music/royalty-free/) (CC BY 4.0, credit "Kevin MacLeod
  (incompetech.com), CC BY 4.0"), [Pixabay Music](https://pixabay.com/music/) (Pixabay licence, no credit; check
  that the track has no Content ID note).
- **Generating locally (Stable Audio Open) only when one of these holds**, and the reason goes into
  `LICENCES.md`: (a) no audited stock track fits the 24-bar structure without an audible edit; (b) we need a
  short custom element a stock track lacks: a 2-bar riser into the drop, a "servo whoosh" or a 1-bar logo sting;
  (c) a platform claims the stock track. A generated element is mixed under the stock track, never as the only
  music, unless (c).
- Fallback when posting: TikTok and Instagram also let you replace the sound in the app with their licensed
  library. Keep a **music-less export** of the promo (`promo_nomusic.mp4`) for that.

Chosen tracks and their BPM go into each script's *Music* section once auditioned. The beat grid in the promo
script assumes 128 BPM and is rescaled to the real BPM (bar = 240 / BPM seconds).

## Production pipeline (what Claude will run)

1. **Set up**: `build/.venv` with `kokoro soundfile faster-whisper librosa`; `apt install espeak-ng`; Remotion
   project in `build/motion/`. (Blender and Stable Audio Open only if needed.)
2. **Clips**: one ffmpeg command per clip ID in the scripts' *Clip list*, cut from
   `recordings/<run>/showcase.mp4` (960×720, top camera + wrist inset + status label). Each clip gets a 4×3
   contact sheet, and Claude checks that it shows the described moment. Timestamps in the scripts come from
   `run_reports/analysis_2026-12-15_act_runs/analysis.md` and are to within ±2 s.
3. **3D**: SolidCraft fixes → R1–R5 renders to `build/renders/`.
4. **Motion graphics**: Remotion compositions (titles, counters, diagrams D1…) rendered as ProRes 4444 / PNG
   sequences with alpha, so they overlay footage.
5. **Voice** (explainer): one WAV per section from the narration text; faster-whisper gives word timings →
   `explainer.srt`; the section lengths then fix the timeline (pictures follow the voice, not the other way round).
6. **Music**: audition → pick → `librosa.beat` for BPM and the downbeat → rescale the promo beat grid.
7. **Assemble**: `build_project.py` writes `promo.kdenlive` / `explainer.kdenlive` from the timeline tables;
   you open it in Kdenlive to review; `melt` renders.
8. **Mix and export**: ducking under the voice; loudness −14 LUFS integrated, −1 dBTP; H.264 High, 30 fps,
   promo ~12 Mbit/s, explainer ~10 Mbit/s; AAC 320 kbit/s. Also `promo_nomusic.mp4`.
9. **Fact check**: every number on screen matches the *Facts used* list of its script (which cites the source file).

## Asset index (what already exists)

| Asset | Path | Used for |
|---|---|---|
| Run videos with overlay (34 runs, Oct 22 – Dec 15) | `recordings/*/showcase.mp4` | almost all footage |
| Raw top / wrist video of the Dec 15 runs | `recordings/box_20261215_*/front.mp4`, `wrist.mp4` | clean shots without the status label |
| October open-table rollouts (LeRobot format) | `recordings/rollout_*/videos/…/file-000.mp4` | the "attempt 1" chapter |
| Per-cycle review of the Dec 15 runs, with frame sheets | `run_reports/analysis_2026-12-15_act_runs/` (`analysis.md`, `img/`) | timestamps, numbers, failure stills |
| Final slides / A2 poster and their figures | `docs/slides/final/`, `docs/poster/figures/` | numbers, YOLO overlays, failure stills, QR |
| Midterm slides and figures | `docs/slides/midterm/` | October numbers, open-table photos |
| Photos, CAD render, pipeline diagram, start positions, memes | `assets/` | diagrams, B-roll |
| 3D model | `3d_models/Main_Assembly.step` (`.f3z` = Fusion source) | renders R1–R5 |
| Item crops, YOLO frames, start frames | `data/pick_v2/items/`, `data/pick/items/` | data montage |
| Datasets / models on the Hub | `huggingface.co/cleany-ai` (8 datasets, 14 models) | screen-capture of the Hub page, counts |
| Stills picked for these scripts | `docs/videos/stills/` | storyboard images in the scripts |

Eras, so footage is never mixed up:

| Era | Dates | Look | Runs |
|---|---|---|---|
| Open table, setup v2 | Oct 20–22 | wooden table, two cardboard boxes, label "Plastic ACT" / "Metal ACT" | `rollout_*`, `pipeline_20261022_*` |
| Box, pick model v1 | Nov 30 – Dec 1 | white box, dark bins, labels "metal GRASP" etc. | `box_20261130_*`, `box_20261201_*` |
| Box, pick model v2 | Dec 4–5 | same box | `box_20261204_*`, `box_20261205_*` |
| Diffusion Policy test | Dec 13 | same box | `box_20261213_151246` (ACT v2: `box_20261213_150912`) |
| Final models, live analysis | Dec 15 | same box | `box_20261215_144646` (run 1), `_151506` (2), `_152427` (4), `_153335` (5) |

## No new recordings needed

Both scripts are built only from what exists. One optional extra would help the promo a lot: a **10–15 s phone
clip of the box from the outside** (someone drops an item on the tray, the arm moves; the inside cameras cannot
show the whole machine). The 3D renders stand in for it if it is not recorded.
