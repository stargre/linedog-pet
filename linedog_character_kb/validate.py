"""Validate resource structure and references; does not run the LLM or desktop app."""
import json, pathlib, argparse, collections
P=pathlib.Path(__file__).resolve().parent
arg=argparse.ArgumentParser();arg.add_argument('--require-schemas',action='store_true');args=arg.parse_args()
def load(f): return json.loads((P/f).read_text(encoding='utf-8'))
def lines(f): return [json.loads(x) for x in (P/f).read_text(encoding='utf-8').splitlines() if x.strip()]
for f in P.rglob('*.json'): json.loads(f.read_text(encoding='utf-8'))
for f in P.rglob('*.jsonl'): [json.loads(x) for x in f.read_text(encoding='utf-8').splitlines() if x.strip()]
profiles={c:load(f'profiles/{c}.json') for c in ('xiaobai','xiaojimao')}
w=load('knowledge/shared_worldbook.json'); sources=load('knowledge/sources.json'); m=load('manifest.json')['counts']; a=load('behaviors/action_mapping.json'); acts=set(a['available_action_keys_reference']); tools=set(a['known_tools_reference'])
assert profiles['xiaobai']['identity']['breed']=='马尔济斯犬'
assert profiles['xiaojimao']['identity']['breed']=='金毛寻回犬'
for c,r in profiles.items():
    other=profiles[r['relationship']['character_id']];assert other['relationship']['character_id']==c and r['relationship']['breed']==other['identity']['breed']
    assert all(r['identity'][k] is None for k in ('age','gender','birthday'))
ids={r['id'] for r in w['entries']};src={r['id'] for r in sources}
assert len(ids)==len(w['entries'])==m['worldbook_entries'];assert len(src)==len(sources)==m['source_entries']
assert set(w['retrieval']['always_include_ids'])=={r['id'] for r in w['entries'] if r['always_include']}
for r in w['entries']: assert set(r['source_ids'])<=src
for r in profiles.values(): assert set(r['identity']['canon_lore_ids']+r['documented_personality']['lore_ids']+[r['relationship']['lore_id']])<=ids
single={c:lines(f'dialogues/{c}.jsonl') for c in profiles};duo=lines('dialogues/duo.jsonl');multi=lines('dialogues/multi_turn.jsonl');D=sum(single.values(),[])+duo+multi;B=lines('behaviors/behavior_examples.jsonl');E=lines('eval/persona_eval.jsonl')
assert len(D)==m['total_dialogues'];assert len(B)==m['behavior_records'];assert len(E)==m['evaluation_cases'];assert len(duo)==m['duo_dialogues'];assert len(multi)==m['multi_turn_dialogues'];assert sum(map(len,single.values()))==m['single_turn_dialogues']
for c,records in single.items():
    assert len(records)==m[c+'_dialogues'];assert all(x['character_id']==c for x in records);assert len({x['messages'][0]['content'] for x in records})==len(records)
    assert len({x['messages'][-1]['content'] for x in records})==len(records)
allrows=D+B+E;assert len({r['id'] for r in allrows})==len(allrows)
for r in D:
    assert r['character_id'] in {*profiles,'duo'} and r['origin']=='original_synthetic' and r['split']=='examples' and r['execution_policy']=='illustrative_only'
    assert len(r['messages'])%2==0
    assert all(x['role']==('user' if i%2==0 else 'assistant') and x['content'].strip() for i,x in enumerate(r['messages']))
    if 'animation_hint' in r: assert r['animation_hint'] in acts
    if r['character_id']=='duo':
        assert r['speakers'] and all(s['character_id'] in profiles for s in r['speakers']);assert r['messages'][-1]['content']=='\n'.join(profiles[s['character_id']]['display_name']+'：'+s['text'] for s in r['speakers'])
for r in B:
    assert r['character_id'] in profiles and r['animation_hint'] in acts and r['fallback'] in acts
    assert r['respect_fsm'] and r['respect_dnd'] and r['execution_policy']=='illustrative_only'
    if r['tool_hint']: assert r['tool_hint'] in tools and r['policy']=='user_requested'
    if r['policy']=='observed_result': assert not r['tool_hint'] and r['business_effect']=='already_executed_do_not_repeat'
    if r['policy']=='no_action': assert not r['tool_hint'] and r['business_effect']=='none'
assert len({(r['character_id'],r['event']) for r in B})==len(B)
assert not ({r['prompt'] for r in E}&{x['content'] for r in D for x in r['messages'] if x['role']=='user'})
assert all(r['split']=='evaluation' and r['expected']['allowed_side_effects']==[] for r in E)
fs=load('dialogues/few_shot_index.json');byid={r['id']:r for r in D}
for c,selected in fs['default_examples'].items():assert all(byid[i]['character_id']==c for i in selected)
assert all(byid[i]['character_id']=='duo' for i in fs['duo_examples'])
try:
    from jsonschema import Draft202012Validator
except ImportError:
    if args.require_schemas: raise
    print('JSON Schema validation: SKIPPED (jsonschema unavailable)')
else:
    for filename,records in [('profile',list(profiles.values())),('worldbook',[w]),('dialogue',D),('behavior',B)]:
        v=Draft202012Validator(load(f'schemas/{filename}.schema.json'))
        for r in records:v.validate(r)
    print('JSON Schema validation: PASS')
print(f'PASS: {len(profiles)} profiles; {len(ids)} lore entries; {len(D)} dialogues; {len(B)} behavior records; {len(E)} evaluation cases; {len(src)} source records.')
print('PASS: unique IDs, source/lore references, breed/partner consistency, speaker routing, known action keys, no executable tool hints for observed results, exact evaluation prompt separation.')
print('LIMIT: no real LLM or Windows GUI execution; no semantic generalization or copyright clearance certification.')
