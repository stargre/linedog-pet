"""Pure local notification policy: no Qt, networking, or persistent message data."""
from collections import deque
import hashlib
import re
import time

PRESETS=[
    {"name":"TIM","processes":["TIM"],"keywords":["TIM","腾讯TIM"],"enabled":True},
    {"name":"QQ","processes":["QQ","QQNT"],"keywords":["QQ"],"enabled":True},
    {"name":"微信","processes":["WeChat","Weixin"],"keywords":["微信","WeChat","Weixin"],"enabled":True},
    {"name":"钉钉","processes":["DingTalk"],"keywords":["钉钉","DingTalk"],"enabled":False},
    {"name":"飞书","processes":["Feishu","Lark"],"keywords":["飞书","Feishu","Lark"],"enabled":False},
    {"name":"Telegram","processes":["Telegram"],"keywords":["Telegram"],"enabled":False},
    {"name":"Discord","processes":["Discord"],"keywords":["Discord"],"enabled":False},
    {"name":"Outlook","processes":["OUTLOOK","olk"],"keywords":["Outlook"],"enabled":False},
    {"name":"Teams","processes":["ms-teams","Teams"],"keywords":["Teams"],"enabled":False},
]


def clean_apps(apps):
    result=[]
    if not isinstance(apps,list):
        return result
    for app in apps[:20]:
        if not isinstance(app,dict):
            continue
        name=str(app.get("name","")).strip()[:40]
        proc=app.get("processes",[])
        keys=app.get("keywords",[])
        processes=[re.sub(r"(?i)\.exe$","",x.strip())[:80] for x in (proc if isinstance(proc,list) else []) if isinstance(x,str) and re.fullmatch(r"[\w. -]{1,80}",x)]
        keywords=[str(x).strip()[:40] for x in (keys if isinstance(keys,list) else []) if isinstance(x,str) and str(x).strip()][:8]
        if name and (processes or keywords):
            result.append({"name":name,"processes":processes,"keywords":keywords,"enabled":bool(app.get("enabled",False))})
    return result


def notification_sender(app,lines,title=""):
    """Best effort from a visible notification only; never infer from old chats."""
    if app not in ("QQ","TIM","微信","Telegram","Discord","钉钉","飞书","Teams"):
        return ""
    ignored={"qq","tim","腾讯tim","微信","wechat","weixin",app.casefold(),
             "新通知","消息通知","通知","新消息","notification","new notification",
             "关闭","回复","打开","更多选项","关闭通知","忽略","close","reply","dismiss"}
    def valid(value):
        value=value.strip().strip('「」')
        if not value or len(value)>40 or value.casefold() in ignored:
            return ""
        if re.search(r"[\r\n\x00-\x1f]|https?://|[\d一二三四五六七八九十多几]+\s*(?:条|个).*?(?:消息|通知)|未读|新消息|通知|提醒|登录|验证码|好友申请|new messages?|unread",value,re.I):
            return ""
        if re.fullmatch(r"[\d:：. /-]+|(?:刚刚|现在|今天|昨天|\d+\s*(?:秒|分钟|小时)前)",value):
            return ""
        return value
    if not isinstance(lines,list):
        lines=[]
    lines=list(dict.fromkeys(part.strip()[:250] for v in lines[:30] if isinstance(v,str)
                             for part in v[:1000].splitlines() if part.strip()))[:30]
    # Explicit app notification title is stronger than arbitrary message text.
    candidate=valid(title) if isinstance(title,str) else ""
    if candidate and not re.search(r"[:：]",candidate):
        return candidate
    content=[v for v in lines if v.casefold() not in ignored and not re.fullmatch(r"\d{1,2}:\d{2}|刚刚|现在|\d+\s*(?:秒|分钟|小时)前",v)]
    if len(content)>=2 and valid(content[0]) and not re.search(r"[:：]",content[0]):
        return valid(content[0])
    for line in content:
        match=re.match(r"^(.{1,40}?)(?:给你发来(?:了)?(?:一条)?消息|发来(?:了)?(?:一条)?消息|\s*[:：]\s*.+)",line)
        if match and valid(match[1]):
            return valid(match[1])
    return ""


class NotificationPolicy:
    def __init__(self):
        self.initial=True
        self.counts={}
        self.seen={}
        self.last={}
        self.last_named={}

    def accept(self,notice,now=None):
        now=time.monotonic() if now is None else now
        app=notice["app"]
        # A late named notification may improve an earlier generic blink notice.
        upgrade=bool(notice.get("sender")) and not self.last_named.get(app,False)
        if now-self.last.get(app,-100)<5 and not upgrade:
            return False
        self.last[app]=now
        self.last_named[app]=bool(notice.get("sender"))
        return True

    def consume(self, snapshot, preview=False, now=None, sender=True):
        now=time.monotonic() if now is None else now
        notices=[]
        current=snapshot.get("counts",{})
        for app,count in current.items():
            if type(count) is int and 0<count<=999999 and count>self.counts.get(app,0):
                notices.append({"app":app,"source":"未读数量变化","text":"有新消息，去看看吧～","key":"count:"+app})
        self.counts={k:v for k,v in current.items() if type(v) is int}
        active=set()
        for toast in snapshot.get("toasts",[])[:30]:
            app,key=toast.get("app"),toast.get("key")
            if not isinstance(app,str) or not isinstance(key,str):
                continue
            identity=app+"|"+key
            active.add(identity)
            if identity not in self.seen:
                source="应用提示窗" if toast.get("source")=="应用提示窗" else "系统通知"
                name=notification_sender(app,toast.get("lines",[]),toast.get("title","")) if sender else ""
                text=str(toast.get("text",""))[:200] if preview and toast.get("text") else "有新提示，去看看吧～"
                if name:
                    text=name+"给你发来了一条消息～"+(" "+text if preview and toast.get("text") else "")
                notices.append({"app":app[:40],"source":source,"text":text,"sender":name,"key":identity})
            self.seen[identity]=now
        self.seen={k:v for k,v in self.seen.items() if k in active}
        if self.initial:
            self.initial=False
            return []
        result=[]
        # The same app's toast and unread-counter update are coalesced.
        for notice in sorted(notices,key=lambda x:(not bool(x.get("sender")),x["source"]!="系统通知")):
            if self.accept(notice,now):
                result.append(notice)
        return result
