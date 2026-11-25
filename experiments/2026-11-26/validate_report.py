from pathlib import Path
from html.parser import HTMLParser
from urllib.parse import urlparse,unquote
import sys,json
class Links(HTMLParser):
 def __init__(self):super().__init__();self.links=[]
 def handle_starttag(self,tag,attrs):
  for k,v in attrs:
   if (tag=='a' and k=='href') or (tag=='img' and k=='src'):self.links.append(v)
root=Path(sys.argv[1]);missing=[];count=0
for file in root.glob('*.html'):
 text=file.read_text(encoding='utf-8-sig');p=Links();p.feed(text)
 assert '<meta charset="utf-8">' in text.lower(),file
 assert '</html>' in text.lower(),file
 for link in p.links:
  u=urlparse(link)
  if u.scheme or not u.path:continue
  count+=1;target=(file.parent/unquote(u.path)).resolve()
  if not target.exists():missing.append({'file':str(file),'link':link})
s=json.loads((root/'실험결과/analysis/summary.json').read_text(encoding='utf8'))
assert s['metadata']['frames']==1000 and s['metadata']['repeats']==3
assert s['baseline_reference_max_abs']==0
assert all(x['distinct_hashes']==1 for x in s['input_identity'].values())
assert all(r['repeat_final_positions_bitwise_equal'] for r in s['results'])
assert s['synthetic_independent_box_top_separation']
result={'html_files':len(list(root.glob('*.html'))),'local_links_checked':count,'missing':missing,'input_identity_pass':True,'reference_match_pass':True,'repeat_reproducibility_pass':True,'synthetic_separation_pass':True}
(root/'보고서_검증.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf8')
print(json.dumps(result,ensure_ascii=False));raise SystemExit(bool(missing))
