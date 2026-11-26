from pathlib import Path
import numpy as np,json,csv,shutil,hashlib
h=Path(__file__).parent;p=h/'package';r=h/'results/at342_to543'
with np.load(p/'states.npz') as z: arrays={k:z[k] for k in z.files}
verified=0
for branch in ['original','mode16']:
    for f in range(343,544):
        for field in ['position','velocity','sdf']:
            a=np.load(r/f'{branch}/frame_{f}/{field}.npy')
            key=f'at342_{branch}_{f}_{field}'
            if f<=500:
                assert np.array_equal(a,arrays[key]),(branch,f,field)
                verified+=1
            else:arrays[key]=a
            if field in ['position','velocity']:assert np.isfinite(a).all(),key
for f in range(343,346):
    for field in ['position','velocity','old_position','last_position','acceleration']:
        assert np.array_equal(np.load(r/f'original/frame_{f}/{field}.npy'),np.load(r/f'original_check/frame_{f}/{field}.npy'))
for name in ['position.npy','velocity.npy','old_position.npy','last_position.npy','acceleration.npy','rest_position.npy','mass.npy','inv_mass.npy','sdf.npy','contacts.csv','state.json']:
    assert len({hashlib.sha256((r/b/name).read_bytes()).hexdigest() for b in ['checkpoint','original/input','mode16/input']})==1
np.savez_compressed(p/'states_extended.npz',**arrays)
(p/'states_extended.npz').replace(p/'states.npz')
shutil.copy2(r/'metrics.csv',p/'metrics_to543.csv')
shutil.copy2(r/'experiment.json',p/'experiment_342_to543.json')
result={'start_state':342,'first_frame':343,'last_frame':543,'frames_after_onset':200,'prior_arrays_exactly_reproduced':verified,'original_check_first_3_frames':'exact','input_states':'identical','finite_positions_and_velocities':True}
(p/'extension_200_validation.json').write_text(json.dumps(result,indent=2),encoding='utf8')
print(json.dumps(result))
