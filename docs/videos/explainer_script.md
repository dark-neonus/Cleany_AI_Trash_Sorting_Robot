# Explainer video: "Cleany: how we taught a robot arm to sort trash"

A calm, clear walk through the project: the problem, the box, the first attempt and why we changed course, the
data, the models, live results on the arm, and where it still fails. High level, not a lecture. Same dark, cold
style as the promo, but slower: no glitches, longer holds, diagrams that build step by step
([README → Visual style](README.md#visual-style-dark-cold-robotics-startup)).

## 0. Tools and requirements

| Need | Tool (details in [README](README.md#0-tools-mcp-servers-and-requirements)) |
|---|---|
| Voice-over | **Kokoro-82M**, voice **`am_fenrir`** (chosen 2026-12-15), speed 0.95; one WAV per section from `tools/narration.txt` |
| Subtitles, cut timing | faster-whisper `small.en` on the TTS output → `explainer.srt` (burned in, 2 lines max, Inter 40 px, bottom) |
| Clips | ffmpeg from `recordings/*/showcase.mp4` (16:9 canvas, 4:3 footage in a framed panel) |
| 3D shots R1, R2, R3, R4 | SolidCraft MCP, 1920×1080 |
| Diagrams D1–D9, chapter cards, charts | Remotion (numbers from the *Facts used* table, not typed by hand) |
| Montage, render | generated `explainer.kdenlive` → Kdenlive → `melt` |
| Music | one calm dark-ambient CC0 / CC BY underscore, ducked under the voice |

Requirements: no new recordings. The voice can be regenerated at any time, so the narration below can be edited
freely until the final render.

## 1. Length and format

- **~6:45 target** (narration ≈ 1,000 words ≈ 6:15 at Kokoro speed 0.95 ≈ 160 wpm, plus pauses, title and outro).
  Allowed range 6:00–7:30; if it runs long, cut chapter 7 first (Diffusion vs ACT) to one sentence.
- 1920×1080, 30 fps, H.264, −14 LUFS integrated (voice peaks ≈ −3 dBFS, music −24 dB under voice, −16 dB in gaps).
- Chapters (YouTube chapter list in the description; the on-screen chapter bar at the top fills as the video plays):
  `0:00 Intro · 0:25 The problem · 0:50 The box · 1:35 Attempt 1 · 2:30 The pivot · 3:15 Data · 3:55 Seeing ·
  4:45 Grasping · 5:15 On the arm · 6:05 Lessons` (to be re-timed from the real TTS lengths).

## 2. Music

| | |
|---|---|
| Mood | dark ambient / minimal electronic: slow pads, soft pulse, no vocals, no drums louder than the voice; a slightly brighter lift for "On the arm" |
| Candidates to audition | FMA CC0 "ambient electronic"; incompetech calm electronic / ambient tracks (CC BY 4.0); Pixabay "ambient technology" |
| Structure | one bed track of ≥ 7 min, or 2 tracks crossfaded at the pivot (2:30) and at "On the arm" (5:15) |
| Chosen | *to fill after audition*: title, artist, licence, URL |
| Generated (only if justified) | none planned; Stable Audio Open only if the bed needs a seamless loop extension (≤ 47 s pieces) |
| SFX | very little: soft UI tick when a diagram node appears (−26 dB), servo whirr under arm clips (−22 dB), door clack in the box chapter |
| Credit | end card + video description |

## 3. Canvas and recurring elements

- Background: dark gradient + grid (README). Footage sits in a **framed panel** (rounded, 1 px cyan border):
  full-height 4:3 panel 1440×1080 centred, or 1120×840 on one side with text or a diagram on the other.
- **Chapter bar**: a thin progress line at the top with 10 chapter ticks; the current chapter name in mono, top-left.
- **Lower-third tag** for footage: mono, e.g. `RUN 1 · 15 DEC · UNSEEN CAN · 1×` so the viewer always knows date and speed.
- Speeds are always labelled (`1×`, `4×`); in this video most footage is 1×–2×.

## 4. Clip list

Times are in the `showcase.mp4` timeline (= "video t" in [analysis.md](../../run_reports/analysis_2026-12-15_act_runs/analysis.md)), ±2 s; checked on a contact sheet before use.

| Clip | Run folder (`recordings/…`) | In → out (s) | Content | Speed |
|---|---|---|---|---|
| E1 | `box_20261215_144646` (run 1) | 50 → 72 | c1: unseen HELL can, full cycle into the metal bin | 1× |
| E2 | `pipeline_20261022_141947` (Oct) | 126 → 160 | open table: can dropped, metal ACT picks it | 2× |
| E3 | `pipeline_20261022_141947` | 215 → 245 | open table: plastic bottle picked and carried | 2× |
| E4 | `rollout_plastic_setupv2_act_plastic_20261020_1926_20261020_201337` | `videos/observation.images.front/chunk-000/file-000.mp4`, 0 → 30 | one whole-task ACT rollout, raw front camera | 2× |
| E5 | `box_20261215_144646` | 20 → 32 | d0: bottle with low confidence (plastic 0.53) → doors | 1× |
| E6 | `box_20261215_144646` | 122 → 137 | yellow ball and hair tie → doors | 1.5× |
| E7 | `box_20261130_194438` (Nov 30, pick v1) | 70 → 135 | first box runs with the v1 pick model | 4× |
| E8 | `box_20261213_151246` (Dec 13, Diffusion) | 20 → 50 | Diffusion Policy grasping a bottle: jerky | 1× |
| E9 | `box_20261215_144646` | 32 → 40 | ACT-DINO grasping a bottle (side-by-side with E8) | 1× |
| E10 | `box_20261215_152427` (run 4) | 24 → 50 | two detergent jugs picked into the plastic bin | 2× |
| E11 | `box_20261215_153335` (run 5) | 364 → 450 | three caps, 7 tries, 0 picks | 8× |
| E12 | `box_20261215_153335` | 586 → 622 | a sock on a can: both carried into the metal bin | 2× |
| E13 | `box_20261215_153335` | 840 → 900 | pile of four cans, 1 picked | 4× |
| E14 | `box_20261215_153335` | 299 → 330 | plastic bottle in a printed sleeve → `metal 0.75` | 2× |
| E15 | `box_20261215_153335` | 1024 → 1140 | Karpatska bottle, white cream bottle, white + gold bottles: 4 clean picks | 4× |
| E16 | `box_20261215_151506` (run 2) | 373 → 420 | crumpled bottle jams the lift 3×, run stopped | 2× |

Run 2 stopped with a `MoveError` and has **no `showcase.mp4`**: E16 is cut from its `front.mp4` (+ `wrist.mp4`
as an inset), converting the run time to a frame index via `frames.jsonl` (`t` → `front`; the file plays at
30 fps a capture made at ~25 fps) and adding our own HUD tag instead of the missing status label.

## 5. Diagrams and 3D shots

| ID | What | Built from |
|---|---|---|
| R1 | turntable hero of the box | SolidCraft, dark studio |
| R2 | exploded view coming together | SolidCraft exploded view |
| R3 | cut-away: front wall hidden, each part lights up in cyan as it is named (arm, top camera, wrist camera, LED, metal bin, plastic bin, trap doors, mixed bin) | SolidCraft, one render per highlighted part, cross-faded |
| R4 | trap doors opening, from below | SolidCraft motion study |
| D1 | **project timeline** Sep → Dec: proposal · open table · midterm · box · dataset v1 · dataset v2 · Diffusion vs ACT · live runs (recurs small in the chapter cards) | git history, README |
| D2 | **one big policy vs split**: left, cameras → one ACT box → arm (whole task); right, models only for "what is it" + "grasp", scripted moves for the rest | final slides slide 3 |
| D3 | **demo time bar**: one demo as a horizontal bar, the grasp segment (17 %, 3.1 s) highlighted, the rest greyed "scripted" | final slides slide 3 |
| D4 | **pipeline**, built node by node: tray changed → item still 0.5 s → YOLO26n → DINOv3 probe → metal / plastic → hover → ACT grasp → grasp check → carry → bin; side branch other / not sure / 3 failed grasps → trap doors → mixed bin. Material colours on the branches | `assets/box_pipeline_workflow.svg`, final slides slide 3 |
| D5 | **data counters** + 68 start positions drawn as dots on the tray, filling in | `data/README.md`, `assets/start_positions.png` |
| D6 | **detector bars**: YOLO26n vs RT-DETR-L, mAP50 and speed | final slides slide 5 |
| D7 | **classifier on never-seen items**: horizontal bars, accuracy and wrong-bin for the 4 models | final slides slide 6 |
| D8 | **live-run funnel**: 64 cycles → 62 right class → 27 grasped → 26 right bin | analysis §0.1 |
| D9 | **grasp by scene type**: single 18/19 · two apart 6/9 · pile 3/14 · caps 0/16 | final slides slide 7 |

Still images used directly:

| | | | |
|---|---|---|---|
| ![](../../assets/setup_v3_workspace_labeled.png) labelled box | ![](../slides/midterm/figures/setup_clean.jpg) Oct open table | ![](../slides/midterm/figures/yolo_test_ours.jpg) Oct YOLO test | ![](../../assets/setup_v3_metal_cans_split.jpg) train / held-out cans |
| ![](../poster/figures/front_0.jpg) YOLO + material | ![](../poster/figures/crops_metal_grid.jpg) item crops | ![](../poster/figures/fail_sleeve.jpg) printed sleeve | ![](../poster/figures/fail_pile.jpg) pile |
| ![](stills/nov_box_first_grasp.jpg) Nov: pick v1 | ![](stills/dec13_diffusion_grasp.jpg) Dec 13: Diffusion | ![](stills/run5_caps.jpg) caps | ![](stills/run5_sock_on_can.jpg) sock on can |

## 6. Script

Narration is what Kokoro reads (one section = one WAV). Times are estimates until the TTS is generated.
`[pause]` = 0.6 s of silence inserted between WAVs.

### Chapter 0 · Intro (0:00 – 0:25)

| Time | Picture | Text on screen | Narration |
|---|---|---|---|
| 0:00 – 0:04 | black; the music pad fades in; **E1** fades up in a framed panel at 1×, no voice for 3 s, the arm hovers | lower third `RUN 1 · 15 DEC · NEVER-SEEN CAN · 1×` | – |
| 0:04 – 0:18 | E1 continues: grasp, carry, release into the metal bin; HUD tag `[ METAL · 0.98 ]` | | "This is Cleany. You put a piece of trash into the box, and a robot arm decides what it is and where it goes: metal, plastic, or, if it isn't sure, the mixed bin." |
| 0:18 – 0:25 | **R1** turntable; title builds | `CLEANY` · `How we taught a robot arm to sort trash` · `Y. Bugir · N. Pasichnyk · UCU AI 2026` | "In this video: how we built it, what didn't work, and how well it does today." |

### Chapter 1 · The problem (0:25 – 0:50)

| Time | Picture | Text on screen | Narration |
|---|---|---|---|
| 0:25 – 0:38 | chapter card `01 · THE PROBLEM`; then a simple icon animation: a can falls into a mixed bin and fades out | `recyclables in a mixed bin = lost` | "Recyclables thrown into a mixed bin are lost. Sorting plants use infrared sensors and air jets, but they're built for a plant, not for an office, a dorm, or a kitchen." |
| 0:38 – 0:50 | two bins side by side: a sock drops into the plastic bin → the whole bin turns red; a can drops into the mixed bin → only the can greys out | `wrong item → whole bin spoiled` · `missed item → one item lost` | "So we built a small sorter, around one rule: a wrong item can spoil a whole recycling bin, but a can in the mixed bin only loses one item. So the robot is always allowed to say: I'm not sure." |

### Chapter 2 · The box (0:50 – 1:35)

| Time | Picture | Text on screen | Narration |
|---|---|---|---|
| 0:50 – 0:58 | chapter card `02 · THE BOX`; **R2** exploded view coming together | | "Everything happens inside a closed box that we designed and built." |
| 0:58 – 1:18 | **R3** cut-away; each part lights up as it is named | mono labels as each part lights: `SO-101 ARM` `TOP CAMERA` `WRIST CAMERA` `LED LIGHT` `METAL BIN` `PLASTIC BIN` | "Inside is an SO-101 arm, an open-source arm made of 3D-printed parts and small servos. A camera on the roof looks down at the tray, a second one rides on the gripper, and an LED strip keeps the light the same every time. On the sides are the metal and the plastic bins." |
| 1:18 – 1:28 | **R4** doors open in 3D → cut to **E6** (real doors drop the yellow ball, 1.5×) | `ESP32 TRAP DOORS → MIXED BIN` (amber) | "The tray itself is a pair of trap doors, driven by a small ESP32 board. Anything that isn't metal or plastic, or that the robot is unsure about, simply falls through into the mixed bin." |
| 1:28 – 1:35 | labelled photo `assets/setup_v3_workspace_labeled.png`, slow push-in | `the real thing` | "This is the real box, seen from the front." |

### Chapter 3 · Attempt 1: one big model (1:35 – 2:30)

| Time | Picture | Text on screen | Narration |
|---|---|---|---|
| 1:35 – 1:47 | chapter card `03 · ATTEMPT 1` with D1 (timeline at October); photo `setup_clean.jpg` | `OCT · OPEN TABLE` | "We didn't start with a box. In October, the arm stood on a table between two cardboard boxes." |
| 1:47 – 2:05 | **D2 left half** only (cameras → one ACT box → arm); then **E4** raw rollout, 2× | `ACT = Action Chunking with Transformers` · `140 demos: 60 plastic, 80 metal` | "The plan from our proposal was one end-to-end model, ACT, that looks at the cameras and moves the arm through the whole task. We recorded 140 demonstrations by guiding the arm ourselves, and trained one model for plastic and one for metal." |
| 2:05 – 2:18 | **E2** and **E3**, 2×, side by side; result tags | `plastic 9 / 10` · `metal 8 / 10` · `~18 h training each` | "It worked, mostly: nine out of ten plastic and eight out of ten metal attempts succeeded. But each model needed about eighteen hours of training on a laptop GPU, and when it failed, we couldn't tell why. Did it see wrong, grab wrong, or carry wrong?" |
| 2:18 – 2:30 | `yolo_test_ours.jpg`; a big number | `detector trained on internet photos: mAP 0.002` → `on our own frames: 0.870` | "Even our first item detector, trained on internet photos, scored practically zero on our table. The lesson: models only work in the scene they were trained in." |

### Chapter 4 · The pivot: split the task (2:30 – 3:15)

| Time | Picture | Text on screen | Narration |
|---|---|---|---|
| 2:30 – 2:42 | chapter card `04 · THE PIVOT`; D1 at November; **R1** short | `closed box · own light · fixed cameras` | "So we changed two things. First, the scene: the closed box, with its own light and fixed cameras, so the models always see the same world." |
| 2:42 – 2:58 | **D3** demo time bar: the grasp segment lights up | `grasp = 17 % of a demo (3.1 s)` | "Second, the job. In a demonstration, the actual grasp is only seventeen percent of the time, about three seconds. Moving over the tray, carrying to a bin, letting go and coming home are the same every time, so we scripted them, as smooth moves between poses we captured by hand." |
| 2:58 – 3:15 | **D2 right half** → **D4** pipeline builds node by node | `MODELS: what is it? how to grab it?` · `MATH: everything else` | "What's left for AI is two questions: what is this item, and how do I pick it up? Here is the whole loop. The tray changes, the item stops moving, a detector finds it, a classifier decides the material. Metal or plastic goes to the arm; anything else, or three failed grasps, goes through the trap doors." |

### Chapter 5 · Data (3:15 – 3:55)

| Time | Picture | Text on screen | Narration |
|---|---|---|---|
| 3:15 – 3:30 | chapter card `05 · DATA`; **E7** (Nov 30, v1 model) 4× in a panel; D1 at Nov/Dec | `dataset v1 · Nov · 83 demos, 20 items` → `dataset v2 · Dec · 376 demos` | "Every piece of data was recorded by us, inside the box. A first dataset in November taught us what to fix. The second one, in December, has 376 pick demonstrations, about 65 thousand frames." |
| 3:30 – 3:43 | **D5**: start-position dots fill the tray | `68 fixed start positions` · `standing · lying · caps · freestyle` | "To stop the model memorising a single path, every demo starts from one of 68 fixed positions on the tray: standing, lying, bottle caps, plus freestyle." |
| 3:43 – 3:55 | `setup_v3_metal_cans_split.jpg`: green = train, red = held out; then `huggingface.co/cleany-ai` mock card | `8 held-out items · 318 pictures · never trained on` · `all on Hugging Face` | "And some items were kept out completely: eight objects, 318 pictures, that no model ever trained on. That's how we test on things the robot has truly never seen. All the data is on Hugging Face." |

### Chapter 6 · Seeing: what is it? (3:55 – 4:45)

| Time | Picture | Text on screen | Narration |
|---|---|---|---|
| 3:55 – 4:15 | chapter card `06 · SEEING`; `front_0.jpg` boxes redraw; then **D6** bars | `YOLO26n · 2.5 M params · 4.1 ms · mAP50 0.982` vs `RT-DETR-L · 32.8 M · 44.2 ms · 0.974` · `29 bad boxes fixed` | "Step one: find the item. We use a tiny YOLO detector with a single class, 'item'. It's slightly more accurate than RT-DETR, a model thirteen times bigger, and eleven times faster: four milliseconds. The win came from the data, not the model: we checked every label and fixed 29 bad boxes." |
| 4:15 – 4:35 | `crops_metal_grid.jpg` → animation: crop → frozen DINOv3 (grey block, lock icon) → small linear layer (cyan) → metal / plastic / other; then **D7** | `frozen DINOv3 + linear probe` · `never-seen items: 83.3 % right · ≤ 0.6 % wrong bin` · `fine-tuned ViT-B: 71 % (81 % with 2.2 k internet photos)` | "Step two: what material is it? Instead of retraining a big network, we keep DINOv3, a large pretrained vision model, frozen, and train only one small layer on top. On the never-seen items it's right 83 percent of the time, and sends something to the wrong bin at most 0.6 percent of the time. A fully fine-tuned model did worse, even with two thousand extra internet photos." |
| 4:35 – 4:45 | **E5**: the 1886 bottle at `plastic 0.53` → doors | `below 0.60 → mixed bin` (amber) | "And when it's unsure, below sixty percent, the item goes to the mixed bin. Adding a new item takes under two seconds of refitting." |

### Chapter 7 · Grasping (4:45 – 5:15)

| Time | Picture | Text on screen | Narration |
|---|---|---|---|
| 4:45 – 5:00 | chapter card `07 · GRASPING`; **E1** grasp moment 1× with the wrist camera large | `ACT + DINOv3 features + item position` · `only the ~3 s grasp` | "Step three: the grasp. The pick model is ACT again, but now it only learns those three seconds, and it's told what the item looks like and where it is on the tray." |
| 5:00 – 5:15 | split screen: **E8** Diffusion (Dec 13) vs **E9** ACT-DINO (Dec 15), both 1× | `Diffusion Policy: jerky, fewer grasps` · `ACT-DINO: kept` | "We also trained a Diffusion Policy for comparison. On the real arm it moved in jerks and grasped less often, so ACT stayed." |

### Chapter 8 · On the arm (5:15 – 6:05)

| Time | Picture | Text on screen | Narration |
|---|---|---|---|
| 5:15 – 5:30 | chapter card `08 · ON THE ARM`; **E15** 4× (four clean picks) | `15 DEC · 5 live runs · 37.5 min · 57 items · 64 grasps` | "On the 15th of December we ran the whole system live: five runs, 37 minutes, 57 items, 64 grasp attempts, and we reviewed every one of them on video." |
| 5:30 – 5:42 | **D8** funnel builds; **E10** behind it, dimmed | `82 % right material` · `56 / 57 right or safe` · `41 % full cycles` · `61 % in the right bin` | "The material was right 82 percent of the time, and right or safe in 56 cases out of 57: when unsure, the item went to the mixed bin. Overall, 41 percent of grasp attempts were full successes, and 61 percent of items ended in the right bin." |
| 5:42 – 6:05 | **D9** bars; each bar plays its clip in a small panel: single (E10), pile (E13), caps (E11), sock on can (E12), sleeve (E14), jam (E16) | `single item 18/19` · `pile 3/14` · `caps 0/16` · `sock on can → metal bin (only wrong bin)` · `printed sleeve → "metal 0.75"` | "With a single bottle, can or jug, the arm picked it 18 times out of 19, mostly items it had never seen. It breaks on scenes our demos never showed: bottle caps, zero out of sixteen; piles, three out of fourteen; and a sock lying on a can, which rode along into the metal bin. It wasn't about unfamiliar positions: every target was within a cap's width of a training start." |

### Chapter 9 · Lessons and next (6:05 – 6:45)

| Time | Picture | Text on screen | Narration |
|---|---|---|---|
| 6:05 – 6:25 | chapter card `09 · LESSONS`; four lines appear one by one over a slow **R1** | `1 · split the task` · `2 · frozen features + a tiny head` · `3 · clean data > bigger model` · `4 · a safe way to say "not sure"` | "What we learned: let models do only what is hard to script. Frozen features with a tiny head can beat fine-tuning. Clean data beats a bigger model. And give the robot a safe way to say: not sure." |
| 6:25 – 6:37 | three "next" items with icons | `caps & piles → straight to the doors` · `record caps, piles, item-on-item demos` · `laptop → Jetson` | "Next, we'd send caps and piles straight to the doors, record demonstrations of exactly those scenes, and move from a laptop to a small Jetson board." |
| 6:37 – 6:45 | end card: R1 freeze, logo, QR (`docs/poster/figures/qr_repo.svg`), links, music credit | `github.com/dark-neonus/Cleany_AI_Trash_Sorting_Robot` · `huggingface.co/cleany-ai` · `Y. Bugir · N. Pasichnyk` | "Code, data and models are open. Thanks for watching." |

Narration word count ≈ 1,000. If the TTS runs past 7:30, shorten chapter 8's last sentence and chapter 6's third sentence first.

## 7. Facts used (every number)

| Fact | Value | Source |
|---|---|---|
| Oct demos | 140 (60 plastic, 80 metal) | `data/archive/setupv2/*/meta/info.json`; midterm slides |
| Oct results | plastic 9/10, metal 8/10, ~18 h training each (RTX 2050) | `docs/slides/midterm/midterm.tex` |
| Oct detector | Kaggle-only mAP50-95 0.002; own frames 0.870 | midterm slides |
| Grasp share of a demo | 17 %, 3.1 s | final slides slide 2 |
| Datasets | v1 83 demos / 20 items; v2 376 demos, 64,650 frames, 12 training items, 68 start positions; 318 test pictures of 8 held-out items | `data/README.md`, final slides slide 4 |
| Detector | YOLO26n 0.982 mAP50, 4.1 ms, 2.5 M; RT-DETR-L 0.974, 44.2 ms, 32.8 M; 29 boxes fixed | final slides slide 5 |
| Classifier, held out | linear probe 83.3 %, wrong bin 0.0–0.6 %; fine-tuned ViT-B 71 % / 81 % with 2.2 k Kaggle; confidence floor 0.60; refit < 2 s | final slides slides 6, 8 |
| Live runs | 5 runs, 37.5 min, 57 items/scenes, 64 cycles; 82 % class right; 56/57 right or safe; 41 % full cycles (26/64); 61 % right bin (35/57) | analysis §0.1, final slides slide 7 |
| Grasp by scene | single 18/19 (unseen 15/17), two apart 6/9, pile 3/14, caps 0/16; sock → metal bin; sleeve → metal 0.75; targets ≤ 33 px from a training start | final slides slides 7–8, analysis §0.5 |
| Diffusion vs ACT-DINO | Diffusion jerky, grasped worse (13 Dec) | final slides slides 2, 7 |

## 8. Description (YouTube / defence upload)

> Cleany is a robot arm in a box that sorts trash into metal, plastic, or a mixed bin when it isn't sure.
> Final project of the UCU Artificial Intelligence course, 2026, by Yelyzaveta Bugir and Nazar Pasichnyk.
> Built with LeRobot, an SO-101 arm, YOLO26n, DINOv3 and ACT.
> Code: github.com/dark-neonus/Cleany_AI_Trash_Sorting_Robot · Data and models: huggingface.co/cleany-ai
> Chapters: (from section 1) · Music: (credit) · Voice: Kokoro-82M (Apache-2.0)
