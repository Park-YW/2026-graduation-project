from pathlib import Path
import subprocess,os,json
P=Path(__file__).resolve().parent;R=P.parents[2];exe=R/'experiments/2026-11-26/build/Release/gpu_face_replay.exe';D=R/'MADYPG/collision_evidence_20261113'
env=os.environ.copy();env.pop('MADYPG_GPU_PROFILE',None);env.pop('MADYPG_FACE_TRACE',None)
for name,mode,force,horizon in [('new_f3','16-1-9','3',1000),('new_actual','16-1-9','3.01099992',1000),('base_actual','16-1','3.01099992',1000),('regression','16-1','3',200)]:
 with (P/(name+'.log')).open('w') as log:
  p=subprocess.run([str(exe.relative_to(R)),str(D.relative_to(R)),str((P/name).relative_to(R)),'0',str(horizon),f'prod={mode}',f'force={force}','threads=1','save=1','diag=1'],executable=str(exe),cwd=R,env=env,stdout=log,stderr=subprocess.STDOUT)
 assert p.returncode==0,(name,p.returncode)
 print('finished',name,flush=True)
