"""Exercise the real GIF browser without AI or user profile writes."""
import copy
from pathlib import Path
import unittest
import _ctx
from PyQt6.QtWidgets import QApplication
from smartpet import assets,config
from smartpet.asset_gallery import AssetGallery


class GallerySmoke(unittest.TestCase):
    def test_role_filters_preview_refresh_and_cleanup(self):
        qapp=QApplication.instance() or QApplication([])
        cfg=copy.deepcopy(config.DEFAULT_CONFIG)
        gallery=AssetGallery(assets.AssetIndex(),cfg)
        gallery.show();qapp.processEvents()
        try:
            for role,count in (('xiaobai',243),('xiaojimao',137),('duo',115)):
                gallery.character.setCurrentIndex(gallery.character.findData(role));qapp.processEvents()
                self.assertEqual(gallery.grid.count(),count)
                self.assertTrue(gallery.movie and gallery.movie.isValid())
                self.assertEqual(gallery.grid.item(0).data(256)['character'],role)
            gallery.action.setCurrentIndex(1);qapp.processEvents()
            self.assertGreater(gallery.grid.count(),0)
            self.assertLess(gallery.grid.count(),115)
            gallery.refresh();qapp.processEvents()
            self.assertTrue(gallery.movie.isValid())
            gallery.character.setCurrentIndex(gallery.character.findData('xiaobai'))
            gallery.action.setCurrentIndex(0);qapp.processEvents()
            target=Path(_ctx.TEST_ROOT)/'asset-gallery-light.png'
            self.assertTrue(gallery.grab().save(str(target)))
        finally:
            gallery.close();qapp.processEvents()
        self.assertIsNone(gallery.movie)


if __name__=='__main__':unittest.main(verbosity=2)
