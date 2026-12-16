from pathlib import Path
import os,subprocess,csv,json,re
import numpy as np
r=Path(__file__).resolve().parents[3];out=Path(__file__).parent/'results';fps=out/'start1_fps';env=os.environ.copy();env['OMP_NUM_THREADS']='1';env['MADYPG_FACE_TRACE']='1';env.pop('MADYPG_GPU_PROFILE',None)
results=[]
for mode in ['16-1',*[f'16-1-{i}' for i in range(1,9)],'16-2','16-3']:
 d=out/('start1_'+mode);before=set(fps.glob('*/fps.csv'))
 with (out/(d.name+'.log')).open('w') as log:
  p=subprocess.run([str(r/'MADYPG/bin/mesh2yarns_projection.exe'),'--hidden','--scene=3',f'--physics-sequence={mode}','--sequence-start=1','--force=3','--iterations=25','--frames=5','--capture-frames=0,1,5',f'--outputdir={d}',f'--fps-outputdir={fps}'],cwd=r/'MADYPG',stdout=log,stderr=subprocess.STDOUT,env=env)
 assert p.returncode==0,(mode,p.returncode)
 log=(out/(d.name+'.log')).read_text(errors='replace');traces=[int(m) for m in re.findall(r'^FACE16,(\d+),',log,re.M)];assert traces==[1,2,3,4,5],(mode,traces)
 file=(set(fps.glob('*/fps.csv'))-before).pop();rows=list(csv.DictReader(file.open()));assert len(rows)==5 and all(x['contact_active']=='1' for x in rows)
 cfg=json.loads((d/'run_config.json').read_text());assert cfg['sequence_start']==1
 if mode=='16-2':assert 'FACE_GPU_BACKEND,NVIDIA' in log
 results.append(dict(mode=mode,trace_frames=traces,fps_rows=5,start=1,passed=True));print(results[-1],flush=True)
(out/'start1_checks.json').write_text(json.dumps(results,indent=2))
