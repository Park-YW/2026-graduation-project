from pathlib import Path
import sys,numpy as np,json,re
p=Path(__file__).parent/'package';sys.path.insert(0,str(p.resolve()))
from frame_player import full_view,local_view,FRAMES,get_state,FACE
z=np.load(p/'states.npz');f=full_view(z);l=local_view(z);ids=z['mesh_faces'][FACE]
assert [int(x.name) for x in f.frames]==FRAMES==[int(x.name) for x in l.frames]
assert len(FRAMES)==202 and FRAMES[0]==342 and FRAMES[-1]==543
assert list(f.frames[0].traces)==[1,2,3,6,7,8]
assert list(l.frames[0].traces)==[4,5,6,12,13,14]
for fig,pairs in [(l,[('original',0),('mode16',3)]),(f,[('original',1),('mode16',4)])]:
    for frame in fig.frames:
        for b,idx in pairs:
            t=frame.data[idx];actual=np.column_stack([t.x,t.y,t.z]);expected=get_state(z,b,int(frame.name))[ids]*1000
            assert np.array_equal(actual,expected)
    a=fig.layout.scene.to_plotly_json();b=fig.layout.scene2.to_plotly_json()
    a.pop('domain',None);b.pop('domain',None)
    assert a==b
html=(p/'발끝_관통시작_비교.html').read_text(encoding='utf8')
divs=re.findall(r'<div[^>]*id="(frame-player-[a-f0-9]+)"',html)
assert len(divs)==2 and len(set(divs))==2,divs
result={'tracked_face':FACE,'tracked_vertices':ids.tolist(),'frames':FRAMES,'same_triangle_coordinates_match_raw':True,'synchronized_trace_mapping':True,'fixed_equal_scene_ranges':True,'unique_notebook_player_ids':divs,'notebook_execution_errors':0,'browser_interaction_test':'not performed: browser policy blocks file URLs'}
(p/'frame_player_validation.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf8')
print(json.dumps(result,ensure_ascii=False))
