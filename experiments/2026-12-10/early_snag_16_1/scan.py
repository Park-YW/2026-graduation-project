from pathlib import Path
import numpy as np,json
P=Path(__file__).resolve().parent;R=P.parents[2];A=R/'experiments/2026-12-04/review/alternatives'
F=np.load(R/'MADYPG/collision_evidence_20261113/snapshot_000001/mesh_faces.npy').reshape(-1,3)
E=np.unique(np.sort(np.concatenate([F[:,[0,1]],F[:,[1,2]],F[:,[2,0]]]),axis=1),axis=0)
X=np.load(A/'start1_16-1/positions.npy').astype(float)
rows=[];same_all=np.all(X[1:]==X[:-1],axis=2)
for v in range(X.shape[1]):
 same=same_all[:,v]
 starts=np.flatnonzero(same&~np.r_[False,same[:-1]])+1;ends=np.flatnonzero(same&~np.r_[same[1:],False])+1
 for a,b in zip(starts,ends):
  if a>=200 or b-a+1<5:continue
  ns=np.unique(E[np.any(E==v,axis=1)]);ns=ns[ns!=v]
  lens=np.linalg.norm(X[[a-1,b]][:,ns]-X[[a-1,b]][:,v,None],axis=2)*1000;g=lens[1]-lens[0];i=g.argmax()
  rows.append(dict(vertex=v,start=int(a),end=int(b),duration=int(b-a+1),neighbor=int(ns[i]),edge_start_mm=float(lens[0,i]),edge_end_mm=float(lens[1,i]),growth_mm=float(g[i])))
rows.sort(key=lambda r:r['start']);(P/'intervals.json').write_text(json.dumps(rows,indent=2));print(json.dumps(rows,indent=2))


