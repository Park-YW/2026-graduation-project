from pathlib import Path
import sys,nbformat
from nbclient import NotebookClient
from jupyter_client import KernelManager
from nbconvert import HTMLExporter
p=Path(sys.argv[1]) if len(sys.argv)>1 else Path(__file__).parent/'package/500프레임_동일상태_비교.ipynb'
nb=nbformat.read(p,as_version=4)
km=KernelManager(kernel_name='python3')
km.kernel_spec.argv[0]=sys.executable
client=NotebookClient(nb,km=km,timeout=300,resources={'metadata':{'path':str(p.parent)}})
try:
    client.execute()
finally:
    if km.has_kernel:km.shutdown_kernel(now=True)
nbformat.write(nb,p)
html,_=HTMLExporter().from_notebook_node(nb)
p.with_suffix('.html').write_text(html,encoding='utf8')
print('Executed',sum(c.cell_type=='code' for c in nb.cells),'code cells; errors:',sum(o.output_type=='error' for c in nb.cells if c.cell_type=='code' for o in c.outputs))
