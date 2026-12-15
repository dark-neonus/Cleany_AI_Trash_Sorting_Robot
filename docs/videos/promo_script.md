# Promo video: "This box sorts trash"

Short, loud, vertical. Shows the machine, the data and the numbers, and is honest for one beat about what
still fails (that beat makes it feel real). Style: dark, cold robotics startup ([README → Visual style](README.md#visual-style-dark-cold-robotics-startup)).

## 0. Tools and requirements

| Need | Tool (details in [README](README.md#0-tools-mcp-servers-and-requirements)) |
|---|---|
| Clip cutting, speed ramps, crops | ffmpeg (`setpts`, `minterpolate` for the 1 slow-motion moment, `crop`, `scale`) |
| 3D shots R1, R2, R4 | SolidCraft MCP (STEP → colour → exploded view + turntable as PNG sequences, 1080×1920); Blender optional |
| Titles, counters, HUD, diagrams | Remotion, rendered with alpha |
| HUD telemetry (joint angles, gripper load) | `recordings/<run>/frames.jsonl` → JSON fed to Remotion |
| Montage, render | generated `promo.kdenlive` → Kdenlive (review) → `melt` |
| Music | one stock CC0 / CC BY track; Stable Audio Open only for a riser/sting if justified |
| SFX | servo whirr, UI ticks, sub boom: Freesound CC0 / Pixabay SFX (or generated, see README) |
| Beat detection | `librosa.beat.beat_track` on the chosen track |

Requirements: no new recordings. Optional: a 10–15 s outside phone shot of the box (would replace R2 in bars 3–4).

## 1. Length and format

- **45.0 s**, 24 bars at 128 BPM (1 bar = 1.875 s, 1 beat = 0.469 s). If the chosen track has another tempo, every
  time below is scaled by `128 / BPM` (bars stay the same).
- 1080×1920, 30 fps, H.264, −14 LUFS. Also `promo_nomusic.mp4` (for adding a sound in the app).
- **Safe zone** for TikTok / Reels UI: no text above y = 220 px, below y = 1500 px, or right of x = 940 px.

## 2. Music

| | |
|---|---|
| Mood | cold, driving electronic: dark synth arpeggio intro, build, a **drop at bar 16 (28.1 s)**, a filtered breakdown at bars 20–21, short final hit |
| Tempo | 120–130 BPM |
| Candidates to audition | Free Music Archive (CC0 / CC BY) searches "dark synthwave", "cyberpunk", "tech house"; incompetech electronic tracks (CC BY 4.0); Pixabay Music "technology", "cyberpunk" (no-Content-ID tracks only) |
| Chosen | *to fill after audition*: title, artist, licence, URL, BPM, offset of the first downbeat |
| Generated (only if justified) | 2-bar riser into the drop (bars 14–15) and 1-bar logo sting (bar 24) with Stable Audio Open, *if* the stock track has none. Prompt: `cold cinematic electronic riser, 128 BPM, white noise sweep and rising synth, ends on a hard cut, 4 seconds` |
| SFX | servo whirr under each arm move (−18 dB), UI tick per counter digit (−20 dB), sub boom on bar 1, 16 and 24 downbeats, glitch zap on the bar-6 transition |
| Credit (if CC BY) | in the post caption and as small text on the end card |

## 3. Layouts

| ID | What | Build |
|---|---|---|
| **V-HERO** | top camera, vertical crop | `showcase.mp4` crop `540:720:200:0` → scale ×2 = 1080×1440, at y = 240. The wrist inset is clipped to a sliver at the bottom right: cover it with the HUD tag panel. Graded per README. Background above/below: dark gradient + grid |
| **V-SPLIT** | top camera over wrist camera | top: `front.mp4` crop `480:480:80:0` → 1080×1080 at y = 0; bottom: `wrist.mp4` crop `480:360:80:0` → 1080×810 at y = 1110; a 1 px cyan rule between them. `front.mp4`/`wrist.mp4` are 25 fps captures written at 30 fps: map a showcase time `t` to frame indices through `frames.jsonl` (`t` → `front`, `wrist`) |
| **V-HALF** | two clips one above the other | each `showcase.mp4` crop `720:640:120:40` → 1080×960 |
| **V-CARD** | full-screen motion graphics on the dark background | Remotion 1080×1920 |
| **V-3D** | 3D render | SolidCraft / Blender, 1080×1920 native |

HUD on footage (Remotion overlay, from `frames.jsonl`): top-left mono block `SYS://CLEANY  T+00:53.2`,
6 joint angles as small bars with numbers, `GRIP LOAD 408`; corner brackets around the item; the material tag
`[ METAL · 0.98 ]` in the material colour when the pipeline classifies.

## 4. Clip list (sources)

Times are in the `showcase.mp4` timeline (= "video t" in [analysis.md](../../run_reports/analysis_2026-12-15_act_runs/analysis.md)), ±2 s; each clip is checked on a contact sheet before use.

| Clip | Run folder (`recordings/…`) | In → out (s) | Content | Speed |
|---|---|---|---|---|
| P1 | `box_20261215_144646` (run 1) | 53 → 63 | c1: HELL goji-berry can, hover → jaws close → lift | 4× (2.5 s) |
| P2 | `pipeline_20261022_141947` (Oct, open table) | 126 → 142 | can dropped on the table, arm goes for it | 4× |
| P3 | `box_20261215_152427` (run 4) | 24 → 33 | c0: white detergent jug picked → plastic bin | 2.4× |
| P4 | `box_20261215_144646` (run 1) | 50 → 70 | c1 full cycle: hover, grasp, carry, release into metal bin | ramp, see bars 10–12 |
| P5 | `box_20261215_144646` (run 1) | 122 → 130 | yellow ball settles → `other 0.96` → trap doors open, it falls | 2× |
| P6a–h | rapid successes | | | 6–8× each, 0.94 s |
| P6a | `box_20261215_144646` | 32 → 43 | c0: clear bottle → plastic | |
| P6b | `box_20261215_144646` | 104 → 117 | c3: crushed Red Bull can → metal | |
| P6c | `box_20261215_144646` | 171 → 182 | c5: dry-shampoo can → metal | |
| P6d | `box_20261215_152427` | 43 → 55 | c1: second detergent jug → plastic | |
| P6e | `box_20261215_152427` | 142 → 154 | c3: 1886 bottle (held-out TEST item) → plastic | |
| P6f | `box_20261215_153335` (run 5) | 84 → 96 | c3: HELL Classic can → metal | |
| P6g | `box_20261215_153335` | 1024 → 1036 | c33: Karpatska bottle → plastic | |
| P6h | `box_20261215_153335` | 1125 → 1140 | c35–c36: white + gold bottle, two picks → plastic | 8× |
| P7 | `box_20261215_153335` | 364 → 450 | c11–c17: three caps, 7 tries, 0 picks | 40× (≈2.1 s), stepped |
| P8 | `box_20261215_153335` | 598 → 622 | c19: can lifted with the sock still on it | 12× |

Stills (for the storyboard; the real shots are the clips):

| P1 / P4 hover → grasp → carry | P5 doors | P7 caps | P8 sock |
|---|---|---|---|
| ![](stills/run1_hover_can.jpg) ![](stills/run1_grasp_can.jpg) ![](stills/run1_carry_can.jpg) | ![](stills/run1_settle_ball.jpg) ![](stills/run1_doors_drop_ball.jpg) | ![](stills/run5_caps.jpg) | ![](stills/run5_sock_on_can.jpg) |

| P2 Oct open table | P3 jug | P6h two bottles | YOLO overlay (bars 14–15) |
|---|---|---|---|
| ![](stills/oct_open_table_can.jpg) | ![](stills/run4_jug.jpg) | ![](stills/run5_two_bottles.jpg) | ![](../poster/figures/front_0.jpg) |

3D shots (SolidCraft, see [README → 3D](README.md#about-3d-solidcraft-first-blender-optional)):

| ID | Shot | Length |
|---|---|---|
| R1 | hero turntable: 3/4 view, box slowly rotates 40°, cyan rim light, LED strip glowing, reflection on black floor | 5.6 s |
| R2 | exploded view coming together (reverse of `motion.export_animation` exploded view), camera slowly orbiting; parts land on beats | 3.75 s |
| R4 | trap doors opening (motion study on the door hinge), close-up from below at an angle | 1 s, optional insert in bar 13 |

Reference for the look of the model today: ![](../../assets/final_setup_CAD_1.jpg)

## 5. Timeline

`B` = bar (1-based), times at 128 BPM. Text is in Space Grotesk unless marked mono.

| B | Time | Picture | On-screen text | Audio |
|---|---|---|---|---|
| 1 | 0:00.00 – 0:01.88 | black → a cyan scan line wipes top to bottom revealing **V-SPLIT P1** (4×): the arm drops onto the can | `THIS BOX SORTS TRASH.` (white, centre, y≈1300, appears word by word on beats) | sub boom on beat 1, synth arp starts, servo whirr |
| 2 | 0:01.88 – 0:03.75 | P1 continues; **jaws close exactly on beat 1 of bar 2**; freeze 4 frames with a cyan flash on the gripper; HUD brackets snap onto the can, tag `[ METAL · 0.98 ]` | `BY ITSELF.` | click SFX on the freeze |
| 3 | 0:03.75 – 0:05.63 | **V-3D R2**: parts of the box fly together on the dark studio floor | mono call-outs pop on beats, with thin leader lines: `SO-101 ARM` · `TOP CAMERA` | arp builds, tick per call-out |
| 4 | 0:05.63 – 0:07.50 | R2 completes; camera pushes through the roof into the box → hard white-blue flash | `WRIST CAMERA` · `ESP32 TRAP DOORS` · `LED LIGHT` | whoosh into the flash |
| 5 | 0:07.50 – 0:09.38 | **V-HALF**: top = P2 (Oct open table, 4×, slightly desaturated), bottom = P3 (Dec box, 2.4×, full grade) | top tag `OCT · AN ARM ON A TABLE`, bottom tag `DEC · A SORTING MACHINE` (mono, small) | |
| 6 | 0:09.38 – 0:11.25 | P2 glitches out (RGB split, 6 frames), P3 expands to full **V-HERO** | `3 MONTHS. 2 STUDENTS.` | glitch zap on beat 1 |
| 7 | 0:11.25 – 0:13.13 | **V-CARD DATA**: background = wall of real item crops (`data/pick_v2/items/crops/`, 8 columns, scrolling up, 25 % opacity, cold tint) | counter `0 → 376` mono, huge; label `PICK DEMOS, RECORDED BY HAND` | tick per digit |
| 8 | 0:13.13 – 0:15.00 | same wall; on beat 3 the start-position diagram draws itself in cyan lines (redrawn from `assets/start_positions.png`) | `64,650 FRAMES` (beat 1) → `68 START POSITIONS` (beat 3) | ticks |
| 9 | 0:15.00 – 0:16.88 | crops wall turns: 8 held-out items light up in amber outlines (from `data/pick_v2/test_images/`) | `318 TEST PICTURES OF NEVER-SEEN ITEMS` | riser starts low |
| 10 | 0:16.88 – 0:18.75 | **V-HERO P4**, 4×: hover over the can; HUD live (joint bars moving, `T+` clock running) | `IT SEES.` | servo whirr |
| 11 | 0:18.75 – 0:20.63 | P4 grasp at **0.5× slow motion** (optical-flow `minterpolate`) for ~1 s, then back to 4× for the lift | `IT GRABS.` | whirr pitched down during slow-mo |
| 12 | 0:20.63 – 0:22.50 | P4 carry → release into the metal bin at 4×; metal-blue glow pulse on the bin edge | `IT SORTS.` `[ METAL BIN ]` | soft impact on the release |
| 13 | 0:22.50 – 0:24.38 | **P5** 2×: the yellow ball → amber tag `[ OTHER · 0.96 ]` → doors open, ball drops (optional 1 s R4 insert of the doors opening in 3D) | `NOT SURE? TRAP DOORS.` (amber) | door clack |
| 14 | 0:24.38 – 0:26.25 | **V-CARD VISION**: poster YOLO frames (`docs/poster/figures/front_0.jpg`, `front_1.jpg`) with boxes; a scan line sweeps, boxes redraw in material colours | `YOLO26n · 4 ms` (mono) | riser |
| 15 | 0:26.25 – 0:28.13 | `front_2.jpg` → zoom into one crop → a stylised 768-number embedding vector streams past (mono digits, cyan) | `DINOv3 + LINEAR PROBE` | riser peaks, 1 beat of silence before the drop |
| 16 | 0:28.13 – 0:30.00 | **DROP.** Rapid montage, one success per half bar: P6a, P6b | big: `83%` / small: `MATERIAL ACCURACY ON NEVER-SEEN ITEMS` | sub boom, drop |
| 17 | 0:30.00 – 0:31.88 | P6c, P6d | `0.6%` / `WRONG BIN, AT MOST` | |
| 18 | 0:31.88 – 0:33.75 | P6e, P6f | `56 / 57` / `DECISIONS RIGHT OR SAFE` | |
| 19 | 0:33.75 – 0:35.63 | P6g, P6h | `18 / 19` / `SINGLE BOTTLES, CANS, JUGS PICKED` | |
| 20 | 0:35.63 – 0:37.50 | music low-pass. **P7** caps: the arm stabs at three caps, 40×, stepped every 3 frames (stop-motion look); fail-red tag | `BOTTLE CAPS: 0 / 16` | filtered breakdown, a sad servo "bonk" |
| 21 | 0:37.50 – 0:39.38 | **P8** sock rides along on a can into the metal bin, 12×; freeze on the sock mid-air with red brackets | `STILL LEARNING.` (amber) | record-scratch-free: just a tick and silence on the freeze |
| 22 | 0:39.38 – 0:41.25 | **V-3D R1** hero turntable starts; light sweeps across | `CLEANY` logo builds letter by letter (Space Grotesk, wide tracking) | final build, sub boom on beat 1 |
| 23 | 0:41.25 – 0:43.13 | R1 continues | tagline `METAL. PLASTIC. NOT SURE? MIXED BIN.` (material colours on the three words) | |
| 24 | 0:43.13 – 0:45.00 | R1 holds; credits fade in; on the last beat hard cut to black | mono small: `Y. Bugir · N. Pasichnyk · UCU AI 2026` · `github.com/dark-neonus/Cleany_AI_Trash_Sorting_Robot` · (music credit if CC BY) | final hit + sub boom, then silence |

## 6. Facts used (every number on screen)

| On screen | Source |
|---|---|
| 376 demos, 64,650 frames, 68 start positions | `data/README.md` (Size and format), final slides slide 4 |
| 318 test pictures of 8 never-seen items | `data/README.md`, final slides slide 4 |
| YOLO26n 4 ms | final slides slide 5 (4.1 ms, 5-fold CV) |
| 83 % material accuracy on never-seen items; ≤ 0.6 % wrong bin | final slides slide 6 (DINOv3 linear probe, 83.3 %, 0.0–0.6 %) |
| 56 / 57 decisions right or safe | `run_reports/analysis_2026-12-15_act_runs/analysis.md` §0.1 |
| 18 / 19 single bottles, cans, jugs picked | final slides slide 7 |
| bottle caps 0 / 16 | final slides slide 7 / analysis §0.3 |
| `[ METAL · 0.98 ]`, `[ OTHER · 0.96 ]` | analysis §0.6 run 1 rows 3 and 7 |
| "3 months, 2 students" | first commit 2026-09-18 → 2026-12-15; team of two |

## 7. Post

Caption draft (both platforms):

> We built a robot that sorts trash. 🤖♻️ A SO-101 arm in a box sees an item, decides metal / plastic / not sure,
> and grabs it. 376 hand-recorded demos, 83% on items it never saw. Bottle caps still beat it. 😅
> Open source: github.com/dark-neonus/Cleany_AI_Trash_Sorting_Robot · UCU AI course 2026
> (music credit line if CC BY)

Hashtags: `#robotics #AI #machinelearning #recycling #lerobot #so101 #computervision #engineering #studentproject #ucu`

Cover frame: bar 2 freeze (jaws on the can, `[ METAL · 0.98 ]`) with `THIS BOX SORTS TRASH.`
