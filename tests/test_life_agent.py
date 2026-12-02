import copy
import tempfile
import types
import unittest
from unittest import mock
import _ctx
from PyQt6.QtCore import QCoreApplication,QEventLoop,QTimer
from PyQt6.QtWidgets import QMessageBox
from smartpet.agent import Agent
from smartpet.life.service import LifeService,uid
from smartpet.life.timer import FocusModel
from mock_llm import MockLLM,_tool_chunks,_text_chunks
import json


class LifeAgentTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.qapp=QCoreApplication.instance() or QCoreApplication([])

    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.app=_ctx.make_app_stub(self.tmp.name)
        self.app.life=LifeService(self.app.cfg,':memory:')
        self.model=FocusModel(self.app.cfg,service=self.app.life)
        self.app.focus=types.SimpleNamespace(model=self.model,start=self.model.start,cancel=self.model.cancel,
            _event=lambda e:None,changed=types.SimpleNamespace(emit=lambda:None))
        self.opened=[];self.app.open_life=self.opened.append;self.app.life_center=None
        self.server=MockLLM().start();self.app.cfg.update(ai_enabled=True,ai_key='mock-key',ai_base=self.server.base_url,ai_model='mock',ai_context=True)
        self.agent=Agent(self.app)

    def tearDown(self):
        self.server.stop();self.app.life.close();self.app.memory.close();self.tmp.cleanup()

    def run_tool(self,text,name,args=None):
        args=args or {}
        self.server.responder=lambda p:_text_chunks('完成啦') if any(m['role']=='tool' for m in p['messages']) else _tool_chunks(name,[json.dumps(args,ensure_ascii=False)])
        state={};loop=QEventLoop()
        self.agent.run(text,on_done=lambda v:(state.update(done=v),loop.quit()),on_error=lambda e:(state.update(error=e),loop.quit()))
        QTimer.singleShot(5000,loop.quit);loop.exec()
        self.assertNotIn('error',state);self.assertIn('done',state)
        response=self.server.requests[-1]['messages']
        return json.loads(next(m['content'] for m in reversed(response) if m['role']=='tool'))

    def test_mock_focus_task_wallet_and_home(self):
        r=self.run_tool('陪我学习25分钟','start_focus',dict(minutes=25));self.assertEqual(r['phase'],'focus')
        self.model.cancel()
        r=self.run_tool('创建阅读论文任务','create_task',dict(title='阅读论文',estimated_minutes=120));self.assertEqual(r['estimated_minutes'],120)
        r=self.run_tool('看看余额','get_wallet_balance');self.assertEqual(r['paw_coins'],0)
        self.run_tool('回家','enter_home');self.assertEqual(self.opened[-1],'home')

    def test_purchase_confirmation_negative_and_inquiry(self):
        sid=uid();self.app.life.record_focus(sid,self.app.life.pet_id,'countdown',18000);self.app.life.settle_focus(sid,18000)
        with mock.patch.object(QMessageBox,'question',return_value=QMessageBox.StandardButton.Yes) as confirm:
            self.assertFalse(self.run_tool('不要买家具','purchase_item',dict(item_id='bed'))['ok'])
            self.assertFalse(self.run_tool('买床的价格是多少','purchase_item',dict(item_id='bed'))['ok'])
            confirm.assert_not_called()
            self.assertEqual(self.run_tool('给小狗买一张床','purchase_item',dict(item_id='bed'))['balance'],0)
            confirm.assert_called_once()
        self.assertEqual(self.app.life.quantity('bed'),1)

    def test_invalid_unlock_privacy_and_no_balance_setter(self):
        r=self.run_tool('去森林探索','start_exploration',dict(map_id='forest',minutes=25));self.assertFalse(r['ok'])
        self.assertNotIn('set_balance',self.agent.tool_names())
        self.assertFalse(self.agent.tools.call('start_focus',dict(minutes=25,elapsed=1500))[0])
        self.app.cfg['ai_context']=False
        self.assertFalse(self.agent.tools.call('get_wallet_balance',{})[0])
        self.assertFalse(self.agent.tools.call('list_tasks',{})[0])


if __name__=='__main__':unittest.main()
