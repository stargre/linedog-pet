"""Monotonic timer used by the existing FocusController; one active session."""
import copy
import math
import time
from datetime import datetime
from .service import LifeService, uid, bounded


class FocusModel:
    def __init__(self, cfg, clock=time.monotonic, now=datetime.now, service=None):
        self.cfg,self.clock,self.now=cfg,clock,now
        self.service=service or LifeService(cfg,':memory:',now=now)
        self.db=self.service.db
        saved=self.db.get('focus_state')
        preferences=self.db.get('focus_preferences',{'minutes':25})
        self.data=dict(phase='idle',duration=1500,elapsed=0.0,paused=True,minutes=preferences['minutes'],
                       mode='countdown',round=1,total_rounds=4,short_break=5,long_break=15,
                       auto_start=False,session_id=None,cycle_id=None,task_id=None,scene_id='0',tags=[],pet_id=None)
        if saved:
            self.data.update(saved)
            self.data['paused']=True
        else:
            legacy=self.db.get('legacy_focus_snapshot',{})
            if legacy.get('phase') in ('focus','break'):
                self.data.update(phase=legacy['phase'],duration=max(60,int(bounded(legacy.get('duration',1500),1500,10800))),
                    elapsed=bounded(legacy.get('elapsed'),maximum=10800),paused=True,pet_id=self.service.pet_id)
                self.data['elapsed']=min(self.data['elapsed'],self.data['duration'])
                if self.data['phase']=='focus':self._new_session()
        self._last=self.clock();self._checkpoint=0
        if self.data['phase']=='focus' and self.data['session_id']:
            row=self.db.one('SELECT status FROM focus_sessions WHERE session_id=?',(self.data['session_id'],))
            if row and row['status']=='COMPLETED':self._next()
            elif row and row['status']=='CANCELLED':self.data.update(phase='idle',session_id=None,paused=True)
        self.data['paused']=True
        self.refresh_growth()
        if self.data['session_id'] and self.data['phase']=='focus':
            self.db.execute("UPDATE focus_sessions SET status='PAUSED' WHERE session_id=?",(self.data['session_id'],))
            self.service._exploration_progress(self.data['session_id'],self.data['elapsed'],'PAUSED')
        self.checkpoint()

    def refresh_growth(self):
        p=self.service.profile();stats=self.service.statistics()
        self.data.update(xp=p['total_xp'],snacks=self.service.quantity('snack'),affection=p['affection'],feeds=p['feeds'],
                         sessions=stats['sessions'],total_seconds=stats['total'])
        self.data['history']=[dict(time=r['completed_at'],minutes=r['effective_seconds']/60,xp=0,snacks=0) for r in reversed(stats['records'][:30]) if r['status']=='COMPLETED']

    @property
    def running(self):return self.data['phase']!='idle' and not self.data['paused']

    @property
    def focusing(self):return self.running and self.data['phase']=='focus'

    @property
    def remaining(self):return max(0,math.ceil(self.data['duration']-self.data['elapsed']))

    @property
    def level(self):return 1+self.service.profile()['total_xp']//100

    def _new_session(self):
        d=self.data;d['session_id']=uid();d['pet_id']=self.service.pet_id
        if d['task_id'] and not self.db.one('SELECT task_id FROM tasks WHERE task_id=?',(d['task_id'],)):d['task_id']=None
        self.service.record_focus(d['session_id'],d['pet_id'],d['mode'],d['duration'],d['task_id'],d['scene_id'],d['tags'],d['cycle_id'])

    def start(self, minutes=25, rest=False, mode='countdown', task_id=None, scene_id='0', tags=None,
              rounds=4, short_break=5, long_break=15, auto_start=False, exploration_map=None):
        if self.data['phase']!='idle':return False
        if mode not in ('countdown','stopwatch','pomodoro'):raise ValueError('无效计时模式')
        if type(minutes) is not int or not 1<=minutes<=180:raise ValueError('专注时长须为 1–180 分钟')
        if not 1<=rounds<=24 or not 1<=short_break<=60 or not 1<=long_break<=120:raise ValueError('无效番茄钟配置')
        if task_id:self.service.task(task_id)
        if exploration_map and not self.service.map_unlocked(exploration_map)['unlocked']:raise ValueError('探索地图尚未解锁')
        if exploration_map and mode=='stopwatch':raise ValueError('派遣探索请使用倒计时或循环专注')
        if exploration_map and self.db.one("SELECT exploration_id FROM exploration_sessions WHERE pet_id=? AND status IN ('READY','EXPLORING','PAUSED')",(self.service.pet_id,)):raise ValueError('小狗已有进行中的探索')
        self.data.update(phase='break' if rest else 'focus',duration=minutes*60,elapsed=0.0,paused=False,
                         mode=mode,task_id=task_id,scene_id=scene_id,tags=tags or [],round=1,total_rounds=rounds,
                         short_break=short_break,long_break=long_break,auto_start=auto_start,cycle_id=uid() if mode=='pomodoro' else None,
                         session_id=None,pet_id=self.service.pet_id,exploration_map=exploration_map)
        if not rest:
            self.data['minutes']=minutes
            if mode=='stopwatch':self.data['duration']=self.service.rules['max_stopwatch_seconds']
            self._new_session()
            if exploration_map:self.service.start_exploration(exploration_map,self.data['session_id'])
        self._last=self.clock();self.checkpoint()
        return True

    def checkpoint(self, reason='checkpoint'):
        d=self.data
        keys=('phase','duration','elapsed','paused','minutes','mode','round','total_rounds','short_break','long_break','auto_start','session_id','cycle_id','task_id','scene_id','tags','pet_id','exploration_map')
        with self.db.transaction():
            self.db.put('focus_state',{k:d.get(k) for k in keys})
            self.db.put('focus_preferences',{'minutes':d['minutes']})
            if d['phase']=='focus' and d['session_id']:
                status='PAUSED' if d['paused'] else 'IN_PROGRESS'
                self.db.execute('UPDATE focus_sessions SET effective_seconds=?,status=? WHERE session_id=? AND status NOT IN (\'COMPLETED\',\'CANCELLED\')',(d['elapsed'],status,d['session_id']))
                self.db.execute('INSERT INTO focus_segments VALUES(?,?,?,?,?)',(uid(),d['session_id'],self.service.timestamp(),d['elapsed'],reason))
                self.service._exploration_progress(d['session_id'],d['elapsed'],status)

    def _next(self):
        d=self.data
        if d['phase']=='focus':
            if d['mode']=='pomodoro':
                d.update(phase='break',duration=(d['long_break'] if d['round']%4==0 else d['short_break'])*60,
                         elapsed=0.0,session_id=None,paused=not d['auto_start'])
            else:d.update(phase='idle',paused=True,session_id=None)
        elif d['mode']=='pomodoro' and d['round']<d['total_rounds']:
            d.update(phase='focus',duration=d['minutes']*60,elapsed=0.0,round=d['round']+1,paused=not d['auto_start'])
            self._new_session()
        else:d.update(phase='idle',paused=True,session_id=None)
        self._last=self.clock()

    def _finish(self, status='COMPLETED'):
        d=self.data;phase=d['phase'];event={'kind':'rested'}
        if phase=='focus':
            result=self.service.settle_focus(d['session_id'],d['elapsed'],status)
            event=dict(result,kind='completed' if status=='COMPLETED' else 'cancelled')
        if status=='CANCELLED':d.update(phase='idle',paused=True,session_id=None)
        else:self._next()
        self.refresh_growth();self.checkpoint('transition')
        return event

    def tick(self):
        current=self.clock();delta=current-self._last;self._last=current
        if not self.running:return None
        if delta>self.service.rules['gap_seconds'] or delta<0:
            self.data['paused']=True;self.checkpoint('interrupted')
            return {'kind':'interrupted'}
        self.data['elapsed']=min(self.data['duration'],self.data['elapsed']+delta)
        self._checkpoint+=delta
        if self.remaining==0:return self._finish()
        if self._checkpoint>=5:
            self._checkpoint=0;self.checkpoint()
        return None

    def pause(self):
        event=self.tick()
        if self.data['phase']!='idle':self.data['paused']=True;self.checkpoint('pause')
        return event

    def resume(self):
        if self.data['phase']=='idle' or not self.data['paused']:return False
        if self.data['pet_id']!=self.service.pet_id:raise ValueError('请切回本次专注的宠物后继续')
        self.data['paused']=False;self._last=self.clock();self.checkpoint('resume')
        return True

    def cancel(self):
        event=self.tick()
        if self.data['phase']=='focus':return self._finish('CANCELLED')
        self.data.update(phase='idle',paused=True,session_id=None);self.checkpoint('cancel')
        return event

    def finish_stopwatch(self):
        if self.data['mode']!='stopwatch' or self.data['phase']!='focus':raise ValueError('当前不是正计时专注')
        event=self.tick()
        if self.data['phase']=='idle':return event
        return self._finish()

    def skip_break(self):
        if self.data['phase']!='break':raise ValueError('当前不是休息阶段')
        self._next();self.checkpoint('skip_break')

    def feed(self):
        if self.service.quantity('snack')<1:return False
        self.service.use_item('snack',uid());self.refresh_growth()
        return True
