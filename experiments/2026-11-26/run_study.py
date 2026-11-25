"""Run serial, fixed-thread native comparisons. Never changes the source snapshot."""
from pathlib import Path
import argparse,subprocess,os,json,hashlib,platform
p=argparse.ArgumentParser();p.add_argument('--frames',type=int,default=20);p.add_argument('--repeats',type=int,default=3);a=p.parse_args()
here=Path(__file__).resolve().parent;root=here.parents[1];results=here/'results';results.mkdir(exist_ok=True)
env=os.environ.copy();env['OMP_NUM_THREADS']='1';env['OMP_DYNAMIC']='FALSE'
exe=here/'build/Release/native_replay.exe';data=root/'MADYPG/collision_evidence_20261113'
commands=[]
syn=[str(here/'build/Release/synthetic_contact.exe'),str(results/'synthetic.csv')]
with (results/'synthetic.log').open('w',encoding='utf8') as f:subprocess.run(syn,cwd=root,env=env,stdout=f,stderr=subprocess.STDOUT,check=True)
for repeat in range(a.repeats):
 # Rotate order across repeats to reduce fixed-order timing bias.
 modes=['original','vertex26','face26','face6','face2'];modes=modes[repeat:]+modes[:repeat]
 for mode in modes:
  out=results/f'{mode}_r{repeat+1}';out.mkdir(exist_ok=True)
  cmd=[str(exe),str(data),str(out),mode,str(a.frames)];commands.append(cmd)
  print(f'Running {mode} repeat {repeat+1}',flush=True)
  with (out/'run.log').open('w',encoding='utf8') as f:subprocess.run(cmd,cwd=root,env=env,stdout=f,stderr=subprocess.STDOUT,check=True)
metadata={'commands':commands,'frames':a.frames,'repeats':a.repeats,'omp_threads':1,'platform':platform.platform(),'source_commit':subprocess.check_output(['git','rev-parse','HEAD'],cwd=root,text=True).strip(),'native_exe_sha256':hashlib.sha256(exe.read_bytes()).hexdigest(),'timing_scope':'CPU step including per-hook instrumentation; excludes snapshots, SDF diagnostics and intersection diagnostics; not GUI FPS'}
(results/'run_metadata.json').write_text(json.dumps(metadata,indent=2),encoding='utf8')
print('Completed native study',flush=True)
