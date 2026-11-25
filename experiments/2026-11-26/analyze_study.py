from pathlib import Path
import csv,json,hashlib,shutil,sys
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from mpl_toolkits.mplot3d.art3d import Poly3DCollection
here=Path(__file__).resolve().parent;root=here.parents[1];res=here/'results';out=here/'analysis';out.mkdir(exist_ok=True)
modes=['original','vertex26','face26','face6','face2']
meta=json.loads((res/'run_metadata.json').read_text());reps=meta['repeats'];frames=meta['frames']
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
inputs=['position','velocity','old','last','acceleration'];identity={}
for field in inputs:
 hashes={sha(res/f'{m}_r{r}'/f'input_{field}.npy') for m in modes for r in range(1,reps+1)}
 identity[field]={'distinct_hashes':len(hashes),'sha256':sorted(hashes)}
assert all(x['distinct_hashes']==1 for x in identity.values()),'Input state mismatch'
reference=np.load(root/'MADYPG/collision_evidence_20261113/native/original_controller_final_position.npy')
baseline=np.load(res/'original_r1/frame_1_position.npy')
referr=float(np.max(np.abs(reference-baseline)));assert referr<1e-7
mesh=np.load(root/'MADYPG/collision_evidence_20261113/snapshot_000001/mesh_faces.npy').reshape(-1,3)
edges=np.unique(np.sort(np.concatenate([mesh[:,[0,1]],mesh[:,[1,2]],mesh[:,[2,0]]]),axis=1),axis=0)
initial=np.load(res/'original_r1/input_position.npy');length=np.linalg.norm(initial[edges[:,0]]-initial[edges[:,1]],axis=1)
records=[];tables={};crossings={}
for mode in modes:
 runs=[np.genfromtxt(res/f'{mode}_r{r}'/'metrics.csv',delimiter=',',names=True) for r in range(1,reps+1)]
 assert all(len(a)==frames for a in runs)
 tables[mode]=runs[0]
 ds=[]
 for r in range(1,reps+1):
  lines=(res/f'{mode}_r{r}'/'run.log').read_text().splitlines()
  ds.append(np.array([[float(x) for x in s.split(',')[1:]] for s in lines if s.startswith('FACE16,')]))
 crossings[mode]=ds[0]
 times=np.concatenate([a['step_ms'][5:] for a in runs]);hooks=np.concatenate([a['hook_ms'][5:] for a in runs])
 a=runs[0];d=ds[0];last=np.load(res/f'{mode}_r1'/f'frame_{frames}_position.npy')
 init=np.load(res/f'{mode}_r1/initialized_position.npy');repeat_equal=all(np.array_equal(last,np.load(res/f'{mode}_r{r}'/f'frame_{frames}_position.npy')) for r in range(2,reps+1))
 ratio=np.linalg.norm(last[edges[:,0]]-last[edges[:,1]],axis=1)/np.maximum(length,1e-12)
 reference_last=np.load(res/'face26_r1'/f'frame_{frames}_position.npy')
 shape_distance=np.linalg.norm(last-reference_last,axis=1)*1000
 no_valid=np.flatnonzero(a['min_vertex_sdf']>=1e99)
 records.append({'mode':mode,'step_median_ms':float(np.median(times)),'step_p95_ms':float(np.percentile(times,95)),'hook_median_ms':float(np.median(hooks)),'step_equivalent_hz':float(1000/np.median(times)),'same_input_first_step_median_ms':float(np.median([run['step_ms'][0] for run in runs])),'first_frame_inside_vertices':int(a['inside_vertices'][0]),'first_frame_min_sdf_mm':float(a['min_vertex_sdf'][0]*1000),'max_crossed_faces':int(d[:,1].max()),'frames_with_crossings':int((d[:,1]>0).sum()),'final_crossed_faces':int(d[-1,1]),'final_toe_escape_mm':float(d[-1,3]),'first_toe_escape_over_30mm_frame':int(np.flatnonzero(d[:,3]>30)[0]+1) if np.any(d[:,3]>30) else None,'first_all_vertices_outside_sdf_grid_frame':int(no_valid[0]+1) if len(no_valid) else None,'initialization_max_displacement_mm':float(np.linalg.norm(init-initial,axis=1).max()*1000),'final_edge_ratio_p95':float(np.percentile(ratio,95)),'final_edge_ratio_max':float(ratio.max()),'final_rms_position_difference_from_face26_mm':float(np.sqrt(np.mean(shape_distance**2))),'final_max_position_difference_from_face26_mm':float(shape_distance.max()),'repeat_final_positions_bitwise_equal':repeat_equal})
syncheck=np.genfromtxt(res/'synthetic.csv',delimiter=',',names=True,dtype=None,encoding='utf8')
synthetic_separated=bool(np.min(syncheck['face_z'])>=.5)
assert synthetic_separated,'Synthetic result still crosses box top plane'
summary={'metadata':meta,'input_identity':identity,'baseline_reference_max_abs':referr,'synthetic_independent_box_top_separation':synthetic_separated,'results':records,'limitations':['Reconstructed frame-0 snapshot, not full GUI state replay','Input old/last/acceleration are reconstructed equally, not recorded original history','CPU timings include hook instrumentation and exclude rendering','Crossing diagnostic omits coplanar/edge contacts and containment','SDF counts ignore outside-grid samples; zero after escape does not mean successful contact','Edge ratios are relative to imported input, not stress or energy measurements']}
(out/'summary.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding='utf8')
with (out/'comparison.csv').open('w',encoding='utf-8-sig',newline='') as f:w=csv.DictWriter(f,fieldnames=list(records[0]));w.writeheader();w.writerows(records)
fig,ax=plt.subplots(2,2,figsize=(12,8),layout='constrained')
for m in modes:
 a=tables[m];d=crossings[m];ax[0,0].plot(a['frame'],a['step_ms'],label=m,linewidth=.8);ax[0,1].plot(d[:,0],d[:,1],label=m);ax[1,0].plot(d[:,0],d[:,3],label=m)
 valid=a['min_vertex_sdf']<1e99;ax[1,1].plot(a['frame'],np.where(valid,a['min_vertex_sdf']*1000,np.nan),label=m)
for a,title,y in zip(ax.flat,['CPU step including instrumentation','Open-triangle edge crossings','Toe escape diagnostic','Minimum valid vertex SDF'],['ms','cloth faces','mm','mm']):a.set_title(title);a.set_xlabel('Frame');a.set_ylabel(y);a.grid(alpha=.2)
ax[0,0].legend(fontsize=8);ax[1,0].set_yscale('symlog',linthresh=1)
fig.suptitle(f'{frames} frames | fixed input | 25 cloth iterations | OMP=1')
fig.savefig(out/'long_run_comparison.png',dpi=170);plt.close(fig)
fig,ax=plt.subplots(figsize=(8,4),layout='constrained');ax.bar(modes,[r['step_median_ms'] for r in records]);ax.set_ylabel('Median CPU step ms');ax.set_title(f'{reps} repeats, first 5 frames excluded; not GUI FPS');ax.grid(axis='y',alpha=.2);fig.savefig(out/'timing.png',dpi=170);plt.close(fig)
# Exact synthetic triangle viewed in its x-z plane, without perspective ambiguity.
syn=np.genfromtxt(res/'synthetic.csv',delimiter=',',names=True,dtype=None,encoding='utf8')
fig,axes=plt.subplots(1,2,figsize=(10,4),layout='constrained')
for ax,prefix,title in zip(axes,['proposed','face'],['Proposed: vertices outside, triangle intersects','Actual C++ face contact result']):
 x=syn[prefix+'_x'];z=syn[prefix+'_z'];ax.fill([-.5,.5,.5,-.5],[-.5,-.5,.5,.5],alpha=.25,color='gray',label='Closed box section');ax.plot(np.r_[x,x[0]],np.r_[z,z[0]],'-o',color='#1668a8',label='Cloth triangle');ax.set_aspect('equal');ax.set_xlim(-2.2,2.2);ax.set_ylim(-1,1.6);ax.set_xlabel('x');ax.set_ylabel('z');ax.set_title(title,fontsize=10);ax.grid(alpha=.2)
axes[0].plot(0,0,'rx',label='Interior witness');axes[0].legend(fontsize=8);fig.savefig(out/'synthetic_contact.png',dpi=180);plt.close(fig)
# First-frame local geometry: same input, actual saved output from each mode.
ox=np.load(root/'MADYPG/collision_evidence_20261113/obstacle_vertices.npy').reshape(-1,3);of=np.load(root/'MADYPG/collision_evidence_20261113/obstacle_faces.npy').reshape(-1,3)
delta=np.linalg.norm(baseline-np.load(res/'face26_r1/frame_1_position.npy'),axis=1);watch=int(np.argmax(delta));center=baseline[watch];radius=.025
cloth_mask=np.any(np.linalg.norm(initial[mesh]-center,axis=2)<radius,axis=1);foot_mask=np.any(np.linalg.norm(ox[of]-center,axis=2)<radius,axis=1)
fig=plt.figure(figsize=(12,4),layout='constrained')
for n,m in enumerate(['original','vertex26','face26']):
 ax=fig.add_subplot(1,3,n+1,projection='3d');pos=np.load(res/f'{m}_r1/frame_1_position.npy');ax.add_collection3d(Poly3DCollection(ox[of[foot_mask]],facecolor='#bbbbbb',alpha=.35,edgecolor='none'));ax.add_collection3d(Poly3DCollection(pos[mesh[cloth_mask]],facecolor='#2386c8',alpha=.35,edgecolor='#14577b',linewidth=.2));ax.scatter(*pos[watch],color='red',s=22)
 ax.set_xlim(center[0]-radius,center[0]+radius);ax.set_ylim(center[1]-radius,center[1]+radius);ax.set_zlim(center[2]-radius,center[2]+radius);ax.set_box_aspect((1,1,1));ax.view_init(22,-65);ax.set_title(m);ax.tick_params(labelsize=6)
fig.suptitle(f'Frame 1 local geometry around vertex {watch} | same input');fig.savefig(out/'frame1_closeup.png',dpi=180);plt.close(fig)
final_modes=['face26','face6','face2'];finals=[np.load(res/f'{m}_r1'/f'frame_{frames}_position.npy') for m in final_modes]
combined=np.concatenate([ox]+finals);lo=combined.min(axis=0);hi=combined.max(axis=0);mid=(lo+hi)/2;half=float((hi-lo).max())*.55
fig=plt.figure(figsize=(12,5),layout='constrained')
for n,(m,pos) in enumerate(zip(final_modes,finals)):
 ax=fig.add_subplot(1,3,n+1,projection='3d');ax.add_collection3d(Poly3DCollection(ox[of],facecolor='#8c9297',alpha=.65,edgecolor='none'));ax.add_collection3d(Poly3DCollection(pos[mesh],facecolor='#208dcc',alpha=.35,edgecolor='#14577b',linewidth=.1));ax.set_xlim(mid[0]-half,mid[0]+half);ax.set_ylim(mid[1]-half,mid[1]+half);ax.set_zlim(mid[2]-half,mid[2]+half);ax.set_box_aspect((1,1,1));ax.view_init(22,-65);ax.set_title(m);ax.tick_params(labelsize=6)
fig.suptitle(f'Frame {frames}: same camera and scale | contact counts do not imply equal shape');fig.savefig(out/'final_shape_comparison.png',dpi=170);plt.close(fig)
print(json.dumps({'reference_error':referr,'results':records},ensure_ascii=False,indent=2))
