from .protocol import ACTIONS


class RemoteActionMapper:
    animations = {"poke":"hop","hug":"relax","kiss":"happy","pet":"pet","feed":"eat","letter":"paper"}

    @classmethod
    def animation(cls, action, assets, character):
        if action not in ACTIONS:
            raise ValueError("非法动作")
        name = cls.animations[action]
        # AssetIndex itself provides character/shared fallback using real GIF paths.
        return name if assets.resolve(name,character) else "idle"
