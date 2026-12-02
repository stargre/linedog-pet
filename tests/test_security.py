import copy
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock
sys.path.insert(0,str(Path(__file__).resolve().parent))
import _ctx
from smartpet.tools import Tool,ToolRegistry,build_default_registry
from smartpet import config
from PyQt6.QtCore import QCoreApplication


class SecurityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.qapp=QCoreApplication.instance() or QCoreApplication([])

    def test_schema_and_real_handler_failure_and_permission(self):
        reg=ToolRegistry()
        reg.add(Tool("tool","test",{"type":"object","properties":{"n":{"type":"integer","minimum":1}},"required":["n"]},lambda n:{"ok":False,"error":"business rejection"}))
        for args in ({"n":True},{"n":0},{"n":"1"},{"n":1,"command":"exec"},[],{}):
            self.assertFalse(reg.call("tool",args)[0])
        self.assertFalse(reg.call("tool",{"n":1})[0])
        reg.add(Tool("privileged","test",{},lambda:{"ok":True},permission="unknown"))
        self.assertFalse(reg.call("privileged",{})[0])

    def test_disabled_memory_and_perception(self):
        with tempfile.TemporaryDirectory() as tmp:
            app=_ctx.make_app_stub(tmp)
            reg=build_default_registry(app)
            app.cfg.update(memory_enabled=False,perception_enabled=False)
            self.assertFalse(reg.call("remember",{"key":"secret","value":"private"})[0])
            self.assertFalse(reg.call("recall",{"query":"secret"})[0])
            self.assertFalse(reg.call("get_environment",{})[0])
            self.assertEqual(app.perception.context_text(),"")
            app.memory.close()

    def test_key_never_written_as_plaintext(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch.dict(os.environ,{"LINEDOG_DATA_DIR":tmp}):
            with mock.patch.object(config,"_RESOLVED_CONFIG",None), mock.patch("smartpet.credentials.CredentialVault.write",return_value=True):
                cfg=copy.deepcopy(config.DEFAULT_CONFIG)
                cfg["ai_key"]="mock-sensitive-key"
                config.save_config(cfg)
                content=(Path(tmp)/"config.json").read_text(encoding="utf-8")
                self.assertNotIn("mock-sensitive-key",content)
                self.assertEqual(json.loads(content)["ai_key"],"")
                self.assertEqual(cfg["ai_key"],"mock-sensitive-key")



if __name__=="__main__":
    unittest.main(verbosity=2)
