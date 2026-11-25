"""Read-only import verification. All files: size. Maintained files: SHA256."""
from pathlib import Path
import argparse,csv,hashlib,json,subprocess
p=argparse.ArgumentParser();p.add_argument('source',type=Path);p.add_argument('target',type=Path);p.add_argument('output',type=Path);a=p.parse_args();a.output.mkdir(parents=True,exist_ok=True)
generated={'.vs','__pycache__','bin','build','build_projection','debug_runs','debug_output','projection_gui_100','projection_gui_validation','projection_validation'}
def sha(f):
 h=hashlib.sha256()
 with f.open('rb') as s:
  for b in iter(lambda:s.read(1024*1024),b''):h.update(b)
 return h.hexdigest()
summary={'source':str(a.source),'target':str(a.target),'files':0,'bytes':0,'sha256_checked':0,'mismatches':[]}
with (a.output/'import_manifest.csv').open('w',encoding='utf-8-sig',newline='') as f:
 w=csv.writer(f);w.writerow(['relative_path','bytes','verification','source_sha256','target_sha256','match'])
 for src in sorted(a.source.rglob('*')):
  if not src.is_file():continue
  r=src.relative_to(a.source);dst=a.target/r
  if '.git' in r.parts:continue
  summary['files']+=1;n=src.stat().st_size;summary['bytes']+=n
  checked=r.parts[0] not in generated and src.suffix not in {'.pyc','.log','.exe','.dll','.pdb'}
  x=y='';ok=dst.is_file() and dst.stat().st_size==n
  if checked and ok:x=sha(src);y=sha(dst);ok=x==y;summary['sha256_checked']+=1
  if not ok:summary['mismatches'].append(str(r))
  w.writerow([r.as_posix(),n,'sha256' if checked else 'size',x,y,ok])
(a.output/'import_summary.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding='utf8')
print(json.dumps({k:v for k,v in summary.items() if k not in {'source','target'}},ensure_ascii=False))
raise SystemExit(bool(summary['mismatches']))
