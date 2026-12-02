"""Isolated end-to-end diagnostic reused by source and frozen EXE checks."""
from pathlib import Path
from PyQt6.QtCore import QPointF
from PyQt6.QtGui import QImage,QPainter
from .service import uid


def exercise_life(app,qapp,target):
    target=Path(target);target.mkdir(parents=True,exist_ok=True)
    life=app.life
    # Explicit test-only preconditions through real business rules, never a
    # production balance setter. No normal user profile calls this function.
    for minutes in (180,180,180,60):
        sid=uid();life.record_focus(sid,life.pet_id,'countdown',minutes*60)
        life.settle_focus(sid,minutes*60)
    app.open_life();center=app.life_center
    from .ui import TaskEditor
    editor=TaskEditor(life);editor.title.setText('阅读论文 · GUI 验收');editor.minutes.setValue(100);editor.save()
    assert editor.result()==editor.DialogCode.Accepted
    task=next(t for t in life.list_tasks() if t['title']=='阅读论文 · GUI 验收')
    center.refresh();center.navigate('focus');panel=center.focus
    panel.minutes.setValue(25);panel.task.setCurrentIndex(panel.task.findData(task['task_id']))
    panel.destination.setCurrentIndex(panel.destination.findData('forest'))
    clock=[1000.0];app.focus.model.clock=lambda:clock[0]
    panel.start.click();assert app.focus.model.focusing
    expedition=life.exploration_status()[0]
    for _ in range(1500):
        clock[0]+=1
        event=app.focus.model.tick()
        if event:app.focus._event(event)
    assert life.task(task['task_id'])['actual_focus_seconds']==1500
    assert life.task(task['task_id'])['status']=='TODO'
    life.update_task(task['task_id'],status='COMPLETED')
    assert life.exploration_status()[0]['status']=='COMPLETED'
    center.navigate('world');center.world.refresh()
    center.world.expeditions.setCurrentIndex(center.world.expeditions.findData(expedition['exploration_id']))
    center.world.claim()
    assert life.exploration_status()[0]['status']=='CLAIMED'
    for iid in ('bed','bow','scarf'):life.purchase(iid,uid())
    life.equip('bow');life.equip('scarf');center.refresh()
    center.enter_home();home=center.home;home.autonomy=False;home.timer.stop()
    assert all(not item.pixmap().isNull() for item in home.scene.items() if item.data(0) and item.data(0)[0]=='furniture')
    home.edit.setChecked(True);home.furniture_box.setCurrentIndex(home.furniture_box.findData('bed'))
    home.hover(QPointF(5,5));assert home.preview.pen().color().name()=='#bf6a6a'
    home.hover(QPointF(4*32+8,13*32+8));qapp.processEvents()
    center.grab().save(str(target/'placement.png'))
    home.click(QPointF(4*32+8,13*32+8))
    placed=next(f for f in home.manager.furniture() if f['grid_x']==4 and f['grid_y']==13 and f['item_id']=='bed')
    assert life.quantity('bed')==0
    home.edit.setChecked(False);home.interact_furniture(placed['instance_id'])
    for _ in range(600):
        if not home.path:break
        home.tick()
        assert tuple(round(v) for v in home.position) not in home.blocked()
    assert not home.path and home.pet.action=='sleep'
    assert tuple(home.position) not in home.blocked()
    home.save_position()
    home.pet.set_action('idle');home.pet.outfits=life.profile()['equipped_outfits'];qapp.processEvents()
    def frame_bytes():
        image=QImage(768,576,QImage.Format.Format_ARGB32);image.fill(0)
        painter=QPainter(image);home.scene.render(painter);painter.end()
        return image.constBits().asstring(image.sizeInBytes())
    dressed=frame_bytes();outfits=home.pet.outfits;home.pet.outfits=[]
    assert dressed!=frame_bytes(),'Outfits must actually change rendered pixels'
    home.pet.outfits=outfits
    center.grab().save(str(target/'home.png'))
    for key in ('focus','tasks','growth','shop','inventory','world','collection','statistics'):
        center.navigate(key);qapp.processEvents();center.grab().save(str(target/f'{key}.png'))
    center.enter_home('forest');home.timer.stop();home.autonomy=False
    node=life.maps['forest']['gathering'][0]
    home.walk((node['x'],node['y']),lambda:home.gather(node['id']))
    for _ in range(600):
        if not home.path:break
        home.tick()
    assert life.quantity(node['item_id'])>=1
    qapp.processEvents();center.grab().save(str(target/'forest.png'))
    center.enter_home('home_garden');qapp.processEvents();home.timer.stop();center.grab().save(str(target/'garden.png'))
    sid=uid();life.record_focus(sid,life.pet_id,'countdown',10800);life.settle_focus(sid,10800)
    for mid in ('beach','snow_mountain'):
        center.enter_home(mid);home.timer.stop();home.autonomy=False
        home.walk((8,9))
        for _ in range(600):
            if not home.path:break
            home.tick()
        assert tuple(home.position)==(8,9)
        qapp.processEvents();center.grab().save(str(target/f'{mid}.png'))
    center.enter_home('home_room');home.timer.stop();center.close()
    assert not home.timer.isActive()
    app.open_life('home');qapp.processEvents()
    assert home.isVisible() and home.timer.isActive(),'Home must reopen after closing the center'
    center.close()
    return dict(balance=life.balance(),xp=life.profile()['total_xp'],pet_id=life.pet_id,
                bed_instance=placed['instance_id'],task_id=task['task_id'],snacks=life.quantity('snack'),
                equipped=life.profile()['equipped_outfits'],exploration_id=expedition['exploration_id'])
