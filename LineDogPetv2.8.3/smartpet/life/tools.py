"""Validated adapters for the existing Agent; no direct resource setters."""
import re
from PyQt6.QtWidgets import QMessageBox
from ..tools import Tool
from .maps import HomeManager
from .service import uid


def register_life_tools(reg,app):
    life=app.life;reg.intent_text=''
    reg.permission_check=lambda permission: permission=='life_read' and app.cfg.get('ai_context',True)
    S={'type':'string','maxLength':200};I={'type':'integer','minimum':0,'maximum':100000}
    def compact(items,keys=('item_id','name','category','price','unlock_level','quantity')):
        return [{k:i[k] for k in keys if k in i} for i in items]
    def add(name,fn,props=None,required=None,read=False,confirm=None,description=''):
        def handler(**args):
            intent=reg.intent_text or ''
            if not read:
                if re.search(r'不要|别买|不买|不想|不用|do not|don.t',intent,re.I):raise ValueError('用户是否定指令，未执行修改')
                if confirm:
                    if not intent.strip():raise ValueError('需要用户明确操作意图')
                    if name=='purchase_item' and (not re.search(r'买|购买|添置|buy|purchase',intent,re.I) or re.search(r'多少钱|价格|how much|price',intent,re.I)):raise ValueError('询价不会购买')
                    if QMessageBox.question(getattr(app,'life_center',None),'小狗操作确认',confirm(args))!=QMessageBox.StandardButton.Yes:return dict(ok=False,error='用户未确认，未执行操作')
            result=fn(**args)
            if hasattr(app,'focus'):app.focus.model.refresh_growth();app.focus.changed.emit()
            if getattr(app,'life_center',None) and app.life_center.isVisible():app.life_center.refresh()
            return result if isinstance(result,dict) else dict(result=result)
        reg.add(Tool(name,description or name+'：操作真实本地业务，失败如实返回。',
            dict(type='object',properties=props or {},required=required or []),handler,permission='life_read' if read else 'safe'))
    def status():return {k:app.focus.model.data[k] for k in ('phase','mode','elapsed','duration','paused','round','total_rounds','session_id','task_id')}
    def start(minutes=25,mode='countdown',task_id=None):
        if not app.focus.start(minutes,mode=mode,task_id=task_id):raise ValueError('已有计时')
        return status()
    add('start_focus',start,dict(minutes={'type':'integer','minimum':1,'maximum':180},mode={'type':'string','enum':['countdown','stopwatch','pomodoro']},task_id=S),description='开始真实倒计时、正计时或番茄钟；不能设置已专注时长。')
    add('pause_focus',lambda:app.focus._event(app.focus.model.pause()) or status())
    add('resume_focus',lambda:dict(resumed=app.focus.model.resume()))
    add('cancel_focus',lambda:app.focus.cancel() or status(),confirm=lambda a:'结束本次计时？未完成轮次没有奖励。')
    add('get_focus_status',status,read=True)
    add('start_break',lambda minutes=5:dict(started=bool(app.focus.start(minutes,rest=True))),dict(minutes={'type':'integer','minimum':1,'maximum':60}))
    add('get_focus_statistics',lambda:{k:v for k,v in life.statistics().items() if k!='records'},read=True)
    add('create_task',lambda **a:life.create_task(**a),dict(title=S,description=S,estimated_minutes=I,priority={'type':'integer','minimum':0,'maximum':3},due_at=S,parent_task_id=S),['title'])
    add('list_tasks',lambda query='':dict(tasks=life.list_tasks(query)[:50]),dict(query=S),read=True)
    add('update_task',lambda task_id,**a:life.update_task(task_id,**a),dict(task_id=S,title=S,notes=S,status={'type':'string','enum':['TODO','IN_PROGRESS','PAUSED','COMPLETED','ARCHIVED']}),['task_id'])
    add('complete_task',lambda task_id:life.update_task(task_id,status='COMPLETED'),dict(task_id=S),['task_id'])
    add('get_task_progress',lambda task_id:life.task(task_id),dict(task_id=S),['task_id'],read=True)
    add('get_growth_status',life.profile,read=True)
    add('get_wallet_balance',lambda:dict(paw_coins=life.balance()),read=True)
    add('get_inventory',lambda:dict(inventory=compact(life.inventory())),read=True)
    add('list_shop_items',lambda category='':dict(items=compact([i for i in life.items.values() if i['price'] and (not category or i['category']==category)])),dict(category=S),read=True)
    add('purchase_item',lambda item_id,quantity=1:life.purchase(item_id,uid(),quantity),dict(item_id=S,quantity={'type':'integer','minimum':1,'maximum':99}),['item_id'],
        confirm=lambda a:f"花费 {life.items.get(a['item_id'],{}).get('price',0)*a.get('quantity',1)} 爪爪币购买「{life.items.get(a['item_id'],{}).get('name',a['item_id'])}」？",
        description='需要明确购买意图，并由真实确认对话框批准；询价或不要买时不得执行。')
    add('use_item',lambda item_id:life.use_item(item_id,uid()),dict(item_id=S),['item_id'])
    add('equip_outfit',lambda item_id,remove=False:life.equip(item_id,remove),dict(item_id=S,remove={'type':'boolean'}),['item_id'])
    add('enter_home',lambda:app.open_life('home') or dict(map_id='home_room'))
    add('return_to_desktop',lambda:app.life_center.close() if app.life_center else dict(desktop=True))
    add('get_home_status',lambda:dict(map_id=app.life_center.home.map_id,position=app.life_center.home.position) if app.life_center else dict(map_id='home_room'),read=True)
    add('list_home_furniture',lambda map_id='home_room':dict(furniture=HomeManager(life).furniture(map_id)),dict(map_id=S),read=True)
    add('place_furniture',lambda item_id,x,y,map_id='home_room',rotation=0:HomeManager(life).place(item_id,map_id,x,y,rotation,uid()),dict(item_id=S,x=I,y=I,map_id=S,rotation={'type':'integer','enum':[0,90,180,270]}),['item_id','x','y'])
    add('move_furniture',lambda instance_id,x,y,rotation=0:HomeManager(life).move(instance_id,x,y,rotation),dict(instance_id=S,x=I,y=I,rotation={'type':'integer','enum':[0,90,180,270]}),['instance_id','x','y'])
    add('remove_furniture',lambda instance_id:HomeManager(life).remove(instance_id),dict(instance_id=S),['instance_id'])
    def interact(instance_id=None,action='sleep'):
        app.open_life('home');home=app.life_center.home
        f=next((f for f in HomeManager(life).furniture(home.map_id) if f['instance_id']==instance_id or (not instance_id and life.items[f['item_id']]['interaction_type']==action)),None)
        if not f:raise ValueError('没有对应家具')
        return home.interact_furniture(f['instance_id'])
    add('pet_interact_furniture',interact,dict(instance_id=S,action={'type':'string','enum':['sleep','eat','play','relax','work']}),description='小狗实际寻路到家具，到达后才互动。')
    add('list_exploration_maps',lambda:dict(maps=[dict(name=m['name'],drops=m['drops'],**life.map_unlocked(mid)) for mid,m in life.maps.items()]),read=True)
    add('get_map_unlock_status',lambda map_id:life.map_unlocked(map_id),dict(map_id=S),['map_id'],read=True)
    def explore(map_id,minutes=25):
        if app.focus.model.data['phase']=='idle':
            app.focus.start(minutes,exploration_map=map_id);return dict(explorations=life.exploration_status()[:1])
        return life.start_exploration(map_id,app.focus.model.data['session_id'])
    add('start_exploration',explore,dict(map_id=S,minutes={'type':'integer','minimum':1,'maximum':180}),['map_id'])
    add('get_exploration_status',lambda:dict(explorations=life.exploration_status()),read=True)
    add('cancel_exploration',lambda exploration_id:life.cancel_exploration(exploration_id),dict(exploration_id=S),['exploration_id'],confirm=lambda a:'取消本次探索？未完成奖励不会发放。')
    add('claim_exploration_reward',lambda exploration_id:life.claim_exploration(exploration_id),dict(exploration_id=S),['exploration_id'])
    add('get_collection_status',lambda map_id='':dict(collection=compact(life.collection(map_id),('item_id','name','category','discovered_at','owned_count','source_map'))),dict(map_id=S),read=True)
