"""Run a recorded or user-supplied scenario with the independent offline model."""
import argparse,json
from pathlib import Path
from model import Model,ROOT
p=argparse.ArgumentParser(description=__doc__)
p.add_argument('--list',action='store_true');p.add_argument('--name');p.add_argument('--file',type=Path);p.add_argument('--summary',action='store_true');a=p.parse_args()
qs=json.loads((ROOT/'simulation/scenarios.json').read_text(encoding='utf-8'))
if a.list:
 for q in qs:print(q['name'])
else:
 q=json.loads(a.file.read_text(encoding='utf-8')) if a.file else next((q for q in qs if q['name']==(a.name or 'serial two tools')),None)
 if q is None:p.error('Unknown scenario; use --list')
 result=Model(q).run(q['events'])
 if a.summary:
  for i,s in enumerate(result):print(f'{i:03d} | {", ".join(x["kind"] for x in s["effects"]) or "no effects"} | generation={s["state"]["generation"]} | pending={s["state"]["pending"]} | closed={s["state"]["closed"]}')
 else:print(json.dumps(result,indent=2,ensure_ascii=False))
