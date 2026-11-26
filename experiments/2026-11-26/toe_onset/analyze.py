from pathlib import Path
import json,csv,hashlib,shutil,zipfile
import numpy as np
import pandas as pd
HERE=Path(__file__).resolve().parent
REPO=HERE.parents[2]
PKG=HERE/'package';PKG.mkdir(exist_ok=True)
old=HERE.parent/'frame500/package'
static=old/'data/static'
arrays={}
for name in ['obstacle_vertices','obstacle_faces','mesh_faces']:
    arrays[name]=np.load(static/(name+'.npy')).reshape(-1,3)
foot=arrays['obstacle_vertices'];faces=arrays['mesh_faces'];tip=float(foot[:,0].min())
allmetrics=[];summaries=[];pointrows=[]
for start in [342,475]:
    root=HERE/f'results/at{start}'
    def load(rel,field='position'):
        return np.load(root/rel/(field+'.npy'))
    files=['position.npy','velocity.npy','old_position.npy','last_position.npy','acceleration.npy','rest_position.npy','mass.npy','inv_mass.npy','sdf.npy','contacts.csv','state.json']
    same={n:len({hashlib.sha256((root/b/n).read_bytes()).hexdigest() for b in ['checkpoint','original/input','mode16/input','original_check/input']})==1 for n in files}
    assert all(same.values())
    replay=[]
    for f in range(start+1,start+4):
        for field in ['position','velocity','old_position','last_position','acceleration']:
            replay.append(float(np.abs(load(f'original/frame_{f}',field)-load(f'original_check/frame_{f}',field)).max()))
    assert max(replay)==0
    gui=np.load(static/'gui500_mesh_position.npy')
    gui_error=float(np.abs(load('original/frame_500')-gui).max());assert gui_error==0
    x0=load('checkpoint');toe_ids=np.flatnonzero(x0[:,0]<tip+.035)
    sdf0=load('checkpoint','sdf').ravel()
    watch=sorted(set([int(x0[:,0].argmin()),int(toe_ids[sdf0[toe_ids].argmin()])]))
    m=pd.read_csv(root/'metrics.csv');m['fork_frame']=start
    allmetrics.append(m)
    for field in ['position','velocity','sdf']:
        arrays[f'at{start}_checkpoint_{field}']=load('checkpoint',field)
        arrays[f'at{start}_initialized_{field}']=load(f'mode16/frame_{start+1}_initialized',field)
    for branch in ['original','mode16']:
        for f in range(start+1,501):
            for field in ['position','velocity','sdf']:
                arrays[f'at{start}_{branch}_{f}_{field}']=load(f'{branch}/frame_{f}',field)
            x=load(f'{branch}/frame_{f}');v=load(f'{branch}/frame_{f}','velocity');d=load(f'{branch}/frame_{f}','sdf').ravel()
            for vid in watch:
                pointrows.append(dict(start=start,branch=branch,frame=f,vertex=vid,sdf_mm=float(d[vid]*1000),x_mm=float(x[vid,0]*1000),y_mm=float(x[vid,1]*1000),z_mm=float(x[vid,2]*1000),vx=float(v[vid,0]),vy=float(v[vid,1]),vz=float(v[vid,2]),speed=float(np.linalg.norm(v[vid])),displacement_mm=float(np.linalg.norm(x[vid]-x0[vid])*1000)))
        for f in range(start+1,start+4):
            for it in range(26):
                for side in ['before','after']:
                    for field in ['position','velocity','sdf']:
                        arrays[f'at{start}_{branch}_{f}_it{it}_{side}_{field}']=load(f'{branch}/stages/frame_{f}_iteration_{it}_{side}',field)
    for f in range(start-5,start+1):
        arrays[f'baseline_{f}_position']=load(f'baseline/frame_{f}')
    init=load(f'mode16/frame_{start+1}_initialized')
    summaries.append(dict(fork=start,same_state=same,replay_error=max(replay),gui500_error=gui_error,watch_vertices=watch,initialization_max_shift_mm=float(np.linalg.norm(init-x0,axis=1).max()*1000),common_inside=int((sdf0<0).sum()),common_gap_mm=max(0,float(x0[:,0].min()-tip)*1000),common_min_sdf_mm=float(sdf0.min()*1000)))
    with zipfile.ZipFile(PKG/f'checkpoint_{start}.zip','w',zipfile.ZIP_DEFLATED) as z:
        for f in (root/'checkpoint').iterdir():z.write(f,'checkpoint/'+f.name)
        z.write(root/'constraint_state.csv','constraint_state.csv')
        z.write(root/'experiment.json','experiment.json')
    shutil.copy2(root/'experiment.json',PKG/f'experiment_{start}.json')
metrics=pd.concat(allmetrics,ignore_index=True)
metrics.to_csv(PKG/'metrics.csv',index=False,encoding='utf-8-sig')
pd.DataFrame(pointrows).to_csv(PKG/'point_history.csv',index=False,encoding='utf-8-sig')
baseline=pd.concat([metrics[(metrics.fork_frame==342)&(metrics.branch=='baseline')],metrics[(metrics.fork_frame==342)&(metrics.branch=='original')]]).sort_values('frame')
thresholds=[]
for t in [0,.2,1,5,10,20,30]:
    q=baseline[baseline.toe_escape_mm>t].iloc[0]
    thresholds.append(dict(threshold_mm=t,frame=int(q.frame),gap_mm=float(q.toe_escape_mm)))
# Shared original trajectories must match even when fork times differ.
for f in range(476,501):
    assert np.array_equal(arrays[f'at342_original_{f}_position'],arrays[f'at475_original_{f}_position'])

from geometry import front_distance
origin=foot[foot[:,0].argmin()]
trace=[]
for frame in range(0,501):
    if frame==0:x=np.load(HERE/'results/at342/baseline/frame_0/position.npy')
    elif frame<=342:x=np.load(HERE/f'results/at342/baseline_positions/frame_{frame}.npy')
    else:x=arrays[f'at342_original_{frame}_position']
    arrays[f'baseline_{frame}_position']=x
    distance,face_id=front_distance(x,faces,origin)
    trace.append(dict(branch='original',fork=342,frame=frame,front_distance_mm=distance*1000,face_id=face_id))
for start in [342,475]:
    for frame in range(start+1,501):
        x=arrays[f'at{start}_mode16_{frame}_position'];distance,face_id=front_distance(x,faces,origin)
        trace.append(dict(branch='mode16',fork=start,frame=frame,front_distance_mm=distance*1000,face_id=face_id))
tip_trace=pd.DataFrame(trace);tip_trace.to_csv(PKG/'tip_trace.csv',index=False,encoding='utf-8-sig')
original=tip_trace[tip_trace.branch=='original'];neg=original[original.front_distance_mm<0]
first=int(original[original.front_distance_mm>=0].frame.max())+1
assert (original[original.frame>=first].front_distance_mm<0).all()
assert first==343,(first,neg.head())
assert float(original[original.frame==342].front_distance_mm.iloc[0])>0
kin=[]
for start in [342,475]:
    for branch in ['original','mode16']:
        prev=arrays[f'at{start}_checkpoint_position']
        for frame in range(start+1,501):
            x=arrays[f'at{start}_{branch}_{frame}_position'];v=arrays[f'at{start}_{branch}_{frame}_velocity'];d=arrays[f'at{start}_{branch}_{frame}_sdf'].ravel();dx=np.linalg.norm(x-prev,axis=1)
            kin.append(dict(fork=start,branch=branch,frame=frame,max_move_mm=float(dx.max()*1000),moving_vertices=int((dx>1e-7).sum()),inside_still=int(((d<0)&(dx<1e-9)).sum()),rms_speed=float(np.sqrt(np.mean(np.sum(v*v,axis=1))))))
            prev=x
pd.DataFrame(kin).to_csv(PKG/'motion.csv',index=False,encoding='utf-8-sig')
np.savez_compressed(PKG/'states.npz',**arrays)

report=dict(onset_definition='Start of the last uninterrupted toe-tip exposure episode continuing through original frame 500, measured by actual -X line/cloth intersections',onset_frame=first,bounding_extent_onset=thresholds[0]['frame'],tip_vertex=int(foot[:,0].argmin()),onset_cloth_face=2397,onset_cloth_vertices=[13,17,18],thresholds=thresholds,experiments=summaries,foot_tip_x_mm=tip*1000,early_transient_exposure_frames=original[(original.frame<95)&(original.front_distance_mm<0)].frame.tolist(),notes=['Primary onset uses actual triangle intersection through the toe tip; extent gap is a separate secondary measure.','Neither measure is the full exposed surface area of all toes.','Original frames 26-27 and 29-94 have earlier transient tip exposure; frames 95-342 are covered, then sustained exposure starts at 343.','Existing local penetrations are present before the sustained tip exposure.','475 is a sensitivity case before exposure exceeds 10 mm; not the first exposure.'])
(PKG/'summary.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf8')
print(json.dumps(report,ensure_ascii=False,indent=2))
print(metrics[(metrics.branch.isin(['original','mode16']))&metrics.frame.isin([343,344,345,476,477,478,500])].to_string(index=False))
