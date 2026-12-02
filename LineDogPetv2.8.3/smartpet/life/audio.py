"""Optional local synthesized noise, using Qt audio and no network."""
from PyQt6.QtCore import QUrl


class NoisePlayer:
    def __init__(self,parent,resources):
        self.parent,self.resources=parent,resources;self.effect=None;self.volume=.25

    def select(self,name):
        if self.effect:self.effect.stop()
        if name=='off':return
        from PyQt6.QtMultimedia import QSoundEffect
        if self.effect is None:self.effect=QSoundEffect(self.parent)
        self.effect.setSource(QUrl.fromLocalFile(str(self.resources/'audio'/f'{name}.wav')))
        self.effect.setLoopCount(QSoundEffect.Loop.Infinite.value);self.effect.setVolume(self.volume);self.effect.play()

    def set_volume(self,value):
        self.volume=max(0,min(100,value))/100
        if self.effect:self.effect.setVolume(self.volume)
