from pathlib import Path
import json,csv,shutil
import numpy as np
h=Path(__file__).parent;p=h/'package';r=h/'results/at342_trace9'
z=np.load(p/'states.npz');faces=z['obstacle_faces'];records={str(f):{'cached_faces':set(),'tested_faces':set(),'contact_faces':set()} for f in range(342,544)}
count=0
with (r/'face9_foot_pairs.csv').open() as source:
    for row in csv.DictReader(source):
        frame=str(int(row['frame']));key=['cached_faces','tested_faces','contact_faces'][int(row['stage'])]
        records[frame][key].add(int(row['foot_face']));count+=1
verified=0
for b in ['original','mode16']:
    for f in range(343,544):
        for field in ['position','velocity','sdf']:
            assert np.array_equal(z[f'at342_{b}_{f}_{field}'],np.load(r/f'{b}/frame_{f}/{field}.npy')),(b,f,field)
            verified+=1
for frame,rec in records.items():
    assert rec['contact_faces']<=rec['tested_faces']<=rec['cached_faces']
    for level in ['cached','tested','contact']:
        ids=sorted(rec[level+'_faces']);rec[level+'_faces']=ids
        rec[level+'_vertices']=np.unique(faces[ids]).astype(int).tolist() if ids else []
result={'cloth_face':9,'cloth_vertices':[16,11,13],'source':'instrumented copy of SweptFaceContact.h; exact comparisons during original mode16 execution','scope':'union of calls in this frame; frame 343 includes initialization; frame 342 has no mode16 call','original_side':'same mode16 reference points only; original uses SDF contact instead of triangle-pair tests','stages':{'cached':'cached BVH candidates visited','tested':'passed bounding-box rejection and called needsContact','contact':'needsContact returned true; not necessarily a nonzero correction'},'frames':records}
(p/'face9_foot_reference.json').write_text(json.dumps(result,ensure_ascii=False,separators=(',',':')),encoding='utf8')
shutil.copy2(r/'face9_foot_pairs.csv',p/'face9_foot_pairs.csv')
validation={'equal_saved_arrays':verified,'trace_rows':count,'total_unique_tested_faces':len(set().union(*(set(v['tested_faces']) for v in records.values()))),'total_unique_tested_vertices':len(set().union(*(set(v['tested_vertices']) for v in records.values()))),'production_collision_code_changed':False}
(p/'foot_reference_validation.json').write_text(json.dumps(validation,indent=2),encoding='utf8')
print(json.dumps(validation))
for f in ['343','344','443','543']:print(f,{k:len(v) for k,v in records[f].items()})
