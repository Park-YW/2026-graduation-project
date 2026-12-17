from pathlib import Path
import numpy as np,pandas as pd,json
P=Path(__file__).resolve().parent;R=P.parents[2];A=R/'experiments/2026-12-04/review/alternatives'
F=np.load(R/'MADYPG/collision_evidence_20261113/snapshot_000001/mesh_faces.npy').reshape(-1,3)
E=np.unique(np.sort(np.concatenate([F[:,[0,1]],F[:,[1,2]],F[:,[2,0]]]),axis=1),axis=0)
def intervals(X,stop=200):
 same=np.all(X[1:stop+1]==X[:stop],axis=2);result=[]
 for v in range(X.shape[1]):
  mask=same[:,v];starts=np.flatnonzero(mask&~np.r_[False,mask[:-1]])+1;ends=np.flatnonzero(mask&~np.r_[mask[1:],False])+1
  for a,b in zip(starts,ends):
   if b-a+1<5:continue
   ns=np.unique(E[np.any(E==v,axis=1)]);ns=ns[ns!=v]
   lengths=np.linalg.norm(X[[a-1,b]][:,ns]-X[[a-1,b]][:,v,None],axis=2)*1000;grow=lengths[1]-lengths[0];k=grow.argmax()
   result.append(dict(vertex=v,start=int(a),end=int(b),frames=int(b-a+1),neighbor=int(ns[k]),growth_mm=float(grow[k])))
 return sorted(result,key=lambda x:x['start'])
rows=[];tracks={}
for m in ['16','16-1',*[f'16-1-{i}' for i in range(1,9)],'16-2','16-3']:
 path=A/f'start1_{m}/positions.npy'
 if m=='16-2':path=next((R/'experiments/2026-12-04').rglob('gpu_strict/positions.npy'))
 X=np.load(path)[:201].astype(float);ins=intervals(X);events=[r for r in ins if r['growth_mm']>.05]
 rows.append(dict(mode=m,stationary1622=[r for r in ins if r['vertex']==1622],stuck_vertices=sorted(set(r['vertex'] for r in events)),events=events,source=str(path.relative_to(R))))
 tracks[m]=X[:,[1622,1623,1625,756]]
np.savez_compressed(P/'comparison_tracks.npz',**tracks);(P/'mode_comparison.json').write_text(json.dumps(rows,indent=2))
base=np.load(A/'start1_16-1/positions.npy');release=np.stack([np.load(P/'release1622'/f'position_{f}.npy') for f in range(1,101)])
v=json.loads((P/'verification.json').read_text());v['staged100_equal']=all(np.array_equal(base[f],np.load(P/'staged'/f'position_{f}.npy')) for f in range(1,101));v['ablation_before35_equal']=bool(np.array_equal(base[1:35],release[:34]))
v['base1622_travel_34_66_mm']=float(np.linalg.norm(np.diff(base[34:67,1622],axis=0),axis=1).sum()*1000)
v['released1622_travel_34_66_mm']=float(np.linalg.norm(np.diff(release[33:66,1622],axis=0),axis=1).sum()*1000)
(P/'verification.json').write_text(json.dumps(v,indent=2));print({k:x for k,x in v.items() if k!='manual_checks'})
print([(r['mode'],len(r['stuck_vertices']),[(e['start'],e['end']) for e in r['stationary1622']]) for r in rows])
M=np.concatenate([base[:1],np.stack([np.load(P/'manual'/f'position_{f}.npy') for f in range(1,251)])]);(P/'manual_intervals.json').write_text(json.dumps(intervals(M.astype(float)),indent=2))
