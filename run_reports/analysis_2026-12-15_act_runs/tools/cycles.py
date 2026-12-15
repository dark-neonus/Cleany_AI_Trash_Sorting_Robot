import sys,json
sys.path.insert(0,str(__import__("pathlib").Path(__file__).resolve().parent))
from common import *
def segments(run):
    rec,ev,fr=load(run)
    segs=[];prev=None
    for f in fr:
        m=f["mode"].strip()
        if m!=prev:
            segs.append([f["t"],m]); prev=m
    for i,s in enumerate(segs): s.append(segs[i+1][0] if i+1<len(segs) else fr[-1]["t"])
    return rec,ev,fr,segs
def cycles(run):
    rec,ev,fr,segs=segments(run)
    cyc=[];cur=None
    for t0,m,t1 in segs:
        if m.endswith("HOVER"):
            cur={"cls":m.split()[0],"hover":t0,"grasp":None,"carry":None,"release":None,"home":None,"end":None}
            cyc.append(cur)
        elif cur and m.endswith("GRASP"): cur["grasp"]=t0
        elif cur and m.endswith("CARRY"): cur["carry"]=t0
        elif cur and m.endswith("RELEASE"): cur["release"]=t0
        elif cur and m.endswith("HOME"): cur["home"]=t0; cur["end"]=t1; cur=None
    return rec,ev,fr,segs,cyc
if __name__=="__main__":
    for run in sys.argv[1:]:
        rec,ev,fr,segs,cyc=cycles(run)
        print("=====",run,rec,"modes:",sorted(set(s[1] for s in segs)))
        for i,c in enumerate(cyc):
            ge=[e for e in ev if e["event"] in("grasped","grasp_failed","timeout_carry","sorted","carried_nothing","gave_up","slipped","arm_short","jammed","sort_confirmed") and c["hover"]-1<=e["t"]<=(c["end"] or 1e9)+4]
            print(i,c["cls"],{k:round(v,1) if v else v for k,v in c.items() if k!="cls"},[ (e["event"],round(e["t"],1)) for e in ge])
