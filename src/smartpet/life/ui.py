"""Unified local Pet Life Center. Widgets call business services, never SQL writes."""
import json
from PyQt6.QtCore import Qt, QTimer, QPointF
from PyQt6.QtGui import QColor, QPen, QBrush, QPixmap, QPainter, QImage
from PyQt6.QtWidgets import (QDialog,QWidget,QVBoxLayout,QHBoxLayout,QLabel,QPushButton,QListWidget,
    QStackedWidget,QScrollArea,QLineEdit,QComboBox,QTableWidget,QTableWidgetItem,QFormLayout,QSpinBox,
    QPlainTextEdit,QDialogButtonBox,QMessageBox,QGraphicsScene,QHeaderView)
from ..panels import apply_theme
from ..focus_panel import FocusPanel, label
from .service import uid
from .home import HomePanel, HomeView, Ground


def table(headers):
    w=QTableWidget(0,len(headers));w.setHorizontalHeaderLabels(headers)
    w.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
    w.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
    w.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
    w.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
    w.verticalHeader().hide();return w


def populate(widget, rows):
    selected=widget.currentRow();widget.setRowCount(len(rows))
    for row,values in enumerate(rows):
        for col,value in enumerate(values):
            item=QTableWidgetItem(str(value));item.setData(Qt.ItemDataRole.UserRole,row);widget.setItem(row,col,item)
    if selected>=0 and selected<len(rows):widget.selectRow(selected)


class TaskEditor(QDialog):
    def __init__(self,life,task=None):
        super().__init__();self.setWindowTitle('编辑任务' if task else '创建任务');self.resize(520,620)
        self.life,self.task=life,task or {};root=QVBoxLayout(self);form=QFormLayout()
        self.title=QLineEdit(self.task.get('title',''));form.addRow('标题',self.title)
        self.description=QPlainTextEdit(self.task.get('description',''));self.description.setMaximumHeight(90);form.addRow('描述',self.description)
        self.category=QComboBox()
        for s in life.db.get('scenes',[]):self.category.addItem(s['name'],s['scene_id'])
        self.category.setCurrentIndex(max(0,self.category.findData(self.task.get('category_id','0'))));form.addRow('场景',self.category)
        self.tags=QLineEdit(','.join(json.loads(self.task.get('tags','[]'))));form.addRow('标签',self.tags)
        self.priority=QSpinBox();self.priority.setRange(0,3);self.priority.setValue(self.task.get('priority',1));form.addRow('优先级 0–3',self.priority)
        self.status=QComboBox()
        for state in ('TODO','IN_PROGRESS','PAUSED','COMPLETED','CANCELLED','ARCHIVED'):self.status.addItem(state,state)
        self.status.setCurrentIndex(max(0,self.status.findData(self.task.get('status','TODO'))));form.addRow('任务状态',self.status)
        self.minutes=QSpinBox();self.minutes.setRange(1,100000);self.minutes.setValue(self.task.get('estimated_minutes',25));form.addRow('预计分钟',self.minutes)
        self.due=QLineEdit(self.task.get('due_at') or '');self.due.setPlaceholderText('可空：2026-12-03T18:00:00');form.addRow('截止日期时间',self.due)
        self.parent_task=QComboBox();self.parent_task.addItem('无父任务',None)
        for t in life.list_tasks():
            if t['task_id']!=self.task.get('task_id'):self.parent_task.addItem(t['title'],t['task_id'])
        self.parent_task.setCurrentIndex(max(0,self.parent_task.findData(self.task.get('parent_task_id'))));form.addRow('父任务',self.parent_task)
        self.notes=QPlainTextEdit(self.task.get('notes',''));self.notes.setMaximumHeight(90);form.addRow('备注',self.notes)
        root.addLayout(form);self.error=label('');root.addWidget(self.error)
        buttons=QDialogButtonBox(QDialogButtonBox.StandardButton.Save|QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self.save);buttons.rejected.connect(self.reject);root.addWidget(buttons);apply_theme(self,life.cfg)

    def save(self):
        args=dict(title=self.title.text(),description=self.description.toPlainText(),category_id=self.category.currentData(),
            tags=[s.strip() for s in self.tags.text().replace('，',',').split(',') if s.strip()],priority=self.priority.value(),
            due_at=self.due.text().strip() or None,estimated_minutes=self.minutes.value(),parent_task_id=self.parent_task.currentData(),notes=self.notes.toPlainText())
        try:
            if self.status.currentData()=='CANCELLED' and self.task and self.task['status']=='IN_PROGRESS':
                if QMessageBox.question(self,'取消任务','取消这个正在进行中的任务？专注历史仍会保留。')!=QMessageBox.StandardButton.Yes:return
            if self.task:self.life.update_task(self.task['task_id'],status=self.status.currentData(),**args)
            else:
                task=self.life.create_task(**args)
                if self.status.currentData()!='TODO':self.life.update_task(task['task_id'],status=self.status.currentData())
            self.accept()
        except (ValueError,RuntimeError) as ex:self.error.setText(str(ex))


class WorldPanel(QWidget):
    def __init__(self,center):
        super().__init__();self.center=center;self.life=center.life;self.selected='home_garden'
        root=QHBoxLayout(self);self.scene=QGraphicsScene(0,0,660,480,self);self.view=HomeView(self.scene);root.addWidget(self.view,3)
        info=QVBoxLayout();self.title=label('选择地图','title');info.addWidget(self.title)
        self.preview=QLabel();self.preview.setMinimumSize(220,160);self.preview.setScaledContents(True);info.addWidget(self.preview)
        self.details=label('');info.addWidget(self.details)
        roam=QPushButton('进入场景自由漫游');roam.clicked.connect(lambda:center.enter_home(self.selected));info.addWidget(roam)
        dispatch=QPushButton('专注派遣');dispatch.clicked.connect(self.dispatch);info.addWidget(dispatch)
        self.expeditions=QComboBox();info.addWidget(self.expeditions)
        claim=QPushButton('打开探索宝箱');claim.clicked.connect(self.claim);info.addWidget(claim)
        self.chest_feedback=label('');info.addWidget(self.chest_feedback);info.addStretch()
        root.addLayout(info,2);self.view.clicked.connect(self.click);self.refresh()

    def refresh(self):
        self.scene.clear();self.scene.setBackgroundBrush(QColor('#edf0df'))
        roads=[((130,350),(270,300)),((270,300),(240,120)),((270,300),(530,330)),((240,120),(520,90))]
        for a,b in roads:
            self.scene.addLine(*a,*b,QPen(QColor('#c8bea3'),14,Qt.PenStyle.SolidLine,Qt.PenCapStyle.RoundCap))
            self.scene.addLine(*a,*b,QPen(QColor('#ede3cb'),8,Qt.PenStyle.DashLine))
        locations=[('home_room',130,350,'#d5b4a0'),('home_garden',270,300,'#a9c5a0'),('forest',240,120,'#6f9a78'),('beach',530,330,'#8db9c9'),('snow_mountain',520,90,'#b1c5d2')]
        for mid,x,y,color in locations:
            unlocked=self.life.map_unlocked(mid)['unlocked']
            item=self.scene.addEllipse(x-39,y-30,78,60,QPen(QColor('#667d74'),2),QBrush(QColor(color if unlocked else '#c6c8c1')))
            item.setData(0,mid)
            name=self.life.maps[mid]['name'];text=self.scene.addSimpleText(name+('' if unlocked else ' · 锁定'))
            text.setPos(x-text.boundingRect().width()/2,y+37)
            text.setBrush(QBrush(QColor('#304d43')));text.setData(0,mid)
            symbol=self.scene.addSimpleText({'home_room':'家','home_garden':'园','forest':'林','beach':'海','snow_mountain':'雪'}[mid]);symbol.setScale(2);symbol.setPos(x-11,y-23);symbol.setData(0,mid)
        old=self.expeditions.currentData();self.expeditions.clear()
        for e in self.life.exploration_status():self.expeditions.addItem(f"{self.life.maps[e['map_id']]['name']} · {e['status']} · {int(e['progress_seconds']//60)}/{e['required_seconds']//60}分",e['exploration_id'])
        i=self.expeditions.findData(old)
        if i>=0:self.expeditions.setCurrentIndex(i)
        self.select(self.selected);self.view.fitInView(self.scene.sceneRect(),Qt.AspectRatioMode.KeepAspectRatio)

    def click(self,p):
        mid=next((i.data(0) for i in self.scene.items(p) if i.data(0)),None)
        if mid:self.select(mid)

    def select(self,mid):
        self.selected=mid;m=self.life.maps[mid];state=self.life.map_unlocked(mid)
        self.title.setText(m['name'])
        self.details.setText(f"解锁：Lv.{m['unlock_level']} · 当前 Lv.{state['level']}\n派遣：完成一轮关联专注\n可能带回："+'、'.join(self.life.items[i]['name'] for i in m['drops'])+'\n派遣从列表等概率抽取一项，结果在完成时固定。自由采集每点冷却 10 分钟。')
        image=QImage(384,288,QImage.Format.Format_ARGB32);image.fill(QColor('#f3f4ed'))
        scene=QGraphicsScene();scene.addItem(Ground(m));scene.setSceneRect(0,0,768,576)
        p=QPainter(image);scene.render(p);p.end();self.preview.setPixmap(QPixmap.fromImage(image))

    def dispatch(self):
        def run():
            m=self.center.app.focus.model
            if m.data['phase']=='focus':
                self.life.start_exploration(self.selected,m.data['session_id']);self.center.feedback('已关联当前专注，暂停时探索也会暂停')
            else:
                self.center.navigate('focus');p=self.center.focus
                p.destination.setCurrentIndex(p.destination.findData(self.selected));self.center.feedback('已选择探索目的地，开始专注即可出发')
        self.center.action(run)

    def claim(self):
        eid=self.expeditions.currentData()
        if not eid:return
        def run():
            result=self.life.claim_exploration(eid)
            self.chest_feedback.setText('宝箱已打开\n'+self.life.items[result['item_id']]['name']+f"\n+{result['coin']} 爪爪币 · +{result['xp']} XP")
            self.chest_feedback.setStyleSheet('background:#efe0b7;color:#604e31;border-radius:12px;padding:18px;font-size:15px;')
        self.center.action(run)


class LifeCenter(QDialog):
    names=[('dashboard','生活首页'),('focus','专注中心'),('tasks','待办任务'),('growth','宠物成长'),('shop','小狗商店'),
           ('inventory','背包与装扮'),('home','我的家园'),('world','世界地图'),('collection','收藏与成就'),('statistics','记录与统计')]
    def __init__(self,app):
        super().__init__();self.app=app;self.life=app.life;self.setObjectName('root')
        self.setWindowTitle('LineDogPet · 小狗生活中心');self.resize(1180,820);self.setMinimumSize(980,680)
        root=QVBoxLayout(self);top=QHBoxLayout();top.addWidget(label('小狗生活中心','title'),1)
        self.summary=label('');top.addWidget(self.summary);root.addLayout(top)
        body=QHBoxLayout();self.nav=QListWidget();self.nav.setFixedWidth(155)
        for _,title in self.names:self.nav.addItem(title)
        body.addWidget(self.nav);self.stack=QStackedWidget();body.addWidget(self.stack,1);root.addLayout(body,1)
        self.notice=label('认真生活，慢慢长大。','muted');root.addWidget(self.notice)
        self.pages={}
        self.build_dashboard();self.build_focus();self.build_tasks();self.build_growth();self.build_shop();self.build_inventory()
        self.home=HomePanel(app);self.home.updated.connect(self.refresh);self.add_page('home',self.home,scroll=False)
        self.world=WorldPanel(self);self.add_page('world',self.world,scroll=False)
        self.build_collection();self.build_statistics()
        self.nav.currentRowChanged.connect(self.stack.setCurrentIndex);self.stack.currentChanged.connect(self.refresh)
        self.timer=QTimer(self);self.timer.setInterval(1000);self.timer.timeout.connect(self.pulse)
        self.app.focus.changed.connect(self.pulse)
        self.nav.setCurrentRow(0);apply_theme(self,app.cfg);self.refresh()

    def add_page(self,key,widget,scroll=True):
        self.pages[key]=widget
        if scroll:
            area=QScrollArea();area.setWidgetResizable(True);area.setWidget(widget);self.stack.addWidget(area)
        else:self.stack.addWidget(widget)

    def page(self,key,title):
        w=QWidget();layout=QVBoxLayout(w);layout.setContentsMargins(20,16,20,16);layout.setSpacing(14)
        layout.addWidget(label(title,'title'));self.add_page(key,w);return layout

    def feedback(self,text):self.notice.setText(str(text))

    def action(self,fn):
        try:
            result=fn();self.app.focus.model.refresh_growth();self.refresh();return result
        except (ValueError,RuntimeError,KeyError) as ex:self.feedback(str(ex))

    def buttons(self,layout,entries):
        row=QHBoxLayout()
        for title,fn in entries:
            b=QPushButton(title);b.clicked.connect(fn);row.addWidget(b)
        layout.addLayout(row)

    def navigate(self,key):
        self.nav.setCurrentRow(next(i for i,(k,_) in enumerate(self.names) if k==key))

    def enter_home(self,mid='home_room'):
        def run():
            if not self.life.map_unlocked(mid)['unlocked']:raise ValueError('地图尚未解锁')
            self.navigate('home');self.home.change_map(mid)
        return self.action(run)

    def build_dashboard(self):
        box=self.page('dashboard','和小狗一起，把生活过好')
        box.addWidget(label('专注一会儿，带回一点收获；回到自己的小屋，慢慢布置喜欢的生活。','subtitle'))
        self.dashboard=label('');self.dashboard.setStyleSheet('font-size:18px;line-height:160%;padding:24px;');box.addWidget(self.dashboard)
        self.buttons(box,[('开始今日专注',lambda:self.navigate('focus')),('创建待办',lambda:self.edit_task()),('回家看看',lambda:self.enter_home()),('打开世界地图',lambda:self.navigate('world'))]);box.addStretch()

    def build_focus(self):
        self.focus=FocusPanel(self.app.focus);self.focus.setWindowFlags(Qt.WindowType.Widget)
        self.app.focus.window=self.focus;self.add_page('focus',self.focus)

    def build_tasks(self):
        box=self.page('tasks','今天想完成什么？');filters=QHBoxLayout()
        self.task_query=QLineEdit();self.task_query.setPlaceholderText('搜索标题或描述');filters.addWidget(self.task_query)
        self.task_scope=QComboBox()
        for title,key in [('全部','all'),('今日待办','today'),('即将到期','upcoming'),('已逾期','overdue')]:self.task_scope.addItem(title,key)
        filters.addWidget(self.task_scope);self.task_status=QComboBox();self.task_status.addItem('全部状态','')
        for s in ('TODO','IN_PROGRESS','PAUSED','COMPLETED','CANCELLED','ARCHIVED'):self.task_status.addItem(s,s)
        filters.addWidget(self.task_status);box.addLayout(filters)
        self.task_sort=QComboBox()
        for name,value in [('按优先级','priority'),('按截止时间','due'),('按创建日期','created')]:self.task_sort.addItem(name,value)
        filters.addWidget(self.task_sort)
        self.tasks=table(['任务','状态','优先级','已专注 / 预计','截止日期']);box.addWidget(self.tasks,1)
        self.task_details=label('选中任务后编辑描述、标签、父任务和备注。');box.addWidget(self.task_details)
        self.tasks.itemSelectionChanged.connect(self.task_selected)
        self.buttons(box,[('新建',lambda:self.edit_task()),('编辑',lambda:self.edit_task(self.selected_task())),('开始专注',self.focus_task),
            ('完成',lambda:self.task_status_change('COMPLETED')),('重新打开',lambda:self.task_status_change('TODO')),('归档',lambda:self.task_status_change('ARCHIVED')),('删除',self.delete_task)])
        for w in (self.task_query,self.task_scope,self.task_status,self.task_sort):
            (w.textChanged if isinstance(w,QLineEdit) else w.currentIndexChanged).connect(self.refresh_tasks)
        self._task_rows=[]

    def selected_task(self):
        index=self.tasks.currentRow()
        return self._task_rows[index] if 0<=index<len(self._task_rows) else None

    def task_selected(self):
        t=self.selected_task()
        if t:self.task_details.setText(t['description']+'\n标签：'+t['tags']+'\n备注：'+t['notes'])

    def edit_task(self,task=None):
        dialog=TaskEditor(self.life,task)
        if dialog.exec()==QDialog.DialogCode.Accepted:self.refresh();self.feedback('任务已保存')

    def task_status_change(self,status):
        t=self.selected_task()
        if t:self.action(lambda:self.life.update_task(t['task_id'],status=status))

    def delete_task(self):
        t=self.selected_task()
        if t and QMessageBox.question(self,'删除任务','删除任务？真实专注历史会保留。')==QMessageBox.StandardButton.Yes:self.action(lambda:self.life.delete_task(t['task_id']))

    def focus_task(self):
        t=self.selected_task()
        if t:
            self.navigate('focus');self.focus.task.setCurrentIndex(self.focus.task.findData(t['task_id']))
            self.focus.minutes.setValue(min(180,t['estimated_minutes']))

    def refresh_tasks(self,*_):
        if not hasattr(self,'tasks'):return
        self._task_rows=self.life.list_tasks(self.task_query.text(),self.task_status.currentData(),self.task_scope.currentData(),self.task_sort.currentData())
        populate(self.tasks,[(t['title'],t['status'],t['priority'],f"{t['actual_focus_seconds']//60}/{t['estimated_minutes']} 分",t['due_at'] or '无') for t in self._task_rows])

    def build_growth(self):
        box=self.page('growth','每一只小狗，都有自己的成长')
        self.pet_choice=QComboBox()
        for c,n in [('xiaobai','小白'),('xiaojimao','小鸡毛')]:self.pet_choice.addItem(n,c)
        self.pet_choice.currentIndexChanged.connect(self.switch_pet);box.addWidget(self.pet_choice)
        self.growth_text=label('');self.growth_text.setStyleSheet('font-size:18px;padding:24px;');box.addWidget(self.growth_text)
        self.buttons(box,[('免费喂食',lambda:self.action(self.app.feed)),('一起玩耍',lambda:self.action(self.app.play)),('回家休息',lambda:self.enter_home())]);box.addStretch()

    def switch_pet(self):
        def run():
            if self.app.focus.model.running:self.app.focus.toggle_pause()
            self.app.cfg['character']=self.pet_choice.currentData();self.life.bind_pet();self.app.pet.replay()
            self.home.load_map(self.home.map_id) if hasattr(self,'home') else None
        self.action(run)

    def build_shop(self):
        box=self.page('shop','给小狗添一点喜欢的东西');self.shop_category=QComboBox();self.shop_category.addItem('全部商品','')
        for c,n in [('food','食品'),('toy','玩具'),('outfit','装扮'),('furniture','家具'),('supply','探索补给')]:self.shop_category.addItem(n,c)
        box.addWidget(self.shop_category);self.shop=table(['商品','分类','价格 / 爪爪币','解锁等级']);box.addWidget(self.shop,1)
        self.shop_details=label('选择商品查看说明');box.addWidget(self.shop_details)
        self.shop.itemSelectionChanged.connect(self.describe_shop);self.shop_category.currentIndexChanged.connect(self.refresh_shop)
        self.buy_button=QPushButton('购买选中商品');self.buy_button.clicked.connect(self.buy);box.addWidget(self.buy_button);self._shop_rows=[];self._purchase_request=None

    def refresh_shop(self,*_):
        category=self.shop_category.currentData();self._shop_rows=[i for i in self.life.items.values() if i['price'] and (not category or category==i['category'])]
        populate(self.shop,[(i['name'],i['category'],i['price'],f"Lv.{i['unlock_level']}") for i in self._shop_rows])

    def describe_shop(self):
        r=self.shop.currentRow()
        if 0<=r<len(self._shop_rows):self.shop_details.setText(self._shop_rows[r]['description'])

    def buy(self):
        row=self.shop.currentRow()
        if not 0<=row<len(self._shop_rows):return
        item=self._shop_rows[row]
        if QMessageBox.question(self,'购买确认',f"花费 {item['price']} 爪爪币购买「{item['name']}」一份？")==QMessageBox.StandardButton.Yes:
            self.buy_button.setEnabled(False);request=uid()
            self.action(lambda:self.life.purchase(item['item_id'],request));self.feedback('购买完成，物品已放入背包' if self.life.db.one('SELECT event_id FROM events WHERE event_id=?',('purchase:'+request,)) else self.notice.text())
            QTimer.singleShot(500,lambda:self.buy_button.setEnabled(True))

    def build_inventory(self):
        box=self.page('inventory','背包里的小小收获');self.inventory_category=QComboBox();self.inventory_category.addItem('全部物品','')
        for c in ('food','toy','furniture','outfit','material','collectible','supply'):self.inventory_category.addItem(c,c)
        self.inventory_category.currentIndexChanged.connect(self.refresh_inventory);box.addWidget(self.inventory_category)
        self.inventory=table(['物品','分类','可用数量']);box.addWidget(self.inventory,1)
        self.inventory_details=label('选择食品使用、装扮装备或家具放置。');box.addWidget(self.inventory_details)
        self.buttons(box,[('使用 / 装备',self.use_selected),('卸下装扮',self.unequip_selected),('放入家园',self.place_selected)]);self._inventory_rows=[]

    def refresh_inventory(self,*_):
        category=self.inventory_category.currentData();self._inventory_rows=[i for i in self.life.inventory() if not category or i['category']==category]
        populate(self.inventory,[(i['name'],i['category'],i['quantity']) for i in self._inventory_rows])

    def selected_inventory(self):
        row=self.inventory.currentRow();return self._inventory_rows[row] if 0<=row<len(self._inventory_rows) else None

    def use_selected(self):
        item=self.selected_inventory()
        if not item:return
        def use():
            if item['category']=='outfit':self.life.equip(item['item_id'])
            else:self.life.use_item(item['item_id'],uid());self.app.pet.feed() if item['category']=='food' else None
            self.feedback('已使用 / 装备：'+item['name'])
        self.action(use)

    def unequip_selected(self):
        item=self.selected_inventory()
        if item:self.action(lambda:self.life.equip(item['item_id'],remove=True))

    def place_selected(self):
        item=self.selected_inventory()
        if item and item['category'] in ('furniture','toy'):
            self.enter_home();self.home.edit.setChecked(True);self.home.refresh_inventory();self.home.furniture_box.setCurrentIndex(self.home.furniture_box.findData(item['item_id']))

    def build_collection(self):
        box=self.page('collection','把每一段冒险，收进生活里')
        self.collection=table(['物品','分类','发现日期','现有数量']);box.addWidget(self.collection,1)
        self.missions=QListWidget();box.addWidget(self.missions,1)
        self.buttons(box,[('领取选中目标奖励',self.claim_mission),('查看原收藏册',self.app.open_diary)]);self._mission_rows=[]

    def claim_mission(self):
        row=self.missions.currentRow()
        if 0<=row<len(self._mission_rows):self.action(lambda:self.life.claim_mission(self._mission_rows[row]['event_id']))

    def build_statistics(self):
        box=self.page('statistics','认真生活留下的记录');filters=QHBoxLayout()
        self.date_from=QLineEdit();self.date_from.setPlaceholderText('开始日期 YYYY-MM-DD');filters.addWidget(self.date_from)
        self.date_to=QLineEdit();self.date_to.setPlaceholderText('结束日期 YYYY-MM-DD');filters.addWidget(self.date_to)
        query=QPushButton('筛选');query.clicked.connect(self.refresh_statistics);filters.addWidget(query);box.addLayout(filters)
        categories=QHBoxLayout();self.stat_scene=QComboBox();self.stat_scene.addItem('全部场景','')
        for s in self.life.db.get('scenes',[]):self.stat_scene.addItem(s['name'],s['scene_id'])
        categories.addWidget(self.stat_scene);self.stat_task=QComboBox();self.stat_task.addItem('全部任务','');categories.addWidget(self.stat_task)
        self.stat_status=QComboBox();self.stat_status.addItem('全部状态','')
        for status in ('IN_PROGRESS','PAUSED','COMPLETED','CANCELLED'):self.stat_status.addItem(status,status)
        categories.addWidget(self.stat_status);box.addLayout(categories)
        self.statistics_text=label('');box.addWidget(self.statistics_text)
        self.records=table(['时间','模式','状态','分钟','任务']);box.addWidget(self.records,1)
        self.ledger=table(['时间','来源','资源','变化','余额']);box.addWidget(self.ledger,1)

    def refresh_statistics(self):
        old=self.stat_task.currentData();self.stat_task.clear();self.stat_task.addItem('全部任务','')
        for t in self.life.list_tasks():self.stat_task.addItem(t['title'],t['task_id'])
        index=self.stat_task.findData(old)
        if index>=0:self.stat_task.setCurrentIndex(index)
        s=self.life.statistics(self.date_from.text().strip(),self.date_to.text().strip(),self.stat_scene.currentData(),self.stat_task.currentData(),self.stat_status.currentData())
        self.statistics_text.setText(f"今日 {int(s['today']//60)} 分钟 · 本周 {int(s['week']//60)} 分钟 · 本月 {int(s['month']//60)} 分钟\n累计 {int(s['total']//60)} 分钟 · {s['sessions']} 次 · 完成任务 {s['tasks']} 个")
        populate(self.records,[(r['started_at'][:16],r['mode'],r['status'],round(r['effective_seconds']/60,1),r['task_id'] or '无') for r in s['records'][:300]])
        rows=self.life.db.rows('SELECT * FROM resource_ledger ORDER BY created_at DESC,rowid DESC LIMIT 100')
        populate(self.ledger,[(r['created_at'][5:16],r['source'],r['resource_type'],r['amount'],r['balance_after']) for r in rows])

    def pulse(self):
        if not self.isVisible():return
        p=self.life.profile();self.summary.setText(f"{p['nickname']} · Lv.{p['level']}   爪爪币 {self.life.balance()}")
        if self.stack.currentIndex()==1:self.focus.refresh()
        if self.stack.currentIndex()==0:self.refresh_dashboard()
        # Due reminders are local and at most once per task per process.
        if not hasattr(self,'_reminded'):self._reminded=set()
        for t in self.life.list_tasks(scope='overdue'):
            if t['task_id'] not in self._reminded:self._reminded.add(t['task_id']);self.feedback('待办提醒：'+t['title']+' 已到截止时间')

    def refresh_dashboard(self):
        p=self.life.profile();s=self.life.statistics();d=self.app.focus.model.data
        active=next((e for e in self.life.exploration_status() if e['status'] in ('EXPLORING','PAUSED','COMPLETED')),None)
        self.dashboard.setText(f"{p['nickname']} · Lv.{p['level']}\n\n经验 {p['total_xp']%100}/100 · 亲密度 {p['affection']}/100\n心情 {p['mood']:.0f} · 体力 {p['energy']:.0f} · 饱食度 {p['satiety']:.0f}\n\n爪爪币 {self.life.balance()} · 今日专注 {int(s['today']//60)} 分钟\n今日待办 {len(self.life.list_tasks(scope='today'))} 项 · 计时状态 {d['phase']}\n探索："+(self.life.maps[active['map_id']]['name']+' · '+active['status'] if active else '在家陪着你'))

    def refresh(self,*_):
        if not hasattr(self,'home'):return
        self.app.focus.model.refresh_growth();self.refresh_dashboard();self.refresh_tasks();self.refresh_shop();self.refresh_inventory()
        p=self.life.profile();self.growth_text.setText(f"{p['nickname']} · Lv.{p['level']}\n\n总经验 {p['total_xp']} · 亲密度 {p['affection']}\n心情 {p['mood']:.0f} · 体力 {p['energy']:.0f} · 饱食度 {p['satiety']:.0f}\n\nLv.5 森林与围巾 · Lv.10 海边与花园长椅\nLv.15 雪山 · Lv.20 高级庭院装饰\n原有角色、动作、小游戏和免费互动始终保留。")
        self.pet_choice.blockSignals(True);self.pet_choice.setCurrentIndex(max(0,self.pet_choice.findData(p['character_id'])));self.pet_choice.blockSignals(False)
        self.home.refresh_inventory();self.home.pet.outfits=p['equipped_outfits'];self.home.pet.update()
        if self.home._layout_signature!=repr(self.home.manager.furniture(self.home.map_id)):
            self.home.draw_layout()
            self.home.position=self.home.definition.nearest(tuple(round(v) for v in self.home.position),self.home.blocked());self.home.place_pet()
        self.world.refresh();self.refresh_statistics()
        collections=[(i['name'],i['category'],i['discovered_at'] or '尚未发现',i['owned_count']) for i in self.life.collection()]
        for row in self.app.diary_db.collection_list():
            collections.append((row['item'],'原桌面收藏',row.get('first_date',''),row['count']))
        for pet in self.life.db.rows('SELECT nickname,adopted_at FROM pet_profiles'):
            collections.append((pet['nickname'],'宠物伙伴',pet['adopted_at'][:10],1))
        populate(self.collection,collections)
        self._mission_rows=self.life.missions();self.missions.clear()
        for m in self._mission_rows:self.missions.addItem(f"{'每日' if m['kind']=='daily' else '成就'} · {m['title']} · {min(m['progress'],m['target'])}/{m['target']} · "+('已领取' if m['claimed'] else '可领取' if m['ready'] else '进行中'))
        self.focus.refresh();self.pulse()

    def showEvent(self,e):super().showEvent(e);self.timer.start()

    def closeEvent(self,e):
        # Let parent visibility hide the page. Explicitly hiding the child here
        # persists its hidden flag and leaves an empty page on the next open.
        self.timer.stop();super().closeEvent(e)
