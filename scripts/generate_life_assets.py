"""Generate original vector art and map/catalog data; no third-party assets."""
import json
import random
import struct
import wave
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / 'LineDogPetv2.8.3/resources'


def write(path, obj):
    target = ROOT / path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding='utf-8')


def main():
    write('catalogs/rules.json', dict(coin_seconds=60, xp_seconds=30, snack_seconds=1500,
          task_min_seconds=300, task_coins=5, feed_xp=15, feed_affection=3,
          max_stopwatch_seconds=10800, gap_seconds=10, gather_cooldown=600,
          furniture_cooldown=60, desktop_affection_cooldown=30, exploration_xp=10, exploration_coins=10))
    rows = [
        ('snack','小饼干','food',10,1,[1,1],'eat',False),
        ('bone','骨头','food',15,1,[1,1],'eat',False),
        ('milk','牛奶','food',12,1,[1,1],'eat',False),
        ('fruit','水果','food',8,1,[1,1],'eat',False),
        ('food_pack','零食礼包','food',45,1,[1,1],'eat',False),
        ('ball','小球','toy',50,1,[1,1],'play',True),
        ('doll','玩偶','toy',60,1,[1,1],'play',True),
        ('yarn','毛线球','toy',40,1,[1,1],'play',True),
        ('scarf','围巾','outfit',200,5,[1,1],'scarf',False),
        ('bow','蝴蝶结','outfit',120,1,[1,1],'bow',False),
        ('hat','小帽子','outfit',180,5,[1,1],'hat',False),
        ('backpack','小背包','outfit',200,5,[1,1],'backpack',False),
        ('bed','宠物床','furniture',300,1,[3,2],'sleep',True),
        ('bowl','食盆','furniture',40,1,[1,1],'eat',True),
        ('sofa','沙发','furniture',500,1,[3,2],'relax',True),
        ('rug','地毯','furniture',80,1,[3,2],'relax',False),
        ('desk','工作桌','furniture',240,1,[2,2],'work',True),
        ('lamp','台灯','furniture',90,1,[1,1],'relax',True),
        ('plant','花盆','furniture',70,1,[1,1],'relax',True),
        ('toybox','玩具箱','furniture',120,1,[2,1],'play',True),
        ('shelf','书架','furniture',260,5,[2,1],'work',True),
        ('bench','花园长椅','furniture',220,10,[3,1],'relax',True),
        ('lantern','庭院灯','furniture',300,20,[1,1],'relax',True),
        ('supply','探索补给','supply',25,1,[1,1],'supply',False),
        ('wood','木材','material',0,1,[1,1],'',False),
        ('leaf','树叶','collectible',0,1,[1,1],'',False),
        ('flower','花朵','collectible',0,1,[1,1],'',False),
        ('seed','种子','material',0,1,[1,1],'',False),
        ('pinecone','松果','collectible',0,1,[1,1],'',False),
        ('mushroom','蘑菇纪念品','collectible',0,1,[1,1],'',False),
        ('shell','贝壳','collectible',0,1,[1,1],'',False),
        ('starfish','海星纪念品','collectible',0,1,[1,1],'',False),
        ('driftwood','漂流木','material',0,1,[1,1],'',False),
        ('crystal','雪花晶石','collectible',0,1,[1,1],'',False),
        ('summit','山顶纪念章','collectible',0,1,[1,1],'',False),
    ]
    items = {}
    palette = ['#d9b5a0','#9fbca9','#e9c77d','#aebed5','#d6a6b2']
    for index,(iid,name,cat,price,level,size,interaction,blocks) in enumerate(rows):
        items[iid] = dict(item_id=iid,name=name,description=f'{name} · '+{
            'food':'消耗后恢复体力、饱食度并获得成长。','toy':'可在家园放置并玩耍。',
            'furniture':'布置家园后，小狗可自动寻路互动。','outfit':'家园宠物支持的原创视觉覆盖层。',
            'supply':'用于探索生活的备用补给。','material':'探索带回的材料。',
            'collectible':'可在图鉴中收藏的探索纪念物。'}[cat],
            category=cat,price=price,unlock_level=level,stackable=True,max_stack=9999,
            footprint=size,interaction_type=interaction,blocks_movement=blocks,
            asset_id=f'furniture/{iid}.svg',effects={'energy':20,'mood':8,'satiety':25} if cat=='food' else {},
            rarity='rare' if iid in ('summit','starfish','mushroom') else 'common')
        color=palette[index%len(palette)]
        if iid=='bed':
            body=f'<rect x="5" y="10" width="86" height="48" rx="15" fill="{color}"/><rect x="12" y="17" width="72" height="34" rx="12" fill="#fff0d6"/><ellipse cx="48" cy="33" rx="22" ry="10" fill="#f4d6ae"/>'
        elif iid=='bowl':
            body='<path d="M13 28 L83 28 L73 54 L23 54 Z" fill="#a3c1be"/><ellipse cx="48" cy="28" rx="35" ry="11" fill="#5d7775"/><ellipse cx="48" cy="28" rx="24" ry="7" fill="#d7af73"/>'
        elif iid in ('sofa','bench'):
            body=f'<rect x="9" y="12" width="78" height="34" rx="9" fill="{color}"/><rect x="5" y="30" width="86" height="26" rx="8" fill="{color}"/><path d="M16 55V62M80 55V62M48 18V43" stroke="#65564c" stroke-width="4"/>'
        elif iid in ('plant','flower','leaf'):
            body='<path d="M32 38H64L59 60H37Z" fill="#c98e72"/><path d="M48 40V12" stroke="#5b8666" stroke-width="5"/><ellipse cx="34" cy="22" rx="16" ry="9" fill="#8bad77"/><ellipse cx="61" cy="16" rx="15" ry="9" fill="#91b88c"/>'
        elif iid=='rug':
            body='<rect x="3" y="5" width="90" height="54" rx="10" fill="#d9b0a2"/><rect x="10" y="12" width="76" height="40" rx="7" fill="none" stroke="#f8e9ce" stroke-width="3"/>'
        elif iid in ('ball','yarn','doll'):
            body=f'<circle cx="48" cy="33" r="24" fill="{color}"/><path d="M26 24L70 43M28 46L68 20" stroke="#fff1da" stroke-width="5"/>'
        else:
            body=f'<rect x="14" y="12" width="68" height="40" rx="8" fill="{color}"/><path d="M22 53V61M74 53V61M24 24H72M24 34H65" stroke="#796b5e" stroke-width="3"/>'
        folder=ROOT/'furniture';folder.mkdir(parents=True,exist_ok=True)
        (folder/f'{iid}.svg').write_text(f'<svg xmlns="http://www.w3.org/2000/svg" width="96" height="64" viewBox="0 0 96 64"><g stroke="#6d665d" stroke-width="1.2" stroke-linejoin="round">{body}</g></svg>',encoding='utf-8')
    write('catalogs/items.json', items)
    maps=[('home_room','小狗的家','room',1,['leaf']),('home_garden','花园草地','garden',1,['leaf','flower','seed']),
          ('forest','松风森林','forest',5,['wood','pinecone','mushroom']),('beach','贝壳海岸','beach',10,['shell','starfish','driftwood']),
          ('snow_mountain','晴雪山谷','snow',15,['crystal','summit'])]
    for mid,name,theme,level,drops in maps:
        w,h=24,18
        collision=[[int(x in (0,w-1) or y in (0,h-1)) for x in range(w)] for y in range(h)]
        decorations=[]
        if theme!='room':
            for x,y in [(4,4),(8,5),(15,4),(19,6),(5,11),(18,12)]:
                collision[y][x]=1;decorations.append(dict(x=x,y=y,kind='tree' if theme in ('garden','forest') else 'rock'))
        ground=[['path' if x in (11,12) or y in (9,10) else theme for x in range(w)] for y in range(h)]
        target='home_garden' if mid=='home_room' else 'home_room'
        portals=[dict(id='door',x=12,y=16,target_map=target,target_spawn='entrance')]
        if mid=='home_garden':portals.append(dict(id='world',x=22,y=9,target_map='world',target_spawn='entrance'))
        write(f'maps/{mid}.json',dict(map_id=mid,name=name,theme=theme,width=w,height=h,tile_size=32,
              unlock_level=level,required_seconds=1500,drops=drops,
              layers=dict(ground=ground,collision=collision,decoration=decorations),
              spawn_points=[dict(id='entrance',x=12,y=14)],portals=portals,
              gathering=[dict(id=f'{mid}-{i}',x=x,y=y,item_id=drops[i%len(drops)],kind='chest' if i==2 else 'gather')
                         for i,(x,y) in enumerate([(6,8),(17,9),(20,14)])] if theme!='room' else []))
    write('catalogs/scenes.json',[dict(scene_id=str(i),name=name,icon='●',color=palette[i%5],minutes=25,noise='off',behavior='work')
          for i,name in enumerate(['学习','工作','科研','编程','阅读','写作','运动','其他'])])
    write('catalogs/unlocks.json',{'forest':5,'beach':10,'snow_mountain':15,'garden_extension':10,'title':20})
    folder=ROOT/'audio';folder.mkdir(exist_ok=True)
    for name in ('white','rain','brown'):
        rng=random.Random(42);previous=0;samples=[]
        for i in range(22050*4):
            value=rng.uniform(-1,1)
            if name=='brown':previous=max(-1,min(1,previous*.98+value*.12));value=previous
            elif name=='rain':value=(value+previous)/2;previous=value
            samples.append(struct.pack('<h',int(value*7500)))
        with wave.open(str(folder/f'{name}.wav'),'wb') as f:
            f.setnchannels(1);f.setsampwidth(2);f.setframerate(22050);f.writeframes(b''.join(samples))


if __name__=='__main__':
    main()
