from pathlib import Path
import numpy as np,json
R=Path(__file__).resolve().parents[3];D=R/'MADYPG/collision_evidence_20261113';A=R/'experiments/2026-12-04/review/alternatives'
F=np.load(D/'snapshot_000001/mesh_faces.npy').reshape(-1,3);E=np.unique(np.sort(np.concatenate([F[:,[0,1]],F[:,[1,2]],F[:,[2,0]]]),axis=1),axis=0)
X=np.load(A/'start1_16/positions.npy').astype(float);motion=np.linalg.norm(np.diff(X,axis=0),axis=2)*1000
rows=[]
for a in range(100,181,10):
 b=a+20
 travel=motion[a:b].sum(axis=0)
 length=np.linalg.norm(X[[a,b]][:,E[:,0]]-X[[a,b]][:,E[:,1]],axis=2)*1000
 growth=length[1]-length[0]
 for j,(v,n) in enumerate(E):
  if travel[v]>travel[n]:v,n=n,v
  if travel[v]>.8 or growth[j]<.1:continue
  rows.append(dict(vertex=int(v),neighbor=int(n),start=a,end=b,travel_mm=float(travel[v]),neighbor_travel_mm=float(travel[n]),ratio=float(travel[n]/max(travel[v],1e-9)),growth_mm=float(growth[j]),edge_start_mm=float(length[0,j]),edge_end_mm=float(length[1,j])))
rows.sort(key=lambda r:r['ratio'],reverse=True)
print(json.dumps(rows[:20],indent=2));Path(__file__).with_name('window_candidates.json').write_text(json.dumps(rows,indent=2))
