"""The shared focus page, usable inside Life Center or as a compatibility dialog."""
from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (QDialog,QVBoxLayout,QHBoxLayout,QLabel,QPushButton,QSpinBox,QFrame,
    QProgressBar,QListWidget,QMessageBox,QComboBox,QFormLayout,QCheckBox,QLineEdit,QInputDialog,QSlider)
from .panels import apply_theme
from PyQt6.QtGui import QColor


def label(text, role=None):
    w=QLabel(text);w.setTextFormat(Qt.TextFormat.PlainText);w.setWordWrap(True)
    if role:w.setProperty('role',role)
    return w


class FocusPanel(QDialog):
    def __init__(self,controller):
        super().__init__();self.controller=controller;self._history_key=None;self._choices_key=None
        self.setObjectName('root');self.setWindowTitle('小狗 · 专注与成长');self.setMinimumWidth(540)
        root=QVBoxLayout(self);root.setContentsMargins(22,18,22,18);root.setSpacing(12)
        root.addWidget(label('把认真生活，变成小狗的冒险','title'))
        self.state=label('准备开始','section');root.addWidget(self.state)
        timer=QHBoxLayout();self.clock=label('25:00');self.clock.setStyleSheet('font-size:48px;font-weight:700;')
        timer.addWidget(self.clock,1);self.preview=QLabel();self.preview.setFixedSize(90,90);self.preview.setScaledContents(True);timer.addWidget(self.preview)
        root.addLayout(timer)
        self.progress=QProgressBar();self.progress.setRange(0,1000);self.progress.setTextVisible(False);root.addWidget(self.progress)
        form=QFormLayout();self.mode=QComboBox()
        for title,value in [('倒计时','countdown'),('正计时','stopwatch'),('循环番茄钟','pomodoro')]:self.mode.addItem(title,value)
        form.addRow('计时模式',self.mode)
        time_row=QHBoxLayout();self.minutes=QSpinBox();self.minutes.setRange(1,180);self.minutes.setSuffix(' 分钟');self.minutes.setValue(controller.model.data['minutes']);time_row.addWidget(self.minutes)
        for value in (15,25,45,60):
            b=QPushButton(str(value));b.clicked.connect(lambda _,v=value:self.minutes.setValue(v));time_row.addWidget(b)
        form.addRow('专注时长',time_row)
        self.task=QComboBox();form.addRow('关联任务',self.task)
        scene_row=QHBoxLayout();self.scene=QComboBox();scene_row.addWidget(self.scene,1)
        custom=QPushButton('自定义场景');custom.clicked.connect(self.custom_scene);scene_row.addWidget(custom);form.addRow('场景',scene_row)
        edit_scene=QPushButton('编辑');edit_scene.clicked.connect(lambda:self.custom_scene(edit=True));scene_row.addWidget(edit_scene)
        self.tags=QLineEdit();self.tags.setPlaceholderText('可选标签，用逗号分隔');form.addRow('标签',self.tags)
        self.destination=QComboBox();self.destination.addItem('安静陪伴，不派遣',None)
        for mid,m in controller.app.life.maps.items():
            if mid!='home_room':self.destination.addItem(f"{m['name']} · Lv.{m['unlock_level']}",mid)
        form.addRow('专注派遣',self.destination)
        cycle=QHBoxLayout();self.rounds=QSpinBox();self.rounds.setRange(1,24);self.rounds.setValue(4)
        self.short=QSpinBox();self.short.setRange(1,60);self.short.setValue(5)
        self.long=QSpinBox();self.long.setRange(1,120);self.long.setValue(15)
        for title,w in [('轮数',self.rounds),('短休息',self.short),('长休息',self.long)]:cycle.addWidget(label(title));cycle.addWidget(w)
        form.addRow('循环设置',cycle)
        self.auto=QCheckBox('自动开始下一阶段（每四轮长休息）');form.addRow('',self.auto)
        root.addLayout(form)
        buttons=QHBoxLayout();self.start=QPushButton('开始专注');self.start.setProperty('variant','primary');self.start.clicked.connect(self.primary)
        self.cancel=QPushButton('结束本次');self.cancel.clicked.connect(self.cancel_session)
        self.rest=QPushButton('休息 5 分钟');self.rest.clicked.connect(lambda:self.action(lambda:controller.start(5,rest=True)))
        self.skip=QPushButton('跳过休息');self.skip.clicked.connect(lambda:self.action(controller.model.skip_break))
        for b in (self.start,self.cancel,self.rest,self.skip):buttons.addWidget(b)
        root.addLayout(buttons)
        options=QHBoxLayout();self.quiet=QCheckBox('安静陪伴');self.quiet.setChecked(controller.app.cfg.get('focus_quiet',True))
        self.quiet.toggled.connect(lambda on:controller.app.cfg.update(focus_quiet=on));options.addWidget(self.quiet)
        self.floating=QCheckBox('悬浮计时条');self.floating.toggled.connect(controller.show_floating);options.addWidget(self.floating)
        self.distraction=QCheckBox('温和分心提醒');self.distraction.setChecked(False)
        self.distraction.toggled.connect(lambda on:controller.app.cfg.update(focus_distraction=on));options.addWidget(self.distraction)
        root.addLayout(options)
        sounds=QHBoxLayout();sounds.addWidget(label('白噪音'));self.noise=QComboBox()
        for text,key in [('关闭','off'),('白噪音','white'),('柔和雨声','rain'),('低频噪音','brown')]:self.noise.addItem(text,key)
        self.noise.currentIndexChanged.connect(lambda:self.controller.set_noise(self.noise.currentData()))
        sounds.addWidget(self.noise);self.volume=QSlider(Qt.Orientation.Horizontal);self.volume.setRange(0,100);self.volume.setValue(25)
        self.volume.valueChanged.connect(controller.set_volume);sounds.addWidget(self.volume);root.addLayout(sounds)
        self.feedback=label('关闭面板仍计时；退出、锁屏或休眠后需手动继续。计时不代表实际注意力。','muted');root.addWidget(self.feedback)
        growth=QHBoxLayout();self.growth=label('','section');growth.addWidget(self.growth,1)
        self.feed=QPushButton('喂一份零食 · +15 XP');self.feed.clicked.connect(self.feed_snack);growth.addWidget(self.feed);root.addLayout(growth)
        self.xp=QProgressBar();self.xp.setRange(0,100);root.addWidget(self.xp)
        self.stats=label('');root.addWidget(self.stats)
        root.addWidget(label('每有效分钟 1 爪爪币、2 XP；累计 25 分钟 1 份零食。倒计时完成整轮才结算，正计时确认保存后结算。','muted'))
        self.history=QListWidget();self.history.setMaximumHeight(100);root.addWidget(self.history)
        self.minutes.valueChanged.connect(self.refresh);controller.changed.connect(self.refresh)
        self.scene.currentIndexChanged.connect(self.scene_selected)
        apply_theme(self,controller.app.cfg);self.refresh()

    def action(self,fn):
        try:
            result=fn();self.controller.sync_companion();self.controller._save();self.refresh();return result
        except (ValueError,RuntimeError) as ex:self.feedback.setText(str(ex))

    def primary(self):
        if self.controller.model.data['phase']=='idle':
            self.action(lambda:self.controller.start(self.minutes.value(),mode=self.mode.currentData(),task_id=self.task.currentData(),
                scene_id=self.scene.currentData(),tags=[t.strip() for t in self.tags.text().replace('，',',').split(',') if t.strip()],
                rounds=self.rounds.value(),short_break=self.short.value(),long_break=self.long.value(),auto_start=self.auto.isChecked(),exploration_map=self.destination.currentData()))
        else:self.action(self.controller.toggle_pause)

    def cancel_session(self):
        stopwatch=self.controller.model.data['mode']=='stopwatch' and self.controller.model.data['phase']=='focus'
        message='结束正计时并保存有效专注记录？将按实际计时结算。' if stopwatch else '结束本次计时及循环？未完成的一轮没有奖励，已完成轮次保留。'
        if QMessageBox.question(self,'结束本次',message)==QMessageBox.StandardButton.Yes:
            if stopwatch:self.action(lambda:self.controller._event(self.controller.model.finish_stopwatch()))
            else:self.action(self.controller.cancel)

    def feed_snack(self):
        from .life.service import uid
        def feed():
            self.controller.app.life.use_item('snack',uid());self.controller.app.pet.feed()
            self.controller.model.refresh_growth()
        self.action(feed)

    def custom_scene(self,checked=False,edit=False):
        from .life.service import uid
        scenes=self.controller.app.life.db.get('scenes',[])
        old=next((s for s in scenes if s['scene_id']==self.scene.currentData()),{}) if edit else {}
        dialog=QDialog(self);dialog.setWindowTitle('编辑场景' if edit else '自定义场景');box=QVBoxLayout(dialog);form=QFormLayout()
        name=QLineEdit(old.get('name',''));icon=QLineEdit(old.get('icon','●'));color=QLineEdit(old.get('color','#9fbca9'))
        minutes=QSpinBox();minutes.setRange(1,180);minutes.setValue(old.get('minutes',25))
        noise=QComboBox()
        for title,value in [('关闭','off'),('白噪音','white'),('柔和雨声','rain'),('低频噪音','brown')]:noise.addItem(title,value)
        noise.setCurrentIndex(max(0,noise.findData(old.get('noise','off'))))
        behavior=QComboBox();behavior.addItem('安静工作','work');behavior.addItem('安静待机','idle');behavior.setCurrentIndex(max(0,behavior.findData(old.get('behavior','work'))))
        for title,w in [('名称',name),('图标',icon),('颜色（#RRGGBB）',color),('默认分钟',minutes),('默认白噪音',noise),('默认陪伴',behavior)]:form.addRow(title,w)
        box.addLayout(form);error=label('');box.addWidget(error);save=QPushButton('保存场景');box.addWidget(save)
        def persist():
            if not name.text().strip() or not QColor(color.text()).isValid():error.setText('请输入名称和有效颜色');return
            item=dict(scene_id=old.get('scene_id',uid()),name=name.text().strip()[:30],icon=icon.text()[:4],color=QColor(color.text()).name(),minutes=minutes.value(),noise=noise.currentData(),behavior=behavior.currentData())
            self.controller.app.life.save_scene(item);dialog.accept()
        save.clicked.connect(persist);apply_theme(dialog,self.controller.app.cfg)
        if dialog.exec():self._choices_key=None;self.refresh()

    def scene_selected(self):
        if self.controller.model.data['phase']!='idle':return
        scene=next((s for s in self.controller.app.life.db.get('scenes',[]) if s['scene_id']==self.scene.currentData()),None)
        if scene:
            self.minutes.setValue(scene['minutes']);self.noise.setCurrentIndex(max(0,self.noise.findData(scene['noise'])))

    def refresh(self):
        m=self.controller.model;d=m.data;life=self.controller.app.life
        m.refresh_growth();idle=d['phase']=='idle'
        seconds=self.minutes.value()*60 if idle else int(d['elapsed']) if d['mode']=='stopwatch' else m.remaining
        self.clock.setText(f'{seconds//60:02d}:{seconds%60:02d}')
        self.state.setText('准备开始 · 小狗陪着你' if idle else ('专注' if d['phase']=='focus' else '休息')+('已暂停' if d['paused'] else '进行中')+f" · 第 {d['round']} / {d['total_rounds'] if d['mode']=='pomodoro' else 1} 轮")
        self.progress.setValue(0 if idle else round(d['elapsed']/d['duration']*1000));self.start.setText('开始专注' if idle else '继续' if d['paused'] else '暂停')
        for w in (self.minutes,self.mode,self.task,self.scene,self.tags,self.destination,self.rounds,self.short,self.long,self.auto):w.setEnabled(idle)
        self.cancel.setEnabled(not idle);self.rest.setEnabled(idle);self.skip.setEnabled(d['phase']=='break')
        self.cancel.setText('结束并保存' if not idle and d['mode']=='stopwatch' else '结束本次')
        self.growth.setText(f"Lv.{m.level} · 爪爪币 {life.balance()} · 零食 {d['snacks']}")
        self.xp.setValue(d['xp']%100);self.xp.setFormat(f"{d['xp']%100} / 100 XP")
        self.stats.setText(f"累计专注 {int(d['total_seconds']//60)} 分钟 · {d['sessions']} 次 · 亲密度 {d['affection']} / 100")
        self.feed.setEnabled(d['snacks']>0)
        records=life.statistics()['records'][:8];key=repr(records)
        if key!=self._history_key:
            self._history_key=key;self.history.clear()
            for r in records:self.history.addItem(f"{r['started_at'][:16].replace('T',' ')} · {int(r['effective_seconds']//60)} 分钟 · {r['status']}")
        tasks=life.list_tasks();scenes=life.db.get('scenes',[]);key=repr(([(t['task_id'],t['title']) for t in tasks],scenes))
        if key!=self._choices_key and idle:
            self._choices_key=key
            for box,rows in [(self.task,[('不关联任务',None)]+[(t['title'],t['task_id']) for t in tasks if t['status'] not in ('COMPLETED','CANCELLED')]),(self.scene,[(s.get('icon','●')+' '+s['name'],s['scene_id']) for s in scenes])]:
                old=box.currentData();box.clear()
                for title,value in rows:box.addItem(title,value)
                index=box.findData(old)
                if index>=0:box.setCurrentIndex(index)
        movie=self.controller.app.pet.movie
        if movie and self.preview.movie() is not movie:self.preview.setMovie(movie)
