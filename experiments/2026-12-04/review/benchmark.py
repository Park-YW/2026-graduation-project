from pathlib import Path
import subprocess,csv,json,statistics,time
r=Path(__file__).resolve().parents[3];out=r/'experiments/2026-12-04/review/performance';out.mkdir(exist_ok=True)
cases=[('16_cpu1',['prod=16','threads=1']),('parallel_cpu1',['prod=16-2','threads=1']),('parallel_cpu4',['prod=16-2','threads=4']),('16-2_gpu',['prod=16-2','gpu=1','threads=1'])];results=[]
for trial in range(3):
 for name,args in cases[trial:]+cases[:trial]:
  d=out/f'{name}_{trial}';start=time.perf_counter()
  with (out/f'{name}_{trial}.log').open('w') as f:
   exe=Path('experiments/2026-11-26/build/Release/gpu_face_replay.exe')
   p=subprocess.run([str(exe),str(Path('MADYPG/collision_evidence_20261113')),str(d.relative_to(r)),'342','101',*args,'save=0','diag=0'],executable=str(r/exe),cwd=r,stdout=f,stderr=subprocess.STDOUT)
  if p.returncode:raise RuntimeError((name,p.returncode))
  rows=list(csv.DictReader((d/'frames.csv').open()))[6:]
  result=dict(case=name,trial=trial,frames=len(rows),step_median_ms=statistics.median(float(x['step_ms']) for x in rows),hook_median_ms=statistics.median(float(x['hook_ms']) for x in rows))
  results.append(result);(out/'timings.json').write_text(json.dumps(results,indent=2));print(result,flush=True)
