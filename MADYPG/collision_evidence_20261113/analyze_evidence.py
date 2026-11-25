"""Produce readable evidence tables, figures, and offline interactive viewer."""
from pathlib import Path
import csv,json,hashlib,base64
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from reproduce import SDF
ROOT=Path(__file__).resolve().parent
watch=[1298,1432,1440,1460,1463]
def load(stage,field):return np.load(ROOT/f'native/{stage}_{field}.npy').squeeze()
def writecsv(name,rows):
 with open(ROOT/name,'w',newline='',encoding='utf-8-sig') as f:
  w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
sdf=SDF(ROOT/'native/foot.cdf')
stages=['initial','predicted']+[f'iteration_{i}' for i in range(12)]+['first_before','first_after']+[f'iteration_{i}' for i in range(12,25)]+['final']
labels=['초기 상태 · frame 0','외력 + 적분 직후 · 1298 임시 관통']+[f'위치 반복 {i+1} 종료' for i in range(12)]+['반복 13 / 그룹 8 / 제약 3653 직전','반복 13 / 그룹 8 / 제약 3653 직후']+[f'위치 반복 {i+1} 종료' for i in range(12,25)]+['접촉 속도 보정 후 · frame 1']
rows=[]
for stage,label in zip(stages,labels):
 x=load(stage,'position');v=load(stage,'velocity');d=load(stage,'sdf')
 for vi in watch:
  rows.append(dict(stage=stage,label=label,vertex0=vi,x_mm=x[vi,0]*1000,y_mm=x[vi,1]*1000,z_mm=x[vi,2]*1000,sdf_mm=d[vi]*1000,vx_m_s=v[vi,0],vy_m_s=v[vi,1],vz_m_s=v[vi,2],inside_count=int((d<0).sum()),valid_sdf_count=int((d<1e100).sum())))
writecsv('stage_values_mm.csv',rows)
events=list(csv.DictReader(open(ROOT/'native/crossings.csv')))
trans=list(csv.DictReader(open(ROOT/'native/transitions.csv')))
human=[dict(phase='integration',iteration1='',group1='',constraint0='',type='semiImplicitEuler',vertex0=1298,direction='enter',before_sdf_mm=load('initial','sdf')[1298]*1000,after_sdf_mm=load('predicted','sdf')[1298]*1000)]
for r in trans:human.append(dict(phase='position_projection',iteration1=int(r['iteration0'])+1,group1=int(r['group0'])+1,constraint0=int(r['constraint0']),type=r['type'],vertex0=int(r['vertex0']),direction=r['direction'],before_sdf_mm=float(r['before_sdf_m'])*1000,after_sdf_mm=float(r['after_sdf_m'])*1000))
writecsv('transitions_mm.csv',human)
raw=list(csv.DictReader(open(ROOT/'native/watched.csv')))
fig,ax=plt.subplots(figsize=(11,5.5),layout='constrained')
colors={1298:'#7c3aed',1432:'#d97706',1440:'#059669',1460:'#2563eb',1463:'#dc2626'}
for vi in watch:
 rr=[r for r in raw if int(r['vertex0'])==vi]
 xx=[-1,0]+[int(r['iteration0'])*28+int(r['group0'])+1 for r in rr]
 yy=[load('initial','sdf')[vi]*1000,load('predicted','sdf')[vi]*1000]+[float(r['sdf_m'])*1000 for r in rr]
 ax.plot(xx,yy,label=f'vertex {vi}',color=colors[vi],lw=1.5)
ax.axhline(0,color='black',lw=1);ax.axvline(12*28+8,color='#dc2626',ls=':',lw=1)
ax.set(xlabel='Solver group boundaries (0 = after integration; 700 = 25 iterations)',ylabel='Signed distance to foot SDF (mm)',title='One physical step: transient penetration and four persistent penetrations')
ax.legend(ncol=5,loc='upper right');ax.grid(alpha=.2)
fig.savefig(ROOT/'sdf_timeline.png',dpi=170);plt.close(fig)
fig,axes=plt.subplots(1,2,figsize=(12,5),layout='constrained')
for ax,vi,sa,sb in [(axes[0],1298,'initial','predicted'),(axes[1],1463,'first_before','first_after')]:
 a=load(sa,'position')[vi].astype(float);b=load(sb,'position')[vi].astype(float);mid=(a+b)/2
 _,n=sdf(mid,True);n=n[0]/np.linalg.norm(n[0]);u=b-a;u-=np.dot(u,n)*n;u/=np.linalg.norm(u)
 extent=max(np.linalg.norm(b-a)*.7,5e-5);axis=np.linspace(-extent,extent,160);U,V=np.meshgrid(axis,axis)
 points=mid+U[...,None]*u+V[...,None]*n;D=sdf(points.reshape(-1,3)).reshape(U.shape)*1000
 ax.contourf(U*1000,V*1000,D,levels=[-1e6,0,1e6],colors=['#fee2e2','#e0f2fe'],alpha=.8)
 ax.contour(U*1000,V*1000,D,levels=[0],colors=['#111827'],linewidths=1.5)
 aa=np.array([np.dot(a-mid,u),np.dot(a-mid,n)])*1000;bb=np.array([np.dot(b-mid,u),np.dot(b-mid,n)])*1000
 ax.annotate('',xy=bb,xytext=aa,arrowprops=dict(arrowstyle='->',color='#7c3aed',lw=2))
 ax.scatter(*aa,c='#2563eb',s=45);ax.scatter(*bb,c='#dc2626',s=45)
 ax.set_title(f'Vertex {vi}: {load(sa,"sdf")[vi]*1000:+.6f} -> {load(sb,"sdf")[vi]*1000:+.6f} mm')
 ax.set(xlabel='Tangential direction (mm)',ylabel='Local outward-normal direction (mm)',aspect='equal')
 ax.text(.02,.02,'Blue: SDF > 0 / Red: SDF < 0\nArrow: discrete position correction, not physical time',transform=ax.transAxes,fontsize=8)
fig.savefig(ROOT/'crossing_closeups.png',dpi=170);plt.close(fig)
# An offline Canvas viewer: data in millimetres; the raw arrays retain full precision.
data=dict(watch=watch,labels=labels,foot=np.round(np.load(ROOT/'obstacle_vertices.npy').astype(float)*1000,6).tolist(),footFaces=np.load(ROOT/'obstacle_faces.npy').tolist(),faces=np.load(ROOT/'snapshot_000001/mesh_faces.npy').tolist(),frames=[])
for stage in stages:
 d=load(stage,'sdf');data['frames'].append(dict(x=np.round(load(stage,'position').astype(float)*1000,6).tolist(),s=[float(d[i]*1000) for i in watch],inside=int((d<0).sum())))
template='''<!doctype html><html lang="ko"><meta charset="utf-8"><title>run_0007 관통 증거</title>
<style>body{font:16px system-ui;margin:24px;background:#f8fafc;color:#172033}h1{font-size:25px}button,select,input{font:inherit;margin:5px;padding:6px}canvas{background:white;width:100%;height:560px;border:1px solid #ccd3df;touch-action:none}table{border-collapse:collapse}td,th{padding:7px 16px;border:1px solid #ccd3df}img{max-width:100%}.note{background:#fff3cd;padding:12px}#status{font-size:20px;font-weight:600}</style>
<h1>run_0007: 첫 물리 스텝 안의 관통</h1>
<p class="note">처음 관통은 적분 직후 정점 1298입니다. 이후 밖으로 복귀합니다. 최종적으로 남는 4개 정점 중 첫 관통은 제약 3653의 정점 1463입니다. 물리 시간 0 → 0.001초 안의 수치 계산 단계를 표시하며, 반복 번호는 추가 물리 시간이 아닙니다.</p>
<label>초점 <select id="focus"><option value="1298">1298 · 가장 먼저 일시 관통</option><option value="1463">1463 · 제약에서 최초 관통</option><option value="1440">1440</option><option value="1460">1460</option><option value="1432">1432</option><option value="all">전체</option></select></label>
<button id="prev">이전 단계</button><button id="next">다음 단계</button><button id="reset">시점 초기화</button>
<p><input id="stage" type="range" min="0" max="29" value="0" style="width:90%"></p><p id="status"></p>
<canvas id="view"></canvas><p>드래그: 회전 / 휠: 확대. 회색 면: 원본 발 삼각형 / 파란 선: 베이스 메시 / 빨간 점: SDF 내부 / 파란 점: 외부. 점은 보기 쉽게 확대했으며 실 반지름을 뜻하지 않습니다. 발 삼각형과 SDF 표면은 완전히 같지 않을 수 있습니다.</p>
<table><thead><tr><th>정점 번호 (0-based)</th><th>SDF (mm)</th><th>판정</th></tr></thead><tbody id="values"></tbody></table>
<h2>SDF 추적</h2><img src="data:image/png;base64,TIMELINE"><h2>경계 통과 확대</h2><img src="data:image/png;base64,CLOSEUP">
<p>표와 그림의 증거는 C++ 계측 실행에서 수집했습니다. Python은 초기 상태에서 계산해 매 반복의 위치와 최종 SDF가 정확히 일치했습니다. 전체 설명은 README_KO.md, 원시 데이터는 native/, 재현 코드는 reproduce.py를 보세요.</p>
<script>const D=DATA;const cv=document.getElementById('view'),ctx=cv.getContext('2d'),slider=document.getElementById('stage'),focus=document.getElementById('focus');slider.max=D.frames.length-1;let yaw=.6,pitch=.35,zoom=1,drag=null;
function draw(){const w=cv.clientWidth,h=cv.clientHeight;cv.width=w*devicePixelRatio;cv.height=h*devicePixelRatio;ctx.setTransform(devicePixelRatio,0,0,devicePixelRatio,0,0);ctx.clearRect(0,0,w,h);const fi=+slider.value,f=D.frames[fi],all=focus.value==='all',vi=all?1463:+focus.value;const center=all?[-65,-25,0]:D.frames[0].x[vi].map((v,k)=>(v+D.frames.at(-1).x[vi][k])/2);const scale=(all?2:15)*zoom;
function proj(p){let x=p[0]-center[0],y=p[1]-center[1],z=p[2]-center[2];let a=Math.cos(yaw)*x-Math.sin(yaw)*z,b=Math.sin(yaw)*x+Math.cos(yaw)*z;return [w/2+a*scale,h/2-(Math.cos(pitch)*y-Math.sin(pitch)*b)*scale,Math.sin(pitch)*y+Math.cos(pitch)*b]}
function near(p){return all||Math.hypot(...p.map((v,k)=>v-center[k]))<45/Math.sqrt(zoom)}
const fp=D.foot.map(proj);let tris=D.footFaces.filter(t=>t.some(i=>near(D.foot[i]))).sort((a,b)=>fp[a[0]][2]-fp[b[0]][2]);ctx.fillStyle='rgba(100,116,139,0.22)';ctx.strokeStyle='rgba(100,116,139,0.12)';ctx.lineWidth=.4;for(const t of tris){ctx.beginPath();t.forEach((j,k)=>k?ctx.lineTo(...fp[j].slice(0,2)):ctx.moveTo(...fp[j].slice(0,2)));ctx.closePath();ctx.fill();ctx.stroke()}
const xp=f.x.map(proj);ctx.strokeStyle='rgba(37,99,235,.35)';ctx.lineWidth=.7;for(const t of D.faces){if(!t.some(i=>near(f.x[i])))continue;ctx.beginPath();t.forEach((j,k)=>k?ctx.lineTo(...xp[j].slice(0,2)):ctx.moveTo(...xp[j].slice(0,2)));ctx.closePath();ctx.stroke()}
ctx.font='bold 14px system-ui';D.watch.forEach((i,k)=>{if(!near(f.x[i]))return;const p=xp[i];ctx.fillStyle=f.s[k]<0?'#dc2626':'#2563eb';ctx.beginPath();ctx.arc(p[0],p[1],i===vi?7:4,0,2*Math.PI);ctx.fill();ctx.fillText(String(i),p[0]+10,p[1]-7)});
document.getElementById('status').textContent=D.labels[fi]+' | 내부 정점 '+f.inside+'개';document.getElementById('values').innerHTML=D.watch.map((i,k)=>`<tr><td>${i}</td><td>${f.s[k].toFixed(9)}</td><td>${f.s[k]<0?'내부':'외부'}</td></tr>`).join('')}
slider.oninput=draw;focus.onchange=()=>{zoom=1;draw()};document.getElementById('prev').onclick=()=>{slider.value=Math.max(0,+slider.value-1);draw()};document.getElementById('next').onclick=()=>{slider.value=Math.min(+slider.max,+slider.value+1);draw()};document.getElementById('reset').onclick=()=>{yaw=.6;pitch=.35;zoom=1;draw()};cv.onpointerdown=e=>{drag=[e.clientX,e.clientY];cv.setPointerCapture(e.pointerId)};cv.onpointermove=e=>{if(!drag)return;yaw+=(e.clientX-drag[0])*.01;pitch+=(e.clientY-drag[1])*.01;drag=[e.clientX,e.clientY];draw()};cv.onpointerup=()=>drag=null;cv.onwheel=e=>{e.preventDefault();zoom=Math.max(.2,Math.min(20,zoom*Math.exp(-e.deltaY*.001)));draw()};window.onresize=draw;draw();</script></html>'''
for tag,file in [('TIMELINE','sdf_timeline.png'),('CLOSEUP','crossing_closeups.png')]:template=template.replace(tag,base64.b64encode((ROOT/file).read_bytes()).decode())
template=template.replace('DATA',json.dumps(data,separators=(',',':'),ensure_ascii=False));(ROOT/'evidence_viewer.html').write_text(template,encoding='utf-8')
summary={'earliest_discrete_inside_stage':'predicted','earliest_vertex0':1298,'first_constraint_crossing':events[0],'transitions':human,'stage_counts':{s:int((load(s,'sdf')<0).sum()) for s in stages},'contact_changes_position':bool(not np.array_equal(load('before_contact','position'),load('final','position')))}
for field in ['position','velocity','sdf']:
 p=ROOT/f'native/original_controller_final_{field}.npy'
 if p.exists():summary['original_controller_'+field+'_equal']=bool(np.array_equal(np.load(p),np.load(ROOT/f'native/final_{field}.npy')))
(ROOT/'evidence_summary.json').write_text(json.dumps(summary,indent=2,ensure_ascii=False),encoding='utf-8')
print('Created readable tables, two plots, and evidence_viewer.html')
