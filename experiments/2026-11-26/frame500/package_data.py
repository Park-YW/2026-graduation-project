from pathlib import Path
import zipfile,hashlib,json
p=Path(__file__).parent/'package'
files=sorted(f for f in (p/'data').rglob('*') if f.is_file())
groups=[[]];size=0
for f in files:
    if size+f.stat().st_size>50_000_000 and groups[-1]:groups.append([]);size=0
    groups[-1].append(f);size+=f.stat().st_size
manifest={}
for i,group in enumerate(groups,1):
    target=p/f'data_{i:03}.zip'
    with zipfile.ZipFile(target,'w',zipfile.ZIP_DEFLATED,compresslevel=1) as z:
        for f in group:z.write(f,f.relative_to(p).as_posix())
    manifest[target.name]={'sha256':hashlib.sha256(target.read_bytes()).hexdigest(),'bytes':target.stat().st_size}
(p/'data_manifest.json').write_text(json.dumps(manifest,indent=2),encoding='utf8')
print(manifest)
