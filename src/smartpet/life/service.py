"""Single authority for life.db. All rewards and consumption use transactions."""
import copy
import json
import math
import random
import re
import uuid
from datetime import datetime, timedelta
from pathlib import Path
from .database import LifeDatabase


def uid():
    return uuid.uuid4().hex


def bounded(value, default=0, maximum=10**9):
    try:
        n=float(value)
        return max(0,min(maximum,n)) if math.isfinite(n) else default
    except (TypeError,ValueError):
        return default


class LifeService:
    def __init__(self, cfg, path=None, now=datetime.now, rng=None):
        from .. import config
        self.cfg,self.now,self.rng=cfg,now,rng or random.Random()
        self.resources=Path(config.APP_DIR)/'resources'
        self.items=self.load('catalogs/items.json')
        self.rules=self.load('catalogs/rules.json')
        self.maps={p.stem:json.loads(p.read_text(encoding='utf-8')) for p in (self.resources/'maps').glob('*.json')}
        self.db=LifeDatabase(path or Path(config.data_dir())/'life.db')
        self._active_id=None
        try:self.migrate()
        except BaseException:self.db.close();raise
        self.bind_pet()

    def load(self, name):
        return json.loads((self.resources/name).read_text(encoding='utf-8'))

    def save_scene(self,item):
        if not item.get('name','').strip() or not 1<=item.get('minutes',0)<=180:raise ValueError('无效场景名称或时长')
        if not re.fullmatch(r'#[0-9a-fA-F]{6}',item.get('color','')):raise ValueError('场景颜色须为 #RRGGBB')
        if item.get('noise') not in ('off','white','rain','brown') or item.get('behavior') not in ('work','idle'):raise ValueError('无效场景默认设置')
        scenes=self.db.get('scenes',[]);old=next((s for s in scenes if s['scene_id']==item['scene_id']),None)
        if old:scenes[scenes.index(old)]=item
        else:scenes.append(item)
        self.db.put('scenes',scenes)

    def save_home_position(self,map_id,position):
        with self.db.transaction():
            self.db.put('position:'+self.pet_id+':'+map_id,list(position))
            self.db.execute('UPDATE pet_profiles SET home_position=? WHERE pet_id=?',
                (json.dumps(dict(map_id=map_id,position=list(position))),self.pet_id))

    def timestamp(self):
        return self.now().isoformat(timespec='seconds')

    def _pet_create(self, character):
        row=self.db.one('SELECT * FROM pet_profiles WHERE character_id=?',(character,))
        if row:
            return row['pet_id']
        pid=uid(); ts=self.timestamp()
        name={'xiaobai':'小白','xiaojimao':'小鸡毛','duo':'双狗伙伴'}.get(character,character)
        self.db.execute('INSERT INTO pet_profiles(pet_id,character_id,nickname,mood,energy,adopted_at,last_active_at) VALUES(?,?,?,?,?,?,?)',
                        (pid,character,name,80,80,ts,ts))
        return pid

    def migrate(self):
        if self.db.one('SELECT id FROM migration_records WHERE id=?',('v3-focus',)):
            return
        raw=copy.deepcopy(self.cfg.get('focus_growth') or {})
        if not isinstance(raw,dict):
            raw={}
        # Backup before touching business records. Keep the original cfg intact.
        if self.db.path!=':memory:':
            backup=Path(self.db.path).with_name('focus_growth-v3-backup.json')
            if not backup.exists():
                with backup.open('x',encoding='utf-8') as fp:
                    json.dump(dict(character=self.cfg.get('character','xiaobai'),focus_growth=raw),fp,ensure_ascii=False,indent=2)
        with self.db.transaction():
            pid=self._pet_create(self.cfg.get('character','xiaobai'))
            self._pet_create('xiaobai');self._pet_create('xiaojimao')
            self.db.execute('UPDATE pet_profiles SET total_xp=?,affection=?,feeds=?,mood=?,energy=?,total_companion_seconds=? WHERE pet_id=?',
                (int(bounded(raw.get('xp'))),int(bounded(raw.get('affection'),maximum=100)),int(bounded(raw.get('feeds'))),
                 bounded(self.cfg.get('mood',80),80,100),bounded(self.cfg.get('energy',80),80,100),int(bounded(raw.get('total_seconds'))),pid))
            self.db.execute('INSERT OR REPLACE INTO inventory VALUES(?,?)',('snack',int(bounded(raw.get('snacks',3),3))))
            history=raw.get('history',[])
            history=history if isinstance(history,list) else []
            known_seconds=0;known_count=0
            for i,r in enumerate(history):
                if not isinstance(r,dict):continue
                seconds=int(bounded(r.get('minutes'),maximum=180))*60
                ts=str(r.get('time',''))
                try:datetime.fromisoformat(ts)
                except ValueError:continue
                known_seconds+=seconds;known_count+=1
                self.db.execute('INSERT INTO focus_sessions(session_id,pet_id,mode,status,started_at,completed_at,effective_seconds,target_seconds,manual) VALUES(?,?,?,?,?,?,?,?,1)',
                    ('legacy-'+str(i),pid,'countdown','COMPLETED',ts,ts,seconds,seconds))
            self.db.put('legacy_seconds',max(0,int(bounded(raw.get('total_seconds')))-known_seconds))
            self.db.put('legacy_sessions',max(0,int(bounded(raw.get('sessions')))-known_count))
            self.db.put('legacy_focus_snapshot',raw)
            self.db.put('focus_preferences',dict(minutes=max(1,int(bounded(raw.get('minutes',25),25,180)))))
            self.db.put('scenes',self.load('catalogs/scenes.json'))
            self.db.put('reward_remainders',{})
            self.db.put('migration_pet',pid)
            for iid,x,y in [('bed',3,3),('bowl',8,4),('sofa',16,3),('rug',9,10),('ball',6,11),('desk',17,10),('plant',3,8)]:
                self.db.execute('INSERT INTO furniture_instances VALUES(?,?,?,?,?,?,?)',(uid(),iid,'home_room',x,y,0,self.timestamp()))
            self.db.execute('INSERT INTO furniture_instances VALUES(?,?,?,?,?,?,?)',(uid(),'bench','home_garden',7,12,0,self.timestamp()))
            self.db.execute('INSERT INTO furniture_instances VALUES(?,?,?,?,?,?,?)',(uid(),'ball','home_garden',17,13,0,self.timestamp()))
            # Historical thresholds are recorded as already known, without
            # minting a new V4 reward for importing the same old progress.
            old_achievements=[('first_focus',bounded(raw.get('sessions'))>=1),('ten_hours',bounded(raw.get('total_seconds'))>=36000),
                ('hundred_hours',bounded(raw.get('total_seconds'))>=360000),('hundred_focus',bounded(raw.get('sessions'))>=100),('level_five',bounded(raw.get('xp'))>=400)]
            for key,earned in old_achievements:
                if earned:
                    event='achievement:'+key
                    self.db.execute('INSERT OR IGNORE INTO claims VALUES(?,?,?)',(event,'migration',self.timestamp()))
                    self.db.execute('INSERT OR IGNORE INTO events VALUES(?,?,?)',(event,'{"migrated_without_reward":true}',self.timestamp()))
            self.db.execute('INSERT INTO migration_records VALUES(?,?,?)',('v3-focus',self.timestamp(),json.dumps({'owner':pid,'history':known_count,'no_rewards':True})))

    def bind_pet(self):
        character=self.cfg.get('character','xiaobai')
        old=self.db.one('SELECT * FROM pet_profiles WHERE pet_id=?',(self._active_id,)) if self._active_id else None
        if old and old['character_id']==character:
            return
        if old:self.sync_pet()
        self._active_id=self._pet_create(character)
        p=self.db.one('SELECT * FROM pet_profiles WHERE pet_id=?',(self._active_id,))
        self.cfg.update(mood=p['mood'],energy=p['energy'])

    @property
    def pet_id(self):
        self.bind_pet()
        return self._active_id

    def profile(self, pet_id=None):
        pid=pet_id or self.pet_id
        p=self.db.one('SELECT * FROM pet_profiles WHERE pet_id=?',(pid,))
        if not p:raise ValueError('宠物档案不存在')
        if pid==self._active_id:p.update(mood=self.cfg['mood'],energy=self.cfg['energy'])
        p['level']=1+p['total_xp']//100
        p['equipped_outfits']=self.db.rows('SELECT slot,item_id FROM equipped_outfits WHERE pet_id=?',(pid,))
        p['unlocked_actions']=['idle','walk','eat','sleep','play','work']
        p['unlocks']={mid:p['level']>=m['unlock_level'] for mid,m in self.maps.items()}
        return p

    def sync_pet(self):
        if self._active_id:
            self.db.execute('UPDATE pet_profiles SET mood=?,energy=?,last_active_at=? WHERE pet_id=?',
                (bounded(self.cfg.get('mood'),80,100),bounded(self.cfg.get('energy'),80,100),self.timestamp(),self._active_id))

    def _event(self, event_id, fn):
        if not isinstance(event_id,str) or not 1<=len(event_id)<=150:raise ValueError('无效业务请求 ID')
        with self.db.transaction():
            old=self.db.one('SELECT result FROM events WHERE event_id=?',(event_id,))
            if old:return json.loads(old['result'])
            result=fn()
            self.db.execute('INSERT INTO events VALUES(?,?,?)',(event_id,json.dumps(result,ensure_ascii=False),self.timestamp()))
            return result

    def balance(self):
        return self.db.one('SELECT balance FROM wallets WHERE id=1')['balance']

    def inventory(self):
        return [dict(self.items[r['item_id']],quantity=r['quantity']) for r in self.db.rows('SELECT * FROM inventory WHERE quantity>0') if r['item_id'] in self.items]

    def quantity(self, iid):
        r=self.db.one('SELECT quantity FROM inventory WHERE item_id=?',(iid,))
        return r['quantity'] if r else 0

    def _change(self, resource, amount, event, source, source_id, pid=None):
        amount=int(amount)
        if not amount:return
        if resource=='coin':
            before=self.balance();after=before+amount
            if after<0:raise ValueError('爪爪币不足')
            self.db.execute('UPDATE wallets SET balance=? WHERE id=1',(after,))
        elif resource in ('xp','affection'):
            field={'xp':'total_xp','affection':'affection'}[resource]
            row=self.db.one(f'SELECT {field} AS value FROM pet_profiles WHERE pet_id=?',(pid,))
            if not row:raise ValueError('宠物不存在')
            before=row['value'];after=max(0,min(100,before+amount)) if resource=='affection' else before+amount
            amount=after-before
            self.db.execute(f'UPDATE pet_profiles SET {field}=? WHERE pet_id=?',(after,pid))
        else:
            iid=resource.removeprefix('item:')
            if iid not in self.items:raise ValueError('未知物品')
            before=self.quantity(iid);after=before+amount
            if after<0:raise ValueError('库存不足')
            if after>self.items[iid]['max_stack']:raise ValueError('背包数量达到上限')
            self.db.execute('INSERT OR REPLACE INTO inventory VALUES(?,?)',(iid,after))
            if amount>0:
                self.db.execute('INSERT INTO collection_records VALUES(?,?,?,?) ON CONFLICT(item_id) DO UPDATE SET owned_count=owned_count+excluded.owned_count',
                    (iid,self.timestamp(),source_id,amount))
        self.db.execute('INSERT INTO resource_ledger VALUES(?,?,?,?,?,?,?,?,?,?,?)',
            (uid(),event,'credit' if amount>=0 else 'debit',resource,amount,before,after,source,source_id,pid,self.timestamp()))

    def purchase(self, iid, request_id, quantity=1):
        if iid not in self.items:raise ValueError('商品不存在')
        item=self.items[iid]
        if type(quantity) is not int or not 1<=quantity<=99:raise ValueError('购买数量须为 1–99')
        if not item['price']:raise ValueError('该物品只能通过探索获取')
        pid=self.pet_id
        if self.profile()['level']<item['unlock_level']:raise ValueError('等级未解锁商品')
        event='purchase:'+request_id
        def buy():
            self._change('coin',-item['price']*quantity,event,'shop',iid,pid)
            self._change('item:'+iid,quantity,event,'shop',iid,pid)
            return dict(item_id=iid,quantity=quantity,balance=self.balance())
        return self._event(event,buy)

    def use_item(self, iid, request_id, pet_id=None):
        pid=pet_id or self.pet_id
        item=self.items.get(iid)
        if not item or item['category'] not in ('food','supply','toy'):raise ValueError('此物品不能直接使用')
        if self.quantity(iid)<1:raise ValueError('库存不足')
        if item['category']=='toy':
            return self.interact('toy:'+iid,'play',pid)
        event='use:'+request_id
        def use():
            self._change('item:'+iid,-1,event,'feeding',iid,pid)
            effects=item['effects']
            self._change('xp',self.rules['feed_xp'],event,'feeding',iid,pid)
            self._change('affection',self.rules['feed_affection'],event,'feeding',iid,pid)
            p=self.profile(pid)
            self.db.execute('UPDATE pet_profiles SET feeds=feeds+1,satiety=min(100,satiety+?) WHERE pet_id=?',(effects.get('satiety',10),pid))
            mood=min(100,p['mood']+effects.get('mood',5));energy=min(100,p['energy']+effects.get('energy',10))
            self.db.execute('UPDATE pet_profiles SET mood=?,energy=? WHERE pet_id=?',(mood,energy,pid))
            return dict(item_id=iid,pet_id=pid,mood=mood,energy=energy,xp=self.rules['feed_xp'])
        result=self._event(event,use)
        if pid==self._active_id:self.cfg.update(mood=result['mood'],energy=result['energy'])
        return result

    def equip(self, iid, remove=False):
        item=self.items.get(iid)
        if not item or item['category']!='outfit':raise ValueError('不是装扮')
        if not remove and self.quantity(iid)<1:raise ValueError('未拥有该装扮')
        pid=self.pet_id;slot=item['interaction_type']
        with self.db.transaction():
            self.db.execute('DELETE FROM equipped_outfits WHERE pet_id=? AND slot=?',(pid,slot))
            if not remove:self.db.execute('INSERT INTO equipped_outfits VALUES(?,?,?)',(pid,slot,iid))
        return dict(equipped=not remove,item_id=iid)

    def create_task(self, title, description='', category_id='0', tags=None, priority=1, due_at=None, estimated_minutes=25, parent_task_id=None, notes=''):
        title=str(title).strip()
        if not title or len(title)>200:raise ValueError('任务标题须为 1–200 字')
        if type(priority) is not int or not 0<=priority<=3:raise ValueError('优先级须为 0–3')
        if not 1<=estimated_minutes<=100000:raise ValueError('预计时长无效')
        if due_at:datetime.fromisoformat(due_at)
        tid=uid();ts=self.timestamp()
        self.db.execute('INSERT INTO tasks VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)',
            (tid,title,str(description)[:4000],category_id,json.dumps(tags or [],ensure_ascii=False),priority,'TODO',ts,ts,due_at,estimated_minutes,0,None,parent_task_id,str(notes)[:4000]))
        return self.task(tid)

    def task(self, tid):
        r=self.db.one('SELECT * FROM tasks WHERE task_id=?',(tid,))
        if not r:raise ValueError('任务不存在')
        return r

    def list_tasks(self, query='', status='', scope='all', sort='priority'):
        clauses=['(title LIKE ? OR description LIKE ?)'];args=['%'+query+'%']*2
        if status:clauses.append('status=?');args.append(status)
        else:clauses.append("status!='ARCHIVED'")
        today=self.now().date().isoformat()
        if scope=='today':clauses.append('(substr(due_at,1,10)=? OR substr(created_at,1,10)=?)');args.extend([today,today])
        elif scope=='overdue':clauses.append("due_at<? AND status NOT IN ('COMPLETED','CANCELLED')");args.append(self.timestamp())
        elif scope=='upcoming':clauses.append('due_at BETWEEN ? AND ?');args.extend([self.timestamp(),(self.now()+timedelta(days=7)).isoformat()])
        order={'priority':'priority DESC,created_at DESC','due':'due_at IS NULL,due_at','created':'created_at DESC'}.get(sort,'created_at DESC')
        return self.db.rows('SELECT * FROM tasks WHERE '+' AND '.join(clauses)+' ORDER BY '+order+' LIMIT 500',args)

    def update_task(self, tid, **changes):
        task=self.task(tid)
        allowed={'title','description','category_id','tags','priority','status','due_at','estimated_minutes','parent_task_id','notes'}
        if set(changes)-allowed:raise ValueError('不允许修改任务内部计时字段')
        if changes.get('status') not in (None,'TODO','IN_PROGRESS','PAUSED','COMPLETED','CANCELLED','ARCHIVED'):raise ValueError('无效任务状态')
        if 'title' in changes and not str(changes['title']).strip():raise ValueError('任务标题不能为空')
        if changes.get('due_at'):datetime.fromisoformat(changes['due_at'])
        if 'estimated_minutes' in changes and not 1<=changes['estimated_minutes']<=100000:raise ValueError('预计时长无效')
        parent=changes.get('parent_task_id')
        seen={tid}
        while parent:
            if parent in seen:raise ValueError('子任务不能构成循环')
            seen.add(parent);parent=self.task(parent)['parent_task_id']
        with self.db.transaction():
            for key,value in changes.items():
                if key=='tags':value=json.dumps(value,ensure_ascii=False)
                self.db.execute(f'UPDATE tasks SET {key}=? WHERE task_id=?',(value,tid))
            self.db.execute('UPDATE tasks SET updated_at=?,completed_at=? WHERE task_id=?',
                (self.timestamp(),self.timestamp() if changes.get('status')=='COMPLETED' else task['completed_at'],tid))
            if changes.get('status')=='COMPLETED' and task['actual_focus_seconds']>=self.rules['task_min_seconds']:
                event='task:'+tid
                if not self.db.one('SELECT event_id FROM events WHERE event_id=?',(event,)):
                    self._change('coin',self.rules['task_coins'],event,'task',tid,self.pet_id)
                    self.db.execute('INSERT INTO events VALUES(?,?,?)',(event,'{}',self.timestamp()))
        return self.task(tid)

    def delete_task(self, tid):
        self.task(tid)
        self.db.execute('DELETE FROM tasks WHERE task_id=?',(tid,))

    def settle_focus(self, session_id, seconds, status='COMPLETED'):
        """Only FocusModel calls this with its monotonic measured value; never a tool."""
        event='focus:'+session_id
        def settle():
            row=self.db.one('SELECT * FROM focus_sessions WHERE session_id=?',(session_id,))
            if not row:raise ValueError('专注不存在')
            if row['status'] in ('COMPLETED','CANCELLED'):raise ValueError('专注已经结算')
            value=max(0,min(float(seconds),row['target_seconds']))
            pid=row['pet_id'];rewards=dict(coin=0,xp=0,snacks=0)
            self.db.execute('UPDATE focus_sessions SET status=?,effective_seconds=?,completed_at=? WHERE session_id=?',(status,value,self.timestamp(),session_id))
            if row['task_id']:
                self.db.execute('UPDATE tasks SET actual_focus_seconds=actual_focus_seconds+? WHERE task_id=?',(int(value),row['task_id']))
            if status=='COMPLETED' and value>=60:
                remainders=self.db.get('reward_remainders',{})
                for name,resource,divisor in [('coin','coin',self.rules['coin_seconds']),('xp','xp',self.rules['xp_seconds']),('snacks','item:snack',self.rules['snack_seconds'])]:
                    key=pid+':'+name
                    total=remainders.get(key,0)+value
                    rewards[name]=int(total//divisor);remainders[key]=total%divisor
                    self._change(resource,rewards[name],event,'focus',session_id,pid)
                self.db.put('reward_remainders',remainders)
                self.db.execute('UPDATE pet_profiles SET total_companion_seconds=total_companion_seconds+? WHERE pet_id=?',(int(value),pid))
                self._change('affection',1,event,'focus',session_id,pid)
            self._exploration_progress(session_id,value,status)
            return dict(session_id=session_id,seconds=value,minutes=value/60,**rewards)
        return self._event(event,settle)

    def record_focus(self, session_id, pet_id, mode, seconds, task_id=None, scene_id='0', tags=None, cycle_id=None):
        if task_id:self.task(task_id)
        self.db.execute('INSERT INTO focus_sessions(session_id,pet_id,task_id,scene_id,tags,mode,status,started_at,target_seconds,cycle_id) VALUES(?,?,?,?,?,?,?,?,?,?)',
            (session_id,pet_id,task_id,scene_id,json.dumps(tags or []),mode,'IN_PROGRESS',self.timestamp(),seconds,cycle_id))

    def statistics(self, date_from='', date_to='', scene_id='', task_id='', status=''):
        clauses=['1=1'];args=[]
        for condition,value in [('substr(completed_at,1,10)>=?',date_from),('substr(completed_at,1,10)<=?',date_to),('scene_id=?',scene_id),('task_id=?',task_id),('status=?',status)]:
            if value:clauses.append(condition);args.append(value)
        rows=self.db.rows('SELECT * FROM focus_sessions WHERE '+' AND '.join(clauses)+' ORDER BY started_at DESC LIMIT 1000',args)
        completed=[r for r in rows if r['status']=='COMPLETED']
        today=self.now().date();week=(today-timedelta(days=today.weekday())).isoformat();month=today.replace(day=1).isoformat()
        total=self.db.one("SELECT coalesce(sum(effective_seconds),0) AS seconds,count(*) AS count FROM focus_sessions WHERE status='COMPLETED'")
        by_scene={r['scene_id'] or '未分类':r['seconds'] for r in self.db.rows("SELECT scene_id,sum(effective_seconds) seconds FROM focus_sessions WHERE status='COMPLETED' GROUP BY scene_id")}
        def period(start):
            return self.db.one("SELECT coalesce(sum(effective_seconds),0) seconds FROM focus_sessions WHERE status='COMPLETED' AND completed_at>=?",(start,))['seconds']
        return dict(today=period(today.isoformat()),week=period(week),month=period(month),
            total=total['seconds']+self.db.get('legacy_seconds',0),sessions=total['count']+self.db.get('legacy_sessions',0),
            tasks=self.db.one("SELECT count(*) AS n FROM tasks WHERE status='COMPLETED'")['n'],by_scene=by_scene,records=rows)

    def map_unlocked(self, mid, pet_id=None):
        if mid not in self.maps:raise ValueError('地图不存在')
        p=self.profile(pet_id)
        return dict(map_id=mid,unlocked=p['level']>=self.maps[mid]['unlock_level'],level=p['level'],required_level=self.maps[mid]['unlock_level'])

    def start_exploration(self, mid, session_id):
        if not self.map_unlocked(mid)['unlocked']:raise ValueError('地图等级尚未解锁')
        row=self.db.one('SELECT * FROM focus_sessions WHERE session_id=?',(session_id,))
        if not row or row['status'] not in ('IN_PROGRESS','PAUSED') or row['pet_id']!=self.pet_id:raise ValueError('没有可关联的当前专注')
        if row['mode']=='stopwatch':raise ValueError('专注派遣请关联有明确结束时长的倒计时或番茄钟')
        eid=uid()
        with self.db.transaction():
            self.db.execute('INSERT INTO exploration_sessions(exploration_id,pet_id,map_id,focus_session_id,status,started_at,required_seconds) VALUES(?,?,?,?,?,?,?)',
                (eid,self.pet_id,mid,session_id,'EXPLORING',self.timestamp(),row['target_seconds']))
        return self.db.one('SELECT * FROM exploration_sessions WHERE exploration_id=?',(eid,))

    def _exploration_progress(self, sid, value, status):
        e=self.db.one('SELECT * FROM exploration_sessions WHERE focus_session_id=?',(sid,))
        if not e or e['status'] in ('CANCELLED','CLAIMED','COMPLETED'):return
        reward=e['reward_snapshot'];done=status=='COMPLETED' and value>=e['required_seconds']
        if done and not reward:
            pool=self.maps[e['map_id']]['drops']
            reward=json.dumps(dict(item_id=self.rng.choice(pool),quantity=1,coin=self.rules['exploration_coins'],xp=self.rules['exploration_xp']))
        self.db.execute('UPDATE exploration_sessions SET progress_seconds=?,status=?,completed_at=?,reward_snapshot=? WHERE exploration_id=?',
            (value,'COMPLETED' if done else 'CANCELLED' if status=='CANCELLED' else 'PAUSED' if status=='PAUSED' else 'EXPLORING',self.timestamp() if done else None,reward,e['exploration_id']))

    def exploration_status(self):
        return self.db.rows('SELECT * FROM exploration_sessions ORDER BY started_at DESC LIMIT 100')

    def cancel_exploration(self, eid):
        row=self.db.one('SELECT * FROM exploration_sessions WHERE exploration_id=?',(eid,))
        if not row or row['status'] not in ('READY','EXPLORING','PAUSED'):raise ValueError('无法取消此探索')
        self.db.execute("UPDATE exploration_sessions SET status='CANCELLED' WHERE exploration_id=?",(eid,))
        return dict(cancelled=eid)

    def claim_exploration(self, eid):
        event='exploration:'+eid
        def claim():
            e=self.db.one('SELECT * FROM exploration_sessions WHERE exploration_id=?',(eid,))
            if not e or e['status']!='COMPLETED':raise ValueError('探索未完成或不可领取')
            r=json.loads(e['reward_snapshot'])
            for resource,value in [('coin',r['coin']),('xp',r['xp']),('item:'+r['item_id'],r['quantity'])]:
                self._change(resource,value,event,'exploration',e['map_id'],e['pet_id'])
            self.db.execute("UPDATE exploration_sessions SET status='CLAIMED',reward_claimed_at=? WHERE exploration_id=?",(self.timestamp(),eid))
            return r
        return self._event(event,claim)

    def collect(self, mid, node_id, position):
        if not self.map_unlocked(mid)['unlocked']:raise ValueError('地图未解锁')
        node=next((r for r in self.maps[mid]['gathering'] if r['id']==node_id),None)
        if not node or abs(position[0]-node['x'])+abs(position[1]-node['y'])>1:raise ValueError('请先走到采集点')
        key='gather:'+node_id;now=self.now()
        def gather():
            old=self.db.one('SELECT available_at FROM cooldowns WHERE key=?',(key,))
            if old and datetime.fromisoformat(old['available_at'])>now:raise ValueError('采集点正在恢复，稍后再来')
            self.db.execute('INSERT OR REPLACE INTO cooldowns VALUES(?,?)',(key,(now+timedelta(seconds=self.rules['gather_cooldown'])).isoformat()))
            self._change('item:'+node['item_id'],1,key+':'+now.isoformat(),'gather',mid,self.pet_id)
            return dict(item_id=node['item_id'],quantity=1)
        with self.db.transaction():return gather()

    def interact(self, instance_id, action=None, pet_id=None):
        pid=pet_id or self.pet_id
        if action is None:
            f=self.db.one('SELECT * FROM furniture_instances WHERE instance_id=?',(instance_id,))
            if not f:raise ValueError('家具不存在')
            action=self.items[f['item_id']]['interaction_type']
        key='interact:'+pid+':'+instance_id
        old=self.db.one('SELECT available_at FROM cooldowns WHERE key=?',(key,))
        if old and datetime.fromisoformat(old['available_at'])>self.now():return dict(action=action,gain=False)
        if action=='eat':
            food=next((i for i in self.inventory() if i['category']=='food'),None)
            if not food:return dict(action='idle',gain=False,message='食盆空空，先补充食品吧')
            result=self.use_item(food['item_id'],uid(),pid)
        else:
            p=self.profile(pid)
            energy=min(100,p['energy']+(8 if action=='sleep' else 3 if action=='relax' else 0))
            mood=min(100,p['mood']+(8 if action=='play' else 2))
            with self.db.transaction():
                self.db.execute('UPDATE pet_profiles SET mood=?,energy=? WHERE pet_id=?',(mood,energy,pid))
                self._change('affection',1,key+':'+self.timestamp(),'home',instance_id,pid)
            if pid==self._active_id:self.cfg.update(mood=mood,energy=energy)
            result={}
        self.db.execute('INSERT OR REPLACE INTO cooldowns VALUES(?,?)',(key,(self.now()+timedelta(seconds=self.rules['furniture_cooldown'])).isoformat()))
        return dict(result,action=action,gain=True)

    def collection(self, map_id=''):
        owned={r['item_id']:r for r in self.db.rows('SELECT * FROM collection_records')}
        pool=self.maps[map_id]['drops'] if map_id else self.items
        return [dict(self.items[iid],discovered_at=owned.get(iid,{}).get('discovered_at'),owned_count=self.quantity(iid),
                     source_map=owned.get(iid,{}).get('source_map')) for iid in pool]

    def missions(self):
        day=self.now().date().isoformat();s=self.statistics();p=self.profile()
        events=self.db.rows('SELECT source,count(DISTINCT event_id) AS n FROM resource_ledger WHERE substr(created_at,1,10)=? GROUP BY source',(day,))
        counts={r['source']:r['n'] for r in events}
        valid=self.db.one("SELECT count(*) n,coalesce(sum(effective_seconds),0) seconds FROM focus_sessions WHERE status='COMPLETED' AND manual=0 AND effective_seconds>=60 AND substr(completed_at,1,10)=?",(day,))
        daily=[('focus_once','完成一次专注',valid['n'],1),
               ('focus_hour','专注 60 分钟',int(valid['seconds']//60),60),('task','完成一项有效待办',counts.get('task',0),1),
               ('feed','喂一次食品',counts.get('feeding',0),1),('explore','领取一次探索',counts.get('exploration',0),1)]
        valid_all=self.db.one("SELECT count(*) n FROM focus_sessions WHERE status='COMPLETED' AND manual=0 AND effective_seconds>=60")['n']
        legacy=self.db.get('legacy_focus_snapshot',{})
        achievements=[('first_focus','第一次专注',valid_all,1),('ten_hours','十小时陪伴',int(s['total']//3600),10),
                      ('hundred_hours','百小时陪伴',int(s['total']//3600),100),('hundred_focus','完成百次专注',valid_all+int(bounded(legacy.get('sessions'))),100),
                      ('first_home','第一次布置',self.db.one("SELECT count(*) n FROM resource_ledger WHERE source='placement'")['n'],1),
                      ('first_shop','第一次购买',self.db.one("SELECT count(*) n FROM resource_ledger WHERE source='shop'")['n'],1),
                      ('first_chest','第一次探索宝箱',self.db.one("SELECT count(*) n FROM exploration_sessions WHERE status='CLAIMED'")['n'],1),
                      ('level_five','成长到五级',p['level'],5)]
        result=[]
        for kind,rows in [('daily',daily),('achievement',achievements)]:
            for iid,title,progress,target in rows:
                event=f'{kind}:{day+":" if kind=="daily" else ""}{iid}'
                result.append(dict(event_id=event,kind=kind,title=title,progress=progress,target=target,
                    ready=progress>=target,claimed=bool(self.db.one('SELECT event_id FROM claims WHERE event_id=?',(event,)))))
        return result

    def claim_mission(self, event_id):
        row=next((m for m in self.missions() if m['event_id']==event_id),None)
        if not row or not row['ready']:raise ValueError('目标尚未完成')
        def claim():
            self._change('coin',5 if row['kind']=='daily' else 20,event_id,row['kind'],event_id,self.pet_id)
            self.db.execute('INSERT INTO claims VALUES(?,?,?)',(event_id,row['kind'],self.timestamp()))
            return dict(claimed=event_id,balance=self.balance())
        return self._event(event_id,claim)

    def close(self):
        self.sync_pet();self.db.close()

    def decay_needs(self,seconds=30):
        self.db.execute('UPDATE pet_profiles SET satiety=max(0,satiety-?),curiosity=max(0,curiosity-?) WHERE pet_id=?',
                        (seconds*.008,seconds*.002,self.pet_id))

    def record_interaction(self,kind):
        if kind not in ('pet','chin','play','chase','hide'):return
        key='desktop:'+self.pet_id+':'+kind
        old=self.db.one('SELECT available_at FROM cooldowns WHERE key=?',(key,))
        if old and datetime.fromisoformat(old['available_at'])>self.now():return
        with self.db.transaction():
            self._change('affection',1,key+':'+self.timestamp(),'interaction',kind,self.pet_id)
            self.db.execute('INSERT OR REPLACE INTO cooldowns VALUES(?,?)',(key,(self.now()+timedelta(seconds=self.rules.get('desktop_affection_cooldown',30))).isoformat()))
