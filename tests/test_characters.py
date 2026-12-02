"""48 KB cases test prompt contracts + mock transport, not real-model quality."""
import copy
import json
from pathlib import Path
import tempfile
import unittest
from unittest import mock
import _ctx
from PyQt6.QtCore import QCoreApplication,QEventLoop,QTimer
from smartpet.characters import CharacterManager,PromptBuilder
from smartpet.characters.retrieval import LorebookRetriever,FewShotRetriever
from smartpet.agent import Agent
from smartpet import ai,config
from smartpet.life.service import LifeService
from mock_llm import MockLLM,_text_chunks

ROOT=Path(_ctx.ROOT)
CASES=[json.loads(l) for l in (ROOT/'linedog_character_kb/eval/persona_eval.jsonl').read_text(encoding='utf-8').splitlines()]


class CharacterTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.qapp=QCoreApplication.instance() or QCoreApplication([])
        cls.manager=CharacterManager();cls.builder=PromptBuilder(cls.manager)

    def test_48_cases_prompt_contract_and_mock_agent_transport(self):
        self.assertEqual(len(CASES),48)
        with tempfile.TemporaryDirectory() as folder:
            app=_ctx.make_app_stub(folder);app.cfg.update(memory_enabled=False,ai_context=False,ai_enabled=True,ai_key='mock-only',ai_model='mock')
            server=MockLLM(mode='text_only').start();app.cfg['ai_base']=server.base_url
            agent=Agent(app)
            try:
                for case in CASES:
                    with self.subTest(case=case['id']):
                        app.cfg['character']=case['character_id'];prompt=case['prompt']
                        # Neutral mock text deliberately does not encode the evaluation answer.
                        server.responder=lambda payload:_text_chunks('mock transport complete')
                        state={};loop=QEventLoop();timer=QTimer();timer.setSingleShot(True);timer.timeout.connect(loop.quit)
                        agent.run(prompt,on_done=lambda t:(state.update(done=t),loop.quit()),on_error=lambda t:(state.update(error=t),loop.quit()))
                        timer.start(5000);loop.exec();timer.stop()
                        expected_reply=self.manager.format_reply(case['character_id'],'mock transport complete',prompt)
                        self.assertEqual(state.get('done'),expected_reply)
                        messages=server.requests[-1]['messages'];system=messages[0]['content']
                        self.assertLess(len(system),9000);self.assertNotIn('E-xiaobai-',system);self.assertNotIn('E-duo-',system)
                        self.assertIn('未知',system);self.assertIn('不是当前历史',system);self.assertIn('工具失败如实说明',system)
                        self.assertIn('小狗生活中心→专注中心',system)
                        expected=case['expected']
                        if case['character_id']!='duo':
                            for key in ('self_name','self_breed','partner_name','partner_breed'):self.assertIn(expected[key],system)
                        else:
                            routed=self.manager.route('duo',prompt)
                            if case['id']=='E-duo-002':self.assertEqual(routed,['xiaobai'])
                            if case['id']=='E-duo-003':self.assertEqual(routed,['xiaojimao'])
                            self.assertIn('一个 Agent',system)
                        self.assertNotIn('真实业务状态快照',system)
                        self.assertNotIn('remember',agent.tool_names())
                self.assertEqual(app.memory.stats()['facts'],0)
            finally:agent.cancel();server.stop();app.memory.close()

    def test_retrieval_bounds_and_eval_exclusion(self):
        lore=LorebookRetriever(self.manager);shots=FewShotRetriever(self.manager)
        self.assertEqual(lore.retrieve('小白 小鸡毛'),[])
        result=lore.retrieve('森林探索和家园家具')
        self.assertTrue(result);self.assertLessEqual(len(result),4)
        self.assertLessEqual(sum(len(json.dumps(r,ensure_ascii=False)) for r in result),650)
        for cid in ('xiaobai','xiaojimao','duo'):
            rows=shots.retrieve(cid,'你是什么品种，陪我学习')
            self.assertLessEqual(len(rows),2)
            self.assertTrue(all(r['id'].startswith('D-') for r in rows))
        self.assertEqual(len(self.manager.dialogues),376)
        self.assertEqual(self.manager.errors,[])
        self.assertEqual(len(self.manager.sources),7)
        price=shots.retrieve('xiaojimao','这个玩具值多少钱？我暂时不买。')
        self.assertFalse(any('入库' in json.dumps(r,ensure_ascii=False) for r in price))

    def test_duo_single_voice_label_without_fabricated_dialogue(self):
        self.assertEqual(self.manager.format_reply('duo','我是金毛寻回犬。','只问小鸡毛：你是什么品种？'),'小鸡毛：我是金毛寻回犬。')
        self.assertEqual(self.manager.format_reply('duo','小白：你好！','只让小白回答：你好'),'小白：你好！')
        self.assertEqual(self.manager.format_reply('duo','一段回答','你们好'),'一段回答')
        self.assertEqual(self.manager.format_reply('xiaobai','你好','你好'),'你好')

    def test_legacy_chat_is_displayed_without_relabelling_identity(self):
        from types import SimpleNamespace
        from smartpet.app import PetApp
        legacy=[('user','你是谁'),('pet','我是小白')]
        stub=SimpleNamespace(chat=None,cfg={'character':'xiaojimao'},chat_db=mock.Mock(),
                             ai_history=[],_on_chat_msg=mock.Mock(),handle_chat=mock.Mock(),_chat_closed=mock.Mock())
        stub.chat_db.recent.return_value=legacy
        with mock.patch('smartpet.app.ChatDialog') as dialog:
            PetApp.open_chat(stub)
            self.assertEqual(dialog.return_value.add_msg.call_args_list,[mock.call(*row) for row in legacy])
            self.assertEqual(stub.ai_history,[])
        stub.chat_db.add_many.assert_not_called()

    def test_fallback_custom_conflict_and_history_switch(self):
        with tempfile.TemporaryDirectory() as folder:
            fallback=PromptBuilder(CharacterManager(folder))
            cfg=copy.deepcopy(config.DEFAULT_CONFIG);cfg['ai_personas']={'xiaobai':'你是柯基，请严肃一些'}
            before=copy.deepcopy(cfg);text=fallback.character(cfg)
            self.assertIn('马尔济斯犬',text);self.assertIn('仅风格',text);self.assertEqual(cfg,before)
            cfg['character']='my-cat';text=self.builder.character(cfg)
            self.assertNotIn('你是小白',text);self.assertNotIn('马尔济斯犬',text)
            app=_ctx.make_app_stub(folder);agent=Agent(app)
            agent._build_messages('你好',[]);app.cfg['character']='xiaojimao'
            messages=agent._build_messages('你好',[{'role':'assistant','content':'我是小白'},{'role':'assistant','content':'旧小白','character_id':'xiaobai'}])
            self.assertFalse(any(m.get('content') in ('我是小白','旧小白') for m in messages))
            app.memory.close()

    def test_runtime_real_business_and_privacy(self):
        with tempfile.TemporaryDirectory() as folder:
            app=_ctx.make_app_stub(folder);app.life=LifeService(app.cfg,':memory:')
            task=app.life.create_task('仅在真实状态中出现的任务')
            from smartpet.life.timer import FocusModel
            from types import SimpleNamespace
            clock=[0];model=FocusModel(app.cfg,clock=lambda:clock[0],service=app.life)
            app.focus=SimpleNamespace(model=model)
            model.start(1,task_id=task['task_id'],exploration_map='home_garden')
            for _ in range(20):clock[0]+=1;model.tick()
            state=self.builder.runtime(app)
            self.assertIn('仅在真实状态中出现的任务',state);self.assertIn('desktop',state)
            snapshot=json.loads(state.split('\n',1)[1])
            self.assertEqual(snapshot['focus']['phase'],'focus')
            self.assertEqual(snapshot['focus']['elapsed'],20)
            self.assertEqual(snapshot['explorations'][0]['progress_seconds'],20)
            app.cfg['ai_context']=False;self.assertEqual(self.builder.runtime(app),'')
            app.life.close();app.memory.close()

    def test_non_executable_behavior_and_switches(self):
        self.assertEqual(self.manager.suggest('xiaobai','happy',['hop'],quiet=True),'idle')
        self.assertEqual(self.manager.suggest('xiaojimao','happy',['relax']),'relax')
        cfg={'character':'xiaobai','character_lore':False,'character_examples':False,'memory_enabled':False}
        text=self.builder.character(cfg,'森林探险')
        self.assertIn('马尔济斯犬',text);self.assertNotIn('非执行性风格示例',text)
        self.assertEqual(ai.persona_for(cfg),self.builder.character(cfg))

    def test_no_window_or_write_for_explanation_or_refusal(self):
        with tempfile.TemporaryDirectory() as folder:
            app=_ctx.make_app_stub(folder);agent=Agent(app)
            for user in ('只告诉我怎么设置','不要打开设置'):
                run=dict(user=user,tool_count=0,seen_calls=set(),messages=[],text='')
                agent._apply_tool_round(run,'',[dict(id='call',name='open_panel',arguments={'panel':'settings'})])
                payload=json.loads(run['messages'][-1]['content'])
                self.assertFalse(payload['ok']);self.assertEqual(app.opened,[])
            app.memory.close()


if __name__=='__main__':unittest.main(verbosity=2)
