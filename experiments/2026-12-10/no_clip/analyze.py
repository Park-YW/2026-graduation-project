from pathlib import Path
import json
import numpy as np
import pandas as pd
P=Path(__file__).resolve().parent; R=P.parents[2]
A=R/'experiments/2026-12-04/review/alternatives/start1_16-1'
F=np.load(R/'MADYPG/collision_evidence_20261113/snapshot_000001/mesh_faces.npy').reshape(-1,3)
E=np.unique(np.sort(np.concatenate([F[:,[0,1]],F[:,[1,2]],F[:,[2,0]]]),axis=1),axis=0)
def streak(mask):
 a=np.flatnonzero(mask&~np.r_[False,mask[:-1]])
 b=np.flatnonzero(mask&~np.r_[mask[1:],False])
 return int(np.max(b-a+1)) if len(a) else 0
rows=[]
for label,path in [('16-1 force3',A),('16-1-9 force3',P/'new_f3'),('16-1 force3.011',P/'base_actual'),('16-1-9 force3.011',P/'new_actual')]:
 X=np.load(path/'positions.npy').astype(float); df=pd.read_csv(path/'frames.csv'); same=np.all(X[1:]==X[:-1],axis=2)
 lengths=np.linalg.norm(X[:,E[:,0]]-X[:,E[:,1]],axis=2)
 rest=lengths[0]; crossings=df.loc[df.frame>0,'crossed_faces']
 rows.append(dict(label=label,frames=len(X)-1,finite=bool(np.isfinite(X).all()),max_crossed_faces=int(crossings.max()),final_crossed_faces=int(crossings.iloc[-1]),frames_with_crossing=int((crossings>0).sum()),first_crossing_frame=int(df.loc[(df.frame>0)&(df.crossed_faces>0),'frame'].min()) if (crossings>0).any() else None,final_inside=int(df.inside.iloc[-1]),final_invalid_sdf=int(df.invalid.iloc[-1]),max_edge_ratio=float((lengths/np.maximum(rest,1e-12)).max()),final_max_edge_ratio=float((lengths[-1]/np.maximum(rest,1e-12)).max()),frozen1622_max=streak(same[:,1622]),frozen1625_max=streak(same[:,1625]),any_vertex_max_frozen=max(streak(same[:,i]) for i in range(X.shape[1])),travel1622_34_66_mm=float(np.linalg.norm(np.diff(X[34:67,1622],axis=0),axis=1).sum()*1000)))
new=np.load(P/'new_f3/positions.npy')
checks=dict(old_force3_200_frames_unchanged=bool(np.array_equal(np.load(P/'regression/positions.npy'),np.load(A/'positions.npy')[:201])),independent_100_frames_exact=all(np.array_equal(new[f],np.load(P/'independent'/f'position_{f}.npy')) for f in range(1,101)),gui_checkpoints={})
for d in sorted((P/'gui').glob('snapshot_*')):
 f=json.loads((d/'metadata.json').read_text())['frame']; x=np.load(next(d.rglob('mesh_position.npy')))
 checks['gui_checkpoints'][str(f)]=bool(np.array_equal(new[f],x.reshape(-1,3)))
out=dict(results=rows,verification=checks)
(P/'results.json').write_text(json.dumps(out,indent=2));print(json.dumps(out,indent=2))
