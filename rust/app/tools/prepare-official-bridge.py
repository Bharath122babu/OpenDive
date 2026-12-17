"""Prepare typed, per-unit JS adapters in a disposable original checkout.
No bridge claims until rust-anything actually runs. No secrets or live I/O.
"""
import argparse, json, pathlib, shutil
p=argparse.ArgumentParser(); p.add_argument('original',type=pathlib.Path);a=p.parse_args();original=a.original.resolve();here=pathlib.Path(__file__).resolve().parent;app=here.parent
assert (original/'app'/'commands.js').is_file(), 'Not an Opensky checkout'
assert json.loads((original/'package.json').read_text())['version']=='0.6.3', 'Original version differs from evidence'
d=original/'migration-oracles';d.mkdir(exist_ok=False);shutil.copy(here/'oracle-extra.cjs',d/'oracle-extra.cjs');shutil.copy(here/'oracle-v3.cjs',d/'oracle-v3.cjs')
groups={
 'commands':['local','validate','context'], 'gateway':['gateway'], 'languages':['language_code','whisper_language','language_instructions','language_catalog'],
 'pointer':['pointer_mode','moved','watch','windows_typing','align'], 'services':['endpoint','local_model','studio_id'], 'pointing':['match_label'],
 'speech':['wave','is_loud','speech','pcm'], 'linux':['chord'], 'updates':['find_update','verify_manifest'], 'providers':['available_key','model_settings','credentials','codex_models'], 'visibility':['visibility'], 'gemini-wire':['wire'], 'i18n':['ui_language','translate'], 'overlay':['label_layout','mark_label_layout'], 'catalog':['router_models','router_options'], 'config':['save_config','read_key'], 'permission-policy':['permissions'], 'vision-marker':['vision_marker']}
rows=[]
for filename in ('oracle.jsonl','extra.jsonl','held-out.jsonl','v3-sync.jsonl'):
    rows.extend(json.loads(line)['query'] for line in (app/'fixtures'/filename).read_text().splitlines())
for unit,ops in groups.items():
    adapter="./oracle-v3.cjs" if unit in {"i18n","overlay","catalog","config","permission-policy","vision-marker"} else "./oracle-extra.cjs"
    method="recordSync" if unit in {"i18n","overlay","catalog","config","permission-policy","vision-marker"} else "record"
    (d/f'{unit}.ts').write_text('''import oracle from "'''+adapter+'''";
// JSON-shaped adapter: the original still computes each response.
function canonical(value: any): any {
  if (Array.isArray(value)) return value.map(canonical);
  if (value !== null && typeof value === "object") {
    const result: Record<string, unknown> = Object.create(null);
    for (const k of Object.keys(value).sort()) if (value[k] !== undefined) result[k] = canonical(value[k]);
    return result;
  }
  return value;
}
export function evaluate(input: string): string {
  let query;
  try { query = JSON.parse(input); } catch { return '{"error":"Invalid JSON"}'; }
  if (!query || !'''+json.dumps(ops)+'''.includes(query.op)) return '{"error":"Unknown operation"}';
  return JSON.stringify(canonical(oracle.'''+method+'''(query).expected));
}
''')
    cases=[r for r in rows if r['op'] in ops]
    # Recorded inputs only, not precomputed expected answers.
    (d/f'{unit}.inputs.jsonl').write_text(''.join(json.dumps({'fn':'evaluate','args':[json.dumps(q,ensure_ascii=False,separators=(',',':'))]},ensure_ascii=False)+'\n' for q in cases))
    (d/f'{unit}.ops.json').write_text(json.dumps(ops))
print('Prepared',len(groups),'adapters at',d)
