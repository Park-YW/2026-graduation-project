from pathlib import Path
import os,subprocess,csv,json
r=Path(__file__).resolve().parents[2];out=r/'experiments/2026-12-10/results';fps=out/'gui_fps';env=os.environ.copy();env['OMP_NUM_THREADS']='4';env.pop('MADYPG_GPU_PROFILE',None)
summary=[]
for name,mode,start,frames in [('fps_cpu','16-1-7',3,8),('fps_gpu','16-2',3,6),('fps_start343','16-1',343,344)]:
 before=set(fps.glob('*/fps.csv'))
 with (out/(name+'.log')).open('w') as log:
  p=subprocess.run([str(r/'MADYPG/bin/mesh2yarns_projection.exe'),'--hidden','--scene=3',f'--physics-sequence={mode}',f'--sequence-start={start}','--force=3','--iterations=25',f'--frames={frames}',f'--capture-frames=0,{frames}',f'--outputdir={out/name}',f'--fps-outputdir={fps}'],cwd=r/'MADYPG',stdout=log,stderr=subprocess.STDOUT,env=env)
 if p.returncode:raise RuntimeError((name,p.returncode))
 files=set(fps.glob('*/fps.csv'))-before;assert len(files)==1
 file=files.pop();rows=list(csv.DictReader(file.open()));meta=json.loads(file.with_name('config.json').read_text())
 assert len(rows)==frames
 assert [int(x['simulation_frame']) for x in rows]==list(range(1,frames+1))
 assert [int(x['contact_active']) for x in rows]==[int(i>=start) for i in range(1,frames+1)]
 assert rows[0]['fps']=='' and all(float(x['fps'])>0 for x in rows[1:])
 assert all(x['rendered']=='0' for x in rows)
 assert meta['sequence_start']==start and meta['mode']==mode and meta['force']==3
 if mode=='16-2':assert 'FACE_GPU_BACKEND,NVIDIA' in (out/(name+'.log')).read_text(errors='replace')
 summary.append(dict(case=name,rows=len(rows),csv=str(file),mode=mode,start=start,passed=True));print(summary[-1],flush=True)
(out/'gui_fps_checks.json').write_text(json.dumps(summary,indent=2))
