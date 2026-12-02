import json
import re
from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QMessageBox
from ..tools import Tool


def register_tools(registry, manager):
    def schema(properties=None, required=None):
        return {"type":"object","properties":properties or {},"required":required or []}
    text = {"type":"string","minLength":1,"maxLength":2000}

    def submit(kind, action=None):
        def handler(**args):
            user = getattr(manager,"agent_user_text","")
            if not user or re.search(r"不要|别发|不发|不[要想].*发送|只是|怎么说|如何说|代拟|草稿|假如|引用|讨论",user):
                return {"ok":False,"error":"缺少明确发送授权；仅生成建议"}
            # Always preview outbound Agent data; a model cannot grant itself consent.
            prompt = QMessageBox()
            prompt.setWindowTitle("确认 Agent 远程操作")
            prompt.setTextFormat(Qt.TextFormat.PlainText)
            prompt.setText("向已绑定伙伴发送：\n"+json.dumps({"type":kind,"action":action,"payload":args},ensure_ascii=False)+"\n确认后仍需等待服务器或对方回执。")
            prompt.setStandardButtons(QMessageBox.StandardButton.Yes|QMessageBox.StandardButton.No)
            prompt.setDefaultButton(QMessageBox.StandardButton.No)
            if prompt.exec()!=QMessageBox.StandardButton.Yes:
                return {"ok":False,"error":"用户取消"}
            return manager.send(kind,args,action,origin="agent")
        return handler

    def add(name,desc,params,handler):
        registry.add(Tool(name,desc,params,handler,permission="remote"))

    add("get_partner_status","读取对方允许共享的状态（缓存；含连接状态）。",schema(),
        lambda:{"ok":True,"partner":manager.snapshot.get("partner",{}),"connection":manager.client.state})
    add("send_partner_message","向对方发送原文；必须明确要求发送；逐次预览确认。",schema({"text":text},["text"]),submit("message"))
    add("send_partner_letter","向对方寄信；等待对方打开后才有已读回执。",schema({"text":text},["text"]),submit("interaction","letter"))
    for action in ("poke","hug","kiss","pet","feed"):
        add(action+"_partner","向对方发送 "+action+" 互动请求；返回提交状态。",schema(),submit("interaction",action))
    from .protocol import GIFTS
    add("send_partner_gift","赠送免费的虚拟祝福礼物，无消耗库存。",schema({"gift_id":{"type":"string","enum":sorted(GIFTS)},"text":text},["gift_id"]),submit("gift"))
    add("invite_partner_visit","邀请串门，需要对方在线并明确接受。",schema({"duration_seconds":{"type":"integer","minimum":1,"maximum":3600}},["duration_seconds"]),submit("visit_request"))
    add("invite_shared_focus","邀请共同学习或工作，需要对方接受。",schema({"duration_seconds":{"type":"integer","minimum":1,"maximum":14400},"mode":{"type":"string","enum":["study","work","rest","sleep","play"]}},["duration_seconds","mode"]),submit("shared_session_request"))
    add("get_interaction_history","查询本机保存的双人互动历史。",schema(),lambda:{"ok":True,"items":[json.loads(x["data"]) for x in manager.store.history(manager.pair_id,limit=20)]})
    def shared_pending(kind):
        def handler():
            manager.client.request("/shared",callback=lambda d:setattr(manager,"shared_cache",d))
            cached=[x for x in getattr(manager,"shared_cache",{}).get("items",[]) if x["kind"]==kind and x["approved"]]
            return {"ok":True,"status":"SUBMITTED","cached":cached,"detail":"异步查询已提交，cached 为已双方确认的上次查询缓存"}
        return handler
    add("get_shared_memories","异步刷新已同意的共享记忆；只返回上次查询缓存。",schema(),shared_pending("memory"))
    add("get_anniversaries","异步刷新共同纪念日；只返回上次查询缓存。",schema(),shared_pending("anniversary"))
