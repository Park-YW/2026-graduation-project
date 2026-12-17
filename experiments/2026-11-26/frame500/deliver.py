from pathlib import Path
import shutil,json
r=Path(__file__).parent
p=r/'package'
d=Path(__file__).resolve().parents[3]/'research-output/11월 26일/500프레임_비교'
d.mkdir(parents=True,exist_ok=True)
for f in p.iterdir():
    if f.is_file() and f.name not in ['data.zip','data.sha256']:shutil.copy2(f,d/f.name)
shutil.copytree(p/'figures',d/'figures',dirs_exist_ok=True)
print('Delivered:',d)
# Persist source and verification information for the editable presentation.
(p/'presentation.json').write_text(json.dumps({'page_id':'page_ac37ce6ad9a081918d83861943d10d18','artifact_ref':'artifact_external_0bd7a7ba-3790-4cda-a40c-1a485ecb0629','slides':14,'template':'white basic','images':'mesh only; labels editable separately','charts':2,'tables':5,'validation':'all 14 rendered and visually inspected; repaired 4 slides rechecked'},ensure_ascii=False,indent=2),encoding='utf8')
shutil.copy2(p/'presentation.json',d/'presentation.json')
