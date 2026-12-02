import sys
from pathlib import Path
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"LineDogPetv2.8.3"))
from smartpet.notifications.model import NotificationPolicy,clean_apps,notification_sender
from smartpet.notifications.tray_pixels import BlinkPolicy


class NotificationsTest(unittest.TestCase):
    def test_startup_baseline_does_not_report_old_messages(self):
        policy=NotificationPolicy()
        self.assertEqual(policy.consume({"counts":{"QQ":3},"toasts":[{"app":"QQ","key":"old"}]},now=0),[])
        self.assertEqual(policy.consume({"counts":{"QQ":3},"toasts":[{"app":"QQ","key":"old"}]},now=10),[])

    def test_unread_increases_and_decreases(self):
        p=NotificationPolicy()
        p.consume({"counts":{"QQ":2}},now=0)
        self.assertEqual(len(p.consume({"counts":{"QQ":3}},now=10)),1)
        self.assertEqual(p.consume({"counts":{"QQ":1}},now=20),[])
        self.assertEqual(len(p.consume({"counts":{"QQ":2}},now=30)),1)

    def test_preview_opt_in_and_same_toast_dedup(self):
        p=NotificationPolicy()
        p.consume({},now=0)
        event={"counts":{},"toasts":[{"app":"微信","key":"one","text":"private <img>"}]}
        self.assertNotIn("private",p.consume(event,preview=False,now=10)[0]["text"])
        self.assertEqual(p.consume(event,preview=True,now=20),[])
        p.consume({},now=25)
        self.assertEqual(p.consume(event,preview=True,now=30)[0]["text"],"private <img>")

    def test_cooldown_and_coalescing(self):
        p=NotificationPolicy()
        p.consume({},now=0)
        results=p.consume({"counts":{"QQ":1},"toasts":[{"app":"QQ","key":"one"}]},now=10)
        self.assertEqual(len(results),1)
        self.assertEqual(results[0]["source"],"系统通知")
        self.assertEqual(p.consume({"counts":{"QQ":2}},now=11),[])

    def test_allowlist_has_no_commands_or_arbitrary_fields(self):
        apps=clean_apps([{"name":"测试","processes":["demo.exe","x;whoami"],"keywords":["测试"],"enabled":True,"shell":"bad"}])
        self.assertEqual(apps[0]["processes"],["demo"])
        self.assertNotIn("shell",apps[0])
        self.assertEqual(clean_apps(None),[])

    def test_icon_blink_requires_repeated_alternation_and_merges_burst(self):
        policy=BlinkPolicy()
        values=[policy.update(key,now=i*.5) for i,key in enumerate("ABABABAB")]
        self.assertEqual(values,[False,False,False,False,True,False,False,False])
        self.assertFalse(policy.update("B",now=10))
        self.assertEqual([policy.update(key,now=11+i*.5) for i,key in enumerate("ABABA")],
                         [False,False,False,False,True])

    def test_icon_single_change_and_unrelated_animation_are_not_messages(self):
        for keys in ("AAAAABBBBB","ABCDEABCDE","ABBCCCCCC"):
            policy=BlinkPolicy()
            self.assertFalse(any(policy.update(key,now=i*.5) for i,key in enumerate(keys)))
        policy=BlinkPolicy()
        self.assertFalse(any(policy.update(key,now=i*8) for i,key in enumerate("ABABA")))

    def test_sender_comes_from_notification_not_unread_counts(self):
        self.assertEqual(notification_sender("微信",["微信","张三","私密正文"]),"张三")
        self.assertEqual(notification_sender("TIM",["李四：你好"]),"李四")
        self.assertEqual(notification_sender("QQ",[],"王五"),"王五")
        self.assertEqual(notification_sender("微信",["微信","张三\n你好"]),"张三")
        self.assertEqual(notification_sender("QQ",["登录提醒","请确认登录"]),"")
        for lines in (["QQ","你有3条新消息"],["微信","新消息"],["微信"],[],["微信","12:30"],["微信","你收到一条消息"]):
            self.assertEqual(notification_sender("微信",lines),"")
        p=NotificationPolicy()
        p.consume({},now=0)
        self.assertNotIn("sender",p.consume({"counts":{"微信":1}},now=10)[0])

    def test_named_message_upgrades_blink_without_preview_or_duplicates(self):
        p=NotificationPolicy()
        p.consume({},now=0)
        self.assertTrue(p.accept({"app":"微信"},now=10))
        snapshot={"toasts":[{"app":"微信","key":"one","lines":["张三","私密正文"],"text":"私密正文"}]}
        notice=p.consume(snapshot,preview=False,now=11)[0]
        self.assertEqual(notice["sender"],"张三")
        self.assertEqual(notice["text"],"张三给你发来了一条消息～")
        self.assertNotIn("私密正文",str(notice))
        self.assertEqual(p.consume(snapshot,now=12),[])
        p=NotificationPolicy()
        p.consume({},now=0)
        self.assertEqual(p.consume(snapshot,now=10,sender=False)[0]["text"],"有新提示，去看看吧～")


if __name__=="__main__":
    unittest.main(verbosity=2)
