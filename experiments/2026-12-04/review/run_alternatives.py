from pathlib import Path
import subprocess,concurrent.futures,json,time
r=Path(__file__).resolve().parents[3];out=r/'experiments/2026-12-04/review/alternatives';out.mkdir(exist_ok=True)
modes=['16-1','16-1-1','16-1-2','16-1-3','16-1-4','16-1-5','16-1-6','16-1-7','16-1-8','16','16-3'];jobs=[(fork,mode) for fork in [0,342] for mode in modes]+[(0,'original')];done=[]
def run(job):
 fork,mode=job;name=f'start{fork+1}_{mode}';d=out/name
 args=['mode=orig'] if mode=='original' else ['prod='+mode]
 start=time.perf_counter()
 with (out/(name+'.log')).open('w') as f:
  exe=Path('experiments/2026-11-26/build/Release/lab.exe')
  p=subprocess.run([str(exe),str(Path('MADYPG/collision_evidence_20261113')),str(d.relative_to(r)),str(fork),str(1000-fork),*args,'threads=1'],executable=str(r/exe),cwd=r,stdout=f,stderr=subprocess.STDOUT)
 return {'name':name,'returncode':p.returncode,'seconds':time.perf_counter()-start}
with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
 for future in concurrent.futures.as_completed([pool.submit(run,j) for j in jobs]):
  item=future.result();done.append(item);(out/'completed.json').write_text(json.dumps(done,indent=2));print(item,flush=True)
if any(x['returncode'] for x in done):raise SystemExit(1)
