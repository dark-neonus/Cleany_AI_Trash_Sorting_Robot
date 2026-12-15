# Tools used to make the images in `../analysis.md`

Helper scripts (run from the repository root with `.venv/bin/python`, they only need OpenCV + numpy).
Times are seconds in the recording (`showcase.mp4`; for run 2, which has no showcase, the front/wrist videos are
used through `frames.jsonl`). Run ids: `r1`..`r5` = the five `recordings/box_20261215_*` folders, see `common.py`.

- `common.py`   – run list, loads the pipeline log + `frames.jsonl`, aligns log time to recording time
- `cycles.py`   – cuts a run into ACT cycles (HOVER → HOME) from the recorded modes: `python cycles.py r5`
- `frames.py`   – one frame / a contact sheet of frames: `python frames.py r5 24,28,34 out.jpg 3`
- `cycsheet.py` – six-frame sheet of one ACT cycle: `python cycsheet.py r5 11,12` (writes next to the script)
- `compact.py`  – four-frame rows for several cycles (`cN`) and door drops (`dN`): `python compact.py r5 out.jpg c11,c13,d5`
