from pathlib import Path
import numpy as np,json
R=Path(__file__).resolve().parents[3]
D=R/'MADYPG/collision_evidence_20261113'
A=R/'experiments/2026-12-04/review/alternatives'
X=np.load(A/'start1_16/positions.npy')[:201].astype(float)
F=np.load(D/'snapshot_000001/mesh_faces.npy').reshape(-1,3)
mass=np.load(D/'snapshot_000001/particle_mass.npy').ravel()
E=np.unique(np.sort(np.concatenate([F[:,[0,1]],F[:,[1,2]],F[:,[2,0]]]),axis=1),axis=0)
mov=np.linalg.norm(np.diff(X,axis=0),axis=2)*1000
rows=[]
for v in np.flatnonzero(mass>0):
 neigh=np.unique(E[np.any(E==v,axis=1)]);neigh=neigh[neigh!=v]
 for threshold in [0,0.0001,0.001,0.01]:
  mask=mov[:,v]<=threshold;starts=np.flatnonzero(mask&~np.r_[False,mask[:-1]]);ends=np.flatnonzero(mask&~np.r_[mask[1:],False])+1
  for a,b in zip(starts,ends):
   if b-a<5:continue
   lengths=np.linalg.norm(X[:,neigh]-X[:,v,None],axis=2)*1000
   growth=lengths[b]-lengths[a];k=growth.argmax()
   rows.append(dict(vertex=int(v),neighbor=int(neigh[k]),start=int(a+1),end=int(b),duration=int(b-a),threshold_mm=threshold,vertex_travel_mm=float(mov[a:b,v].sum()),neighbor_travel_mm=float(mov[a:b,neigh[k]].sum()),edge_start_mm=float(lengths[a,k]),edge_end_mm=float(lengths[b,k]),growth_mm=float(growth[k])))
rows.sort(key=lambda r:r['growth_mm'],reverse=True)
Path(__file__).with_name('candidates.json').write_text(json.dumps(rows,indent=2))
for t in [0,.0001,.001,.01]:
 print('threshold',t)
 print(json.dumps([r for r in rows if r['threshold_mm']==t][:7],indent=2))
