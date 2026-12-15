import sys
SP=__import__("pathlib").Path(__file__).resolve().parent
sys.path.insert(0,str(SP))
from frames import *
from cycles import cycles
from cycsheet import drops
def row(run,times,w=360,label=""):
    tiles=[]
    for t in times:
        im=frame_at(run,t)
        if im is None: im=np.zeros((720,960,3),np.uint8)
        im=cv2.resize(im,(w,int(w*0.75)))
        cv2.putText(im,f"{label} t={t:.0f}s",(5,18),0,0.5,(0,255,255),1,cv2.LINE_AA)
        tiles.append(im)
    return np.hstack(tiles)
def cyc_times(c):
    g=c["grasp"] or c["hover"]; eg=c["carry"] or g+18
    return [c["hover"]-0.3,eg-0.6,(c["release"] or eg+3)+0.8,(c["end"] or eg+6)+0.6]
def make(spec,out):
    """spec: list of ('c',run,idx) or ('d',run,idx)"""
    rows=[]
    cache={}
    for kind,run,i in spec:
        if run not in cache: cache[run]=cycles(run)
        if kind=="c":
            c=cache[run][4][i]; rows.append(row(run,cyc_times(c),label=f"{run} c{i}"))
        else:
            t0,t1=drops(run)[i]; rows.append(row(run,[t0-1.2,t0+2,t1+0.3,t1+2.5],label=f"{run} d{i}"))
    cv2.imwrite(out,np.vstack(rows),[cv2.IMWRITE_JPEG_QUALITY,85])
if __name__=="__main__":
    run=sys.argv[1]; out=sys.argv[2]
    spec=[(x[0],run,int(x[1:])) for x in sys.argv[3].split(",")]
    make(spec,out)
