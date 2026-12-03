"""Live QGraphicsScene home, furniture editor, path following and local Utility AI."""
import math
import random
import time
from pathlib import Path
from PyQt6.QtCore import Qt, QRectF, QPointF, QTimer, pyqtSignal
from PyQt6.QtGui import QColor, QPen, QBrush, QPainter, QPixmap, QMovie, QRegion, QPolygonF, QTransform
from PyQt6.QtWidgets import (QWidget,QVBoxLayout,QHBoxLayout,QLabel,QPushButton,QComboBox,QGraphicsView,
                            QGraphicsScene,QGraphicsItem,QGraphicsPixmapItem,QGraphicsRectItem,QCheckBox)
from .maps import HomeManager, MapDefinition, astar, interaction_points, dimensions


class Ground(QGraphicsItem):
    def __init__(self, definition,decorate=True):
        super().__init__();self.m=definition;self.decorate=decorate;self.setZValue(-1000)

    def boundingRect(self):return QRectF(0,0,self.m['width']*32,self.m['height']*32)

    def paint(self,p,o,w=None):
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        colors={'room':('#eddbc3','#e8d4b7'),'garden':('#bfd2a1','#b8cc99'),'forest':('#a4bd8a','#9cb580'),
                'beach':('#f3ddb0','#ead2a3'),'snow':('#e4edf0','#dbe6ec')}
        a,b=colors[self.m['theme']]
        for y,row in enumerate(self.m['layers']['ground']):
            for x,value in enumerate(row):
                blocked=self.m['layers']['collision'][y][x]
                c='#a4a593' if blocked else '#d4c5ae' if value=='path' else a if (x+y)%2 else b
                p.fillRect(QRectF(x*32,y*32,32,32),QColor(c))
                if self.m['theme']=='room' and not blocked:
                    p.setPen(QPen(QColor('#dbc7a9'),.5));p.drawLine(x*32,y*32,x*32+32,y*32)
        if self.m['theme']=='room':
            p.fillRect(QRectF(32,32,self.m['width']*32-64,50),QColor('#dfc5ab'))
            for x in (7*32,16*32):
                p.setBrush(QColor('#c6dfdd'));p.setPen(QPen(QColor('#fff1d9'),5));p.drawRoundedRect(QRectF(x,37,65,39),4,4)
                p.drawLine(x+32,37,x+32,76)
        for d in self.m['layers']['decoration'] if self.decorate else []:
            x,y=d['x']*32,d['y']*32
            if d['kind']=='tree':
                p.setPen(Qt.PenStyle.NoPen);p.setBrush(QColor('#8a745b'));p.drawRoundedRect(QRectF(x+10,y,11,33),3,3)
                p.setBrush(QColor('#5f8966'));p.drawEllipse(QRectF(x-13,y-25,56,48));p.setBrush(QColor('#729b73'));p.drawEllipse(QRectF(x-6,y-28,40,32))
            else:
                p.setPen(QPen(QColor('#9aa9ad'),2));p.setBrush(QColor('#c4ced0'));p.drawRoundedRect(QRectF(x-3,y,38,29),10,10)
        # Original flowers and a lake/beach edge, drawn without network assets.
        for x,y in ((3,7),(8,14),(16,7),(21,3),(10,3)):
            if self.m['theme'] in ('garden','forest'):
                p.setPen(QPen(QColor('#729764'),2));p.drawLine(x*32,y*32,x*32,y*32-8)
                p.setBrush(QColor('#f1d49c'));p.drawEllipse(QRectF(x*32-4,y*32-14,9,9))
        if self.m['theme']=='beach':
            p.fillRect(QRectF(32,32,45,480),QColor('#91c3cd'))
        if self.m['theme']=='snow':
            p.setBrush(QColor('#f7fafb'));p.setPen(Qt.PenStyle.NoPen)
            for x in (80,400,650):p.drawEllipse(QRectF(x,120,60,18))


class Decoration(QGraphicsItem):
    def __init__(self,data):
        super().__init__();self.kind=data['kind'];self.setPos(data['x']*32,data['y']*32);self.setZValue(data['y']+1)

    def boundingRect(self):return QRectF(-13,-28,60,64)

    def paint(self,p,o,w=None):
        p.setRenderHint(QPainter.RenderHint.Antialiasing);p.setPen(Qt.PenStyle.NoPen)
        if self.kind=='tree':
            p.setBrush(QColor('#8a745b'));p.drawRoundedRect(QRectF(10,0,11,33),3,3)
            p.setBrush(QColor('#5f8966'));p.drawEllipse(QRectF(-13,-25,56,48));p.setBrush(QColor('#729b73'));p.drawEllipse(QRectF(-6,-28,40,32))
        else:
            p.setBrush(QColor('#c4ced0'));p.setPen(QPen(QColor('#9aa9ad'),2));p.drawRoundedRect(QRectF(-3,0,38,29),10,10)


class PetEntity(QGraphicsPixmapItem):
    def __init__(self, app):
        super().__init__();self.app=app;self.movie=None;self.action=None;self.outfits=[];self._character=None
        self.setTransformationMode(Qt.TransformationMode.SmoothTransformation)
        self.set_action('idle')

    def set_action(self, action):
        character=self.app.cfg['character']
        if action==self.action and character==self._character:return
        self.action,self._character=action,character
        if self.movie:
            self.movie.stop();self.movie.deleteLater()
        if action=='idle' and character in ('xiaobai','xiaojimao'):
            path=Path(self.app.life.resources).parent/'pets'/character/'idle'/('emm.gif' if character=='xiaobai' else 'emm_2.gif')
            path=str(path)
        else:path=self.app.assets.resolve_own(action,character)
        self.movie=QMovie(path or '',parent=self.app.focus)
        self.movie.setCacheMode(QMovie.CacheMode.CacheNone)
        self.movie.frameChanged.connect(self.frame)
        self.movie.start();self.movie.jumpToFrame(0);self.frame()

    def frame(self,*_):
        if not self.movie:return
        pm=self.movie.currentPixmap()
        if pm.isNull():return
        pm=pm.scaled(100,100,Qt.AspectRatioMode.KeepAspectRatio,Qt.TransformationMode.SmoothTransformation)
        self.setPixmap(pm);self.setOffset(-pm.width()/2,-pm.height()+18)
        self.update()

    def paint(self,painter,option,widget=None):
        super().paint(painter,option,widget)
        if self.action!='idle' or self._character not in ('xiaobai','xiaojimao'):return
        pm=self.pixmap()
        if pm.isNull():return
        rect=QRegion(pm.mask()).boundingRect()
        x,y=rect.x()+self.offset().x(),rect.y()+self.offset().y()
        w,h=rect.width(),rect.height()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        for outfit in self.outfits:
            slot=outfit['slot']
            painter.setPen(QPen(QColor('#a35f5a'),1))
            if slot=='scarf':
                painter.setBrush(QColor('#d77e78'));painter.drawRoundedRect(QRectF(x+w*.23,y+h*.42,w*.6,4),2,2)
                painter.drawPolygon(QPolygonF([QPointF(x+w*.65,y+h*.45),QPointF(x+w*.73,y+h*.62),QPointF(x+w*.87,y+h*.46)]))
            elif slot=='bow':
                bx=x+w*(.75 if self._character=='xiaobai' else .35);by=y+h*.1
                painter.setBrush(QColor('#d497aa'))
                painter.drawPolygon(QPolygonF([QPointF(bx-8,by-4),QPointF(bx,by),QPointF(bx-7,by+6)]))
                painter.drawPolygon(QPolygonF([QPointF(bx+8,by-4),QPointF(bx,by),QPointF(bx+7,by+6)]))
                painter.drawEllipse(QRectF(bx-2,by-2,4,4))
            elif slot=='hat':
                painter.setBrush(QColor('#a3b8c9'));painter.drawRoundedRect(QRectF(x+w*.32,y,w*.45,7),3,3)
            elif slot=='backpack':
                painter.setBrush(QColor('#bb9d76'));painter.drawRoundedRect(QRectF(x+w*.12,y+h*.49,w*.25,h*.23),3,3)

    def stop(self):
        if self.movie:self.movie.setPaused(True)

    def dispose(self):
        if self.movie:
            self.movie.stop()
            self.movie.frameChanged.disconnect()
            self.movie.deleteLater()


class HomeView(QGraphicsView):
    clicked=pyqtSignal(object)
    hovered=pyqtSignal(object)
    def __init__(self,scene):
        super().__init__(scene)
        self.setRenderHint(QPainter.RenderHint.Antialiasing)
        self.setMouseTracking(True);self.setDragMode(QGraphicsView.DragMode.ScrollHandDrag)
        self.setTransformationAnchor(QGraphicsView.ViewportAnchor.AnchorUnderMouse)
        self.setMinimumSize(500,350)

    def mousePressEvent(self,e):
        if e.button()==Qt.MouseButton.LeftButton:self.clicked.emit(self.mapToScene(e.pos()))
        super().mousePressEvent(e)

    def mouseMoveEvent(self,e):
        self.hovered.emit(self.mapToScene(e.pos()));super().mouseMoveEvent(e)

    def wheelEvent(self,e):
        factor=1.15 if e.angleDelta().y()>0 else 1/1.15
        scale=self.transform().m11()*factor
        if .4<=scale<=2.5:self.scale(factor,factor)


class HomePanel(QWidget):
    updated=pyqtSignal()
    def __init__(self,app):
        super().__init__();self.app=app;self.life=app.life;self.manager=HomeManager(self.life)
        self.scene=QGraphicsScene(self);self.view=HomeView(self.scene)
        self.map_id='home_room';self.position=(12,14);self.path=[];self.target=None;self.arrival=None
        self.editing=False;self.preview=None;self.selected_instance=None;self.rotation=0;self.message='欢迎回家'
        self.autonomy=True;self._idle_until=0;self._last_save=0;self._prior_visible=None;self._layout_signature=None
        root=QVBoxLayout(self);head=QHBoxLayout()
        self.map_choice=QComboBox()
        for mid,m in self.life.maps.items():self.map_choice.addItem(m['name'],mid)
        self.map_choice.currentIndexChanged.connect(lambda:self.load_map(self.map_choice.currentData()))
        head.addWidget(self.map_choice)
        self.edit=QPushButton('布置家园');self.edit.setCheckable(True);self.edit.toggled.connect(self.set_edit)
        head.addWidget(self.edit)
        self.keep_desktop=QCheckBox('同时显示桌宠');self.keep_desktop.toggled.connect(self.sync_desktop);head.addWidget(self.keep_desktop)
        self.back=QPushButton('返回桌面');self.back.clicked.connect(lambda:self.app.open_life('dashboard'));head.addWidget(self.back)
        root.addLayout(head)
        controls=QHBoxLayout();self.furniture_box=QComboBox();controls.addWidget(self.furniture_box,1)
        for text,fn in [('旋转 90°',self.rotate),('移动选中',self.move_selected),('收回选中',self.remove_selected),('保存家园',self.save_position)]:
            b=QPushButton(text);b.clicked.connect(fn);controls.addWidget(b)
        root.addLayout(controls);root.addWidget(self.view,1)
        self.status=QLabel('点击地面移动，点击家具互动；滚轮缩放，拖动空白处平移视野。');self.status.setWordWrap(True);root.addWidget(self.status)
        self.timer=QTimer(self);self.timer.setInterval(80);self.timer.timeout.connect(self.tick)
        self.view.clicked.connect(self.click);self.view.hovered.connect(self.hover)
        self.load_map('home_room')

    def sync_desktop(self):
        if self.isVisible():self.app.set_pet_visible(self.keep_desktop.isChecked())

    def showEvent(self,e):
        super().showEvent(e)
        self._prior_visible=self.app.pet.isVisible();self.sync_desktop();self.timer.start()
        if self.pet.movie:self.pet.movie.setPaused(False)
        self.refresh_inventory();self.view.fitInView(self.scene.sceneRect(),Qt.AspectRatioMode.KeepAspectRatio)

    def hideEvent(self,e):
        self.timer.stop();self.pet.stop();self.save_position()
        if self._prior_visible is not None:self.app.set_pet_visible(self._prior_visible)
        super().hideEvent(e)

    def load_map(self,mid):
        try:
            if not self.life.map_unlocked(mid)['unlocked']:raise ValueError('该地图需要 Lv.'+str(self.life.maps[mid]['unlock_level']))
            if hasattr(self,'pet'):
                self.pet.dispose()
            self.map_id=mid;self.definition=MapDefinition(self.life.maps[mid]);self.scene.clear()
            self.path=[];self.arrival=None;self.preview=None;self.selected_instance=None
            self.scene.setSceneRect(0,0,self.definition.width*32,self.definition.height*32)
            self.scene.addItem(Ground(self.definition.data,decorate=False))
            for d in self.definition.data['layers']['decoration']:self.scene.addItem(Decoration(d))
            self.draw_layout()
            for p in self.definition.data['portals']:
                door=self.scene.addRect(p['x']*32,p['y']*32,32,28,QPen(QColor('#6c8570'),2),QBrush(QColor('#d7dfc5')))
                door.setData(0,('portal',p['target_map']));door.setZValue(2)
                text=self.scene.addSimpleText('↗');text.setPos(p['x']*32+8,p['y']*32);text.setZValue(3)
            for node in self.definition.data['gathering']:
                color='#d5ad64' if node['kind']=='chest' else '#d1a9a0'
                item=self.scene.addEllipse(node['x']*32+4,node['y']*32+4,23,23,QPen(QColor('#796d57')),QBrush(QColor(color)))
                item.setData(0,('gather',node['id']));item.setZValue(node['y']+1)
                text=self.scene.addSimpleText('箱' if node['kind']=='chest' else '采');text.setPos(node['x']*32+7,node['y']*32+2)
            self.pet=PetEntity(self.app);self.scene.addItem(self.pet)
            saved=self.life.db.get('position:'+self.life.pet_id+':'+mid,list(self.definition.spawn))
            self.position=self.definition.nearest(tuple(saved),self.blocked());self.place_pet()
            if not self.isVisible():self.pet.stop()
            self.refresh_inventory()
            if hasattr(self,'status'):self.tell('来到'+self.definition.data['name'])
            self.view.fitInView(self.scene.sceneRect(),Qt.AspectRatioMode.KeepAspectRatio)
        except (ValueError,KeyError) as ex:
            if hasattr(self,'status'):self.tell(str(ex))

    def draw_layout(self):
        for item in list(self.scene.items()):
            if item.data(0) and item.data(0)[0]=='furniture':self.scene.removeItem(item)
        self._furniture_cache=self.manager.furniture(self.map_id)
        self._blocked_cache=self.definition.grid(self._furniture_cache,self.life.items)
        self._layout_signature=repr(self._furniture_cache)
        for f in self._furniture_cache:
            w,h=dimensions(f,self.life.items)
            pm=QPixmap(str(self.life.resources/self.life.items[f['item_id']]['asset_id'])).transformed(QTransform().rotate(f['rotation'])).scaled(w*32,h*32,Qt.AspectRatioMode.IgnoreAspectRatio,Qt.TransformationMode.SmoothTransformation)
            item=self.scene.addPixmap(pm);item.setPos(f['grid_x']*32,f['grid_y']*32)
            item.setData(0,('furniture',f['instance_id']));item.setZValue(f['grid_y']+h if self.life.items[f['item_id']]['blocks_movement'] else -10)

    def blocked(self):return self._blocked_cache

    def place_pet(self):
        x,y=self.position;self.pet.setPos((x+.5)*32,(y+.5)*32);self.pet.setZValue(y+1.1)
        self.pet.outfits=self.life.profile()['equipped_outfits']

    def tell(self,message):self.message=message;self.status.setText(message)

    def refresh_inventory(self):
        old=self.furniture_box.currentData();self.furniture_box.clear()
        self.furniture_box.addItem('选择背包家具后点击地面放置',None)
        for item in self.life.inventory():
            if item['category'] in ('furniture','toy'):self.furniture_box.addItem(f"{item['name']} ×{item['quantity']}",item['item_id'])
        index=self.furniture_box.findData(old)
        if index>=0:self.furniture_box.setCurrentIndex(index)

    def set_edit(self,on):
        self.editing=on;self.path=[];self.arrival=None
        self.position=self.definition.nearest(tuple(round(v) for v in self.position),self.blocked());self.place_pet()
        self.tell('布置模式：选家具后点击空位放置；点击已有家具再移动、旋转或收回。' if on else '点击地面移动，点击家具互动。')
        if not on and self.preview:self.scene.removeItem(self.preview);self.preview=None

    def rotate(self):
        self.rotation=(self.rotation+90)%360;self.tell(f'下一次放置/移动旋转 {self.rotation}°')

    def move_selected(self):
        if not self.selected_instance:return self.tell('请先在布置模式点击已有家具')
        self.furniture_box.setCurrentIndex(0);self.tell('点击目标地块以移动选中家具')

    def remove_selected(self):
        if not self.selected_instance:return self.tell('请先选择家具')
        try:
            self.manager.remove(self.selected_instance);self.selected_instance=None
            self.draw_layout();self.refresh_inventory();self.updated.emit();self.tell('已收回背包')
        except ValueError as ex:self.tell(str(ex))

    def hover(self,point):
        if not self.editing:return
        iid=self.furniture_box.currentData()
        if not iid:return
        x,y=int(point.x()//32),int(point.y()//32)
        f=dict(item_id=iid,grid_x=x,grid_y=y,rotation=self.rotation)
        try:self.manager.validate(self.map_id,f,pet_position=self.position);valid=True
        except ValueError:valid=False
        if self.preview:self.scene.removeItem(self.preview)
        w,h=dimensions(f,self.life.items)
        self.preview=self.scene.addRect(x*32,y*32,w*32,h*32,QPen(QColor('#548c70' if valid else '#bf6a6a'),2),QBrush(QColor(90,170,110,75) if valid else QColor(200,80,80,75)))
        self.preview.setZValue(1000)

    def click(self,point):
        x,y=int(point.x()//32),int(point.y()//32)
        if not self.definition.inside((x,y)):return
        hit=next((i.data(0) for i in self.scene.items(point) if i.data(0)),None)
        try:
            if self.editing:
                if hit and hit[0]=='furniture':
                    self.selected_instance=hit[1];return self.tell('已选择家具；可移动、旋转或收回')
                if self.furniture_box.currentData():
                    self.manager.place(self.furniture_box.currentData(),self.map_id,x,y,self.rotation,pet_position=self.position)
                elif self.selected_instance:self.manager.move(self.selected_instance,x,y,self.rotation,pet_position=self.position);self.selected_instance=None
                self.draw_layout();self.refresh_inventory();self.updated.emit();self.position=self.definition.nearest(self.position,self.blocked());self.place_pet();self.tell('布局已保存')
            elif hit and hit[0]=='furniture':self.interact_furniture(hit[1])
            elif hit and hit[0]=='portal':self.walk((x,y),lambda:self.change_map(hit[1]))
            elif hit and hit[0]=='gather':self.walk((x,y),lambda:self.gather(hit[1]))
            else:self.walk((x,y))
        except ValueError as ex:self.tell(str(ex))

    def change_map(self,mid):
        if mid=='world':self.save_position();self.app.open_life('world');return
        self.save_position();self.load_map(mid)
        self.map_choice.blockSignals(True);self.map_choice.setCurrentIndex(self.map_choice.findData(mid));self.map_choice.blockSignals(False)

    def walk(self,target,arrival=None):
        start=self.definition.nearest(tuple(round(v) for v in self.position),self.blocked())
        path=astar(self.definition,start,tuple(target),self.blocked())
        if not path:raise ValueError('这里无法到达，请换个位置')
        self.position=start;self.path=path[1:];self.target=tuple(target);self.arrival=arrival
        self._idle_until=time.monotonic()+8
        self.pet.set_action('walk' if self.path else 'idle')
        if not self.path and self.arrival:fn=self.arrival;self.arrival=None;fn()
        return dict(target=target,path_length=len(path))

    def interact_furniture(self,iid):
        f=self.life.db.one('SELECT * FROM furniture_instances WHERE instance_id=?',(iid,))
        if not f or f['map_id']!=self.map_id:raise ValueError('家具不在当前场景')
        paths=[astar(self.definition,tuple(round(v) for v in self.position),p,self.blocked()) for p in interaction_points(f,self.life.items)]
        paths=[p for p in paths if p]
        if not paths:raise ValueError('家具被阻挡，无法到达')
        destination=min(paths,key=len)[-1]
        return self.walk(destination,lambda:self.perform_interaction(iid))

    def perform_interaction(self,iid):
        try:
            r=self.life.interact(iid)
            self.pet.set_action(r['action']);self._idle_until=time.monotonic()+8
            self.tell(r.get('message',{'sleep':'在床边睡觉，慢慢恢复体力','eat':'吃到库存中的食品啦','play':'和玩具一起玩耍','relax':'安静休息','work':'陪你一起认真做事'}.get(r['action'],'在家里歇一歇')))
            self.app.focus.model.refresh_growth();self.app.focus.changed.emit();self.updated.emit()
        except ValueError as ex:self.tell(str(ex))

    def gather(self,node_id):
        try:
            r=self.life.collect(self.map_id,node_id,tuple(round(v) for v in self.position));self.pet.set_action('happy')
            self.tell('采集成功：'+self.life.items[r['item_id']]['name']);self._idle_until=time.monotonic()+3;self.updated.emit()
        except ValueError as ex:self.tell(str(ex))

    def tick(self):
        if not self.isVisible():return
        if self.path:
            step=self.path[0]
            if step in self.blocked():
                try:self.walk(self.target,self.arrival)
                except ValueError:self.path=[];self.arrival=None;self.tell('路径发生变化，请重新选择目标')
                return
            x,y=self.position;dx,dy=step[0]-x,step[1]-y;distance=math.hypot(dx,dy)
            if distance<=.22:self.position=step;self.path.pop(0)
            else:self.position=(x+dx/distance*.22,y+dy/distance*.22)
            self.place_pet()
            if not self.path:
                self.pet.set_action('idle')
                if self.arrival:fn=self.arrival;self.arrival=None;fn()
        elif not self.editing and self.autonomy and time.monotonic()>self._idle_until:
            self.decide()
        if time.monotonic()-self._last_save>20:self.save_position();self._last_save=time.monotonic()

    def decide(self):
        self._idle_until=time.monotonic()+random.uniform(7,12)
        profile=self.life.profile();furniture=self.manager.furniture(self.map_id)
        wanted='work' if self.app.focus.model.focusing else 'sleep' if profile['energy']<45 else 'eat' if profile['satiety']<45 else 'play' if profile['mood']<55 else None
        candidates=[f for f in furniture if self.life.items[f['item_id']]['interaction_type']==wanted]
        if wanted and candidates:
            try:self.interact_furniture(random.choice(candidates)['instance_id']);return
            except ValueError:pass
        if self.app.focus.model.focusing:self.pet.set_action('work');return
        # Local personality preference changes pacing, never resource rules.
        playful=self.app.cfg.get('character')=='xiaobai'
        if furniture and random.random()<(.6 if playful else .35):
            try:self.interact_furniture(random.choice(furniture)['instance_id']);return
            except ValueError:pass
        legal=[(x,y) for y in range(2,self.definition.height-2) for x in range(2,self.definition.width-2) if (x,y) not in self.blocked()]
        try:self.walk(random.choice(legal))
        except ValueError:self.pet.set_action('idle')

    def save_position(self):
        self.life.save_home_position(self.map_id,[round(v) for v in self.position])
