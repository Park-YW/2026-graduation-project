from pathlib import Path
import subprocess,json,time,numpy as np
r=Path(__file__).resolve().parent
name='debug_runs/collision_test_'+str(int(time.time()))
with (r/'collision_test.log').open('w') as log:
 subprocess.run([str(r/'bin/mesh2yarns_debug.exe'),'--debug','--hidden','--collision-overlay','--frames=2','--outputdir='+name],cwd=r,stdout=log,stderr=log,check=True,timeout=120)
result=json.loads((r/name/'collision_overlay.json').read_text())
for key in ['surface','boundary']:
 a=np.load(r/name/f'collision_{key}.npy');assert a.ndim==2 and a.shape[1]==3 and len(a)>0 and len(a)%2==0 and np.isfinite(a).all()
 assert result[key+'_max_endpoint_error']<0.0001,result
assert abs(result['tolerance']-.005)<1e-6
result['output']=name
(r/'collision_validation.json').write_text(json.dumps(result,indent=2));print(json.dumps(result,indent=2))
