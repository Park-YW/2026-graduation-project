from pathlib import Path
import json,numpy as np,csv
r=Path('F:/GIT - Graduation Project/2026-graduation-project');o=r/'experiments/2026-12-04/review'
code=(o/'verify_cause.py').read_text(encoding='utf-8-sig');exec(code.split('results=[];arrays={}')[0])
checks=[]
for row in json.loads((o/'alternative_metrics.json').read_text()):
 p=o/'alternatives'/row['name'];X=np.load(p/'positions.npy',mmap_mode='r');count=len(crossings(X[-1].astype(float))[0]);assert count==row['cross_end'];checks.append({'run':row['name'],'frame':1000,'python_crossed':count})
for mode in ['gpu_strict']:
 p=o/'results'/mode;X=np.load(p/'positions.npy',mmap_mode='r');rows=list(csv.DictReader((p/'frames.csv').open()))
 for k in ['inside','crossed_faces']:assert max(int(x[k]) for x in rows[1:])==0
 for fr in [343,500,1000]:
  count=len(crossings(X[fr].astype(float))[0]);assert count==0;checks.append({'run':mode,'frame':fr,'python_crossed':count})
p=o/'alternatives/start343_16-3';X=np.load(p/'positions.npy',mmap_mode='r');F=list(np.load(p/'frames.npy'))
for fr in [343,500]:
 count=len(crossings(X[F.index(fr)].astype(float))[0]);assert count==0;checks.append({'run':'start343_16-3','frame':fr,'python_crossed':count})
(o/'independent_final_checks.json').write_text(json.dumps(checks,indent=2));print('Independent plane/Gram geometry checks passed:',len(checks))
