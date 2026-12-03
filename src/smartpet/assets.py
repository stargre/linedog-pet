# -*- coding: utf-8 -*-
"""
素材管理（文件夹约定，方便后续维护更新）：

素材全部放在 pets/<角色>/<动作>/*.gif，例如：
    pets/xiaobai/idle/无聊.gif
    pets/xiaobai/happy/开心.gif
    pets/xiaojimao/eat/吃饭.gif
新增/更换素材时，只要把 GIF 丢进对应角色的对应动作文件夹即可，无需改代码。

双狗素材放在 pets/shared/<动作>/，仅供双狗模式和明确的特殊互动使用。
单狗日常待机、走路、吃饭、工作等只在当前角色目录内轮转；缺动作时
回退同角色近似动作或其他现有素材，不借用另一只狗或共享池。
抱起、画圈、追逐保留 FIXED_GIFS 对应的双狗招牌互动；自定义角色不参与。
每个动作池洗牌后逐张使用，一轮耗尽再洗牌，避免刚播过的图立即重复。
索引只保存路径，QMovie 仍由播放时创建；音效机制保持不变。
"""
import os
import math
import struct
import wave
import tempfile
import random

from . import config

PETS_DIR = os.path.join(config.APP_DIR, "pets")
# 打包 onefile 后 APP_DIR 是临时解压目录，自定义角色需持久化到 exe 同级目录
PETS_DIRS = [PETS_DIR]
if config.EXE_DIR != config.APP_DIR:
    PETS_DIRS.append(os.path.join(config.EXE_DIR, "pets"))
SOUNDS_DIR = os.path.join(config.APP_DIR, "sounds")
CURSOR_DIR = os.path.join(config.APP_DIR, "cursor")
DEFAULT_CHAR = "xiaobai"
# 「小白和小鸡毛」：特殊默认角色，任何动作都始终播放“双狗同框”共享池素材
DUO_CHAR = "duo"
# 内置默认角色（不可删除/改名；不出现在自定义角色里）
BUILTIN_CHARS = ("xiaobai", "xiaojimao", DUO_CHAR)
# 双狗共享池目录名（保留字，不会被当作角色出现在设置里）
SHARED_DIR = "shared"
# 手势招牌动作 -> pets/shared/<动作>/ 下固定播放的文件名（不随机、不分角色）
FIXED_GIFS = {
    "pickup": "举起来.gif",   # 长按抱起/拖拽
    "spin": "转圈.gif",       # 按住鼠标画圈
    "chase": "啦啦啦.gif",    # 快甩鼠标：两只狗一起跑（原狂奔图只有小白）
}
FIXED_ACTION_FOLDERS = {"chase": "walk"}

# 动作清单（= 可用的动作文件夹名；也是 pet.py 传入的动作 key）
ACTIONS = [
    "idle",      # 发呆/待机
    "happy",     # 开心
    "pet",       # 摸头
    "chin",      # 挠下巴
    "pickup",    # 抱起来
    "spin",      # 转圈
    "hop",       # 蹦跳/呼唤
    "sleep",     # 睡觉
    "deep",      # 蜷成一团深睡
    "walk",      # 走路
    "chase",     # 追球
    "scared",    # 受惊
    "nervous",   # 紧张踱步
    "relax",     # 放松趴着
    "groom",     # 舔毛/小动作
    "eat",       # 吃东西
    "paper",     # 接收信息/发现
    "work",      # 陪写代码
    "peek",      # 探头
    "play",      # 玩耍
    "hide",      # 躲起来
]

# 动作缺素材时的视觉近似回退链（按顺序尝试，最后统一兜底 idle）
ACTION_FALLBACK = {
    "idle": [],
    "happy": ["idle"],
    "pet": ["happy", "idle"],
    "chin": ["groom", "happy", "idle"],
    "pickup": ["hop", "happy", "idle"],
    "spin": ["play", "happy", "idle"],
    "hop": ["happy", "idle"],
    "sleep": ["idle"],
    "deep": ["sleep", "idle"],
    "walk": ["idle"],
    "chase": ["walk", "idle"],
    "scared": ["nervous", "idle"],
    "nervous": ["scared", "idle"],
    "relax": ["groom", "idle"],
    "groom": ["relax", "idle"],
    "eat": ["happy", "idle"],
    "paper": ["work", "idle"],
    "work": ["idle"],
    "peek": ["play", "idle"],
    "play": ["happy", "idle"],
    "hide": ["scared", "idle"],
}


class AssetIndex:
    """按 pets/<角色>/<动作> 文件夹组织的 GIF 索引。"""

    def __init__(self):
        self._by = {}        # (角色, 动作) -> [gif路径...]
        self._shared = {}    # 动作 -> [双狗共享 gif 路径...]
        self._chars = []     # 实际存在的角色（不含 shared）
        self._remaining = {} # (角色, 动作) -> 本轮尚未播放的路径
        self._last = {}      # (角色, 动作) -> 上次选中的路径，避免连播同一张
        self._scan()

    def _scan(self):
        for pets_dir in PETS_DIRS:
            if not os.path.isdir(pets_dir):
                continue
            for ch in sorted(os.listdir(pets_dir)):
                cdir = os.path.join(pets_dir, ch)
                if not os.path.isdir(cdir):
                    continue
                if ch == SHARED_DIR:
                    bucket = self._shared
                    key_is_action = True
                else:
                    if ch in self._chars:
                        continue  # 已从前一个目录扫到，跳过
                    self._chars.append(ch)
                    bucket = self._by
                    key_is_action = False
                for act in sorted(os.listdir(cdir)):
                    adir = os.path.join(cdir, act)
                    if not os.path.isdir(adir):
                        continue
                    gifs = [os.path.join(adir, f) for f in sorted(os.listdir(adir))
                            if f.lower().endswith(".gif")]
                    if gifs:
                        key = act if key_is_action else (ch, act)
                        if key not in bucket:
                            bucket[key] = gifs

    def refresh(self):
        """添加/删除自定义角色后重新扫描素材目录。"""
        self._by.clear()
        self._shared.clear()
        self._chars.clear()
        self._last.clear()
        self._remaining.clear()
        self._scan()

    # ---- 供面板/诊断查看 ----
    def characters(self):
        return list(self._chars)

    def char_display_pairs(self):
        """设置面板用的角色列表：[(显示名, 角色id)]。

        内置角色显示中文名且排前面，自定义角色按文件夹名排序在后。
        """
        builtin = [("小白", "xiaobai"), ("小鸡毛", "xiaojimao"),
                   ("小白和小鸡毛", DUO_CHAR)]
        custom = sorted((ch, ch) for ch in self._chars
                        if ch not in BUILTIN_CHARS and ch != SHARED_DIR)
        return builtin + custom

    def has_character(self, name):
        return name in BUILTIN_CHARS or name in self._chars

    def is_custom(self, name):
        """是否为用户自定义角色（内置角色不允许删除/改名）。"""
        return (name not in BUILTIN_CHARS and name != SHARED_DIR
                and name in self._chars)

    def action_counts(self, character):
        """该角色自己文件夹里每个动作的 gif 数量：{动作: 数量}（不含 shared 池）。"""
        return {a: len(v) for (c, a), v in self._by.items() if c == character}

    def _has_any(self, character):
        return any(k[0] == character for k in self._by)

    def actions(self, char=DEFAULT_CHAR):
        return sorted(a for (c, a) in self._by if c == char)

    def action_count(self, char, action):
        return len(self._by.get((char, action), ()))

    def shared_count(self, action):
        return len(self._shared.get(action, ()))

    def catalog(self, character):
        """图库与统计复用实际扫描结果，duo 映射为同框素材。"""
        if character == DUO_CHAR:
            return [dict(character=DUO_CHAR,action=a,path=p)
                    for a,paths in sorted(self._shared.items()) for p in paths]
        return [dict(character=character,action=a,path=p)
                for (c,a),paths in sorted(self._by.items()) if c==character for p in paths]

    def _shared_for(self, action):
        """该动作的双狗池；为空时沿回退链找视觉近似的双狗图。"""
        pool = self._shared.get(action)
        if pool:
            return pool
        for a in ACTION_FALLBACK.get(action, []):
            if self._shared.get(a):
                return self._shared[a]
        return None

    def _choose(self, pool, character, action):
        if not pool:
            return None
        key = (character, action)
        bag = self._remaining.get(key)
        if not bag:
            bag = list(pool)
            random.shuffle(bag)
            if len(bag) > 1 and bag[-1] == self._last.get(key):
                bag[0], bag[-1] = bag[-1], bag[0]
            self._remaining[key] = bag
        pick = bag.pop()
        self._last[key] = pick
        return pick

    def _pick(self, char, action):
        return self._choose(self._by.get((char, action)), char, action)

    def _chain(self, char, action):
        for candidate in dict.fromkeys([action] + ACTION_FALLBACK.get(action, ["idle"])):
            path = self._pick(char, candidate)
            if path:
                return path
        return None

    def resolve(self, action, character=DEFAULT_CHAR):
        """单狗只选本角色；双狗模式和内置招牌互动才可使用 shared。"""
        if character == DUO_CHAR:
            return self._resolve_duo(action)
        if character in (DEFAULT_CHAR, "xiaojimao"):
            fixed = FIXED_GIFS.get(action)
            if fixed:
                for pets_dir in PETS_DIRS:
                    path = os.path.join(pets_dir, SHARED_DIR, FIXED_ACTION_FOLDERS.get(action,action), fixed)
                    if os.path.isfile(path):
                        return path
        return self.resolve_own(action, character)

    def resolve_own(self, action, character=DEFAULT_CHAR):
        """回退严格限制在同角色内；空的自定义角色保留原有小白占位。"""
        path = self._chain(character, action)
        if not path:
            pool = [g for (char, _), values in self._by.items()
                    if char == character for g in values]
            path = self._choose(pool, character, "__fallback__")
        if not path and character not in BUILTIN_CHARS and not self._has_any(character):
            path = self._chain(DEFAULT_CHAR, "idle")
        return path or ""

    def _resolve_duo(self, action):
        """双狗模式只播放 shared；没有对应动作时借同框池的近似动作。"""
        pool = self._shared_for(action)
        if not pool:
            pool = [g for values in self._shared.values() for g in values]
        return self._choose(pool, DUO_CHAR, action) or ""



# ---------------------------------------------------------------- 音效

def _tone(fr, dur, f0, f1=None, vol=0.4, arch=False, harmonics=()):
    """生成一段带包络的正弦音（可加泛音、可选拱形音高，用于模仿喵叫）。"""
    n = int(fr * dur)
    out = []
    for i in range(n):
        frac = i / max(1, n - 1)
        if arch:
            freq = f0 + (f1 or 0) * math.sin(math.pi * frac)
        else:
            freq = f0 + ((f1 or f0) - f0) * frac
        env = min(1.0, i / (fr * 0.008))
        env *= math.exp(-1.6 * frac)
        val = math.sin(2 * math.pi * freq * i / fr)
        for mul, amp in harmonics:
            val += amp * math.sin(2 * math.pi * freq * mul * i / fr)
        # 结尾 8ms 淡入零，防止爆音
        if i > n - fr * 0.008:
            env *= (n - i) / (fr * 0.008)
        out.append(vol * env * val)
    return out


def _silence(fr, dur):
    return [0.0] * int(fr * dur)


def _write_wav(path, samples, fr=22050):
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(fr)
        frames = bytearray()
        for s in samples:
            v = int(max(-1.0, min(1.0, s)) * 30000)
            frames += struct.pack("<h", v)
        w.writeframes(bytes(frames))


class SoundManager:
    """合成并播放极短音效；静音开关即时生效。"""
    def __init__(self, enabled=True):
        self.enabled = enabled
        self._dir = os.path.join(tempfile.gettempdir(), "smartpet_sounds")
        self._ready = False
        self._winsound = None
        try:
            import winsound
            self._winsound = winsound
        except Exception:
            pass

    def set_enabled(self, on):
        self.enabled = on

    def _ensure(self):
        if self._ready:
            return
        self._ready = True
        if not self._winsound:
            return
        try:
            os.makedirs(self._dir, exist_ok=True)
            fr = 22050
            recipes = {
                # 小狗叫：两声短促的下滑音
                "bark.wav": (_tone(fr, 0.05, 430, 300, 0.5, harmonics=((2, .25),))
                            + _silence(fr, 0.015)
                            + _tone(fr, 0.10, 280, 170, 0.55, harmonics=((2, .3),))),
                # 猫叫：拱形音高 + 轻微颤音感
                "meow.wav": _tone(fr, 0.24, 620, 360, 0.32, arch=True,
                                  harmonics=((2, .12),)),
                # 风铃声（整点 / 转圈）
                "chime.wav": (_tone(fr, 0.10, 880, 880, 0.28,
                                    harmonics=((2.01, .2), (3, .08)))
                            + _silence(fr, 0.02)
                            + _tone(fr, 0.18, 1318, 1318, 0.22,
                                    harmonics=((2.01, .15),))),
                # 啾（呼唤回应）
                "chirp.wav": (_tone(fr, 0.06, 700, 1150, 0.3)
                            + _silence(fr, 0.02)
                            + _tone(fr, 0.07, 760, 1250, 0.28)),
                # 小声哼唧（高负载/害怕）
                "whine.wav": _tone(fr, 0.30, 430, 250, 0.2,
                                   harmonics=((2, .1),)),
                # 吃饭吧唧嘴（两声闷短音）
                "munch.wav": _tone(fr, 0.05, 240, 160, 0.35)
                            + _silence(fr, 0.05)
                            + _tone(fr, 0.05, 220, 150, 0.35),
            }
            for name, samples in recipes.items():
                p = os.path.join(self._dir, name)
                if not os.path.exists(p):
                    _write_wav(p, samples, fr)
        except Exception:
            pass

    def play(self, name):
        if not self.enabled or not self._winsound:
            return
        self._ensure()
        # 用户自定义音效优先：sounds/<name>.wav（例如自定义 bark.wav 取代合成狗叫）
        custom = os.path.join(SOUNDS_DIR, name + ".wav")
        p = custom if os.path.exists(custom) else os.path.join(self._dir, name + ".wav")
        if not os.path.exists(p):
            return
        try:
            ws = self._winsound
            ws.PlaySound(p, ws.SND_FILENAME | ws.SND_ASYNC | ws.SND_NODEFAULT)
        except Exception:
            pass

    @staticmethod
    def has_custom_sound():
        return os.path.exists(os.path.join(SOUNDS_DIR, "bark.wav"))
