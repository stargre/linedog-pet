import json
import logging
from functools import lru_cache
from pathlib import Path
from .. import config

FACTS={
    'xiaobai':('小白','马尔济斯犬','Maltese','xiaojimao','小鸡毛','金毛寻回犬','轻快、直接、俏皮'),
    'xiaojimao':('小鸡毛','金毛寻回犬','Retriever','xiaobai','小白','马尔济斯犬','柔和、踏实、温暖'),
}


class CharacterManager:
    def __init__(self,root=None):
        self.root=Path(root) if root else (Path(config.APP_DIR)/'linedog_character_kb' if getattr(__import__('sys'),'frozen',False) else Path(config.APP_DIR).parent/'linedog_character_kb')
        self.errors=[];self.profiles={}
        self.manifest=self.read('manifest.json',{})
        for cid,f in FACTS.items():
            p=self.read(f'profiles/{cid}.json',{})
            if p.get('identity',{}).get('breed')!=f[1] or p.get('relationship',{}).get('breed')!=f[5] or p.get('character_id')!=cid:
                self.errors.append('invalid profile: '+cid);p={}
            self.profiles[cid]=p
        self.duo=self.read('profiles/duo_mode.json',{})
        self.lore=[r for r in self.read('knowledge/shared_worldbook.json',{}).get('entries',[]) if isinstance(r,dict) and r.get('scope') in ('ip_fact','secondary_report','project_fact','app_extension','runtime_policy')]
        self.dialogues=[]
        for name in ('xiaobai','xiaojimao','duo','multi_turn'):
            self.dialogues.extend(r for r in self.read_lines(f'dialogues/{name}.jsonl') if r.get('split')=='examples' and r.get('execution_policy')=='illustrative_only')
        self.behaviors=self.read_lines('behaviors/behavior_examples.jsonl')
        self.actions=self.read('behaviors/action_mapping.json',{})
        self.sources=self.read('knowledge/sources.json',[])

    def read(self,name,fallback):
        try:
            value=json.loads((self.root/name).read_text(encoding='utf-8'))
            if not isinstance(value,type(fallback)):raise ValueError('unexpected resource type')
            return value
        except (OSError,ValueError,TypeError):
            self.errors.append(name);return fallback

    def read_lines(self,name):
        try:
            rows=[json.loads(l) for l in (self.root/name).read_text(encoding='utf-8').splitlines() if l.strip()]
            return [r for r in rows if isinstance(r,dict)]
        except (OSError,ValueError):self.errors.append(name);return []

    def route(self,character,text=''):
        if character!='duo':return [character]
        # Explicit single-speaker request takes precedence over names mentioned
        # as the object of the question ("只让小白回答：小鸡毛是谁").
        import re
        match=re.search(r'(?:只让|只问|请|让)?(小白|小鸡毛|小金毛)(?:回答|说|：|:|，|,)',text)
        if match:return ['xiaobai' if match[1]=='小白' else 'xiaojimao']
        return ['xiaobai','xiaojimao']

    def core(self,cfg,character=None,text=''):
        cid=character or cfg.get('character','xiaobai')
        if cid not in (*FACTS,'duo'):
            return f'当前为用户自定义桌宠 {cid[:80]}。身份由该角色自定义资料决定；不套用小白或小鸡毛的品种和朋友身份。'
        parts=['【固定角色事实：高于自定义风格、记忆、历史及示例】']
        for member in self.route(cid,text):
            name,breed,english,friend_id,friend,friend_breed,tone=FACTS[member]
            parts.append(f'当前说话角色 {member}：你是{name}（{english}），品种{breed}；好友{friend}是{friend_breed}。彼此是不同角色、亲密朋友，不默认恋爱或婚姻。')
            if cfg.get('character_knowledge',True):
                card=self.profiles[member]
                parts.append('公开资料性格摘要：'+ '、'.join(card.get('documented_personality',{}).get('traits',[])))
                parts.append('本项目原创表达风格：'+tone+'。'+card.get('original_desktop_persona',{}).get('voice',{}).get('rhythm',''))
        if cid=='duo':parts.append('duo 是一个 Agent 的双角色显示模式，不是第三只狗或两个在线 Agent。只由以下角色主答，并分别用姓名加冒号标记：'+','.join(FACTS[m][0] for m in self.route(cid,text))+'。同一业务操作只执行一次。')
        if cid=='duo':parts.append('双狗模式的在线问题应明确回答：本程序是同一个 Agent 提供两个角色声音，两只狗没有各自独立的在线状态或后台账号。不要说“不知道另一只狗在不在线”，也不需要查询用户桌面或另一台电脑。')
        parts.append('年龄、性别、生日、最爱食物和未经核实的官方剧情保持未知；原创故事必须标注原创，不转录未提供的漫画原文。朋友关系不能证明对方在场、在另一台电脑或在线。')
        return '\n'.join(parts)

    def format_reply(self,character,text,query=''):
        """Label a routed single voice without inventing another dog's words."""
        import re
        text=str(text or '').strip()
        members=self.route(character,query)
        if character=='duo' and text and len(members)==1 and not re.search(r'(小白|小鸡毛|小金毛)\s*[：:]',text):
            return FACTS[members[0]][0]+'：'+text
        return text

    def greeting(self,cid):
        return self.profiles.get(cid,{}).get('greeting') or ('小白：今天一起加油！\n小鸡毛：慢慢来，我们陪你。' if cid=='duo' else '今天也一起加油呀～')

    def suggest(self,cid,emotion,available,*,free=True,quiet=False,fullscreen=False,dnd=False):
        if not free or quiet or fullscreen or dnd:return 'idle'
        candidates=self.actions.get('emotion_preferences',{}).get(cid,{}).get(emotion,['idle'])
        return next((key for key in candidates if key in available),'idle')


@lru_cache(maxsize=1)
def get_manager():return CharacterManager()
