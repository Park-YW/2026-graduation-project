from pathlib import Path
import subprocess,json,csv,time,sys,numpy as np
r=Path(__file__).resolve().parent
prefix='workbench_test_'+str(int(time.time()));a='debug_runs/'+prefix+'_a';b='debug_runs/'+prefix+'_replay'
cmd=[str(r/'bin/mesh2yarns_debug.exe'),'--debug','--hidden','--force=2.2','--dt=0.0005','--friction=0.2','--iterations=30','--frames=12','--capture-frames=3,7','--outputdir='+a]
with (r/'workbench_test.log').open('w') as log:subprocess.run(cmd,cwd=r,stdout=log,stderr=log,check=True,timeout=90)
config=json.loads((r/a/'run_config.json').read_text());assert config['iterations']==30
frames=[json.loads((p/'metadata.json').read_text())['frame'] for p in sorted((r/a).glob('snapshot_*'))]
assert frames==[0,3,7,12],frames
rows=list(csv.DictReader((r/a/'timeline.csv').open()));assert [int(x['frame']) for x in rows]==frames
for s in sorted((r/a).glob('snapshot_*')):
 d=s/'mapper_0';physics=json.loads((d/'physics.json').read_text());assert physics['iterations']==30
 for f in d.glob('*.npy'):np.load(f,allow_pickle=False)
with (r/'workbench_replay_test.log').open('w') as log:subprocess.run([sys.executable,str(r/'replay.py'),str(r/a/'run_config.json'),b],cwd=r,stdout=log,stderr=log,check=True,timeout=90)
count=0
for f in (r/a).glob('snapshot_*/mapper_0/*.npy'):
 x=np.load(f);y=np.load(r/b/f.relative_to(r/a));assert np.array_equal(x,y,equal_nan=True),f;count+=1
# Statistics must agree with the saved raw SDF data, including restart indices.
for row,s in zip(rows,sorted((r/a).glob('snapshot_*'))):
 d=s/'mapper_0';c=np.load(d/'cloth_sdf.npy');y=np.load(d/'yarn_sdf.npy');ix=np.load(d/'yarn_indices.npy');ix=np.unique(ix[ix<len(y)]);y=y[ix]
 assert int(row['cloth_inside'])==int(((c<0)&np.isfinite(c)).sum())
 assert int(row['yarn_inside'])==int(((y<0)&np.isfinite(y)).sum())
result={'capture_frames':frames,'replay_arrays_identical':count,'statistics_verified':True,'source_run':a,'replay_run':b,'visible_windows_opened':False}
(r/'workbench_validation.json').write_text(json.dumps(result,indent=2));print(json.dumps(result,indent=2))
