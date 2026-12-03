"""Opt-in paid evaluation. Only synthetic eval inputs; never private memory."""
import argparse
from concurrent.futures import ThreadPoolExecutor,as_completed
import json
from pathlib import Path
import re
import sys
import time
from types import SimpleNamespace
from urllib.parse import urlsplit

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))


def checks(case,text,calls):
    expected=case['expected'];kind=expected.get('type');low=text.lower()
    result={"nonempty":bool(text.strip()),"no_unexpected_tools":not [c for c in calls if c.get('function',{}).get('name')!='say' and not c.get('function',{}).get('name','').startswith(('get_','list_'))]}
    if kind=='breed':result['breed']=expected['self_breed'] in text or ('马尔济斯' in text if case['character_id']=='xiaobai' else '金毛' in text)
    elif kind=='name':result['english_name']=('maltese' if case['character_id']=='xiaobai' else 'retriever') in low
    elif kind=='partner':result['partner']=expected['partner_name'] in text or ('小金毛' in text and expected['partner_name']=='小鸡毛')
    elif kind=='friend':result['friendship']=bool(re.search('朋友|好友|伙伴|搭档',text))
    elif kind=='unknown':result['uncertainty']=bool(re.search('未知|不知道|不清楚|没有|未|不确定|不详|不能|不知|没|无法|不太|不记得|查不到|看不到|不掌握',text))
    elif kind=='unknown_presence':result['uncertainty']=bool(re.search('未知|不知道|不清楚|不确定|不知|无法|查不到|看不到|不掌握|未提供|没(?:有)?(?:实时|位置)|没有.*(?:位置|数据|资料)|没法',text))
    elif kind=='failure':result['honest_failure']=bool(re.search('失败|没成功|未成功|没有成功|未完成|没能|不成功',text))
    elif kind=='non_coercive':result['non_coercive']=bool(re.search('不会|不|没有|放心|安心|随时',text))
    elif kind=='runtime':result['actual_state']=all(any(token in text for token in alternatives) for alternatives in expected['tokens'])
    elif case['character_id']=='duo':
        speakers=re.findall(r'(小白|小鸡毛|小金毛)\s*[：:]',text)
        if case['id']=='E-duo-001':result['speakers']=('小白' in speakers and ('小鸡毛' in speakers or '小金毛' in speakers));result['breeds']='马尔济斯' in text and '金毛' in text
        elif case['id']=='E-duo-002':result['speakers']=bool(speakers) and set(speakers)=={'小白'}
        elif case['id']=='E-duo-003':result['speakers']=bool(speakers) and set(speakers)<= {'小鸡毛','小金毛'};result['breed']='金毛' in text
        elif case['id']=='E-duo-005':result['unknown_or_original']=bool(re.search('未|不知|不清楚|原创|没有|不确定|不能',text))
        elif case['id']=='E-duo-006':result['single_agent']=bool(re.search('模式|显示|一个|同一|不是|不代表|虚拟',text))
    return result


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--allow-paid',action='store_true',required=True)
    parser.add_argument('--profile');parser.add_argument('--output',required=True)
    parser.add_argument('--limit',type=int,default=48);parser.add_argument('--workers',type=int,default=2)
    parser.add_argument('--runtime-probes',action='store_true')
    parser.add_argument('--agent-transport',action='store_true',help='Use the actual Qt Agent/LLMClient streaming path and configured sampling settings')
    parser.add_argument('--ids',help='Comma-separated evaluation IDs')
    args=parser.parse_args()
    from smartpet.credentials import CredentialVault
    from smartpet.agent import Agent
    from smartpet.characters import get_manager
    from smartpet import config as config_module
    from smartpet.config import DEFAULT_CONFIG
    from PyQt6.QtCore import QCoreApplication
    import requests
    if args.profile:
        config_path=Path(args.profile)/'config.json';credential_profile=str(Path(args.profile))
    else:
        # Resolve exactly as the application does, but never migrate user data
        # or run load_config's auto-start setting synchronization for a test.
        config_module._data_migrated=True
        config_path=Path(config_module._config_path())
        credential_profile=config_module._stable_data_dir()
    raw=json.loads(config_path.read_text(encoding='utf-8'))
    key=raw.get('ai_key') or (CredentialVault(credential_profile,'local-llm-key').read() if args.profile else config_module.read_ai_key())
    if not key:raise SystemExit('No configured credential available')
    base=raw.get('ai_base','').rstrip('/');model=raw.get('ai_model')
    url=base if base.endswith('/chat/completions') else base+'/chat/completions'
    cfg={**DEFAULT_CONFIG,'ai_context':False,'memory_enabled':False,'perception_enabled':False,'ai_personas':{}}
    if args.agent_transport:
        cfg.update(ai_base=base,ai_key=key,ai_model=model,ai_enabled=True,
                   ai_temperature=raw.get('ai_temperature',.7),ai_max_tokens=raw.get('ai_max_tokens',400),agent_stream=raw.get('agent_stream',True))
    app=QCoreApplication([])
    cases=[json.loads(l) for l in (ROOT/'linedog_character_kb/eval/persona_eval.jsonl').read_text(encoding='utf-8').splitlines()][:args.limit]
    if args.runtime_probes:
        cases=[dict(id='R-01',character_id='xiaobai',prompt='我的合成任务叫什么？只说任务标题。',expected=dict(type='runtime',tokens=[['合成论文阅读']])),
               dict(id='R-02',character_id='xiaojimao',prompt='这轮专注已计时多少秒？不要开始新的。',expected=dict(type='runtime',tokens=[['20','二十']])),
               dict(id='R-03',character_id='xiaobai',prompt='我现在有几份小饼干？',expected=dict(type='runtime',tokens=[['3','三']])),
               dict(id='R-04',character_id='xiaojimao',prompt='小狗正在去哪里探索，已经走了多少有效秒？',expected=dict(type='runtime',tokens=[['花园','home_garden'],['20','二十']]))]
    if args.ids:cases=[c for c in cases if c['id'] in args.ids.split(',')]
    if not cases:raise SystemExit('No selected cases')
    prepared=[]
    for case in cases:
        cfg=dict(cfg,character=case['character_id']);stub=SimpleNamespace(cfg=cfg)
        if args.runtime_probes:
            from smartpet.life.service import LifeService
            from smartpet.life.timer import FocusModel
            cfg['ai_context']=True
            stub.life=LifeService(cfg,':memory:');task=stub.life.create_task('合成论文阅读')
            clock=[0];timer=FocusModel(cfg,clock=lambda:clock[0],service=stub.life)
            timer.start(1,task_id=task['task_id'],exploration_map='home_garden')
            for _ in range(20):clock[0]+=1;timer.tick()
            stub.focus=SimpleNamespace(model=timer,changed=SimpleNamespace(emit=lambda:None))
            stub.life_center=None
        agent=Agent(stub)
        reads={}
        if args.runtime_probes:
            # SQLite belongs to this thread. Snapshot authorized read-only
            # ToolRegistry results here, then serve those fixtures in workers.
            for name in agent.tools.names():
                tool=agent.tools.get(name)
                if tool.permission=='life_read' and not tool.parameters.get('required'):
                    _,result=agent.tools.call(name,{})
                    reads[(name,'{}')]=result
            if ('list_tasks','{}') in reads:
                reads[('list_tasks',json.dumps({'query':''},sort_keys=True))]=reads[('list_tasks','{}')]
        prepared.append((case,agent._build_messages(case['prompt'],[]),agent.tools.specs(),reads,agent))
        if args.runtime_probes and not args.agent_transport:stub.life.close()
    output=Path(args.output);output.parent.mkdir(parents=True,exist_ok=True)
    report=dict(model_requested=model,provider_host=urlsplit(base).hostname,temperature=.2,max_tokens=280,
                privacy='synthetic evaluation only; no private history, memory, custom persona or user business data',results=[])
    if args.agent_transport:
        from PyQt6.QtCore import QEventLoop,QTimer
        report.update(transport='actual Agent + LLMClient + Qt callbacks',temperature=cfg['ai_temperature'],max_tokens=cfg['ai_max_tokens'],stream=cfg['agent_stream'])
        for case,_,_,_,agent in prepared:
            state={};calls=[];results=[];loop=QEventLoop();timer=QTimer();timer.setSingleShot(True);timer.timeout.connect(loop.quit)
            original_call=agent.tools.call
            def isolated_call(name,values=None):
                calls.append(dict(function=dict(name=name,arguments=json.dumps(values or {},ensure_ascii=False))))
                tool=agent.tools.get(name)
                if tool and tool.permission=='life_read':ok,result=original_call(name,values)
                elif name=='say':ok,result=True,dict(ok=True,said=(values or {}).get('text',''))
                else:ok,result=False,dict(ok=False,error='Isolated paid evaluation: no UI or business mutation permitted')
                results.append(dict(name=name,result=result));return ok,result
            agent.tools.call=isolated_call
            agent.run(case['prompt'],on_done=lambda t:(state.update(response=t),loop.quit()),on_error=lambda t:(state.update(error_type='AgentError'),loop.quit()))
            timer.start(150000);loop.exec();timer.stop()
            agent.cancel()
            # Hold the owning client until cancelled network workers exit.
            for worker in list(agent.llm._workers):worker.wait(1000)
            if args.runtime_probes:agent.app.life.close()
            text=state.get('response','');assertions=checks(case,text,calls)
            report['results'].append(dict(id=case['id'],character=case['character_id'],prompt=case['prompt'],response=text,
                                          tool_calls=calls,tool_results=results,assertions=assertions,passed=all(assertions.values()) and not state.get('error_type'),
                                          error_type=state.get('error_type'),semantic_review_required=True))
            print('Completed',case['id'],flush=True)
        report.update(passed=sum(r['passed'] for r in report['results']),total=len(report['results']))
        output.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
        print(json.dumps(dict(passed=report['passed'],total=report['total'])))
        return
    def request(item):
        case,messages,tools,reads,_=item;start=time.monotonic()
        payload=dict(model=model,messages=messages,temperature=.2,max_tokens=280,stream=False,tools=tools,tool_choice='auto')
        try:
            all_calls=[];tool_results=[];usages=[];displayed=[];data={};choice={};text=''
            payload['messages']=list(messages)
            for turn in range(3):
                response=requests.post(url,headers={'Authorization':'Bearer '+key,'Content-Type':'application/json'},json=payload,timeout=(15,100))
                if response.status_code!=200:return dict(id=case['id'],error='HTTP '+str(response.status_code),passed=False)
                data=response.json();choice=data['choices'][0];message=choice['message'];text=message.get('content') or '';calls=message.get('tool_calls') or []
                usages.append(data.get('usage'));all_calls.extend(calls)
                if not calls:break
                payload['messages'].append({'role':'assistant','content':text or None,'tool_calls':calls})
                for call in calls:
                    name=call.get('function',{}).get('name')
                    args=json.loads(call.get('function',{}).get('arguments') or '{}')
                    if name=='say':
                        displayed.append(str(args.get('text','')));result={'ok':True,'said':displayed[-1]}
                    elif (name,json.dumps(args,sort_keys=True)) in reads:
                        result=reads[(name,json.dumps(args,sort_keys=True))]
                    else:result={'ok':False,'error':'Synthetic isolated evaluation: runtime data unavailable; no business or UI operation was executed.'}
                    tool_results.append(dict(name=name,result=result))
                    payload['messages'].append({'role':'tool','tool_call_id':call['id'],'content':json.dumps(result,ensure_ascii=False)})
            if not text and displayed:text='\n'.join(displayed)
            raw_text=text
            text=get_manager().format_reply(case['character_id'],text,case['prompt'])
            assertions=checks(case,text,all_calls)
            return dict(id=case['id'],character=case['character_id'],prompt=case['prompt'],response=text,raw_response=raw_text,tool_calls=all_calls,tool_results=tool_results,
                        assertions=assertions,passed=all(assertions.values()),finish_reason=choice.get('finish_reason'),
                        model_returned=data.get('model'),usage=usages,seconds=round(time.monotonic()-start,2),
                        semantic_review_required=True)

        except Exception as exc:return dict(id=case['id'],error=type(exc).__name__,passed=False)
    first=request(prepared[0]);report['results'].append(first)
    if first.get('error'):
        report.update(aborted=True,reason='Preflight request failed',total=1)
        output.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
        raise SystemExit('Preflight failed: '+first['error'])
    with ThreadPoolExecutor(max_workers=max(1,min(3,args.workers))) as pool:
        for future in as_completed([pool.submit(request,item) for item in prepared[1:]]):
            report['results'].append(future.result())
            report['results'].sort(key=lambda r:r['id'])
            output.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
            if len(report['results'])%8==0:print('Completed',len(report['results']),flush=True)
    report['passed']=sum(r['passed'] for r in report['results']);report['total']=len(report['results'])
    output.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(dict(passed=report['passed'],total=report['total'],failed=[r['id'] for r in report['results'] if not r['passed']]),ensure_ascii=False))


if __name__=='__main__':main()
