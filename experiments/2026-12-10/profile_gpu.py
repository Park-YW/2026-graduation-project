from pathlib import Path
import subprocess,os,csv,json,statistics
r=Path(__file__).resolve().parents[2];out=r/'experiments/2026-12-10/results';exe=r/'experiments/2026-11-26/build/Release/gpu_face_replay.exe'
data=r/'MADYPG/collision_evidence_20261113';results=[]
for trial in range(2):
 for name,options in [('cpu1',['threads=1']),('cpu4',['threads=4']),('gpu',['threads=1','gpu=1']),('gpu_profile',['threads=1','gpu=1'])]:
  name=f'{name}_{trial}';env=os.environ.copy();env.pop('MADYPG_GPU_PROFILE',None)
  profile=out/(name+'_calls.csv')
  if name.startswith('gpu_profile'):env['MADYPG_GPU_PROFILE']=str(profile)
  with (out/(name+'.log')).open('w') as f:
   p=subprocess.run([str(exe),str(data),str(out/name),'342','36','prod=16-2','save=0','diag=0',*options],stdout=f,stderr=subprocess.STDOUT,env=env)
  if p.returncode:raise RuntimeError((name,p.returncode))
  rows=list(csv.DictReader((out/name/'frames.csv').open()))[6:]
  result={'case':name,'frames':len(rows),'step_median_ms':statistics.median(float(x['step_ms']) for x in rows),'hook_median_ms':statistics.median(float(x['hook_ms']) for x in rows)}
  if profile.exists():
   # 5 initialization push passes plus 52 passes per full step; discard first 5 steps.
   calls=list(csv.DictReader(profile.open()))[5+52*5:]
   result['calls']=len(calls)
   result['mean_call']={key:statistics.mean(float(x[key]) for x in calls) for key in calls[0] if key not in ['call','clip']}
   result['wall_phase_totals_ms']={key:sum(float(x[key]) for x in calls) for key in ['prepare_ms','context_ms','upload_ms','dispatch_ms','readback_wait_ms','restore_ms','backend_ms','gpu_elapsed_ms']}
  results.append(result);(out/'gpu_profile_summary.json').write_text(json.dumps(results,indent=2));print(result,flush=True)
