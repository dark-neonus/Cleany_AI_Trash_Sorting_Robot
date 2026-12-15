import sys
SP=__import__("pathlib").Path(__file__).resolve().parent
sys.path.insert(0,str(__import__("pathlib").Path(__file__).resolve().parent))
from frames import *
from cycles import cycles
def cycle_times(c):
    g=c["grasp"] or c["hover"]
    end_grasp=c["carry"] or (g+18)
    t=[c["hover"]-0.3, g+3, end_grasp-0.6]
    if c["release"]: t+= [c["release"]+0.8, (c["end"] or c["release"]+4)+0.6]
    else: t+= [end_grasp+3,end_grasp+6]
    return t[:6] if len(t)>=6 else t
if __name__=="__main__":
    run=sys.argv[1]; idxs=[int(x) for x in sys.argv[2].split(",")]
    rec,ev,fr,segs,cyc=cycles(run)
    for i in idxs:
        ts=cycle_times(cyc[i])
        # pad to 6 with t before hover
        while len(ts)<6: ts.append(ts[-1]+2)
        sheet(run,ts,f"{SP}/{run}_c{i}.jpg",3)
        print(run,i,[round(x,1) for x in ts])

def drops(run):
    rec,ev,fr,segs=__import__("cycles").segments(run)
    return [(t0,t1) for t0,m,t1 in segs if m.startswith("DROP")]
def drop_sheet(run,i):
    d=drops(run)[i]; t0,t1=d
    ts=[t0-1.2,t0+1.5,t0+3.5,t0+5.5,t1+0.2,t1+2.5]
    sheet(run,ts,f"{SP}/{run}_d{i}.jpg",3)
    return ts
