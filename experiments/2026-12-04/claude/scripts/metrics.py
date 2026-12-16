import os
HERE=os.path.dirname(os.path.abspath(__file__))
REPO=os.environ.get('LAB_REPO',os.path.abspath(os.path.join(HERE,'..','..','..','..')))
RUNS=os.environ.get('LAB_RUNS',os.path.join(HERE,'..','results'))+os.sep
import sys; sys.path.insert(0,HERE); sys.path.insert(0,os.path.join(REPO,'experiments','2026-11-26','toe_onset'))
import numpy as np, csv, geom as g
from geometry import front_distance
X0=np.load(g.R+'snapshot_000001/mesh_position.npy').reshape(-1,3).astype(float)
E=np.unique(np.sort(np.concatenate([g.CF[:,[0,1]],g.CF[:,[1,2]],g.CF[:,[2,0]]]),1),axis=0); L0=np.linalg.norm(X0[E[:,0]]-X0[E[:,1]],axis=1)
N0=np.cross(X0[g.CF[:,1]]-X0[g.CF[:,0]],X0[g.CF[:,2]]-X0[g.CF[:,0]])
def run(name):
    P,S,F=g.load(name); R=list(csv.DictReader(open(RUNS+f'{name}/frames.csv')))[1:]
    col=lambda k:np.array([float(r[k]) for r in R])
    X=P[-1].astype(float); ratio=np.linalg.norm(X[E[:,0]]-X[E[:,1]],axis=1)/L0
    w=min(100,len(P)-1); still=np.all(np.all(P[-w:]==P[-1],axis=2),axis=0)
    # longest run of exactly identical positions per vertex over the applied frames
    same=np.all(P[1:]==P[:-1],axis=2); best=np.zeros(P.shape[1],int); cur=np.zeros(P.shape[1],int)
    for t in range(len(same)): cur=np.where(same[t],cur+1,0); best=np.maximum(best,cur)
    fd,_=front_distance(X,g.CF,g.FV[198]); cr=col('crossed_faces')
    return dict(run=name,calls=int(col('calls')[-1]),crossed_max=int(cr[1:].max()),crossed_end=int(cr[-1]),inside_end=int(col('inside')[-1]),min_sdf_mm=round(col('min_sdf_mm')[-1],2),invalid_end=int(col('invalid')[-1]),
      zeros_per_frame=round(col('zeros').mean(),1),stuck_last100=int(still.sum()),stuck_50plus=int((best>=50).sum()),max_edge_ratio=round(ratio.max(),2),edges_over_1p5=int((ratio>1.5).sum()),toe_front_mm=round(fd*1000,2),speed_end=round(col('max_speed')[-1],1))
if __name__=='__main__':
    import json
    out=[run(n) for n in sys.argv[1:]]
    keys=list(out[0]); print('\t'.join(keys))
    for o in out: print('\t'.join(str(o[k]) for k in keys))
    json.dump(out,open(os.path.join(HERE,'metrics_last.json'),'w'),ensure_ascii=False,indent=1)
