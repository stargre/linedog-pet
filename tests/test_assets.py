"""Character ownership, fallback, rotation and exceptional shared interactions."""
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import _ctx
from smartpet import assets


class CharacterAssets(unittest.TestCase):
    def test_real_assets_stay_in_character_for_every_normal_action(self):
        index=assets.AssetIndex()
        for character in ('xiaobai','xiaojimao'):
            for action in assets.ACTIONS:
                with self.subTest(character=character,action=action):
                    for _ in range(12):
                        path=Path(index.resolve_own(action,character))
                        self.assertTrue(path.is_file())
                        self.assertEqual(path.parent.parent.name,character)
                        if action not in assets.FIXED_GIFS:
                            self.assertEqual(Path(index.resolve(action,character)).parent.parent.name,character)
        for action in assets.ACTIONS:
            self.assertEqual(Path(index.resolve(action,'duo')).parent.parent.name,'shared')

    def test_special_interactions_and_custom_character(self):
        index=assets.AssetIndex()
        for character in ('xiaobai','xiaojimao'):
            for action,name in assets.FIXED_GIFS.items():
                path=Path(index.resolve(action,character))
                self.assertEqual(path.parent.parent.name,'shared')
                self.assertEqual(path.name,name)
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder)
            for char,action in (('my_pet','idle'),('xiaobai','idle'),('shared','pickup')):
                target=root/char/action;target.mkdir(parents=True)
                (target/('举起来.gif' if char=='shared' else 'test.gif')).write_bytes(b'fixture')
            with patch.object(assets,'PETS_DIRS',[folder]):
                isolated=assets.AssetIndex()
                self.assertEqual(Path(isolated.resolve('pickup','my_pet')).parent.parent.name,'my_pet')
                self.assertEqual(isolated.resolve('idle','xiaojimao'),'')
                self.assertEqual(Path(isolated.resolve('unknown','my_pet')).parent.parent.name,'my_pet')

    def test_rotation_exhausts_pool_before_repeating_and_refreshes(self):
        index=assets.AssetIndex()
        pool=index._by[('xiaobai','idle')]
        first=[index.resolve_own('idle','xiaobai') for _ in pool]
        second=[index.resolve_own('idle','xiaobai') for _ in pool]
        self.assertEqual(set(first),set(pool));self.assertEqual(len(first),len(set(first)))
        self.assertEqual(set(second),set(pool));self.assertNotEqual(first[-1],second[0])
        index.refresh();self.assertEqual(index._remaining,{})

    def test_reclassified_files_keep_original_bytes_and_role_counts(self):
        report=json.loads((Path(_ctx.ROOT)/'docs/ASSET_CLASSIFICATION.json').read_text(encoding='utf-8'))
        root=Path(_ctx.ROOT)/'assets/pets'
        for char,count in report['counts'].items():
            self.assertEqual(len(list((root/char).rglob('*.gif'))),count)
        for move in report['moves']:
            self.assertFalse((root/move['source']).exists(),move['source'])
            self.assertEqual(hashlib.sha256((root/move['destination']).read_bytes()).hexdigest(),move['sha256'])


if __name__=='__main__':unittest.main()
