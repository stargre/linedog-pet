import copy
import json
from datetime import datetime, timedelta
from pathlib import Path
import random
import tempfile
import unittest
from unittest import mock
import sqlite3
import _ctx
from smartpet import config
from smartpet.life.service import LifeService, uid
from smartpet.life.timer import FocusModel
from smartpet.life.maps import HomeManager, MapDefinition, astar, footprint, interaction_points


class LifeTests(unittest.TestCase):
    def setUp(self):
        self.cfg=copy.deepcopy(config.DEFAULT_CONFIG)
        self.now=datetime(2026,12,2,23,59,30)
        self.s=LifeService(self.cfg,':memory:',now=lambda:self.now,rng=random.Random(7))
        self.clock=0
        self.m=FocusModel(self.cfg,clock=lambda:self.clock,service=self.s)

    def tearDown(self):self.s.close()

    def advance(self, seconds):
        events=[]
        for _ in range(seconds):
            self.clock+=1;self.now+=timedelta(seconds=1)
            e=self.m.tick()
            if e:events.append(e)
        return events

    def focus(self, minutes=25, **kw):
        self.assertTrue(self.m.start(minutes,**kw));return self.advance(minutes*60)

    def test_reward_remainders_identical_for_fragments(self):
        self.focus(25);long=(self.s.balance(),self.s.profile()['total_xp'],self.s.quantity('snack'))
        s2=LifeService(copy.deepcopy(config.DEFAULT_CONFIG),':memory:')
        clock=[0];m2=FocusModel(s2.cfg,clock=lambda:clock[0],service=s2)
        for _ in range(25):
            m2.start(1)
            for i in range(60):clock[0]+=1;m2.tick()
        self.assertEqual(long,(s2.balance(),s2.profile()['total_xp'],s2.quantity('snack')))
        s2.close()

    def test_pause_cancel_and_gap(self):
        self.m.start(1);self.advance(20);self.m.pause();self.advance(100)
        self.assertEqual(self.m.remaining,40)
        self.m.resume();self.clock+=3600
        self.assertEqual(self.m.tick()['kind'],'interrupted')
        self.assertEqual(self.m.remaining,40)
        self.m.cancel();self.assertEqual(self.s.balance(),0)
        self.assertEqual(self.s.statistics(status='CANCELLED')['records'][0]['effective_seconds'],20)

    def test_stopwatch_saves_only_valid_elapsed(self):
        self.m.start(1,mode='stopwatch');self.advance(90)
        self.m.finish_stopwatch()
        self.assertEqual(self.s.balance(),1)
        self.assertEqual(self.s.profile()['total_xp'],3)

    def test_pomodoro_four_rounds_and_long_rest(self):
        self.m.start(1,mode='pomodoro',rounds=4,short_break=1,long_break=2,auto_start=True)
        for r in range(4):
            self.advance(60);self.assertEqual(self.m.data['phase'],'break')
            self.assertEqual(self.m.data['duration'],120 if r==3 else 60)
            self.advance(self.m.data['duration'])
        self.assertEqual(self.m.data['phase'],'idle');self.assertEqual(self.s.balance(),4)

    def test_cycle_paused_transition_and_skip(self):
        self.m.start(1,mode='pomodoro',rounds=2,short_break=1,auto_start=False)
        self.advance(60);self.assertFalse(self.m.running)
        self.m.skip_break();self.assertEqual(self.m.data['round'],2)
        self.assertFalse(self.m.running);self.m.resume();self.advance(60)
        self.assertEqual(self.s.balance(),2)

    def test_midnight_and_clock_walltime_change(self):
        self.m.start(1);self.advance(20);self.now+=timedelta(days=1);self.advance(40)
        self.assertEqual(self.s.balance(),1)
        self.assertTrue(self.s.statistics()['records'][0]['completed_at'].startswith('2026-12-04'))

    def test_settlement_idempotent(self):
        self.m.start(1);sid=self.m.data['session_id'];self.advance(60)
        first=self.s.balance();self.s.settle_focus(sid,6000)
        self.assertEqual(self.s.balance(),first)

    def test_task_crud_parent_and_linked_time(self):
        t=self.s.create_task('阅读论文',estimated_minutes=100,due_at='2026-12-03T12:00:00')
        child=self.s.create_task('摘要',parent_task_id=t['task_id'])
        with self.assertRaises(ValueError):self.s.update_task(t['task_id'],parent_task_id=child['task_id'])
        self.focus(5,task_id=t['task_id'])
        self.assertEqual(self.s.task(t['task_id'])['actual_focus_seconds'],300)
        self.assertEqual(self.s.task(t['task_id'])['status'],'TODO')
        self.s.update_task(t['task_id'],status='COMPLETED');balance=self.s.balance()
        self.s.update_task(t['task_id'],status='TODO');self.s.update_task(t['task_id'],status='COMPLETED')
        self.assertEqual(balance,self.s.balance())
        self.s.delete_task(t['task_id'])
        self.assertIsNone(self.s.statistics()['records'][0]['task_id'])
        self.assertIsNone(self.s.task(child['task_id'])['parent_task_id'])

    def test_shop_rollback_and_idempotent_purchase(self):
        with self.assertRaises(ValueError):self.s.purchase('snack','poor')
        self.assertEqual(self.s.quantity('snack'),3)
        self.focus(25);req=uid();self.s.purchase('snack',req);self.s.purchase('snack',req)
        self.assertEqual(self.s.balance(),15);self.assertEqual(self.s.quantity('snack'),5)
        with self.assertRaises(ValueError):self.s.purchase('bed',uid())
        self.assertEqual(self.s.balance(),15)

    def test_profiles_feeding_and_outfits(self):
        self.s.use_item('snack','feed1');self.assertEqual(self.s.profile()['total_xp'],15)
        self.s.use_item('snack','feed1');self.assertEqual(self.s.profile()['total_xp'],15)
        self.cfg['character']='xiaojimao';self.s.bind_pet()
        self.assertEqual(self.s.profile()['total_xp'],0)
        self.s.use_item('snack','feed2');self.assertEqual(self.s.profile()['total_xp'],15)
        self.cfg['character']='xiaobai';self.s.bind_pet()
        self.assertEqual(self.s.profile()['total_xp'],15)
        self.assertLessEqual(self.s.profile()['affection'],100)

    def test_gather_and_cooldown(self):
        mid='home_garden';node=self.s.maps[mid]['gathering'][0]
        with self.assertRaises(ValueError):self.s.collect(mid,node['id'],(1,1))
        self.s.collect(mid,node['id'],(node['x'],node['y']))
        with self.assertRaises(ValueError):self.s.collect(mid,node['id'],(node['x'],node['y']))
        self.assertEqual(self.s.quantity(node['item_id']),1)

    def test_exploration_progress_pause_cancel_and_claim(self):
        with self.assertRaises(ValueError):self.m.start(25,exploration_map='forest')
        self.m.start(1,exploration_map='home_garden');self.advance(20);self.m.pause()
        e=self.s.exploration_status()[0];self.assertEqual(e['status'],'PAUSED')
        self.advance(60);self.assertEqual(self.s.exploration_status()[0]['progress_seconds'],20)
        self.m.resume();self.advance(40)
        e=self.s.exploration_status()[0];self.assertEqual(e['status'],'COMPLETED')
        reward=json.loads(e['reward_snapshot']);self.s.claim_exploration(e['exploration_id']);self.s.claim_exploration(e['exploration_id'])
        self.assertEqual(self.s.quantity(reward['item_id']),1)
        self.m.start(1,exploration_map='home_garden');self.advance(20);self.m.cancel()
        self.assertEqual(self.s.exploration_status()[0]['status'],'CANCELLED')

    def test_furniture_interaction_cooldown_no_food_and_limits(self):
        h=HomeManager(self.s);f=h.furniture()
        bed=next(x for x in f if x['item_id']=='bed');bowl=next(x for x in f if x['item_id']=='bowl')
        self.cfg['energy']=20;self.s.interact(bed['instance_id']);self.assertEqual(self.cfg['energy'],28)
        self.assertFalse(self.s.interact(bed['instance_id'])['gain'])
        self.s.interact(bowl['instance_id']);self.assertEqual(self.s.quantity('snack'),2)
        self.now+=timedelta(seconds=61)
        self.s.db.execute('UPDATE inventory SET quantity=0')
        before=self.s.profile()['total_xp'];self.s.interact(bowl['instance_id'])
        self.assertEqual(self.s.profile()['total_xp'],before)

    def test_maps_paths_and_placement(self):
        h=HomeManager(self.s);model=MapDefinition(self.s.maps['home_room'])
        blocked=model.grid(h.furniture(),self.s.items)
        path=astar(model,model.spawn,(2,14),blocked)
        self.assertTrue(path);self.assertTrue(all(p not in blocked for p in path))
        self.assertEqual(astar(model,model.spawn,(-1,0),blocked),[])
        self.assertEqual(astar(model,model.spawn,(0,0),blocked),[])
        f=next(f for f in h.furniture() if f['item_id']=='bed')
        h.remove(f['instance_id'],'take');self.assertEqual(self.s.quantity('bed'),1)
        with self.assertRaises(ValueError):h.place('bed','home_room',12,14,request_id='block')
        with self.assertRaises(ValueError):h.place('bed','home_room',23,17,request_id='outside')
        self.assertEqual(self.s.quantity('bed'),1)
        placed=h.place('bed','home_room',3,3,90,request_id='put')
        self.assertEqual(self.s.quantity('bed'),0)
        self.assertEqual(h.place('bed','home_room',3,3,90,request_id='put'),placed)
        with self.assertRaises(ValueError):h.move(placed['instance_id'],8,4)
        h.move(placed['instance_id'],3,4,180)

    def test_daily_and_achievement_claims_idempotent(self):
        self.focus(1)
        m=next(x for x in self.s.missions() if x['title']=='完成一次专注')
        self.s.claim_mission(m['event_id']);balance=self.s.balance();self.s.claim_mission(m['event_id'])
        self.assertEqual(balance,self.s.balance())

    def test_local_audio_loop_api_and_resources(self):
        from smartpet.life.audio import NoisePlayer
        from PyQt6.QtMultimedia import QSoundEffect
        import wave
        player=NoisePlayer(None,self.s.resources);player.effect=mock.Mock()
        player.select('white')
        player.effect.setLoopCount.assert_called_once_with(QSoundEffect.Loop.Infinite.value)
        player.set_volume(40);player.effect.setVolume.assert_called_with(.4)
        player.select('off');self.assertEqual(player.effect.play.call_count,1)
        for name in ('white','rain','brown'):
            with wave.open(str(self.s.resources/'audio'/f'{name}.wav')) as f:self.assertGreater(f.getnframes(),0)

    def test_short_stopwatch_cannot_claim_focus_missions(self):
        self.m.start(25,mode='stopwatch');self.advance(10);self.m.finish_stopwatch()
        self.assertEqual(self.s.balance(),0)
        for m in self.s.missions():
            if m['title'] in ('完成一次专注','第一次专注'):self.assertFalse(m['ready'])

    def test_inventory_overflow_rolls_back_purchase_debit(self):
        self.focus(25)
        with self.s.db.transaction():self.s._change('item:snack',9999-self.s.quantity('snack'),'fixture','fixture','test',self.s.pet_id)
        before=self.s.balance()
        with self.assertRaises(ValueError):self.s.purchase('snack','overflow')
        self.assertEqual(self.s.balance(),before)
        self.assertIsNone(self.s.db.one('SELECT event_id FROM events WHERE event_id=?',('purchase:overflow',)))

    def test_crash_after_reward_commit_before_checkpoint_does_not_repeat(self):
        self.m.start(1);sid=self.m.data['session_id'];self.advance(20)
        self.s.settle_focus(sid,60)
        restored=FocusModel(self.cfg,clock=lambda:self.clock,service=self.s)
        self.assertEqual(restored.data['phase'],'idle');self.assertFalse(restored.running)
        self.assertEqual(self.s.balance(),1)

    def test_rest_and_exploration_restart_require_manual_resume(self):
        self.m.start(1,exploration_map='home_garden');self.advance(20)
        restored=FocusModel(self.cfg,clock=lambda:self.clock,service=self.s)
        self.assertFalse(restored.running);self.assertEqual(restored.remaining,40)
        self.assertEqual(self.s.exploration_status()[0]['status'],'PAUSED')

    def test_astar_obstacles_and_illegal_spawn_repair(self):
        model=MapDefinition(self.s.maps['home_room']);blocked=model.grid([],self.s.items)
        blocked.update({(8,y) for y in range(1,12)})
        path=astar(model,(3,3),(10,3),blocked)
        self.assertTrue(path);self.assertTrue(all(p not in blocked for p in path))
        blocked.update({(8,y) for y in range(12,17)})
        self.assertEqual(astar(model,(3,3),(10,3),blocked),[])
        repaired=model.nearest((0,0),blocked)
        self.assertNotIn(repaired,blocked);self.assertTrue(astar(model,model.spawn,repaired,blocked))

    def test_repeated_furniture_removal_and_rotation(self):
        h=HomeManager(self.s);f=next(f for f in h.furniture() if f['item_id']=='bed')
        h.remove(f['instance_id'],'same');h.remove(f['instance_id'],'same')
        self.assertEqual(self.s.quantity('bed'),1)
        with self.assertRaises(ValueError):h.remove(f['instance_id'],'different')
        with self.assertRaises(ValueError):h.place('bed','home_room',3,3,45)


class MigrationTests(unittest.TestCase):
    def test_migration_failure_rolls_back_and_retry_is_safe(self):
        cfg=copy.deepcopy(config.DEFAULT_CONFIG);cfg['focus_growth']={'xp':500,'snacks':7}
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'life.db'
            with mock.patch.object(LifeService,'_pet_create',side_effect=RuntimeError('injected migration failure')):
                with self.assertRaises(RuntimeError):LifeService(cfg,path)
            con=sqlite3.connect(path)
            self.assertEqual(con.execute('SELECT count(*) FROM migration_records').fetchone()[0],0);con.close()
            self.assertEqual(cfg['focus_growth']['xp'],500)
            service=LifeService(cfg,path);self.assertEqual(service.profile()['total_xp'],500)
            self.assertEqual(service.balance(),0);self.assertEqual(service.quantity('snack'),7)
            self.assertTrue(next(m for m in service.missions() if m['event_id']=='achievement:level_five')['claimed'])
            service.close()

    def test_migration_restart_and_original_preserved(self):
        with tempfile.TemporaryDirectory() as tmp:
            raw=dict(xp=650,snacks=11,affection=42,feeds=9,sessions=8,total_seconds=9000,minutes=25,
                     history=[dict(time='2026-12-01T10:00:00',minutes=25)],phase='focus',duration=1500,elapsed=300,paused=False)
            cfg=copy.deepcopy(config.DEFAULT_CONFIG);cfg.update(character='xiaojimao',focus_growth=raw)
            original=copy.deepcopy(cfg);path=Path(tmp)/'life.db';s=LifeService(cfg,path)
            self.assertEqual(s.profile()['total_xp'],650);self.assertEqual(s.profile()['level'],7)
            self.assertEqual(s.balance(),0);self.assertEqual(s.quantity('snack'),11)
            self.assertEqual(s.statistics()['total'],9000)
            self.assertEqual(s.statistics()['sessions'],8)
            m=FocusModel(cfg,service=s);self.assertEqual(m.remaining,1200);self.assertFalse(m.running)
            pid=s.pet_id;s.close()
            self.assertEqual(cfg['focus_growth'],original['focus_growth'])
            s=LifeService(cfg,path);m=FocusModel(cfg,service=s)
            self.assertEqual(s.pet_id,pid);self.assertEqual(s.quantity('snack'),11)
            cfg['character']='xiaobai';s.bind_pet();self.assertEqual(s.profile()['total_xp'],0)
            self.assertTrue((Path(tmp)/'focus_growth-v3-backup.json').exists());s.close()


if __name__=='__main__':unittest.main()
