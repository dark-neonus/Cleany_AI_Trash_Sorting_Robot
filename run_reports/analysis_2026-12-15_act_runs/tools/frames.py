import sys,cv2,numpy as np
sys.path.insert(0,str(__import__("pathlib").Path(__file__).resolve().parent))
from common import *
_caps={}
def cap(path):
    if path not in _caps: _caps[path]=cv2.VideoCapture(str(path))
    return _caps[path]
def frame_at(run,t):
    """BGR image of the run at recording time t (seconds), annotated for run 2 (no showcase)."""
    rec,ev,fr=load(run) if run not in _meta else _meta[run]
    _meta[run]=(rec,ev,fr)
    sc=ROOT/f"recordings/{rec}/showcase.mp4"
    if sc.exists():
        c=cap(sc); c.set(cv2.CAP_PROP_POS_MSEC,t*1000); ok,im=c.read()
        return im
    # no showcase: front frame by index + wrist inset + mode label
    import bisect
    ts=[f["t"] for f in fr]; i=min(bisect.bisect_left(ts,t),len(fr)-1)
    f=fr[i]
    cf=cap(ROOT/f"recordings/{rec}/front.mp4"); cf.set(cv2.CAP_PROP_POS_FRAMES,f["front"]); ok,im=cf.read()
    cw=cap(ROOT/f"recordings/{rec}/wrist.mp4"); cw.set(cv2.CAP_PROP_POS_FRAMES,f["wrist"]); ok2,wr=cw.read()
    im=cv2.resize(im,(960,720))
    if ok2:
        wr=cv2.resize(wr,(256,144)); im[720-144-10:720-10,960-256-10:960-10]=wr
    cv2.putText(im,f["mode"].strip(),(780,50),0,1.1,(255,255,255),3,cv2.LINE_AA)
    return im
_meta={}
def sheet(run,times,out,cols=3,w=480,label=True):
    tiles=[]
    for t in times:
        im=frame_at(run,t)
        if im is None: im=np.zeros((720,960,3),np.uint8)
        im=cv2.resize(im,(w,int(w*0.75)))
        if label: cv2.putText(im,f"t={t:.1f}s",(6,22),0,0.65,(0,255,255),2,cv2.LINE_AA)
        tiles.append(im)
    while len(tiles)%cols: tiles.append(np.zeros_like(tiles[0]))
    rows=[np.hstack(tiles[i:i+cols]) for i in range(0,len(tiles),cols)]
    cv2.imwrite(str(out),np.vstack(rows),[cv2.IMWRITE_JPEG_QUALITY,88])
if __name__=="__main__":
    run=sys.argv[1]; ts=[float(x) for x in sys.argv[2].split(",")]; out=sys.argv[3]
    cols=int(sys.argv[4]) if len(sys.argv)>4 else 3
    sheet(run,ts,out,cols)
