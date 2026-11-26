"""Frame-by-frame scientific views; actual saved positions, no interpolated physics."""
from pathlib import Path
import numpy as np
import hashlib
import json
import plotly.graph_objects as go
from plotly.subplots import make_subplots
from geometry import front_distance

FRAMES=list(range(342,544))  # before + onset + 200 subsequent frames
FACE=9

def get_state(z,branch,frame,field='position'):
    return z[f'at342_checkpoint_{field}'] if frame==342 else z[f'at342_{branch}_{frame}_{field}']

def compact(vertices,faces):
    ids=np.unique(faces)
    return vertices[ids],np.searchsorted(ids,faces),ids

def mesh(vertices,faces,color,name,opacity=1.,legend=False):
    return go.Mesh3d(x=vertices[:,0],y=vertices[:,1],z=vertices[:,2],i=faces[:,0],j=faces[:,1],k=faces[:,2],color=color,opacity=opacity,name=name,showlegend=legend,flatshading=True,lighting=dict(ambient=.8,diffuse=.6),hovertemplate=name+'<br>x=%{x:.4f} mm<br>y=%{y:.4f} mm<br>z=%{z:.4f} mm<extra></extra>')

def marker(points,color,name,size=4,text=None,legend=False):
    return go.Scatter3d(x=points[:,0],y=points[:,1],z=points[:,2],mode='markers+text' if text else 'markers',text=text,textposition='top center',marker=dict(color=color,size=size),name=name,showlegend=legend,hovertemplate=name+'<br>x=%{x:.4f} mm<br>y=%{y:.4f} mm<br>z=%{z:.4f} mm<extra></extra>')

def caption(z,frame,local=False):
    foot=z['obstacle_vertices'];faces=z['mesh_faces'];tip=foot[np.argmin(foot[:,0])]
    fields=[]
    for b,label in [('original','원본'),('mode16','16번')]:
        x=get_state(z,b,frame)
        d,fi=front_distance(x,faces,tip)
        if local:
            tri=x[faces[FACE]]
            move=np.linalg.norm(tri.mean(0)-z['at342_checkpoint_position'][faces[FACE]].mean(0))*1000
            fields.append(f'{label}: 면 중심 이동 {move:.3f} mm')
        else:fields.append(f'{label}: 천이 발끝 앞 {d*1000:+.6f} mm / 발끝 앞 면 {fi}')
    phase='전환 직전 · 같은 입력' if frame==342 else '관통 시작' if frame==343 else f'관통 시작 후 {frame-343}프레임'
    return f'<b>{frame}프레임 — {phase}</b><br>'+ '　 /　 '.join(fields)

def layout(fig,z,scenes,local=False):
    fig.update_layout(height=660,margin=dict(l=0,r=0,t=105,b=120),paper_bgcolor='white',font=dict(family='Malgun Gothic',size=13),scene=scenes,scene2=scenes,uirevision='keep-camera',legend=dict(orientation='h',y=-.08),annotations=list(fig.layout.annotations)+[dict(text=caption(z,342,local),xref='paper',yref='paper',x=.5,y=1.19,xanchor='center',showarrow=False,font=dict(size=14))],updatemenus=[dict(type='buttons',direction='left',x=0,y=-.18,xanchor='left',yanchor='top',buttons=[dict(label='재생',method='animate',args=[None,dict(frame=dict(duration=400,redraw=True),transition=dict(duration=0),fromcurrent=True,mode='immediate')]),dict(label='정지',method='animate',args=[[None],dict(frame=dict(duration=0,redraw=True),transition=dict(duration=0),mode='immediate')])])],sliders=[dict(active=0,x=.16,len=.82,y=-.15,currentvalue=dict(prefix='프레임: ',font=dict(size=16)),pad=dict(t=25,b=5),steps=[dict(label=str(f),method='animate',args=[[str(f)],dict(mode='immediate',frame=dict(duration=0,redraw=True),transition=dict(duration=0))]) for f in FRAMES])])
    return fig

def full_view(z):
    foot=z['obstacle_vertices'];ff=z['obstacle_faces'];faces=z['mesh_faces'];tip=foot[np.argmin(foot[:,0])]
    # Fixed set of faces across every frame; prevents changing crop from looking like motion.
    keep=np.zeros(len(faces),bool)
    for b in ['original','mode16']:
        for f in FRAMES:
            x=get_state(z,b,f);keep|=np.any(x[faces][:,:,0]<tip[0]+.070,axis=1)
    selected=faces[keep];cloth_ids=np.unique(selected);cf=np.searchsorted(cloth_ids,selected)
    ft=foot[ff];fm=np.any(ft[:,:,0]<tip[0]+.070,axis=1);fv,ft,_=compact(foot,ff[fm])
    fig=make_subplots(rows=1,cols=2,specs=[[{'type':'scene'},{'type':'scene'}]],subplot_titles=['원본','342 종료 상태에서 켠 16번'])
    dynamic=[]
    def branch_traces(b,f):
        x=get_state(z,b,f);d=get_state(z,b,f,'sdf').ravel();inside=np.flatnonzero((d<0)&(x[:,0]<tip[0]+.070))
        return [mesh(x[cloth_ids]*1000,cf,'#389ec5','천',.62),mesh(x[faces[FACE]]*1000,np.array([[0,1,2]]),'#ed8a23','추적 면 9',.95),marker(x[inside]*1000,'#b90000','관통 정점',3)]
    for col,b in enumerate(['original','mode16'],1):
        fig.add_trace(mesh(fv*1000,ft,'#999999','발',.5,legend=col==1),row=1,col=col)
        for t in branch_traces(b,342):dynamic.append(len(fig.data));fig.add_trace(t,row=1,col=col)
        fig.add_trace(marker(tip.reshape(1,3)*1000,'black','기준 발끝',4,text=['발끝']),row=1,col=col)
    scene=dict(xaxis=dict(title='x (mm)',range=[float(tip[0]*1000-16),float(tip[0]*1000+70)]),yaxis=dict(title='y (mm)',range=[-65,15]),zaxis=dict(title='z (mm)',range=[-52,42]),aspectmode='data',camera=dict(eye=dict(x=-1.7,y=-1.4,z=.9)),uirevision='fixed-full')
    layout(fig,z,scene)
    annotations=[a.to_plotly_json() for a in fig.layout.annotations]
    fig.frames=[go.Frame(name=str(f),data=branch_traces('original',f)+branch_traces('mode16',f),traces=dynamic,layout=dict(annotations=annotations[:-1]+[dict(annotations[-1],text=caption(z,f))])) for f in FRAMES]
    return fig

def local_view(z):
    faces=z['mesh_faces'];ids=faces[FACE];start=z['at342_checkpoint_position'][ids]*1000
    foot=z['obstacle_vertices'];tip=foot[np.argmin(foot[:,0])]*1000
    allpoints=np.concatenate([get_state(z,b,f)[ids]*1000 for b in ['original','mode16'] for f in FRAMES]+[tip[None,:]])
    lo=allpoints.min(0)-2;hi=allpoints.max(0)+2
    fig=make_subplots(rows=1,cols=2,specs=[[{'type':'scene'},{'type':'scene'}]],subplot_titles=['원본 · 같은 면 9','16번 · 같은 면 9'])
    dynamic=[]
    def moving(b,f):
        tri=get_state(z,b,f)[ids]*1000
        border=tri[[0,1,2,0]]
        return [mesh(tri,np.array([[0,1,2]]),'#2877b8' if b=='original' else '#e07b24','현재 면 9',.6),go.Scatter3d(x=border[:,0],y=border[:,1],z=border[:,2],mode='lines',line=dict(color='#333333',width=5),showlegend=False),marker(tri,['#c63c32','#268844','#7549b8'],'추적 정점',5,text=[str(i) for i in ids])]
    for col,b in enumerate(['original','mode16'],1):
        # Only this one cloth face is displayed; no foot surface or neighboring cloth faces.
        fig.add_trace(mesh(start,np.array([[0,1,2]]),'#aaaaaa','342 기준 면',.16,legend=col==1),row=1,col=col)
        for k,vid in enumerate(ids):
            path=np.array([get_state(z,b,f)[vid]*1000 for f in FRAMES])
            fig.add_trace(go.Scatter3d(x=path[:,0],y=path[:,1],z=path[:,2],mode='lines',line=dict(color=['#c63c32','#268844','#7549b8'][k],width=2,dash='dot'),name=f'정점 {vid} 전체 경로',showlegend=col==1,opacity=.5),row=1,col=col)
        for t in moving(b,342):dynamic.append(len(fig.data));fig.add_trace(t,row=1,col=col)
        fig.add_trace(marker(tip[None,:],'black','기준 발끝 위치',4,text=['발끝 기준점']),row=1,col=col)
    scene=dict(xaxis=dict(title='x (mm)',range=[float(lo[0]),float(hi[0])]),yaxis=dict(title='y (mm)',range=[float(lo[1]),float(hi[1])]),zaxis=dict(title='z (mm)',range=[float(lo[2]),float(hi[2])]),aspectmode='data',camera=dict(eye=dict(x=-1.8,y=-1.4,z=1.1)),uirevision='fixed-local')
    layout(fig,z,scene,True)
    annotations=[a.to_plotly_json() for a in fig.layout.annotations]
    fig.frames=[go.Frame(name=str(f),data=moving('original',f)+moving('mode16',f),traces=dynamic,layout=dict(annotations=annotations[:-1]+[dict(annotations[-1],text=caption(z,f,True))])) for f in FRAMES]
    return add_foot_reference(fig,z)


def add_foot_reference(fig,z):
    reference=json.loads(Path(__file__).with_name('face9_foot_reference.json').read_text(encoding='utf8'))
    assert reference['cloth_face']==FACE
    foot=z['obstacle_vertices']*1000;foot_faces=z['obstacle_faces']
    records=reference['frames'];indices=[]
    def traces(frame,showlegend):
        rec=records[str(frame)]
        contact=set(rec['contact_vertices']);tested=set(rec['tested_vertices']);cached=set(rec['cached_vertices'])
        groups=[(sorted(cached-tested),'#bbbbbb','발 검색 후보점',2.5,False),(sorted(tested-contact),'#008c9e','실제 검사한 발 정점',4,True),(sorted(contact),'#df3030','접촉 판정 면의 발 정점',5,True)]
        result=[]
        for ids,color,name,size,labels in groups:
            points=foot[ids] if ids else np.empty((0,3))
            result.append(go.Scatter3d(x=points[:,0],y=points[:,1],z=points[:,2],mode='markers+text' if labels else 'markers',text=[f'F{i}' for i in ids],textposition='top center',textfont=dict(size=10,color=color),customdata=ids,marker=dict(color=color,size=size),name=name,showlegend=showlegend,hovertemplate='발 정점 %{customdata}<br>x=%{x:.5f} mm<br>y=%{y:.5f} mm<br>z=%{z:.5f} mm<extra>'+name+'</extra>'))
        # Draw only the tested foot faces as a thin wireframe, not the full foot.
        xyz=[]
        for fi in rec['tested_faces']:
            tri=foot[foot_faces[fi]]
            xyz.extend([*tri,tri[0],[np.nan,np.nan,np.nan]])
        xyz=np.asarray(xyz).reshape(-1,3)
        result.append(go.Scatter3d(x=xyz[:,0],y=xyz[:,1],z=xyz[:,2],mode='lines',line=dict(color='#629ba3',width=1),name='검사한 발 삼각형',showlegend=showlegend,hoverinfo='skip'))
        return result
    for col in [1,2]:
        for t in traces(343,col==2):
            indices.append(len(fig.data));fig.add_trace(t,row=1,col=col)
    allids=sorted(set().union(*(set(r['cached_vertices']) for r in records.values())))
    limits=foot[allids]
    for scene in [fig.layout.scene,fig.layout.scene2]:
        for k,axis in enumerate([scene.xaxis,scene.yaxis,scene.zaxis]):
            axis.range=[min(axis.range[0],float(limits[:,k].min()-2)),max(axis.range[1],float(limits[:,k].max()+2))]
    updated=[]
    for frame in fig.frames:
        number=int(frame.name);rec=records[frame.name]
        anns=[a.to_plotly_json() for a in frame.layout.annotations]
        anns[0]['text']='원본 · 발 점은 오른쪽 검사점의 위치 참고'
        anns[1]['text']='16번 · 면 9가 실제 검사한 발 점'
        anns[-1]['text']+=f"<br>발 정점: 후보 {len(rec['cached_vertices'])} / 실제 검사 {len(rec['tested_vertices'])} / 접촉 판정 {len(rec['contact_vertices'])} (해당 프레임 전체 합집합)"
        updated.append(go.Frame(name=frame.name,data=list(frame.data)+traces(number,False)+traces(number,True),traces=list(frame.traces)+indices,layout=dict(annotations=anns)))
    fig.frames=updated
    # Open on the actual onset, so reference points are visible immediately.
    first=next(f for f in fig.frames if f.name=='343')
    for index,t in zip(first.traces,first.data):fig.data[index].update(t.to_plotly_json())
    fig.layout.annotations=first.layout.annotations
    fig.layout.sliders[0].active=1
    fig.update_layout(height=760,margin=dict(t=145,b=140),legend=dict(orientation='h',y=-.12))
    return fig

def save_player(fig,path,title,description):
    path=Path(path)
    body=fig.to_html(full_html=False,include_plotlyjs=True,config={'displaylogo':False,'scrollZoom':True},div_id='frame-player-'+hashlib.sha1(path.name.encode('utf8')).hexdigest()[:12],auto_play=False)
    path.write_text('<!doctype html><html lang="ko"><meta charset="utf-8"><title>'+title+'</title><style>body{font-family:Malgun Gothic,sans-serif;margin:20px}h1{font-size:24px}p{line-height:1.7}</style><h1>'+title+'</h1><p>'+description+'</p>'+body+'</html>',encoding='utf8')
    return body
