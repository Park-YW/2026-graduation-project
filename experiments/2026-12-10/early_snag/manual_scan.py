exec(open(__file__.replace('manual_scan.py','scan.py'),encoding='utf8').read().split('rows=[]')[0])
P=R/'MADYPG/debug_runs/session_1796872628349/run_0001'
snaps=sorted(P.glob('snapshot_*'))
frames=np.array([json.loads((d/'metadata.json').read_text())['frame'] for d in snaps])
X=np.stack([np.load(d/'mapper_0/mesh_position.npy').reshape(-1,3) for d in snaps]).astype(float)
rows=[]
for v in np.flatnonzero(mass>0):
 neigh=np.unique(E[np.any(E==v,axis=1)]);neigh=neigh[neigh!=v]
 for a in range(len(frames)-2):
  if frames[a]>=200:continue
  for b in range(a+2,len(frames)):
   travel=np.linalg.norm(np.diff(X[a:b+1,v],axis=0),axis=1).sum()*1000
   if travel>.1:break
   length=np.linalg.norm(X[[a,b]][:,neigh]-X[[a,b]][:,v,None],axis=2)*1000
   growth=length[1]-length[0];k=growth.argmax()
   rows.append(dict(vertex=int(v),neighbor=int(neigh[k]),start=int(frames[a]),end=int(frames[b]),travel_mm=float(travel),growth_mm=float(growth[k]),edge_start_mm=float(length[0,k]),edge_end_mm=float(length[1,k])))
rows.sort(key=lambda r:r['growth_mm'],reverse=True)
Path(__file__).with_name('manual_candidates.json').write_text(json.dumps(rows,indent=2))
print(json.dumps(rows[:15],indent=2))
move=np.linalg.norm(np.diff(X,axis=0),axis=2)*1000
print('frames',frames,'mass',mass.min(),mass.max(),(mass>0).sum(),'xyz',X.shape)
print('minmove',move.min(axis=1),'minids',move.argmin(axis=1),'max',move.max(axis=1))
print('physics',(snaps[0]/'mapper_0/physics.json').read_text())
