"""Single-writer manual task coordinator; no external calls or identity verification."""
import argparse, json, os, tempfile
from pathlib import Path
MODELS={'ASTRA','OPUS','SONNET','CARBON'}
class Queue:
 def __init__(self,path): self.path=Path(path)
 def ready(self):
  rows=json.loads(self.path.read_text()); done={t['id'] for t in rows if t['status']=='reviewed'}
  return [t['id'] for t in rows if t['status']=='pending' and set(t['deps'])<=done]
 def _change(self,id,actor,action,evidence=''):
  if actor not in MODELS: raise ValueError('unknown actor')
  rows=json.loads(self.path.read_text()); t=next((t for t in rows if t['id']==id),None)
  if t is None: raise ValueError('unknown task')
  if action=='start':
   if actor!=t['owner'] or id not in self.ready() or any(x['status']=='active' for x in rows): raise ValueError('not ready, wrong owner or active writer')
   t['status']='active'
  elif action=='submit':
   if actor!=t['owner'] or t['status']!='active' or not evidence.strip(): raise ValueError('invalid submission')
   t.update(status='submitted',evidence=evidence)
  elif action=='review':
   if actor==t['owner'] or t['status']!='submitted': raise ValueError('independent review required')
   t.update(status='reviewed',reviewer=actor)
  with tempfile.NamedTemporaryFile(mode='w',encoding='utf-8',dir=self.path.parent,delete=False) as f:
   json.dump(rows,f,indent=2); name=f.name
  os.replace(name,self.path)
 def start(self,id,actor): self._change(id,actor,'start')
 def submit(self,id,actor,evidence): self._change(id,actor,'submit',evidence)
 def review(self,id,actor): self._change(id,actor,'review')
if __name__=='__main__':
 p=argparse.ArgumentParser(); p.add_argument('action',choices=['ready','start','submit','review']); p.add_argument('task',nargs='?'); p.add_argument('actor',nargs='?'); p.add_argument('--evidence',default=''); a=p.parse_args(); q=Queue(Path(__file__).with_name('task_registry.json'))
 try:
  if a.action=='ready': print(json.dumps(q.ready()))
  elif a.action=='submit': q.submit(a.task,a.actor,a.evidence)
  else: getattr(q,a.action)(a.task,a.actor)
 except ValueError as e: p.exit(1,str(e)+'\n')
