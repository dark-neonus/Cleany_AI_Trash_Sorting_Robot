# Review of the ACT / pipeline runs of 2026-12-15 (last 8 hours)

This report is long on purpose: it describes every run item by item and is meant as raw material for further reporting.

Everything here was reconstructed from the five `recordings/box_20261215_*` folders (showcase video, front/wrist
video, `frames.jsonl`, `info.json`, classifier crops) and the matching pipeline logs `logs/pipeline/box_20261215_*.jsonl`.
The video was reviewed through frame sheets at the key moments of every cycle; the logs were used for timing,
confidences and the pipeline's own verdicts. Where the log and the video disagree, the report says so.

**Contents**

0. [Success rates at a glance (overall, per run, seen / unseen, single / multiple, every item S/F)](#0-success-rates-at-a-glance)
1. [Setup, runs and how to read this report](#1-setup-runs-and-how-to-read-this-report)
2. [Summary and main findings](#2-summary-and-main-findings)
3. [Run 1](#3-run-1--144714-193-s--clean-baseline) · [Run 2](#4-run-2--151517-433-s--ended-by-an-arm-jam) · [Run 3](#5-run-3--152350-26-s--aborted-by-the-operator) · [Run 4](#6-run-4--152440-380-s) · [Run 5](#7-run-5--153348-1218-s--the-stress-test)
4. [Classification review (all runs)](#8-classification-review-all-runs)
5. [ACT review (all runs)](#9-act-review-all-runs)
6. [Pipeline / hardware observations](#10-pipelinehardware-observations)
7. [Suggestions](#11-suggestions)
8. [Appendix: every ACT cycle and every door drop](#appendix-every-act-cycle-and-every-door-drop)

---

## 0. Success rates at a glance

How the numbers are counted (every number below can be traced to the per-item table in 0.6 and to the per-cycle tables in the appendix):

* **Classification decision** = one decision of the classifier about one item or one scene (57 in the five runs; the two throws that YOLO did not see at all are listed in 0.6 but not counted). *Right* = the class matches the truth and the item goes to the right place. *Safe miss* = a metal/plastic item is sent to `other` (it ends in the mixed bin, no harm to the bins). *Wrong* = a class that would put the item into the wrong bin.
* **ACT cycle** = one pick attempt of the arm (hover → grasp → carry → release → home). *Grasp good* = the intended item left the tray in that cycle. *Bin right* = it was released over the bin of its true class, and nothing else came along. **Full cycle success** = classified right **and** grasp good **and** thrown into the correct bin.
* **End-to-end per item** = what finally happened to each item: *S* = it ended in the bin of its true class (`other` items: in the mixed bin), *F safe* = a metal/plastic item ended in the mixed bin or stayed on the tray (the sorter lost yield, nothing was contaminated), *F wrong bin* = something ended in a bin where it does not belong.
* **Seen / unseen**: *seen by the classifier* = the object has crops in the DINO gallery (and YOLO training frames); *seen by ACT* = the object has episodes in `cleany_pick_v2`, the only dataset the ACT model of today was trained on. Held-out `TEST` objects are unseen by every model. Details in section 1.
* **Single / multiple**: *single* = one object on the tray when the decision or the cycle began; *multiple* = two or more objects on the tray at the same time (side by side, touching, piled, or an item with a sock on it; three caps lying together count as multiple).

### 0.1 Overall

| what | result | rate |
|---|---|---|
| **Classification**, right class (57 decisions) | 47 right | **82 %** |
| Classification, safe miss (metal/plastic → `other`) | 9 | 16 % |
| Classification, **wrong** class | 1 (the 'beach' bottle; it never reached a bin) | 2 % |
| Classification, right or safe (nothing wrong came out) | 56 / 57 | 98 % |
| **ACT**, intended item left the tray (64 cycles) | 27 / 64 | **42 %** |
| ACT, class sent to ACT was right (64 cycles) | 62 / 64 | 97 % |
| **Full cycle success** (class right + grasp good + correct bin) | 26 / 64 | **41 %** |
| **End-to-end per item**: ended in the right bin (57 items / scenes) | 35 | **61 %** |
| End-to-end: ended in the mixed bin or stayed on the tray, a metal/plastic item (*F safe*) | 19 | 33 % |
| End-to-end: **wrong bin** (socks delivered into the metal bin, run 5) | 2 scenes (3 socks) | 4 % |
| End-to-end: stuck on the tray (sock hanging over the edge) | 1 | 2 % |

The funnel of the 64 ACT cycles: 64 started → **62** with the right class (the two 'beach' cycles had the wrong one) → **27** with a good grasp → **26** with the correct bin (cycle c19 of run 5 lifted the can together with a sock; the sock went into the metal bin).

### 0.2 Per run

| run | classification right / safe miss / wrong | ACT grasp good | ACT full cycle | end-to-end right bin | end-to-end F safe | end-to-end F wrong bin or stuck |
|---|---|---|---|---|---|---|
| 1 | 9 / 1 / 0 (of 10) = 90 % | 6 / 6 (100 %) | 6 / 6 (100 %) | 9 / 10 (90 %) | 1 | 0 |
| 2 | 10 / 0 / 0 (of 10) = 100 % | 3 / 10 (30 %) | 3 / 10 (30 %) | 8 / 10 (80 %) | 2 | 0 |
| 4 | 7 / 3 / 0 (of 10) = 70 % | 4 / 11 (36 %) | 4 / 11 (36 %) | 5 / 10 (50 %) | 5 | 0 |
| 5 | 21 / 5 / 1 (of 27) = 78 % | 14 / 37 (38 %) | 13 / 37 (35 %) | 13 / 27 (48 %) | 11 | 3 |
| 3 | no item | – | – | – | – | – |
| **all** | 47 / 9 / 1 (of 57) = 82 % | 27 / 64 (42 %) | 26 / 64 (41 %) | 35 / 57 (61 %) | 19 | 3 |

### 0.3 Seen and unseen objects

| group | classification right (seen by the DINO gallery) | | ACT grasp good (seen by ACT = object has `pick_v2` episodes) | | ACT full cycle |
|---|---|---|---|---|---|
| **seen** | 15 / 15 (100 %) | all right | 6 / 6 (100 %) | | 6 / 6 (100 %) |
| **unseen** | 32 / 42 (76 %) (9 safe misses, 1 wrong) | | 21 / 58 (36 %) | | 20 / 58 (34 %) |
| unseen, **without caps** | – | | 21 / 42 (50 %) | | |
| caps only (all unseen colours, 20 cycles) | right in every look | | 0 / 16 (0 %) | | |
| held-out `TEST` objects (cycles) | – | | 5 / 10 (50 %) | | |

Reading: the classifier has never been wrong on an object it had seen; every one of its 10 errors (9 safe misses + 1 wrong) is an unseen object (crumpled bottles, a printed sleeve, a Mojo bottle, a bottle next to a can). ACT succeeded in all 6 cycles on trained objects, but those are few and mostly easy items; on unseen objects it succeeds on isolated bottles/cans/jugs and fails on caps and piles, so the seen/unseen split alone does not explain its failures (section 9 and the appendix).

### 0.4 One object or several objects on the tray

| group | classification right | safe miss | wrong | ACT grasp good | ACT full cycle | end-to-end right bin |
|---|---|---|---|---|---|---|
| **single** | 35 / 40 (88 %) | 4 | 1 | 19 / 36 (53 %) | 19 / 36 (53 %) | 30 / 40 (75 %) |
| **multiple** | 12 / 17 (71 %) | 5 | 0 | 8 / 28 (29 %) | 7 / 28 (25 %) | 5 / 17 (29 %) |
| single, without caps | | | | 19 / 27 (70 %) | | |
| multiple, without caps | | | | 8 / 21 (38 %) | | |

Reading: with one object the classifier is right 88 % of the time and ACT removes the item in about half the cycles (70 % when the 9 single-cap cycles are left out); with several objects the classifier turns conservative (every multi-item error is a safe miss that drops the whole box into the mixed bin) and ACT's grasp rate falls to about a third. The only wrong-bin outcomes of the day are multiple-object scenes (a sock on a can).

### 0.5 Position in training

For every ACT cycle the centre of the YOLO box that was handed to ACT was compared with the centres of all 376 training episodes (caps only against caps). **All 64 of 64 targets lie within 60 px (about one cap's width) of a training start; the median distance to the nearest one is 4 px and the maximum 33 px**, and the typical target has 121 training episodes within 60 px. So no failure of the day was a tray position that ACT had never seen; the per-cycle values are in the appendix. Limits: a box around a pile or two items has no single 'position', and the test does not tell whether the orientation of the object (standing / lying) was in the training set.

### 0.6 Every item of every run: S / F

Codes. **Class** = classifier verdict: S right, F-safe (metal/plastic sent to `other`), F-wrong. **ACT** = result of the arm: S (item removed), F, `–` (item went to the doors, ACT not used). **End** = what finally happened: S, F-safe, F-wrong bin, F-stuck. **Seen**: ACT = the object has `pick_v2` episodes (number), DINO = crops in the gallery (number); ✘ = not in the training data. Scene: 1 = one object on the tray, N = several. ACT cycle numbers (c0…) are those of the appendix; the 'item (truth)' names are the author's reading of the video, matched to the object library.

**Run 1 (14:47, 193 s)**

| # | t (s) | item (truth) | seen in training | scene | class | classifier says | ACT | ACT detail | end | where it ended |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | 21 | 1886 bottle (clear, black label) | TEST, held out: ACT ✘ · DINO ✘ | 1 | F-safe | plastic 0.53 < 0.60 | – |  | F-safe | doors, mixed bin |
| 2 | 32 | clear bottle, blue/white label | p-blue-label: ACT ✔ 48 ep · DINO ✔ 51 | 1 | **S** | plastic 0.95 | **S** | c0, 7.1 s | **S** | plastic bin |
| 3 | 53 | HELL goji-berry can | m-hell-goji-berry: ACT ✘ · DINO ✘ (sibling Hell Classic is trained) | 1 | **S** | metal 0.98 | **S** | c1, 9.7 s | **S** | metal bin |
| 4 | 73 | white bottle, teal cap | p-keratine-lpp-shampoo: ACT ✔ 47 ep · DINO ✔ 48 | 1 | **S** | plastic 0.62 | **S** | c2, 5.2 s | **S** | plastic bin |
| 5 | 91 | cardboard ring | o-paper-tube: ACT ✘ · DINO ✔ 5 | 1 | **S** | other 0.43 | – |  | **S** | doors, mixed bin |
| 6 | 104 | crushed pink Red Bull can | not trained: ACT ✘ · DINO ✘ | 1 | **S** | metal 0.90 | **S** | c3, 8.8 s | **S** | metal bin |
| 7 | 125 | yellow ball | o-yellow-ball: ACT ✔ 21 ep · DINO ✔ 21 | 1 | **S** | other 0.96 | – |  | **S** | doors, mixed bin |
| 8 | 135 | black spiral hair tie | o-spiral-hair-tie: ACT ✔ 47 ep · DINO ✔ 47 | 1 | **S** | other 0.97 | – |  | **S** | doors, mixed bin |
| 9 | 146 | orange can | m-orange-tall: ACT ✘ · DINO ✘ | 1 | **S** | metal 0.94 | **S** | c4, 6.6 s | **S** | metal bin |
| 10 | 171 | dry-shampoo spray can | m-dry-shampoo: ACT ✔ 37 ep · DINO ✔ 38 | 1 | **S** | metal 0.79 | **S** | c5, 6.3 s | **S** | metal bin |

Run total: classification 9 S / 1 F-safe / 0 F-wrong; end-to-end 9 S of 10.

**Run 2 (15:15, 433 s)**

| # | t (s) | item (truth) | seen in training | scene | class | classifier says | ACT | ACT detail | end | where it ended |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | 22 | spring clamp | TEST, held out: ACT ✘ · DINO ✘ | 1 | **S** | other 0.71 | – |  | **S** | doors, mixed bin |
| 2 | 72 | small cardboard box | o-small-cardbox: ACT ✘ · DINO ✔ 3 | 1 | **S** | other 0.69 | – |  | **S** | doors, mixed bin |
| 3 | 90 | clear bottle, blue label, pink cap | not in library: ACT ✘ · DINO ✘ | 1 | **S** | plastic 0.83 | **S** | c0, 6.0 s | **S** | plastic bin |
| 4 | 108 | white cylinder, 1st throw | not identified: ACT ✘ · DINO ✘ | 1 | – | YOLO found no box (safety drop) | – |  | **S** | fell in the 1st door drop (it is `other`) |
| 5 | 127 | white cylinder, 2nd throw | not identified: ACT ✘ · DINO ✘ | 1 | **S** | other 0.71 | – |  | **S** | doors, mixed bin |
| 6 | 151 | black USB cable coil | o-black-type-a-type-c-cable: ACT ✔ 7 ep · DINO ✔ 10 | 1 | **S** | other 0.94 | – |  | **S** | doors, mixed bin |
| 7 | 161 | light-blue bottle cap | c-light-blue: ACT ✘ (only the Fanta cap is trained) · DINO ✘ | 1 | **S** | plastic 0.69 / 0.75 / 0.95 | **F** | c1–c4, 0 / 4 (rolling at first; grasp failed or closed on nothing) | F-safe | gave up, doors, mixed bin |
| 8 | 279 | gold bottle | not in library: ACT ✘ · DINO ✘ | 1 | **S** | plastic 0.86 | **S** | c5, 6.6 s | **S** | plastic bin |
| 9 | 305 | crushed HELL peach-lemon can | m-hell-peach-lemon, TEST, held out: ACT ✘ · DINO ✘ | 1 | **S** | metal 0.97 | **S** | c6, 8.2 s | **S** | metal bin |
| 10 | 323 | speck left after the gold bottle | – | 1 | – | YOLO found no box | – |  | – | 2 phantom door cycles, nothing fell |
| 11 | 341 | crumpled paper leaflet | not in library: ACT ✘ · DINO ✘ | 1 | **S** | other (plastic 0.44 < 0.60) | – |  | **S** | doors, mixed bin |
| 12 | 373 | crumpled transparent Morshynska bottle | p-morshynska: ACT ✘ · DINO ✔ 3 | 1 | **S** | plastic 0.95 / 0.83 / 0.92 | **F** | c7–c9: grasp ok 3/3, lift jammed 3/3 | F-safe | run aborted (`MoveError`), bottle left on the tray |

Run total: classification 10 S / 0 F-safe / 0 F-wrong; end-to-end 8 S of 10.

**Run 4 (15:24, 380 s)**

| # | t (s) | item (truth) | seen in training | scene | class | classifier says | ACT | ACT detail | end | where it ended |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | 24 | white detergent jug (lemon label) | not in library: ACT ✘ · DINO ✘ | 1 | **S** | plastic 0.95 | **S** | c0, 8.5 s | **S** | plastic bin |
| 2 | 43 | second white detergent jug | not in library: ACT ✘ · DINO ✘ | 1 | **S** | plastic 0.96 | **S** | c1, 8.1 s | **S** | plastic bin |
| 3 | 71 | blue 3D-printed ring | p-handle-blue: ACT ✘ · DINO ✔ 4 | 1 | **S** | plastic 0.70 (next look: other 0.51) | **F** | c2, gripper closed on nothing | F-safe | doors, mixed bin |
| 4 | 99 | red/purple crumpled wrapper | not in library: ACT ✘ · DINO ✘ | 1 | **S** | other (plastic 0.60, just below the floor) | – |  | **S** | doors, mixed bin |
| 5 | 112 | crumpled clear PET bottle, no label | not in library: ACT ✘ · DINO ✘ | 1 | F-safe | other (plastic 0.42) | – |  | F-safe | doors, mixed bin |
| 6 | 124 | purple shampoo bottle | not in library: ACT ✘ · DINO ✘ | 1 | F-safe | other (plastic 0.40) | – |  | F-safe | doors, mixed bin |
| 7 | 142 | 1886 / Medenici bottle | p-1886, TEST, held out: ACT ✘ · DINO ✘ | 1 | **S** | plastic 0.79 | **S** | c3, 7.3 s | **S** | plastic bin |
| 8 | 168 | Mojo lemonade bottle | p-mojo, TEST, held out: ACT ✘ · DINO ✘ | 1 | F-safe | other (top class metal 0.49) | – |  | F-safe | doors, mixed bin |
| 9 | 184 | crushed HELL peach-lemon can | m-hell-peach-lemon, TEST, held out: ACT ✘ · DINO ✘ | 1 | **S** | metal 0.98 | **S** | c4 failed (20 s), c5 ok 8.8 s (2 tries) | **S** | metal bin |
| 10 | 242 | light-blue bottle cap | c-light-blue: ACT ✘ · DINO ✘ | 1 | **S** | plastic 0.98 / 0.81 / 0.91 / 0.92 | **F** | c6–c10, 0 / 5 | F-safe | gave up, doors, mixed bin |

Run total: classification 7 S / 3 F-safe / 0 F-wrong; end-to-end 5 S of 10.

**Run 5 (15:33, 1218 s)**

| # | t (s) | item (truth) | seen in training | scene | class | classifier says | ACT | ACT detail | end | where it ended |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | 25 | two clear bottles: blue-label (p-blue-label) + Medenici (TEST) | blue-label: ACT ✔ 48 · DINO ✔ 51; Medenici: ACT ✘ · DINO ✘ | N | **S** | plastic 0.95 (one YOLO box) | **S** | c0 ok, c1 missed, c2 ok (3 cycles, both removed) | **S** | plastic bin |
| 2 | 84 | HELL Classic can | m-hell-classic: ACT ✔ 48 ep · DINO ✔ 48 | 1 | **S** | metal 0.99 | **S** | c3, 7.8 s | **S** | metal bin |
| 3 | 109 | Monster Juice can + crushed HELL peach-lemon (TEST) | Monster: library, ACT ✘ · DINO ✘; HELL: TEST | N | **S** | metal 0.98 (one box, both metal) | **S** | c4 (20 s, took the Monster), c5 (took the HELL) | **S** | metal bin |
| 4 | 164 | green cable box | o-fast-charge-cable-box: ACT ✔ 24 ep · DINO ✔ 24 | 1 | **S** | other 0.83 | – |  | **S** | doors, mixed bin |
| 5 | 179 | cable box + pink-cap bottle | box ✔/✔; bottle: ACT ✘ · DINO ✘ | N | F-safe | other 0.59 (bottle lost with the box) | – |  | F-safe | doors, mixed bin (box + bottle) |
| 6 | 201 | bottle + HELL can | not trained: ACT ✘ · DINO ✘ | N | F-safe | other (metal 0.54) | – |  | F-safe | doors, mixed bin (bottle + can) |
| 7 | 228 | Karpatska bottle + pink-cap bottle + cable box (tangle) | bottles: ACT ✘ · DINO ✘; box ✔/✔ | N | F-safe | plastic for c6; later other for bottle + box | **F** | c6 ok (Karpatska), c7 / c8 closed on nothing | F-safe | pink-cap bottle + box to doors (d3) |
| 8 | 299 | 'Sex on the beach' bottle (plastic in a printed sleeve) | not in library: ACT ✘ · DINO ✘ | 1 | **F-wrong** | **metal 0.75 / 0.76** (truth: plastic) | **F** | c9 closed on nothing, c10 timeout | F-safe | 3rd look other (metal 0.58), doors; no bin was reached |
| 9 | 364 | blue bottle cap (3 caps on the tray) | ACT ✘ (only the Fanta cap is trained) · DINO ✘ | N | **S** | plastic 0.83–0.99 | **F** | c11–c17: 7 cycles for 3 caps, 0 picks | F-safe | gave up, d5, mixed bin |
| 10 | 364 | yellow (TEST) bottle cap (3 caps on the tray) | ACT ✘ (only the Fanta cap is trained) · DINO ✘ | N | **S** | plastic 0.83–0.99 | **F** | c11–c17: 7 cycles for 3 caps, 0 picks | F-safe | gave up, d5, mixed bin |
| 11 | 364 | green bottle cap (3 caps on the tray) | ACT ✘ (only the Fanta cap is trained) · DINO ✘ | N | **S** | plastic 0.83–0.99 | **F** | c11–c17: 7 cycles for 3 caps, 0 picks | F-safe | gave up, d5, mixed bin |
| 12 | 561 | pair of grey socks | o-my-cool-socks: ACT ✔ 4 ep (1 lifted) · DINO ✔ 10 | 1 | **S** | other 0.91 | – |  | **S** | doors, mixed bin |
| 13 | 586 | MAXIMUS can with a sock on top | can: library, ACT ✘ · DINO ✘; sock ✔/✔ | N | **S** | metal 0.91 (sock not noticed) | **S** | c18 slipped; c19 lifted can + sock together | **F-wrong** | can ✔ but **the sock went into the metal bin** |
| 14 | 641 | bottle + sock | bottle: ACT ✘ · DINO ✘; sock ✔/✔ | N | F-safe | other (plastic 0.56) | – |  | F-safe | doors, mixed bin (bottle + sock) |
| 15 | 655 | Karpatska bottle + sock | bottle: ACT ✘ · DINO ✘; sock ✔/✔ | N | **S** | plastic 0.78 / 0.82 | **S** | c20, c21 closed on nothing; c22 ok (3 tries) | **S** | plastic bin |
| 16 | 712 | sock hanging over the top edge | o-my-cool-socks ✔/✔ | 1 | **S** | other 0.69 / 0.73 | – | doors d8, d9 did not remove it | F-stuck | stayed on the tray; absorbed into the reference |
| 17 | 738 | red can + sock | can: ACT ✘ · DINO ✘; sock ✔/✔ | N | **S** | metal 0.90 | **F** | c23, c24 took the **sock**; c25 took the can (10.6 s) | **F-wrong** | can ✔ at 3rd try; **2 socks into the metal bin** |
| 18 | 840 | pile of four cans (3 HELL + Monster) | HELL flavours: Hell Classic ✔, others ACT ✘ · DINO ✘; Monster: ACT ✘ · DINO ✘ | N | **S** | metal 0.99 | **F** | c26 slipped, c27 removed one, c28 / c29 nothing | F-safe | gave up; d12 dropped 3 cans into the mixed bin |
| 19 | 953 | pile of three PET bottles (Karpatska, 1886, clear) | not trained: ACT ✘ · DINO ✘ | N | **S** | plastic 0.95 | **F** | c30–c32 closed on nothing | F-safe | gave up; d13, mixed bin |
| 20 | 1024 | Karpatska bottle (single) | not in library: ACT ✘ · DINO ✘ | 1 | **S** | plastic 0.92 | **S** | c33, 7.9 s | **S** | plastic bin |
| 21 | 1066 | white cream bottle (blue/yellow label) | not in library: ACT ✘ · DINO ✘ | 1 | **S** | plastic 0.94 | **S** | c34, 7.2 s | **S** | plastic bin |
| 22 | 1093 | crumpled white tissue | not in library: ACT ✘ · DINO ✘ | 1 | **S** | other 0.60 | – |  | **S** | doors, mixed bin |
| 23 | 1125 | white cosmetic bottle (next to the gold one) | p-keratine-lpp-shampoo (visual match): ACT ✔ 47 ep · DINO ✔ 48 | N | **S** | plastic 0.72 / 0.89 | **S** | c35, 6.4 s | **S** | plastic bin |
| 24 | 1125 | gold bottle (next to the white one) | not in library: ACT ✘ · DINO ✘ | N | **S** | plastic 0.72 / 0.89 | **S** | c36, 7.4 s | **S** | plastic bin |
| 25 | 1165 | crushed gold can touching the Medenici bottle | can: ACT ✘ · DINO ✘; bottle: TEST | N | F-safe | other (metal 0.50) | – |  | F-safe | doors, mixed bin (can + bottle) |
| 26 | 1189 | white box | not in library: ACT ✘ · DINO ✘ | 1 | **S** | other 0.92 | – |  | **S** | doors, mixed bin |
| 27 | 1198 | terminal-block box | not in library: ACT ✘ · DINO ✘ | 1 | **S** | other 0.74 | – |  | **S** | doors, mixed bin |

Run total: classification 21 S / 5 F-safe / 1 F-wrong; end-to-end 13 S of 27.

---

## 1. Setup, runs and how to read this report

### Models and configuration (identical in all five runs)

| | |
|---|---|
| Detector (YOLO, one class `item`) | `cleany-ai/setupv3_yolo_20261215_0700` |
| Classifier | DINOv3 ViT-B/16 (`facebook/dinov3-vitb16-pretrain-lvd1689m`), CLS token + linear probe (gallery of 463 crops, 33 groups), `min_confidence 0.60`: below it the item is sent to **other** |
| Pick model (ACT) | `cleany-ai/setupv3_act_dino_pick_v2_20261215_0706` (`--grasp policy`) |
| Doors | on (`door_check` at start of every run) |
| Command | `scripts/run/run_box_pipeline.sh --recording true --grasp policy --display` |

All of these models are from today; none had been tested on the arm before these runs.

### The five runs

| run | folder | wall clock | length | what happened |
|---|---|---|---|---|
| 1 | `box_20261215_144646` | 14:47:14 – 14:50:27 | 193 s | 10 items, stopped by the operator |
| 2 | `box_20261215_151506` | 15:15:17 – 15:22:30 | 433 s | 12 throws; **ended by an error** (arm jammed 3× in a row). No `showcase.mp4` was written |
| 3 | `box_20261215_152338` | 15:23:50 – 15:24:16 | 26 s | started and stopped by the operator, no item (showcase is only 5.7 s long) |
| 4 | `box_20261215_152427` | 15:24:40 – 15:31:00 | 380 s | 10 items, stopped by the operator |
| 5 | `box_20261215_153335` | 15:33:48 – 15:54:06 | 1218 s | long stress test with many items at once, stopped by the operator |

Total: 2 250 s (37.5 min) of recording, **64 ACT cycles** (6 + 10 + 0 + 11 + 37) and **41 door drops** (4 + 11 + 0 + 6 + 20).

### What the models had seen in training (needed to read 'seen' and 'unseen')

* **ACT** (`setupv3_act_dino_pick_v2_20261215_0706`) was trained only on `cleany-ai/cleany_pick_v2`: **376 episodes of 12 objects** (below). Episodes of `other` objects were recorded as *Pick other / Save other*, so many of them do not end with a lift (column 'lifted'). The v1 dataset, the 12+ other library objects and all held-out `TEST` objects have **no** pick demonstration.
* **DINO gallery / linear probe** (463 crops, 33 groups) and the **YOLO** frames come from the same recordings plus the v1 dataset: they know the 12 objects below and ~20 more with 1–10 crops each (e.g. `p-handle-blue` 4, `p-morshynska` 3, `o-paper-tube` 5, `o-small-cardbox` 3, `m-monster-juiced-blue` 5, `c-black`, `c-zhyvchyk`). They have no crop of the held-out objects, of the light-blue / yellow / green caps, of the Red Bull, orange (`m-orange-tall`), MAXIMUS, Karpatska, Medenici/1886, 'beach' or Mojo bottles, or of the detergent jugs.
* **Positions**: pick_v2 uses fixed start positions (13 standing, 24 lying, 21 cap spots) plus 10 'freestyle' cells: the object was put at a chosen spot, 101 of the 376 episodes at a freestyle spot. The pipeline's targets are YOLO boxes in camera pixels, so the training spots were converted to the same pixels with the box centre of each training episode (`item_box` in `records.jsonl`). 'Close' below means the nearest training episode (same kind: caps against caps, everything else against everything else) is within 60 px of the target box centre.

| object | what | ACT episodes | of them lifted | DINO crops |
|---|---|---|---|---|
| `m-hell-classic` | HELL Classic can | 48 | 42 | 48 |
| `m-dry-shampoo` | Balea dry-shampoo can | 37 | 37 | 38 |
| `p-blue-label` | clear bottle, blue label | 48 | 42 | 51 |
| `p-keratine-lpp-shampoo` | white bottle, teal cap | 47 | 47 | 48 |
| `p-baking-powder` | baking-powder tube | 49 | 46 | 49 |
| `c-fanta` | Fanta cap (dark blue) | 24 | 20 | 24 |
| `o-spiral-hair-tie` | spiral hair tie | 47 | 0 | 47 |
| `o-yellow-ball` | yellow ball | 21 | 20 | 21 |
| `o-usb-fan` | USB fan | 20 | 17 | 20 |
| `o-fast-charge-cable-box` | cable box | 24 | 8 | 24 |
| `o-black-type-a-type-c-cable` | black cable | 7 | 1 | 10 |
| `o-my-cool-socks` | grey socks | 4 | 1 | 10 |

The 14 cap episodes and 10 freestyle cap episodes are all of the single **Fanta** cap (dark blue, raised letters, ≈ 61 px wide in the camera): 20 of the 24 were lifted. The caps in today's runs were light blue, yellow and green, 53–61 px wide, none of them in the dataset. The socks have only 4 episodes (1 lifted), and the cable box has 24 (8 lifted).

### Physical layout (needed to read the images)

The camera looks straight down on the tray. The **left** black opening is the **plastic bin**, the **right** black
opening is the **metal bin** (the arm releases there in `plastic RELEASE` / `metal RELEASE`, visible in
[r1_02](img/r1_02_c0_plastic_bottle.jpg) and [r1_03](img/r1_03_c1_hell_can.jpg)). Under the tray there are two trap doors: when an item is
`other` (or the arm gives up) the doors open and the item falls into the **mixed bin**. The bins cannot be seen from the
camera, so "went to the right bin" always means "the arm released it over the right opening" or "the doors dropped it",
not that it was seen landing.

### Time stamps

* `t` = seconds in the recording (= position in `showcase.mp4`, which is real time). Wall clock = `info.json: started_at` + `t`
  (accurate to about ±1 s). The same `t` is the `t` field in `frames.jsonl`.
* Run 2 has no showcase: its images were composed from `front.mp4` + `wrist.mp4` through `frames.jsonl`. Note that
  `front.mp4` is stamped at 30 fps but holds only ~25 real frames per second, so it plays **faster than real time**
  (run 2: video position ≈ `t` × 0.83). Runs 1/4/5 front videos behave the same way; use `showcase.mp4` for the times in this report.
* `cN` = the N-th ACT cycle of that run (HOVER → GRASP → CARRY → RELEASE → HOME, numbering from 0), `dN` = the N-th
  door drop. They are the labels printed on the images and used in the appendix tables.

### How to read the image sheets

* **Compact sheets** (`1440×1080`): every row is one cycle, labelled `rX cN t=…`. Columns for an ACT cycle:
  (1) item on the tray before the arm moves, (2) end of the grasp phase (is the item in the gripper?),
  (3) at the bin (release), (4) tray after the arm returned. For a door drop (`dN`): (1) item on the tray at classification,
  (2) doors opening, (3) after the doors, (4) +2.5 s. The white box with `item 0.xx` is the YOLO detection that the classifier saw.
* **Six-frame sheets**: one cycle in more detail, same moments plus the next item.
* **Classifier crop sheets**: every crop that went into the classifier, with the predicted class and the reason, in time order.
* The small inset is the wrist camera.

### Vocabulary of the pipeline log (used in the tables)

* `grasp detected by blocked (gripper g, load l)`: the gripper stopped closing on something (`blocked`), or closed completely (`closed`, gripper < ~6: usually means nothing was between the fingers, but see finding 6).
* `timeout`: 20 s of ACT without a detected grasp; the pipeline carries anyway ("timeout_carry").
* `grasp failed`: 20 s without a grasp and the pipeline restarts the cycle (new HOVER).
* `sorted (unconfirmed)`: the arm released over a bin but the pipeline was not sure it carried anything (`maybe`).
* `item still on the tray afterwards` = the pipeline's `carried_nothing`: after the cycle the same item was still found.
* `gave up on this item after 3 tries`: the pipeline stops trying that item; if nothing else is on the tray the doors open.

### Ground truth

Every item was identified by eye and, where possible, checked against the object library (`objects/train`, `objects/test`):
`m-` metal, `p-` plastic, `c-` caps (class plastic), `o-` other. Items that are not in the library are marked
"not in library". "Right" for the classifier means the class matches the library convention; "safe miss" means a metal/plastic
item was sent to **other** (it ends in the mixed bin, nothing is put in a wrong bin); "wrong" means a wrong metal/plastic class.

---

## 2. Summary and main findings

### Scoreboard

| run | items | classifier: right / safe miss / wrong | ACT cycles | ACT: removed the intended item |
|---|---|---|---|---|
| 1 | 10 | 9 / 1 / 0 | 6 | **6 / 6** (all first try) |
| 2 | 11 throws + a speck | 10 / 0 / 0 (see note) | 10 | 3 / 10 (3 clean picks; 4 failed cap attempts; 3 cycles lost to an arm jam) |
| 3 | 0 | – | 0 | – |
| 4 | 10 | 7 / 3 / 0 (the ring right on its first look) | 11 | 4 / 11 (clean picks; 5 cap attempts and 1 ring attempt failed, 1 can needed 2 tries) |
| 5 | ~35 scenes | see run 5 (1 wrong class: the "beach" bottle) | 37 | ≈14 / 37 (one of them, c19, carried a sock with the can; two more cycles took a sock instead of the can) |

Note for run 2: all 10 classified items were right; two more throws (the first white cylinder, a speck) got no classification at all because YOLO found no box ("occupied but no box", 5 door cycles in total).

### Main findings (details in the sections that follow)

1. **ACT is very good on an isolated bottle, can or jug on an empty tray**: run 1 is 6/6 on the first try (grasp phase 5–10 s, whole cycle ≈ 16.5 s).
   Over all runs 18 of 19 cycles on an isolated bottle/can/jug removed the item (the one failure, a crushed can in run 4, worked on the retry).
2. **ACT cannot pick bottle caps. Not once.** 16 attempts on 5 caps (blue in run 2, blue in run 4, green+yellow+blue in run 5) in three runs:
   0 successful pick-ups; every cap finally left through the doors. Each lost cap cost 100–190 s.
3. **ACT is poor with piles and entangled items** (cans pile, bottle pile, socks lying on cans, bottle + cable box): it moves things around instead of removing them.
4. **A sock was carried into the metal bin three times** (run 5, c19, c23, c24): the socks lay on top of cans and the gripper took the sock (or sock + can). That is the only real "wrong bin" in the footage, and it is an ACT/scene problem, not the classifier's.
5. **The classifier made no wrong-bin decision on a single clean item except one**: a plastic bottle in a red shrink-sleeve printed like a can ("… on the beach", run 5) was classified **metal 0.75/0.76**. It was only saved because ACT failed to lift it (2 attempts) and the third look dropped below the threshold (metal 0.58 → other).
6. **The classifier is conservative**: 5 single metal/plastic items were sent to other (safe misses: 1886 bottle 0.53, clear crumpled bottle 0.42, purple shampoo bottle 0.40, Mojo bottle 0.49, "beach" bottle on the final look). Five scenes in run 5 with two different items in one YOLO box were also sent to other, so a metal or plastic item fell into the mixed bin together with the other item.
7. **The `grasped by closed` verdict is unreliable in both directions**: a crushed Red Bull can ([run 1, c3](img/r1_05_doors_d1-d3_and_c3_redbull.jpg)) and a thin PET bottle (run 5, c0) were picked fine although the log said "closed on nothing", while a cap (run 4, c6) gave `blocked, load 500` and was not picked.
8. **Run 2 ended with a hardware stop**: three picks of the same crumpled, transparent bottle were each followed by `arm_short` (shoulder_lift 10–13°) and `jammed` ("elbow_flex 16° behind the command"), and after the third the run was aborted with `MoveError`.
9. **Transparent and white items are hard for YOLO** (run 2 white cylinder, first look at the clear bottle): 9 door cycles were triggered by "tray occupied but no box" (5 in run 2, 4 in run 5), each wasting ≈ 16 s of door time.
10. **A sock hanging over the top edge of the tray survived two door drops and was then absorbed into the "empty tray" reference** (`reference_refreshed`, run 5, t≈730 s) — afterwards ACT kept picking that sock.
11. The **plastic bin looks full at its mouth**: in run 4 a bottle released at t=155 s is still visible at the left opening for the rest of the run ([still](img/still_r4_plastic_bin_mouth_bottle_t158.jpg)).

12. **Training coverage (details in 0.3–0.5 and section 1):** the classifier was right on all 15 decisions about objects in its gallery and made all 10 errors on unseen ones; ACT succeeded on all 6 cycles with trained objects (few, easy) and on 21 of 58 cycles with unseen ones (21 of 42 when the 16 cap cycles are excluded). **Every ACT target was within 60 px of a training start**, so the failures (caps, piles) are not a matter of unseen tray positions: the caps are a design never demonstrated (ACT has only Fanta-cap episodes), and piles and objects on top of objects are not in the dataset (a training episode places one object at one start spot).

---

## 3. Run 1 — 14:47:14, 193 s — clean baseline

10 items, 6 picked by ACT (all on the first try), 4 sent through the doors. No wrong bin, no retries, no stuck moment.
Every classification can be seen in [the crop sheet](img/r1_00_classifier_crops.jpg).

![Run 1 classifier crops](img/r1_00_classifier_crops.jpg)

| # | t (s) | item (truth) | classifier | route | result |
|---|---|---|---|---|---|
| 1 | 21 | **1886 clear PET bottle, black label** (`p-1886`, TEST, plastic) | other — *low confidence (plastic 0.53 < 0.6)* | doors (d0) | safe miss: a plastic bottle ends in the mixed bin |
| 2 | 32 | clear PET water bottle, blue/white label, plastic | plastic 0.95 ✔ | ACT c0, 7.1 s grasp | plastic (left) bin ✔ |
| 3 | 53 | blue **HELL** can (goji berry, `m-hell-goji-berry`, metal) | metal 0.98 ✔ | ACT c1, 9.7 s | metal (right) bin ✔ |
| 4 | 73 | white plastic cosmetic bottle with teal cap, barcode label (plastic) | plastic 0.62 ✔ (just above the 0.60 threshold) | ACT c2, 5.2 s | plastic bin ✔ |
| 5 | 91 | cardboard ring (`o-paper-tube`, other) | other 0.43 ✔ | doors (d1) | mixed ✔ |
| 6 | 104 | crushed pink **Red Bull** can (metal) | metal 0.90 ✔ | ACT c3, 8.8 s | metal bin ✔ (log said `closed`, `sorted (maybe)`; the empty tray afterwards confirmed it) |
| 7 | 125 | yellow ball (`o-yellow-ball`, other) | other 0.96 ✔ | doors (d2) | mixed ✔ |
| 8 | 135 | black spiral hair tie (`o-spiral-hair-tie`, other) | other 0.97 ✔ | doors (d3) | mixed ✔ |
| 9 | 146 | orange can (`m-orange-tall`, metal) | metal 0.94 ✔ | ACT c4, 6.6 s | metal bin ✔ (`arm_short` elbow_flex 7.3°, harmless) |
| 10 | 171 | purple/white dry-shampoo spray can (`m-dry-shampoo`, metal) | metal 0.79 ✔ | ACT c5, 6.3 s | metal bin ✔ |

### What the video shows

**1886 bottle → doors.** The bottle lies diagonally on the tray, YOLO boxes it, the classifier gives plastic 0.53 and the result is "other", so the
trap doors open (about 3.5 s after the DROP state starts) and the bottle falls into the mixed bin. The sheet shows the tray before, the doors
open (dark rectangle) and the next item arriving. The classification was *correct in direction* (plastic was the top class) but below the confidence floor.

![Door drop of the 1886 bottle](img/r1_01_door_1886_bottle.jpg)

**Bottle (c0) → plastic bin.** Hover over the bottle, the gripper closes around the middle, the arm lifts (the bottle is visible in the wrist
image), swings to the **left** opening and releases (bottle visible at the left edge at t=45.7). The tray is empty at t=48.9 and the next item (the HELL can) is already
lying there at t=50.9 — the operator throws the next item while the arm is still returning.

![c0, plastic bottle](img/r1_02_c0_plastic_bottle.jpg)

**HELL can (c1) → metal bin.** Same pattern, to the **right** opening. While the can is carried a second item (the white bottle) is already on the tray, and it is
classified right after the arm returns (t=72).

![c1, HELL can](img/r1_03_c1_hell_can.jpg)

**White bottle (c2).** The gripper grasps the bottle at the cap end (teal cap in the wrist view); the classifier confidence was only 0.62, i.e. this was a
near miss of the threshold, but it was correct.

![c2, white bottle](img/r1_04_c2_white_bottle.jpg)

**Doors and the crushed Red Bull.** Three `other` items (paper ring, yellow ball, spiral hair tie) fall through the doors one after another, each door
cycle takes 7.6 s (`DROP:` state). The crushed Red Bull can is grasped with the gripper closing to 2.2 (nearly flat can → the log says `closed`) but the can is carried to the metal bin; the following
classification finds the tray empty and the pipeline logs `sort_confirmed`.

![Doors d1–d3 and Red Bull (c3)](img/r1_05_doors_d1-d3_and_c3_redbull.jpg)

**Orange can and dry-shampoo can (c4, c5).** Both are lying on the left side of the tray, partly under the arm's home position; ACT reaches them
without trouble. The dry-shampoo can is a long cylinder: the gripper takes it by the middle.

![c4 and c5, cans](img/r1_06_cans_c4_c5.jpg)

### Verdict run 1

* **Classification:** 9/10 right, 1 safe miss (1886 bottle at 0.53), 0 wrong. Every `metal`/`plastic` decision was right; four `other` items were right.
* **ACT:** 6/6 successful on the first try; grasp phase 5.2–9.7 s (mean 7.3 s), whole cycle ≈ 16–18 s. No timeouts, no slips, no jams.
* **Pipeline:** one door cycle = 7.6 s; no phantom door cycles. A very smooth run — the best of the day.

---

## 4. Run 2 — 15:15:17, 433 s — ended by an arm jam

11 throws and a speck; 3 clean ACT picks, 4 failed ACT attempts on a small cap, 3 ACT picks that ended in an arm jam, 6 door drops with a classification, 5 more door cycles
without any classification ("occupied, no box"). The run was **aborted by the pipeline** at 15:22:30 (`MoveError`). All crops: [crop sheet](img/r2_00_classifier_crops.jpg).

![Run 2 classifier crops](img/r2_00_classifier_crops.jpg)

| # | t (s) | item (truth) | classifier | route | result |
|---|---|---|---|---|---|
| 1 | 22 | spring clamp (`o-spring-clamp`, TEST, other) | other 0.71 ✔ | doors d0 | mixed ✔ |
| 2 | 72 | small cardboard box (`o-small-cardbox`, other) | other 0.69 ✔ | doors d1 | mixed ✔ |
| 3 | 90 | clear PET bottle, blue label, **pink cap** (plastic) | plastic 0.83 ✔ | ACT c0, 6.0 s | plastic bin ✔ |
| 4 | 108 | **white cylinder** (white on a white tray; not identified, other) | **YOLO found nothing** (“occupied, no box”) | doors d2, d3 | falls in the first door drop; second drop was empty |
| 5 | 127 | white cylinder again (thrown a second time) | other 0.71 ✔ | doors d4 | mixed ✔ |
| 6 | 151 | black USB cable coil (other) | other 0.94 ✔ | doors d5 | mixed ✔ |
| 7 | 161 | **blue bottle cap** (`c-light-blue`, plastic; one cap, detected twice at first because it was rolling) | plastic 0.69 / 0.75 / 0.95 ✔ | ACT c1–c4, 4 tries, **0 picks**, then doors d6 | plastic item ends in mixed (safe) |
| 8 | 279 | gold/beige cosmetic bottle (plastic) | plastic 0.86 ✔ | ACT c5, 6.6 s | plastic bin ✔ |
| 9 | 305 | crushed **HELL** can, yellow/black (`m-hell-peach-lemon`, TEST, metal) | metal 0.97 ✔ | ACT c6, 8.2 s | metal bin ✔ |
| 10 | 323 | tiny debris on the tray after the gold bottle | “occupied, no box” | doors d7, d8 | nothing really dropped |
| 11 | 341 | crumpled paper leaflet (not in library, other) | other 0.44 → *low confidence (plastic 0.44 < 0.6)* ✔ | doors d9 | mixed ✔ |
| 12 | 373 | crumpled transparent **Morshynska** bottle (plastic) | plastic 0.95 / 0.83 / 0.92 ✔ | ACT c7–c9, grasped each time, **jammed each time** | run aborted |

### Narrative

**Start (t=22–72).** Spring clamp and cardboard box are `other` and fall through the doors. The tray before and after the door cycle is in the sheet.

![Clamp, box, first bottle and the white cylinder](img/r2_01_clamp_box_bottle_cylinder.jpg)

**White cylinder that YOLO cannot see (t=105–135).** After the pink-cap bottle was sorted, a white cylinder landed on the white tray. The change detector
saw the tray was "occupied" (`changed 0.0059`) but YOLO produced **no box**, so the pipeline did what it is designed to do: open the doors anyway. In the sheet the white cylinder is nearly invisible at t=108,
falls in the first door cycle (t=111, you can see it in the dark mixed-bin opening) and the **second door cycle is empty** (`in_a_row 2`), after which `reference_refreshed` re-takes the empty-tray picture. A moment later
a white cylinder is on the tray again (t=128) and this time YOLO finds it (0.71 → other).

![White cylinder missed by YOLO](img/r2_02_white_cylinder_yolo_miss.jpg)

**The blue cap (t=161–266): four ACT tries, zero picks.**
* c1 (t=161): the cap had just been thrown and was **still rolling** (blurred in the first frame). The pipeline classified it and aimed ACT at where it had been; ACT hovered for the full 20 s, carried an empty gripper to the plastic bin (`timeout_carry`, `sorted (maybe)`) and the pipeline logged `sort_confirmed` because the *original box* was empty — but the cap had only rolled to the lower-left corner and was still on the tray. **That `sort_confirmed` is a false confirmation.**
* c2 (t=192, grasp 13.4 s): the arm reaches the cap (it is visible at the edge of the wrist view next to the fingers) and closes to 4.7 (`closed`) — nothing held, cap still there.
* c3 (t=216): 20 s timeout again.
* c4 (t=247): `closed` again → third `carried_nothing` → `gave_up` → doors (d6, t=266) → the cap goes to the mixed bin.
The cap is small and low (a bottle cap, ~3 cm across): the wrist camera sees it but the fingers do not close around it.

![Cap, first attempt: still rolling](img/r2_03_cap_c1_rolling_cap.jpg)
![Cap attempts c1–c4](img/r2_04_cap_attempts_c1-c4.jpg)

**Gold bottle, HELL can, leaflet (t=278–345).** The gold bottle (c5) and the crushed HELL can (c6) are picked on the first try (6.6 s and 8.2 s) and released over the correct bins. After the can a tiny
speck stays on the tray (visible as a pale dot at t=291–325) and triggers two **phantom door cycles** (d7, d8, no box found) before `reference_refreshed`.
The crumpled paper leaflet that comes next is correctly `other` (the classifier's *top* class was plastic at 0.44, which is exactly why a confidence floor is useful).

![Gold bottle, HELL can, door cycles, leaflet](img/r2_05_gold_bottle_hell_can_leaflet.jpg)

**The Morshynska bottle and the jam (t=373–432).** At 15:21:17 a door cycle was triggered by "occupied, no box" (the transparent bottle was not detected on the first look), 11 s later YOLO
finds the bottle and the classifier says plastic 0.95. Then:

| try | t | what happens |
|---|---|---|
| c7 | 373 | ACT grasps the bottle (`blocked`, load 500, 7.9 s). During the carry the log reports `arm_short shoulder_lift 13.0°` and then `jammed: elbow_flex is 16° behind the command after 3 s`. The state machine goes to **RECOVER**, the arm lets the bottle fall back on the tray. |
| c8 | 394 | same: grasp 7.3 s, `arm_short 10.2°`, `jammed` → RECOVER |
| c9 | 415 | same: grasp 7.2 s, `arm_short 10.5°`, third `jammed` in a row → `MoveError`, the run ends |

The close-up shows the gripper holding the bottle at its neck end while the long, crumpled bottle body lies against the lower rim of the tray; the arm cannot raise it and elbow_flex falls behind the command.
The grasp itself was fine three times in a row; it is the *lift* that fails. This is a repeatable edge case (long, floppy, transparent PET bottle lying at the far side of the tray) and the pipeline's safety stop did exactly what it should.

![Jam, cycle c7](img/r2_06_jam_cycle_c7.jpg)
![Jam, close-up t=383–394](img/r2_07_jam_closeup_t383-394.jpg)

### Verdict run 2

* **Classification:** 10 of 10 classified items were right (plastic bottle, gold bottle, cap, crumpled bottle: plastic; HELL can: metal; clamp, box, cable, white cylinder, leaflet: other). Two confidence values were uncomfortably low but on the right side (leaflet 0.44 vs. threshold, cap 0.69). **But the detector missed two transparent/white items** and a speck produced two empty door cycles.
* **ACT:** isolated bottle/can: 3/3. Small cap: 0/4. Long transparent bottle: grasp 3/3 but the lift jammed 3/3.
* **Pipeline:** false `sort_confirmed` for the rolling cap; settle time too short for a rolling item; the safety stop after three consecutive jams worked.

---

## 5. Run 3 — 15:23:50, 26 s — aborted by the operator

The pipeline started (`ready`, reference taken at 15:24:07) and the operator pressed stop at 15:24:15 before any item was thrown. Only the first 5.7 s were saved in `showcase.mp4`.

![Run 3, empty tray](img/still_r3_empty_tray_t3.jpg)

Nothing to evaluate.

---

## 6. Run 4 — 15:24:40, 380 s

10 items: 4 picked by ACT, 6 door drops (5 classifier decisions + 1 after a give-up on a cap), 11 ACT cycles (4 clean picks). All crops: [crop sheet](img/r4_00_classifier_crops.jpg).

![Run 4 classifier crops](img/r4_00_classifier_crops.jpg)

| # | t (s) | item (truth) | classifier | route | result |
|---|---|---|---|---|---|
| 1 | 24 | **white detergent jug** with yellow lemon label (plastic) | plastic 0.95 ✔ | ACT c0, 8.5 s | plastic bin ✔ |
| 2 | 43 | second white jug of the same kind (plastic) | plastic 0.96 ✔ | ACT c1, 8.1 s | plastic bin ✔ |
| 3 | 71 | blue 3D-printed ring/frame = **`p-handle-blue`** (plastic) | plastic 0.70 ✔ → on the next look *other 0.51 (low confidence)* | ACT c2: closed on nothing; then doors d0 | mixed (safe) |
| 4 | 99 | red/purple crumpled wrapper (not in library, other) | other (*plastic 0.60 < 0.6*, one hundredth below the floor) ✔ | doors d1 | mixed ✔ |
| 5 | 112 | crumpled clear PET bottle without label (plastic) | **other** (plastic 0.42) ✘ safe miss | doors d2 | mixed (safe) |
| 6 | 124 | purple shampoo bottle (plastic) | **other** (plastic 0.40) ✘ safe miss | doors d3 | mixed (safe) |
| 7 | 142 | clear PET bottle, black **1886/Medenici** label (plastic) | plastic 0.79 ✔ | ACT c3, 7.3 s | plastic bin ✔ |
| 8 | 168 | **Mojo** lemonade bottle (`p-mojo`, TEST, plastic) | **other** (metal 0.49 < 0.6) ✘ safe miss | doors d4 | mixed (safe) |
| 9 | 184 | crushed **HELL** can, yellow/black (`m-hell-peach-lemon`, TEST, metal) | metal 0.98 ✔ | ACT c4 (20 s, failed) then **c5** (8.8 s) | metal bin ✔ on the 2nd try |
| 10 | 242 | blue cap at the near edge of the tray (`c-light-blue`, plastic) | plastic 0.98 / 0.81 / 0.91 / 0.92 ✔ | ACT c6–c10, **0 picks**, gave up → doors d5 | mixed (safe) |

### Narrative

**Jugs (c0, c1) and the blue ring (c2, t=24–90).** Both big white jugs are picked cleanly. After c0 the first jug is visible at the left opening (it has been released over the bin).
The blue ring is a flat frame; ACT goes down on it, the gripper closes to 1.8 (nothing between the fingers), `sorted (maybe)` is logged, and the ring is still on the tray when the arm returns (rotated by the gripper). The second look says *other* (plastic 0.51) and the doors take it.

![Jugs and blue ring](img/r4_01_jugs_blue_ring.jpg)

**Wrapper, crumpled bottle, purple bottle, 1886 bottle (t=97–158).** Four door/ACT cycles in a row show the classifier's conservative behaviour: the soft wrapper is correctly `other` (0.60 — exactly at the threshold, on the "other" side by rounding),
the **transparent crumpled bottle (0.42) and the purple shampoo bottle (0.40) are plastic items that the classifier did not dare to call plastic**, so the doors take them. The 1886 bottle that follows is picked (c3). After its release a bottle stays visible at the
left bin opening until the end of the run: see the [still at t=158 s](img/still_r4_plastic_bin_mouth_bottle_t158.jpg) — the plastic bin appears full at its mouth.

![Wrapper, clear bottle, purple bottle, 1886 bottle](img/r4_02_wrapper_bottles_purple_1886.jpg)
![Plastic bin mouth, t=158](img/still_r4_plastic_bin_mouth_bottle_t158.jpg)

**Mojo bottle, HELL can, first cap (t=166–271).** The Mojo bottle (a held-out TEST object) is a green/yellow PET bottle with a large print; the probe's **top class was metal at 0.49**, below the floor, so *other*, and the doors take it (had the score been 0.6 or more it would have been a wrong-class error). The crushed HELL can needs **two tries**: the
first cycle (c4) hovers and grasps for the full 20 s without a grasp (`peak_load 228`, gripper around the lower part of the can), the restart (c5) grasps it in 8.8 s and carries it to the metal bin. Then a blue cap appears near the lower edge.

![Mojo, HELL can, first cap](img/r4_03_mojo_hell_can_first_cap.jpg)

**The cap (t=242–376, 5 ACT cycles).** c6: the log says `blocked, load 500` after 19 s — but at the bin the cap is still on the tray ([sheet, row c6](img/r4_03_mojo_hell_can_first_cap.jpg)): a false "grasp". Then c7 (20 s, failed), c8 (17.7 s, `closed`), c9 (failed), c10 (`closed`) → `gave_up` after the third attempt → doors (t=369) → cap in the mixed bin.
**Elapsed: ~135 s for one cap.**

![Cap attempts and door](img/r4_04_cap_attempts_c8-c10_door.jpg)

### Verdict run 4

* **Classification:** 7 right (jug, jug, wrapper, 1886 bottle, HELL can, cap, and the ring on its first look — on the second look it dropped to *other*), **3 safe misses** (clear bottle, purple bottle, Mojo bottle — all plastic, top-class scores 0.40–0.49), **0 wrong**. The three misses are the same failure mode: crumpled/transparent or heavily printed plastic gets a low plastic score.
* **ACT:** isolated bottles/jugs and the can: 4 clean picks (3 on the first try, the can on the 2nd). Flat items (ring, cap): 0/6. One false `blocked`/load-500 grasp (cap).
* **Pipeline:** the retry logic worked as designed (2nd try for the can; after 3 failed tries on the cap → doors).

---

## 7. Run 5 — 15:33:48, 1218 s — the stress test

The longest run (20 min): the operator throws several items at once, items on top of each other, and 3 caps. **37 ACT cycles, 20 door drops, 72 classifications.**
The crops are in three sheets: [1–24](img/r5_00a_classifier_crops_1-24.jpg), [25–56](img/r5_00b_classifier_crops_25-56.jpg), [57–72](img/r5_00c_classifier_crops_57-72.jpg).

![Run 5 classifier crops 1–24](img/r5_00a_classifier_crops_1-24.jpg)
![Run 5 classifier crops 25–56](img/r5_00b_classifier_crops_25-56.jpg)
![Run 5 classifier crops 57–72](img/r5_00c_classifier_crops_57-72.jpg)

Phases (video time):

| t (s) | phase | outcome in one line |
|---|---|---|
| 25–77 | two PET bottles side by side | 3 cycles: 2 picked, 1 miss (see below) |
| 84 | HELL Classic can | picked ✔ |
| 109–159 | two cans (Monster Juice + crushed HELL) in one scene | 2 cycles: both removed ✔ (first took the Monster, second the HELL) |
| 164–207 | green cable box, then box + bottle, then bottle + HELL can | 3 door drops (d0, d1, d2); d1 and d2 took a plastic bottle and a can along |
| 228–296 | bottles + cable box tangle | c6 ✔ (one bottle), c7, c8 ✘, then d3 (doors) |
| 298–361 | **"Sex on the beach" bottle** | classified **metal** ✘; ACT 2 tries, 0 lifts; finally other → d4 |
| 364–558 | **3 caps** (blue, yellow, green) | 7 ACT cycles, **0 picks**, 3 give-ups, d5 takes all three |
| 561 | grey socks (pair) | other 0.91 → d6 ✔ |
| 586–621 | MAXIMUS can with a sock on top | c18 slipped, c19 picks **can + sock** → both to the **metal** bin ✘ |
| 641–731 | bottle + sock, then sock alone | d7, c20–c22 (bottle picked at 3rd try), sock stuck at the top edge → d8, d9, reference refreshed |
| 737–818 | red can under a sock | c23, c24 carry the **socks** to the metal bin ✘; c25 finally picks the can |
| 819–835 | after c25 | 2 phantom door cycles (d10, d11) |
| 839–938 | pile of four cans | c26 slipped, c27 removed one, c28/c29 nothing, gave up → d12 drops 3 cans |
| 953–1023 | pile of three PET bottles | c30–c32 no net removal, gave up → d13 |
| 1024–1041 | single Karpatska bottle | c33 ✔ |
| 1042–1058 | after c33 | 2 phantom door cycles (d14, d15) |
| 1066–1082 | white cream bottle | c34 ✔ |
| 1093 | crumpled white tissue | other 0.60 → d16 ✔ |
| 1124–1157 | white + gold cosmetic bottles | c35 ✔ (white), c36 ✔ (gold) |
| 1164 | gold crushed can + Medenici bottle in one box | other (metal 0.50) → d17 (both dropped) |
| 1188–1205 | white box, terminal-block box | other 0.92 / 0.74 → d18, d19 ✔ |

### 7.1 Two bottles and a can (t=24–101)

Two PET bottles lie side by side (the 1886 bottle and a bottle with a blue/white label). YOLO draws **one box around both** (`item 0.83`), the classifier says plastic 0.95.
c0 picks the blue-label bottle (the log says `closed`, load 220 — the bottle is thin and crumpled — and then `carried_nothing`, because the *other* bottle is still where the old box was: a false alarm).
c1 grasps at the right place but the gripper closes on nothing (gripper 2.4): the 1886 bottle stays (rotated). c2 picks it (blocked, load 500). Then a HELL Classic can is picked on the first try (c3, 7.8 s).

![Two bottles (c0–c2) and HELL Classic (c3)](img/r5_01_two_bottles_c0-c2_and_hell_c3.jpg)

### 7.2 Two cans, then cable boxes (t=109–207)

Monster Juice + crushed HELL side by side: YOLO boxes both together (metal 0.98). c4 runs the 20 s grasp timeout, carries something anyway and at the bin the Monster is gone, the HELL remains (the arm took one can, see the [still at t=109](img/still_r5_two_cans_t109.jpg)).
c5 takes the HELL (9.1 s) — the tray is empty. Two items in one box worked here because both were metal.
Then a green cable box (`o-fast-charge-cable-box`, other 0.83) is dropped by the doors (d0), a cable box together with a bottle with a pink cap (`other` 0.59, d1) and a bottle + HELL can (`other`, metal 0.54, d2) — **the last two door drops took a plastic bottle and a metal can into the mixed bin along with the box** because the classifier saw one crop with several items.

![c4, c5, door d0, d1](img/r5_02_two_cans_c4-c5_cable_box_d0-d1.jpg)
![Two cans at t=109](img/still_r5_two_cans_t109.jpg)

### 7.3 Bottles tangled with the cable box (t=200–296)

d2 (t=203): a bottle + HELL can are dropped together. Then bottle, pink-cap bottle and the cable box form a tangle: c6 removes the Karpatska bottle (partial success, 9.6 s), c7 and c8 (grasp `closed` 1.8/1.9) do not remove the pink-cap bottle, which ends up leaning on the cable box, so the pipeline sees one `other` object and d3 drops both.

![d2, c6–c8](img/r5_03_d2_c6_c7_c8_bottle_cable_box.jpg)

### 7.4 The "Sex on the beach" bottle — the one real classifier error (t=298–361)

A plastic bottle crushed flat and wrapped in a red-yellow printed shrink sleeve ("… on the beach"). YOLO boxes it (0.83) and the classifier says **metal 0.75 / 0.76** (it looks like a crushed can; the clear bottle neck is visible at the bottom, see the still).
This is the single case in the whole day where a metal/plastic decision was wrong. ACT went for it twice — c9 (closed, nothing lifted) and c10 (20 s timeout) — and carried nothing; on the third look the score fell to metal 0.58 < 0.6 → **other** → doors (d4) and the bottle ended in the mixed bin.
**Had ACT lifted it, it would have gone into the metal bin.**

![Beach bottle: c9, c10, d4](img/r5_04_d3_beach_bottle_c9_c10_d4.jpg)
![Beach bottle with the YOLO box (CLASSIFY, t=319)](img/still_r5_beach_bottle_box_t319.jpg)

### 7.5 Three caps — 188 s, 7 attempts, 0 picks (t=363–558)

A green, a yellow and a blue cap lie on the tray (YOLO sees all three, classifier plastic 0.66–0.99 — **the classification is right every time**). The pipeline works on one cap at a time and gives up on each after about three tries (targets from the log: the blue cap in c11–c13, the yellow cap in c14–c16, the green cap in c17); the doors only open when nothing else is left:

| cycle | t | result |
|---|---|---|
| c11 | 363 | 20 s, no grasp |
| c12 | 386 | 20 s, no grasp |
| c13 | 409 | 20 s timeout, carried nothing → gave up on the blue cap |
| c14 | 439 | 20 s timeout, carried nothing |
| c15 | 471 | 20 s timeout |
| c16 | 502 | 20 s, no grasp → gave up on the yellow cap |
| c17 | 529 | `closed` after 11 s, nothing lifted → gave up on the green cap → doors d5 take all three caps |

In the wrist view the arm approaches the cap, hovers over it and does not close properly; in every release frame all three caps are exactly where they were. In c17 the arm even goes through the whole carry to the bin and the caps are unchanged.

![Caps c11–c15 (YOLO boxes drawn)](img/r5_05_three_caps_c11-c15.jpg)
![Caps c16, c17, doors, then the socks](img/r5_06_three_caps_c16_c17_door_socks.jpg)
![Three caps at t=363 with the YOLO boxes](img/still_r5_three_caps_t363.jpg)

### 7.6 Socks — the contamination events (t=561–818)

* **t=561** a pair of grey socks lands on the tray: other 0.91 → d6 → doors, tray empty ✔.
* **t=586–621** a MAXIMUS can with a sock lying over it. c18: grasp detected, then **slipped**. c19 (12 s): the arm picks up the can **with the sock draped over it**: the six-frame sheet shows the sock hanging from the gripper during CARRY (t=616) and the can with the sock going toward the **metal** opening. The sock (class other) was delivered into the metal bin together with the can.

![MAXIMUS can and sock (c18–c20)](img/r5_07_maximus_can_sock_c18-c20.jpg)
![Sock carried with the can, t=604–621](img/r5_08_sock_carried_with_can_t604-621.jpg)

* **t=641–731** a bottle + sock: `other` (plastic 0.56) → d7 drops both. Next a Karpatska bottle + the second sock: ACT picks the bottle on the **third** try (c20 and c21 close on nothing, c22 `blocked 500`). The sock is left on the tray, **half hanging over the top edge of the tray under the arm**; the classifier says other (0.69, 0.73) and the doors open **twice (d8, d9) but the sock is still there afterwards** (the frames at t=719–730 show it hanging in the same place). Then `reference_refreshed` (t≈727): the empty-tray reference now contains the sock.

![Bottle + sock (c21, c22), doors d8](img/r5_09_bottle_sock_c21-c23.jpg)

* **t=737–818** a red HELL-type can is thrown next to the sock. The classifier looks at can + sock and says metal 0.90. **c23 and c24 (20 s timeouts) pick up the sock, not the can** (the six-frame sheet at t=748–770 shows the sock in the gripper while the can stays on the tray) and release it over the **metal bin**. c25 finally takes the can (10.6 s, load 200).

![c23: sock in the gripper, can stays](img/r5_10_sock_carried_alone_c23_t748-770.jpg)
![c24, c25, d9, c26](img/r5_11_c24_c25_d9_c26_cans.jpg)

**Net result: three socks/sock-pieces went into the metal bin (c19, c23, c24)** — the worst observed outcome of the day, and not a classifier error: the classification (metal for the can) was right, but ACT grabbed whatever lay on top.

### 7.7 Pile of four cans (t=839–938)

Three HELL cans and a Monster Juice can lie in a pile. The classifier says metal 0.99 for every look (correct). c26: `slipped` + `arm_short`; c27 (20 s timeout) removes one can (4 → 3 cans); c28 and c29 (both `closed`) change nothing visible — the cans are shifted but three are still on the tray;
after the third failed try the pipeline gives up and **d12 drops the three remaining cans (metal, 0.99) into the mixed bin**. (Two door cycles for phantom "occupied" followed the c25 pick at t=819 and t=827: d10, d11.)

![Cans c27–c29 and d12](img/r5_12_can_pile_c27-c29_d12.jpg)
![Pile of cans, t=886](img/still_r5_can_pile_t886.jpg)

### 7.8 Pile of three PET bottles (t=953–1023) and single bottles

c30, c31, c32 each close the gripper completely (`closed`, 2.6–3.3) with a pile of three bottles (Karpatska, 1886, clear): no net removal visible, `gave_up`, d13 drops what is left (plastic 0.95 in the log). A new single Karpatska bottle is thrown at t=1024 and **c33 picks it on the first try**
(7.9 s). After c33 two phantom door cycles (d14, d15) and a `reference_refreshed` follow with an apparently empty tray. c34 (white cream bottle with blue/yellow label, `arm_short` 5.6°, 7.2 s) ✔.

![Bottle pile c30–c33](img/r5_13_bottle_pile_c30-c33.jpg)

### 7.9 End of the run (t=1093–1205)

* t=1093 crumpled white tissue → other (0.60) → d16 ✔.
* t=1124 white cosmetic bottle + gold perfume-type bottle: two YOLO boxes (0.77 / 0.83). c35 (6.4 s) takes the white bottle first (the logged target box was the gold bottle's; the arm took its neighbour), c36 (7.4 s) the gold bottle — both ✔ and both released over the plastic bin.
* t=1164 a crushed gold can and the Medenici bottle land touching each other: the classifier looks at one box and says other (metal 0.50 < 0.6) → d17 drops **both** (a metal can and a plastic bottle into the mixed bin) ([still](img/still_r5_two_items_one_box_t1166.jpg)).
* t=1188 and t=1197: a white box and a terminal-block box → other 0.92 / 0.74 → d18, d19 ✔.

![White and gold bottles, tissue](img/r5_14_white_gold_bottles_c34-c36_tissue.jpg)
![Doors d13, d14, d17, d18](img/r5_15_doors_d13_d14_d17_d18.jpg)
![Two items in one box](img/still_r5_two_items_one_box_t1166.jpg)

### Verdict run 5

* **Classification:** 72 classifications. Every single-item metal/plastic/cap decision was right **except the "beach" bottle (metal 0.75/0.76, wrong)**. Multi-item boxes are the main weakness: 5 door drops (d1, d2, d3, d7, d17) sent a metal or plastic item into the mixed bin together with an `other` item (or a different material) because one YOLO box contained several objects.
* **ACT:** about 14 of 37 cycles removed the intended item (c0, c2, c3, c4 partly, c5, c6 partly, c19 with a sock, c22, c25, c27, c33–c36). Isolated items: 5/5. Caps 0/7, "beach" bottle 0/2, can pile 1/4, bottle pile 0/3, socks on cans: 3 cycles carried a sock into the metal bin.
* **Pipeline:** the retry/give-up/door chain keeps the arm from endless loops, but a failed item costs 60–190 s; one sock was absorbed into the reference.

---

## 8. Classification review (all runs)

### Decisions per run (from the pipeline logs)

| run | classifications | plastic | metal | other | “occupied, no box” | empty tray |
|---|---|---|---|---|---|---|
| 1 | 19 | 2 | 4 | 4 | 0 | 9 |
| 2 | 30 | 11 | 1 | 5 | 5 | 9 |
| 4 | 23 | 8 | 1 | 5 | 0 | 9 |
| 5 | 72 | 36 | 15 | 14 | 4 | 17 |

(Counts of item crops: a classification event can contain several boxes. “empty tray” = the verification look after a cycle.)
Reason strings: run 5 had 51 `ok`, 10 `closest to other`, 4 `low confidence`; run 4 had 9 `ok` and **5 `low confidence`** (the conservative floor at work).

### Single-item metal/plastic decisions (what matters for the bins)

| result | count | which |
|---|---|---|
| right class, above the floor | ≈ 32 items | all isolated cans, jugs, bottles and caps except the ones below |
| **safe miss** (true plastic/metal → other) | **5** | 1886 bottle 0.53 (run 1), clear crumpled bottle 0.42 (run 4), purple shampoo bottle 0.40 (run 4), Mojo bottle `p-mojo` 0.49 (run 4), "beach" bottle on its 3rd look (run 5) |
| **wrong class** | **1** | "Sex on the beach" bottle: plastic → **metal 0.75 / 0.76** (run 5) |
| `other` items correctly rejected | all (clamp, box, cable, cylinder, ring (paper), ball, hair tie, wrapper, leaflet, tissue, socks, boxes) | the `other` class was never wrong on a clean item |

* **Wrong-class rate of the classifier: 1 decision out of ~38 single-item metal/plastic decisions, and it never reached a bin.**
* **Safe-miss rate: 5 of ~38** (≈ 13 %): crumpled/transparent PET bottles and strongly printed bottles; they cost yield, not safety. (The `min_confidence 0.60` floor is why the "beach" bottle and the leaflet were not a bigger problem.)
* **Multi-item crops**: when YOLO's box contains two objects (cable box + bottle, can + bottle, sock + bottle, gold can + bottle) the result is almost always `other`, and the doors then drop all of it. That is safe but it destroys the sorting benefit: 5 events in run 5.
* **Confidence near the threshold** was seen several times: 0.62 (white bottle, right), 0.60 (wrapper, rounded to other, right), 0.59 (cable box + bottle), 0.64 (bottle, right). Nothing wrong came from it today.
* **Caps** are classified correctly every time (plastic 0.66–0.99, about 30 cap crops over the three runs).
* Detector (YOLO): it found the items at the first look almost every time; it missed a white cylinder and a transparent crumpled bottle once each, and 9 door cycles were triggered by "occupied" with no box at all.
* The **Mojo bottle's top class was metal (0.49)**; it was only the 0.6 floor that kept it from being a wrong-class decision.

---

## 9. ACT review (all runs)

64 ACT cycles. The distribution is very uneven:

| scene type | cycles | removed the intended item | comment |
|---|---|---|---|
| isolated bottle / can / jug (one item, empty tray around it) | 19 | **18** | 5–10 s grasp phase, cycle ≈ 16.5 s; the one failure (crushed HELL can, run 4) worked on the retry |
| two items side by side, separated | 9 | 6 | run 5 c0, c2, c4, c6 (one of two each), c35, c36; failures c1, c7, c8 |
| pile / entangled (cans, bottles, cable box, socks) | 14 | 3 | the arm moves items around; 3 times it took a sock (one of those together with the can) |
| **bottle caps** | **16** | **0** | all 5 caps ended in the doors |
| flat ring (`p-handle-blue`) | 1 | 0 | gripper closed on nothing |
| crushed bottle in a printed sleeve ("beach") | 2 | 0 | closed on nothing, then 20 s timeout |
| long crumpled bottle at the far side | 3 | 0 | grasp 3/3, lift jammed 3/3 (run 2 abort) |
| **total** | **64** | **27 (42 %)** | |

Timing:
* **Successful cycle:** HOVER 2.6 s + GRASP 5–10 s (mean ≈ 8 s) + CARRY ≈ 3 s + RELEASE ≈ 1.8 s + HOME ≈ 1.6 s ≈ **16–18 s**.
* **Failed cycle:** the grasp phase runs to the **20 s timeout** → 25–30 s per attempt; three attempts + give-up ≈ 80–100 s per item (cap in run 4: ~135 s, caps in run 5: 188 s).
* **Door drop:** 7.6 s.

What worked: isolated cans (metal) in every orientation (lying, tilted, near the arm's home position), jugs and 1.5 L-type PET bottles, thin crushed cans, small cosmetic bottles (white tube, gold bottle), single items next to each other if the gap is clear.
What failed: caps, flat/low items, long floppy bottles at the far rim (lift jam), anything lying on top of something else, piles.

**Against the training data** (0.3–0.5): all 6 cycles on objects with `pick_v2` episodes succeeded (HELL Classic, dry-shampoo can, the blue-label and the white teal-cap bottle, in single or two-item scenes); on the 58 cycles with unseen objects 21 succeeded (36 %), 5 of 10 on held-out `TEST` objects. Unseen isolated bottles, cans and jugs (not counting the ring, the crumpled Morshynska and the printed-sleeve bottle) were picked 15 of 17 times, so ACT generalises to new single items of the trained kinds; it fails on caps (0 / 16, only the dark-blue Fanta cap is trained) and on piles, neither of which can be blamed on the tray position, since every target was within 60 px of a training start.

Two failure *signatures* worth knowing (both from the logs):
* `grasp failed` / `timeout_carry` — ACT hovers without ever closing (typical for caps and piles). The pipeline waits the full 20 s for each.
* `grasp closed` (gripper < 6) — ACT closed on nothing; the pipeline carries an empty gripper to the bin, then retries.
Both are cheap for the arm but expensive in time. ACT's *position* was usually right (the wrist views show the gripper above the item); what fails is the closing / lifting of thin or soft items.

---

## 10. Pipeline/hardware observations

1. **Phantom door cycles:** 9 times the change detector said "occupied" while YOLO found no box (run 2: d2, d3, d7, d8, d10; run 5: d10, d11, d14, d15). Each costs two door cycles (≈ 16 s) and ends with a `reference_refreshed`. Causes seen: a white item on a white tray, a transparent bottle, a tiny speck; in run 5 the frames after d10 and d14 show an apparently empty tray.
2. **`sort_confirmed` false positive** (run 2, c1): the check looks at the original box; a rolling cap left the box and the check passed although the cap was still on the tray.
3. **Settle time for rolling items** (run 2): the cap was targeted while still rolling.
4. **Reference contamination** (run 5, t≈731): an item hanging over the tray's top edge was absorbed into the empty-tray reference, and the next cycles worked around a sock that should have been removed.
5. **`never_settled`** (8 s waits) happened twice (run 2 at 15:20:22, run 5 at 15:52:32); the pipeline continued normally.
6. **Arm warnings:** `arm_short` appeared 6 times (elbow_flex 5.6–7.3° in runs 1 and 5, shoulder_lift 10–13° in the three run-2 jams) and `slipped` twice (run 5, c18 and c26). Only the three run-2 events escalated (`jammed` → RECOVER → `MoveError`).
7. **Plastic bin level:** a bottle remains at the left opening from run 4 t≈155 s on. Empty the bins before the next long run.
8. **Operator behaviour that stressed the pipeline on purpose:** items thrown while the arm is returning (many times), items lying across each other, socks and boxes. The state machine coped, but the "one box = one item" assumption does not hold for them.

---

## 11. Suggestions

1. **Caps:** ACT cannot pick them (0/16). Options: route anything YOLO/DINO sees as a cap straight to the doors (the classification is already reliable), or record more cap demonstrations with the gripper nearly closed; do **not** let the pipeline spend 3 × 25 s on them.
2. **Items on top of items (socks on cans), piles:** add a guard so that a crop with more than one object or with a `sock`-like soft item is dropped through the doors instead of being sent to ACT; or detect `other` objects inside a metal/plastic crop.
3. **`closed` verdict:** treat `closed` less as "nothing grasped" and more as a hint; use the verification look after the cycle (as the pipeline already does) and fix the false `carried_nothing` when a second item is still in the old box (run 5, c0).
4. **Settle check for rolling items:** require two consecutive identical boxes before targeting (run 2 cap).
5. **Reference update:** do not refresh the reference while something sticks out at the edge of the tray (run 5 sock).
6. **Long transparent bottle jam:** add a lower/closer approach or let the pipeline rotate the grasp, or send such a bottle through the doors after the first jam instead of three retries.
7. **Classifier:** the only error is a printed-sleeve bottle; adding a few crushed-sleeve plastic bottles to the gallery would cover it. Safe misses (crumpled transparent bottles, the Mojo bottle) could be reduced with more such samples; do not lower `min_confidence` below 0.6 (the wrong "beach" bottle was 0.75).
8. **Check the plastic bin before the next run** (bottle at the mouth, run 4).

---

## Appendix: every ACT cycle and every door drop

Columns added for the training check: *seen by ACT* (the object has `pick_v2` episodes), *scene* (1 = one object on the tray, N = several), *class / grasp / bin* (right class sent to ACT, the intended item left the tray, released over the bin of its true class with nothing else), **full** (all three), and the distance in camera pixels from the target box centre to the nearest training start of the same kind (caps against caps) and the number of training episodes within 60 px. For piles and multi-item boxes the box centre is not an item position.

Wall clock = `info.json: started_at` + video time. “Pipeline verdict” is what the pipeline log says; the narrative above says where the video differs.

### Run 1 — ACT cycles (`box_20261215_144646`)

| cycle | wall clock | video t (s) | target class | grasp phase | pipeline verdict | item (truth) | seen by ACT | scene | class | grasp | bin | **full** | nearest training start (px) / # within 60 px |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| c0 | 14:47:45 | 32 | plastic | 7.1 s | grasp detected by blocked (gripper 6.8, load 312); sorted | clear bottle, blue/white label | ✔ (p-blue-label) | 1 | ✔ | ✔ | ✔ | **✔** | 3 / 130 |
| c1 | 14:48:06 | 53 | metal | 9.7 s | grasp detected by blocked (gripper 8.8, load 408); sorted | HELL goji-berry can | ✘ (m-hell-goji-berry: in library, no episodes (sibling Hell Classic trained)) | 1 | ✔ | ✔ | ✔ | **✔** | 2 / 106 |
| c2 | 14:48:26 | 72 | plastic | 5.2 s | grasp detected by blocked (gripper 22.9, load 500); sorted | white bottle, teal cap | ✔ (p-keratine-lpp-shampoo) | 1 | ✔ | ✔ | ✔ | **✔** | 1 / 49 |
| c3 | 14:48:57 | 104 | metal | 8.8 s | grasp detected by closed (gripper 2.2, load 96); sorted (unconfirmed) | crushed pink Red Bull can | ✘ (not trained) | 1 | ✔ | ✔ | ✔ | **✔** | 1 / 116 |
| c4 | 14:49:40 | 146 | metal | 6.6 s | grasp detected by blocked (gripper 33.6, load 500); arm_short; sorted | orange can | ✘ (m-orange-tall: in library, no episodes) | 1 | ✔ | ✔ | ✔ | **✔** | 6 / 88 |
| c5 | 14:50:05 | 171 | metal | 6.3 s | grasp detected by blocked (gripper 26.2, load 500); sorted | dry-shampoo spray can | ✔ (m-dry-shampoo) | 1 | ✔ | ✔ | ✔ | **✔** | 8 / 74 |

### Run 1 — door drops

| door | wall clock | video t (s) | what the classifier decided just before |
|---|---|---|---|
| d0 | 14:47:34 | 21 | other — low confidence (plastic 0.53 < 0.6) |
| d1 | 14:48:44 | 91 | other — closest to other (0.43) |
| d2 | 14:49:18 | 125 | other — closest to other (0.96) |
| d3 | 14:49:28 | 135 | other — closest to other (0.97) |

### Run 2 — ACT cycles (`box_20261215_151506`)

| cycle | wall clock | video t (s) | target class | grasp phase | pipeline verdict | item (truth) | seen by ACT | scene | class | grasp | bin | **full** | nearest training start (px) / # within 60 px |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| c0 | 15:16:47 | 90 | plastic | 6.0 s | grasp detected by blocked (gripper 23.8, load 500); sorted | clear bottle, pink cap | ✘ (not in library) | 1 | ✔ | ✔ | ✔ | **✔** | 1 / 127 |
| c1 | 15:17:58 | 161 | plastic | 20 s | timeout: carried after 20 s without a detected grasp; sorted (unconfirmed) | light-blue cap | ✘ (c-light-blue: no episodes (only the Fanta cap is trained)) | 1 | ✔ | ✘ | ✘ | **✘** | 10 / 6 |
| c2 | 15:18:29 | 192 | plastic | 13.4 s | grasp detected by closed (gripper 4.7, load -44); sorted (unconfirmed); **item still on the tray afterwards** | light-blue cap | ✘ (c-light-blue: no episodes (only the Fanta cap is trained)) | 1 | ✔ | ✘ | ✘ | **✘** | 33 / 3 |
| c3 | 15:18:52 | 216 | plastic | 20 s | timeout: carried after 20 s without a detected grasp; sorted (unconfirmed); **item still on the tray afterwards** | light-blue cap | ✘ (c-light-blue: no episodes (only the Fanta cap is trained)) | 1 | ✔ | ✘ | ✘ | **✘** | 29 / 2 |
| c4 | 15:19:23 | 247 | plastic | 8.9 s | grasp detected by closed (gripper 3.2, load -40); sorted (unconfirmed); **item still on the tray afterwards**; **gave up on this item after 3 tries** | light-blue cap | ✘ (c-light-blue: no episodes (only the Fanta cap is trained)) | 1 | ✔ | ✘ | ✘ | **✘** | 31 / 5 |
| c5 | 15:19:55 | 278 | plastic | 6.6 s | grasp detected by blocked (gripper 27.4, load 500); sorted | gold bottle | ✘ (not in library) | 1 | ✔ | ✔ | ✔ | **✔** | 1 / 139 |
| c6 | 15:20:21 | 305 | metal | 8.2 s | grasp detected by blocked (gripper 13.0, load 500); sorted | crushed HELL peach-lemon can | ✘ (TEST object, held out) | 1 | ✔ | ✔ | ✔ | **✔** | 5 / 142 |
| c7 | 15:21:30 | 373 | plastic | 7.9 s | grasp detected by blocked (gripper 16.8, load 500); **arm jammed** (RECOVER) | crumpled Morshynska bottle | ✘ (p-morshynska: in library, no episodes) | 1 | ✔ | ✘ | ✘ | **✘** | 5 / 113 |
| c8 | 15:21:51 | 394 | plastic | 7.3 s | grasp detected by blocked (gripper 18.0, load 500); **arm jammed** (RECOVER) | crumpled Morshynska bottle | ✘ (p-morshynska: in library, no episodes) | 1 | ✔ | ✘ | ✘ | **✘** | 3 / 127 |
| c9 | 15:22:12 | 415 | plastic | 7.2 s | grasp detected by blocked (gripper 18.0, load 500); **arm jammed** (RECOVER) | crumpled Morshynska bottle | ✘ (p-morshynska: in library, no episodes) | 1 | ✔ | ✘ | ✘ | **✘** | 2 / 135 |

### Run 2 — door drops

| door | wall clock | video t (s) | what the classifier decided just before |
|---|---|---|---|
| d0 | 15:15:38 | 21 | other — closest to other (0.71) |
| d1 | 15:16:28 | 72 | other — closest to other (0.69) |
| d2 | 15:17:02 | 106 | **tray occupied but YOLO found no box** (safety drop) |
| d3 | 15:17:10 | 114 | **tray occupied but YOLO found no box** (safety drop) |
| d4 | 15:17:23 | 127 | other — closest to other (0.71) |
| d5 | 15:17:47 | 151 | other — closest to other (0.94) |
| d6 | 15:19:42 | 266 | plastic — ok (0.73) — **drop after the arm gave up (3 failed tries)** |
| d7 | 15:20:40 | 323 | **tray occupied but YOLO found no box** (safety drop) |
| d8 | 15:20:48 | 331 | **tray occupied but YOLO found no box** (safety drop) |
| d9 | 15:20:57 | 341 | other — low confidence (plastic 0.44 < 0.6) |
| d10 | 15:21:17 | 360 | **tray occupied but YOLO found no box** (safety drop) |

### Run 4 — ACT cycles (`box_20261215_152427`)

| cycle | wall clock | video t (s) | target class | grasp phase | pipeline verdict | item (truth) | seen by ACT | scene | class | grasp | bin | **full** | nearest training start (px) / # within 60 px |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| c0 | 15:25:03 | 24 | plastic | 8.5 s | grasp detected by blocked (gripper 7.4, load 272); sorted | white detergent jug | ✘ (not in library) | 1 | ✔ | ✔ | ✔ | **✔** | 2 / 134 |
| c1 | 15:25:22 | 43 | plastic | 8.1 s | grasp detected by blocked (gripper 8.3, load 480); sorted | white detergent jug | ✘ (not in library) | 1 | ✔ | ✔ | ✔ | **✔** | 7 / 119 |
| c2 | 15:25:50 | 70 | plastic | 8.0 s | grasp detected by closed (gripper 1.8, load 60); sorted (unconfirmed); **item still on the tray afterwards** | blue ring p-handle-blue | ✘ (in library, no episodes) | 1 | ✔ | ✘ | ✘ | **✘** | 2 / 94 |
| c3 | 15:27:01 | 141 | plastic | 7.3 s | grasp detected by blocked (gripper 28.1, load 500); sorted | Medenici/1886 bottle | ✘ (p-1886, TEST object) | 1 | ✔ | ✔ | ✔ | **✔** | 3 / 126 |
| c4 | 15:27:43 | 183 | metal | 20 s | grasp failed (20 s, no grasp detected) | crushed HELL peach-lemon can | ✘ (TEST object) | 1 | ✔ | ✘ | ✘ | **✘** | 4 / 142 |
| c5 | 15:28:06 | 206 | metal | 8.8 s | grasp detected by blocked (gripper 8.2, load 464); sorted | crushed HELL peach-lemon can | ✘ (TEST object) | 1 | ✔ | ✔ | ✔ | **✔** | 4 / 142 |
| c6 | 15:28:41 | 242 | plastic | 19.1 s | grasp detected by blocked (gripper 14.5, load 500); sorted | light-blue cap | ✘ (c-light-blue: no episodes) | 1 | ✔ | ✘ | ✘ | **✘** | 24 / 5 |
| c7 | 15:29:10 | 271 | plastic | 20 s | grasp failed (20 s, no grasp detected) | light-blue cap | ✘ (c-light-blue: no episodes) | 1 | ✔ | ✘ | ✘ | **✘** | 18 / 4 |
| c8 | 15:29:34 | 294 | plastic | 17.7 s | grasp detected by closed (gripper 5.5, load 40); sorted (unconfirmed); **item still on the tray afterwards** | light-blue cap | ✘ (c-light-blue: no episodes) | 1 | ✔ | ✘ | ✘ | **✘** | 18 / 4 |
| c9 | 15:30:01 | 322 | plastic | 20 s | grasp failed (20 s, no grasp detected) | light-blue cap | ✘ (c-light-blue: no episodes) | 1 | ✔ | ✘ | ✘ | **✘** | 27 / 5 |
| c10 | 15:30:25 | 345 | plastic | 13.7 s | grasp detected by closed (gripper 3.7, load -32); sorted (unconfirmed); **item still on the tray afterwards**; **gave up on this item after 3 tries** | light-blue cap | ✘ (c-light-blue: no episodes) | 1 | ✔ | ✘ | ✘ | **✘** | 27 / 5 |

### Run 4 — door drops

| door | wall clock | video t (s) | what the classifier decided just before |
|---|---|---|---|
| d0 | 15:26:08 | 88 | other — low confidence (plastic 0.51 < 0.6) |
| d1 | 15:26:18 | 99 | other — low confidence (plastic 0.60 < 0.6) |
| d2 | 15:26:31 | 112 | other — low confidence (plastic 0.42 < 0.6) |
| d3 | 15:26:43 | 124 | other — low confidence (plastic 0.40 < 0.6) |
| d4 | 15:27:27 | 167 | other — low confidence (metal 0.49 < 0.6) |
| d5 | 15:30:48 | 369 | plastic — ok (0.92) — **drop after the arm gave up (3 failed tries)** |

### Run 5 — ACT cycles (`box_20261215_153335`)

| cycle | wall clock | video t (s) | target class | grasp phase | pipeline verdict | item (truth) | seen by ACT | scene | class | grasp | bin | **full** | nearest training start (px) / # within 60 px |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| c0 | 15:34:12 | 25 | plastic | 8.5 s | grasp detected by closed (gripper 4.7, load 220); sorted (unconfirmed); **item still on the tray afterwards** | blue/white-label bottle (two-bottle scene) | ✔ (p-blue-label (visual match)) | N | ✔ | ✔ | ✔ | **✔** | 1 / 130 |
| c1 | 15:34:30 | 43 | plastic | 8.1 s | grasp detected by closed (gripper 2.4, load 40); sorted (unconfirmed); **item still on the tray afterwards** | Medenici/1886 bottle | ✘ (p-1886, TEST object) | 1 | ✔ | ✘ | ✘ | **✘** | 4 / 65 |
| c2 | 15:34:48 | 60 | plastic | 7.3 s | grasp detected by blocked (gripper 32.1, load 500); sorted | Medenici/1886 bottle | ✘ (p-1886, TEST object) | 1 | ✔ | ✔ | ✔ | **✔** | 2 / 128 |
| c3 | 15:35:11 | 84 | metal | 7.8 s | grasp detected by blocked (gripper 16.4, load 500); sorted | HELL Classic can | ✔ (m-hell-classic) | 1 | ✔ | ✔ | ✔ | **✔** | 4 / 143 |
| c4 | 15:35:36 | 109 | metal | 20 s | timeout: carried after 20 s without a detected grasp; sorted (unconfirmed); **item still on the tray afterwards** | Monster Juice can (+ crushed HELL) | ✘ (in library, no episodes) | N | ✔ | ✔ | ✔ | **✔** | 2 / 125 |
| c5 | 15:36:08 | 140 | metal | 9.1 s | grasp detected by blocked (gripper 25.4, load 200); sorted | crushed HELL peach-lemon can | ✘ (TEST object) | 1 | ✔ | ✔ | ✔ | **✔** | 6 / 74 |
| c6 | 15:37:35 | 228 | plastic | 9.6 s | grasp detected by blocked (gripper 10.2, load 500); sorted | Karpatska bottle (bottles + cable box) | ✘ (not in library) | N | ✔ | ✔ | ✔ | **✔** | 4 / 125 |
| c7 | 15:37:55 | 247 | plastic | 9.3 s | grasp detected by closed (gripper 1.8, load -32); sorted (unconfirmed); **item still on the tray afterwards** | pink-cap bottle (+ cable box) | ✘ (not in library) | N | ✔ | ✘ | ✘ | **✘** | 2 / 124 |
| c8 | 15:38:14 | 267 | plastic | 8.4 s | grasp detected by closed (gripper 1.9, load -20); sorted (unconfirmed); **item still on the tray afterwards** | pink-cap bottle (+ cable box) | ✘ (not in library) | N | ✔ | ✘ | ✘ | **✘** | 6 / 61 |
| c9 | 15:38:46 | 298 | metal | 11.0 s | grasp detected by closed (gripper 1.9, load -28); sorted (unconfirmed); **item still on the tray afterwards** | 'beach' bottle | ✘ (not in library) | 1 | ✘ | ✘ | ✘ | **✘** | 2 / 127 |
| c10 | 15:39:07 | 320 | metal | 20 s | timeout: carried after 20 s without a detected grasp; sorted (unconfirmed); **item still on the tray afterwards** | 'beach' bottle | ✘ (not in library) | 1 | ✘ | ✘ | ✘ | **✘** | 2 / 127 |
| c11 | 15:39:51 | 363 | plastic | 20 s | grasp failed (20 s, no grasp detected) | blue cap (3 caps on tray) | ✘ (c-light-blue: no episodes) | N | ✔ | ✘ | ✘ | **✘** | 24 / 2 |
| c12 | 15:40:14 | 386 | plastic | 20 s | grasp failed (20 s, no grasp detected) | blue cap (3 caps on tray) | ✘ (c-light-blue: no episodes) | N | ✔ | ✘ | ✘ | **✘** | 24 / 2 |
| c13 | 15:40:36 | 409 | plastic | 20 s | timeout: carried after 20 s without a detected grasp; sorted (unconfirmed); **item still on the tray afterwards**; **gave up on this item after 3 tries** | blue cap (3 caps on tray) | ✘ (c-light-blue: no episodes) | N | ✔ | ✘ | ✘ | **✘** | 24 / 2 |
| c14 | 15:41:07 | 439 | plastic | 20 s | timeout: carried after 20 s without a detected grasp; sorted (unconfirmed); **item still on the tray afterwards** | yellow cap (3 caps on tray) | ✘ (c-yellow-plain, TEST object) | N | ✔ | ✘ | ✘ | **✘** | 30 / 6 |
| c15 | 15:41:38 | 471 | plastic | 20 s | timeout: carried after 20 s without a detected grasp; sorted (unconfirmed); **item still on the tray afterwards** | yellow cap (3 caps on tray) | ✘ (c-yellow-plain, TEST object) | N | ✔ | ✘ | ✘ | **✘** | 30 / 6 |
| c16 | 15:42:10 | 502 | plastic | 20 s | grasp failed (20 s, no grasp detected); **gave up on this item after 3 tries** | yellow cap (3 caps on tray) | ✘ (c-yellow-plain, TEST object) | N | ✔ | ✘ | ✘ | **✘** | 28 / 8 |
| c17 | 15:42:37 | 529 | plastic | 11.3 s | grasp detected by closed (gripper 4.8, load -32); sorted (unconfirmed); **item still on the tray afterwards**; **gave up on this item after 3 tries** | green cap (3 caps on tray) | ✘ (c-green*: no episodes) | N | ✔ | ✘ | ✘ | **✘** | 14 / 7 |
| c18 | 15:43:33 | 586 | metal | 9.1 s | grasp detected, then **slipped** | MAXIMUS can + sock | ✘ (m-hell-maximus: in library, no episodes) | N | ✔ | ✘ | ✘ | **✘** | 2 / 126 |
| c19 | 15:43:48 | 600 | metal | 12.0 s | grasp detected by blocked (gripper 13.0, load 500); sorted | MAXIMUS can + sock | ✘ (as above) | N | ✔ | ✔ | ✘ | **✘** | 5 / 128 |
| c20 | 15:44:42 | 655 | plastic | 9.1 s | grasp detected by closed (gripper 2.0, load 52); sorted (unconfirmed); **item still on the tray afterwards** | Karpatska bottle + sock | ✘ (not in library) | N | ✔ | ✘ | ✘ | **✘** | 4 / 123 |
| c21 | 15:45:01 | 674 | plastic | 9.3 s | grasp detected by closed (gripper 1.9, load 44); sorted (unconfirmed); **item still on the tray afterwards** | Karpatska bottle + sock | ✘ (not in library) | N | ✔ | ✘ | ✘ | **✘** | 2 / 124 |
| c22 | 15:45:21 | 693 | plastic | 8.2 s | grasp detected by blocked (gripper 16.0, load 500); sorted | Karpatska bottle + sock | ✘ (not in library) | N | ✔ | ✔ | ✔ | **✔** | 1 / 127 |
| c23 | 15:46:05 | 737 | metal | 20 s | timeout: carried after 20 s without a detected grasp; sorted (unconfirmed); **item still on the tray afterwards** | red can + sock (took the sock) | ✘ (can not trained) | N | ✔ | ✘ | ✘ | **✘** | 4 / 109 |
| c24 | 15:46:35 | 768 | metal | 20 s | timeout: carried after 20 s without a detected grasp; sorted (unconfirmed); **item still on the tray afterwards** | red can + sock (took the sock) | ✘ (can not trained) | N | ✔ | ✘ | ✘ | **✘** | 3 / 124 |
| c25 | 15:47:06 | 798 | metal | 10.6 s | grasp detected by blocked (gripper 46.1, load 200); sorted | red can | ✘ (not trained) | 1 | ✔ | ✔ | ✔ | **✔** | 3 / 117 |
| c26 | 15:47:47 | 840 | metal | 8.7 s | grasp detected, then **slipped**; arm_short | pile of four cans | ✘ (Hell cans (Hell Classic is trained) + Monster) | N | ✔ | ✘ | ✘ | **✘** | 6 / 127 |
| c27 | 15:48:02 | 854 | metal | 20 s | timeout: carried after 20 s without a detected grasp; sorted (unconfirmed); **item still on the tray afterwards** | pile of four cans | ✘ (Hell cans (Hell Classic is trained) + Monster) | N | ✔ | ✔ | ✔ | **✔** | 1 / 125 |
| c28 | 15:48:34 | 886 | metal | 10.8 s | grasp detected by closed (gripper 2.1, load 32); sorted (unconfirmed); **item still on the tray afterwards** | pile of four cans | ✘ (Hell cans (Hell Classic is trained) + Monster) | N | ✔ | ✘ | ✘ | **✘** | 4 / 125 |
| c29 | 15:48:55 | 907 | metal | 10.2 s | grasp detected by closed (gripper 2.0, load 28); sorted (unconfirmed); **item still on the tray afterwards**; **gave up on this item after 3 tries** | pile of four cans | ✘ (Hell cans (Hell Classic is trained) + Monster) | N | ✔ | ✘ | ✘ | **✘** | 4 / 127 |
| c30 | 15:49:40 | 953 | plastic | 10.2 s | grasp detected by closed (gripper 2.7, load -44); sorted (unconfirmed); **item still on the tray afterwards** | pile of three PET bottles | ✘ (not trained) | N | ✔ | ✘ | ✘ | **✘** | 3 / 126 |
| c31 | 15:50:01 | 974 | plastic | 10.9 s | grasp detected by closed (gripper 2.6, load 0); sorted (unconfirmed); **item still on the tray afterwards** | pile of three PET bottles | ✘ (not trained) | N | ✔ | ✘ | ✘ | **✘** | 6 / 126 |
| c32 | 15:50:22 | 995 | plastic | 10.4 s | grasp detected by closed (gripper 3.3, load 148); sorted (unconfirmed); **item still on the tray afterwards**; **gave up on this item after 3 tries** | pile of three PET bottles | ✘ (not trained) | N | ✔ | ✘ | ✘ | **✘** | 4 / 126 |
| c33 | 15:50:52 | 1024 | plastic | 7.9 s | grasp detected by blocked (gripper 10.2, load 500); sorted | Karpatska bottle | ✘ (not in library) | 1 | ✔ | ✔ | ✔ | **✔** | 2 / 99 |
| c34 | 15:51:33 | 1066 | plastic | 7.2 s | grasp detected by blocked (gripper 21.2, load 500); arm_short; sorted | white cream bottle | ✘ (not in library) | 1 | ✔ | ✔ | ✔ | **✔** | 6 / 104 |
| c35 | 15:52:32 | 1125 | plastic | 6.4 s | grasp detected by blocked (gripper 23.1, load 500); sorted | white cosmetic bottle (next to gold) | ✔ (p-keratine-lpp-shampoo (visual match)) | N | ✔ | ✔ | ✔ | **✔** | 7 / 137 |
| c36 | 15:52:49 | 1141 | plastic | 7.4 s | grasp detected by blocked (gripper 19.7, load 500); sorted | gold bottle (next to white) | ✘ (not in library) | N | ✔ | ✔ | ✔ | **✔** | 5 / 73 |

### Run 5 — door drops

| door | wall clock | video t (s) | what the classifier decided just before |
|---|---|---|---|
| d0 | 15:36:31 | 163 | other — closest to other (0.83) |
| d1 | 15:36:46 | 179 | other — closest to other (0.59) |
| d2 | 15:37:08 | 201 | other — low confidence (metal 0.54 < 0.6) |
| d3 | 15:38:33 | 285 | other — closest to other (0.58) |
| d4 | 15:39:39 | 351 | other — low confidence (metal 0.58 < 0.6) |
| d5 | 15:42:58 | 551 | plastic — ok (0.83); plastic — ok (0.96); plastic — ok (0.98) — **drop after the arm gave up (3 failed tries)** |
| d6 | 15:43:09 | 561 | other — closest to other (0.91) |
| d7 | 15:44:28 | 641 | other — low confidence (plastic 0.56 < 0.6) |
| d8 | 15:45:39 | 712 | other — closest to other (0.69) |
| d9 | 15:45:47 | 720 | other — closest to other (0.73) |
| d10 | 15:47:26 | 819 | **tray occupied but YOLO found no box** (safety drop) |
| d11 | 15:47:34 | 827 | **tray occupied but YOLO found no box** (safety drop) |
| d12 | 15:49:15 | 928 | metal — ok (0.99) — **drop after the arm gave up (3 failed tries)** |
| d13 | 15:50:43 | 1016 | plastic — ok (0.95) — **drop after the arm gave up (3 failed tries)** |
| d14 | 15:51:10 | 1042 | **tray occupied but YOLO found no box** (safety drop) |
| d15 | 15:51:18 | 1051 | **tray occupied but YOLO found no box** (safety drop) |
| d16 | 15:52:00 | 1093 | other — closest to other (0.60) |
| d17 | 15:53:12 | 1164 | other — low confidence (metal 0.50 < 0.6) |
| d18 | 15:53:36 | 1188 | other — closest to other (0.92) |
| d19 | 15:53:45 | 1197 | other — closest to other (0.74) |
