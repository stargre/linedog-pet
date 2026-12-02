"""Orthogonal maps, A* and atomic furniture placement validation."""
from collections import deque
import heapq
from .service import uid


class MapDefinition:
    def __init__(self, data):
        self.data=data
        self.width,self.height=data['width'],data['height']
        self.spawn=tuple((data['spawn_points'][0][k] for k in ('x','y')))
        if len(data['layers']['collision'])!=self.height or any(len(row)!=self.width for row in data['layers']['collision']):
            raise ValueError('地图碰撞网格尺寸不匹配')

    def inside(self, pos):
        return 0<=pos[0]<self.width and 0<=pos[1]<self.height

    def grid(self, furniture, items):
        blocked={(x,y) for y,row in enumerate(self.data['layers']['collision']) for x,v in enumerate(row) if v}
        for f in furniture:
            if items[f['item_id']]['blocks_movement']:blocked.update(footprint(f,items))
        return blocked

    def nearest(self, pos, blocked):
        legal=[(x,y) for y in range(self.height) for x in range(self.width) if (x,y) not in blocked]
        if not legal:raise ValueError('地图没有可通行区域')
        anchor=self.spawn if self.inside(self.spawn) and self.spawn not in blocked else legal[0]
        reached={anchor};queue=deque([anchor])
        while queue:
            x,y=queue.popleft()
            for dx,dy in ((1,0),(-1,0),(0,1),(0,-1)):
                q=(x+dx,y+dy)
                if self.inside(q) and q not in blocked and q not in reached:reached.add(q);queue.append(q)
        if tuple(pos) in reached:return tuple(pos)
        return min(reached,key=lambda p:abs(p[0]-pos[0])+abs(p[1]-pos[1]))


def dimensions(f, items):
    w,h=items[f['item_id']]['footprint']
    return (h,w) if f.get('rotation',0)%180 else (w,h)


def footprint(f, items):
    w,h=dimensions(f,items)
    return {(f['grid_x']+dx,f['grid_y']+dy) for dx in range(w) for dy in range(h)}


def interaction_points(f, items):
    cells=footprint(f,items)
    if not items[f['item_id']]['blocks_movement']:return sorted(cells)
    return sorted({(x+dx,y+dy) for x,y in cells for dx,dy in ((1,0),(-1,0),(0,1),(0,-1))}-cells)


def astar(model, start, target, blocked):
    start,target=tuple(start),tuple(target)
    if not model.inside(target) or target in blocked or not model.inside(start) or start in blocked:return []
    queue=[(0,start)];cost={start:0};came={}
    while queue:
        _,p=heapq.heappop(queue)
        if p==target:
            path=[p]
            while p in came:p=came[p];path.append(p)
            return list(reversed(path))
        for dx,dy in ((1,0),(-1,0),(0,1),(0,-1)):
            q=(p[0]+dx,p[1]+dy)
            if not model.inside(q) or q in blocked:continue
            n=cost[p]+1
            if n<cost.get(q,10**9):
                cost[q]=n;came[q]=p
                heapq.heappush(queue,(n+abs(q[0]-target[0])+abs(q[1]-target[1]),q))
    return []


class HomeManager:
    def __init__(self, service):
        self.life=service

    def furniture(self, map_id='home_room'):
        return self.life.db.rows('SELECT * FROM furniture_instances WHERE map_id=?',(map_id,))

    def validate(self, map_id, candidate, ignore=None, pet_position=None):
        if map_id not in ('home_room','home_garden'):raise ValueError('这里不能布置家具')
        model=MapDefinition(self.life.maps[map_id]);items=self.life.items
        if candidate['item_id'] not in items or items[candidate['item_id']]['category'] not in ('furniture','toy'):raise ValueError('这不是家具或玩具')
        if type(candidate['grid_x']) is not int or type(candidate['grid_y']) is not int:raise ValueError('坐标须为整数')
        if candidate.get('rotation',0) not in (0,90,180,270):raise ValueError('旋转须为 0/90/180/270')
        cells=footprint(candidate,items)
        static=model.grid([],items)
        if any(not model.inside(p) or p in static for p in cells):raise ValueError('家具越界或覆盖墙面')
        existing=[f for f in self.furniture(map_id) if f['instance_id']!=ignore]
        for f in existing:
            if cells & footprint(f,items) and (items[candidate['item_id']]['blocks_movement']==items[f['item_id']]['blocks_movement']):
                raise ValueError('家具占地发生重叠')
        all_f=existing+[candidate];blocked=model.grid(all_f,items)
        protected=[model.spawn]+[(p['x'],p['y']) for p in model.data['portals']]
        if any(p in blocked for p in protected):raise ValueError('不得封堵出生点或出入口')
        for p in protected:
            if not astar(model,model.spawn,p,blocked):raise ValueError('放置将阻断出入口通路')
        for f in all_f:
            if not any(astar(model,model.spawn,p,blocked) for p in interaction_points(f,items) if model.inside(p) and p not in blocked):
                raise ValueError('家具互动位置将无法到达')
        if pet_position and tuple(pet_position) not in blocked and not astar(model,model.spawn,tuple(pet_position),blocked):raise ValueError('不能把小狗困在封闭区域')
        return True

    def place(self, iid, map_id, x, y, rotation=0, request_id=None, pet_position=None):
        life=self.life;event='placement:'+(request_id or uid())
        candidate=dict(instance_id=uid(),item_id=iid,map_id=map_id,grid_x=x,grid_y=y,rotation=rotation)
        def put():
            self.validate(map_id,candidate,pet_position=pet_position)
            life._change('item:'+iid,-1,event,'placement',map_id,life.pet_id)
            life.db.execute('INSERT INTO furniture_instances VALUES(?,?,?,?,?,?,?)',
                (candidate['instance_id'],iid,map_id,x,y,rotation,life.timestamp()))
            return candidate
        return life._event(event,put)

    def move(self, instance_id, x, y, rotation=0, pet_position=None):
        f=self.life.db.one('SELECT * FROM furniture_instances WHERE instance_id=?',(instance_id,))
        if not f:raise ValueError('家具不存在')
        f.update(grid_x=x,grid_y=y,rotation=rotation)
        with self.life.db.transaction():
            self.validate(f['map_id'],f,ignore=instance_id,pet_position=pet_position)
            self.life.db.execute('UPDATE furniture_instances SET grid_x=?,grid_y=?,rotation=? WHERE instance_id=?',(x,y,rotation,instance_id))
        return f

    def remove(self, instance_id, request_id=None):
        event='remove:'+(request_id or uid())
        def take():
            f=self.life.db.one('SELECT * FROM furniture_instances WHERE instance_id=?',(instance_id,))
            if not f:raise ValueError('家具已收回或不存在')
            self.life.db.execute('DELETE FROM furniture_instances WHERE instance_id=?',(instance_id,))
            self.life._change('item:'+f['item_id'],1,event,'remove',f['map_id'],self.life.pet_id)
            return dict(item_id=f['item_id'])
        return self.life._event(event,take)
