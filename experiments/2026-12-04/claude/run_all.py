"""Runs every line of runs.txt with the lab executable.
   python run_all.py path/to/lab(.exe) [only_name ...]"""
import os, subprocess, sys
here = os.path.dirname(os.path.abspath(__file__)); repo = os.path.abspath(os.path.join(here, '..', '..', '..'))
exe = sys.argv[1]; only = set(sys.argv[2:])
data = os.path.join(repo, 'MADYPG', 'collision_evidence_20261113')
for line in open(os.path.join(here, 'runs.txt'), encoding='utf-8'):
    if not line.strip() or line.startswith('#'): continue
    name, fork, horizon, *options = line.split()
    if only and name not in only: continue
    print(name, flush=True)
    subprocess.run([exe, data, os.path.join(here, 'results', name), fork, horizon, *options], check=True)
