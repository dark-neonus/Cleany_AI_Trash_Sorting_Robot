import json, re
from datetime import datetime
from pathlib import Path
ROOT=Path(__file__).resolve().parents[3]
RUNS={"r1":("box_20261215_144646","144648"),"r2":("box_20261215_151506","151508"),
      "r3":("box_20261215_152338","152340"),"r4":("box_20261215_152427","152429"),"r5":("box_20261215_153335","153338")}
def load(run):
    rec,logid=RUNS[run]
    ev=[json.loads(l) for l in open(ROOT/f"logs/pipeline/box_20261215_{logid}.jsonl")]
    fr=[json.loads(l) for l in open(ROOT/f"recordings/{rec}/frames.jsonl")]
    # offset: first WAIT mode change in frames vs the log 'state WAIT'
    t_wait=next(f["t"] for f in fr if f["mode"].strip()=="WAIT")
    log_wait=next(e for e in ev if e["event"]=="state" and e["state"]=="WAIT")
    off=datetime.fromisoformat(log_wait["time"]).timestamp()-t_wait
    for e in ev: e["t"]=datetime.fromisoformat(e["time"]).timestamp()-off
    return rec,ev,fr
