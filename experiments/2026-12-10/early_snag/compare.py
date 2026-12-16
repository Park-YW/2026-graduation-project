from pathlib import Path
import numpy as np,pandas as pd,json
P=Path(__file__).resolve().parent;R=P.parents[2];A=R/'experiments/2026-12-04/review/alternatives';D=R/'MADYPG/collision_evidence_20261113'
F=np.load(D/'snapshot_000001/mesh_faces.npy').reshape(-1,3);E=np.unique(np.sort(np.concatenate([F[:,[0,1]],F[:,[1,2]],F[:,[2,0]]]),axis=1),axis=0)
M=['16','16-1',*[f'16-1-{i}' for i in range(1,9)],'16-2','16-3'];summary=[]
for m in M:
 path=A/f'start1_{m}/positions.npy'
 if m=='16-2':path=R/'experiments/2026-12-04/review/results/gpu_strict/positions.npy'
 if not path.exists():
  matches=list((R/'experiments/2026-12-04').rglob('gpu_strict/positions.npy'));path=matches[0]
 X=np.load(path).astype(float);move=np.linalg.norm(np.diff(X[:201],axis=0),axis=2)*1000
 near=move<=.01;run=np.zeros(X.shape[1],int);best=run.copy();hits=[]
 for t in range(200):
  run=np.where(near[t],run+1,0);best=np.maximum(best,run)
  if t<4:continue
  a=t-4;b=t+1
  lengths=np.linalg.norm(X[[a,b]][:,E[:,0]]-X[[a,b]][:,E[:,1]],axis=2)*1000
  growth=lengths[1]-lengths[0]
  for j in np.flatnonzero((growth>.05)&((run[E[:,0]]>=5)|(run[E[:,1]]>=5))):
   u,v=E[j]
   for v,n in [(u,v),(v,u)]:
    if run[v]>=5:hits.append(dict(vertex=int(v),neighbor=int(n),start=a+1,end=b,growth_mm=float(growth[j])))
 exact=np.all(X[1:201]==X[:200],axis=2);streak=np.zeros(X.shape[1],int);long=streak.copy()
 for row in exact:streak=np.where(row,streak+1,0);long=np.maximum(long,streak)
 summary.append(dict(mode=m,near_stall_vertices=len(set(x['vertex'] for x in hits)),first_event=hits[0] if hits else None,vertex502_near5=bool(best[502]>=5),vertex502_travel_175_180_mm=float(move[175:180,502].sum()),edge502_505_growth_175_180_mm=float((np.linalg.norm(X[180,502]-X[180,505])-np.linalg.norm(X[175,502]-X[175,505]))*1000),exact_max_frames=int(long.max()),events=hits))
print(json.dumps([{k:v for k,v in x.items() if k!='events'} for x in summary],indent=2));(P/'comparison.json').write_text(json.dumps(summary,indent=2))
base=np.load(A/'start1_16/positions.npy')
ctrl=np.stack([np.load(P/'staged16'/f'position_{i}.npy') for i in range(1,201)])
release=np.stack([np.load(P/'release502'/f'position_{i}.npy') for i in range(1,201)])
result={'baseline_all200_bitwise_equal':bool(np.array_equal(base[1:201],ctrl)),'ablation_before176_bitwise_equal':bool(np.array_equal(ctrl[:175],release[:175]))}
for name,x in [('baseline',ctrl),('release',release)]:
 result[name]={'vertex502_travel_175_180_mm':float(np.linalg.norm(np.diff(x[174:180,502],axis=0),axis=1).sum()*1000),'vertex502_displacement_175_180_mm':float(np.linalg.norm(x[179,502]-x[174,502])*1000),'edge502_505_growth_175_180_mm':float((np.linalg.norm(x[179,502]-x[179,505])-np.linalg.norm(x[174,502]-x[174,505]))*1000)}
st=pd.read_csv(P/'staged16/stages.csv');v=st[(st.frame==176)&(st.vertex==502)];print(v.to_string(index=False));(P/'ablation.json').write_text(json.dumps(result,indent=2));print(json.dumps(result,indent=2))
