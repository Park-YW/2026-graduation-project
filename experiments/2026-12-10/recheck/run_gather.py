from pathlib import Path
import subprocess,csv,json,os,statistics
r=Path(__file__).resolve().parents[3];out=Path(__file__).parent/'results';exe=r/'experiments/2026-11-26/build/Release/gather_replay.exe';results=[]
for fork in [0,342]:
 for trial in range(2):
  cases=[('cpu1',['threads=1']),('cpu4',['threads=4']),('gpu',['threads=1','gpu=1'])]
  if trial:cases.reverse()
  for name,args in cases:
   case=f'start{fork+1}_{name}_{trial}';d=out/case;env=os.environ.copy();env.pop('MADYPG_FACE_TRACE',None);env.pop('MADYPG_GPU_PROFILE',None)
   if name=='gpu':env['MADYPG_GPU_PROFILE']=str(out/(case+'_calls.csv'))
   with (out/(case+'.log')).open('w') as f:
    p=subprocess.run([str(exe),str(r/'MADYPG/collision_evidence_20261113'),str(d),str(fork),'21','prod=16-2','save=0','diag=0',*args],env=env,stdout=f,stderr=subprocess.STDOUT)
   assert p.returncode==0,(case,p.returncode)
   frames=list(csv.DictReader((d/'frames.csv').open()))[6:];parts=list(csv.DictReader((d/'breakdown.csv').open()))[0]
   result=dict(case=case,start=fork+1,backend=name,trial=trial,step_median_ms=statistics.median(float(x['step_ms']) for x in frames),hook_median_ms=statistics.median(float(x['hook_ms']) for x in frames),face_cpu_mean_ms=float(parts['face_cpu_ms'])/21,vertex_gather_mean_ms=float(parts['vertex_gather_ms'])/21)
   if name=='gpu':
    calls=list(csv.DictReader((out/(case+'_calls.csv')).open()))[5+52*5:]
    result['gpu_mean_call_ms']={k:statistics.mean(float(x[k]) for x in calls) for k in ['prepare_ms','upload_ms','gpu_elapsed_ms','readback_wait_ms','backend_ms']}
   results.append(result);(out/'gather_summary.json').write_text(json.dumps(results,indent=2));print(result,flush=True)
