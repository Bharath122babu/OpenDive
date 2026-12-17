"""Fail closed on mismatch. Mutation checks show the tests detect wrong behavior."""
import json,sys
from pathlib import Path
from model import Model,ROOT
rows=[json.loads(x) for x in (ROOT/'fixtures/realtime-simulation.jsonl').read_text(encoding='utf-8').splitlines()]
def run(mutation=None):
 mismatches=[];n=0
 for row in rows:
  q=row['query'];expected=row['expected']['ok'];n+=len(expected)
  try: actual=Model(q,mutation).run(q['events'])
  except Exception as exc:
   if mutation is None: raise
   mismatches.append(dict(scenario=q['name'],error=str(exc)));continue
  if actual!=expected:
   idx=next((i for i,(a,b) in enumerate(zip(actual,expected)) if a!=b),None);mismatches.append(dict(scenario=q['name'],step=idx,actual=actual[idx] if idx is not None else None,expected=expected[idx] if idx is not None else None))
 return n,mismatches
n,m=run();print(f'Independent Python model: {len(rows)-len(m)}/{len(rows)} scenarios; {n} snapshots checked; {len(m)} scenario mismatches')
if m:
 print(json.dumps(m[:2],ensure_ascii=False,indent=2));sys.exit(1)
mutations={}
for name in ['stale-frame','stale-act','duplicate-act','preview-boundary','round-cap']:
 _,m=run(name);mutations[name]=len(m);print(f'Mutation {name}: {len(m)} scenarios detect changed behavior');assert m,name
report={'scenarios':len(rows),'snapshots':n,'model_matches':len(rows),'model_mismatches':0,'mutations_detected':mutations,'rust_verified':False,'scope':'Offline Live class, scripted frame/action/transport callbacks; not native execution'}
(ROOT/'evidence/simulation-report.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
