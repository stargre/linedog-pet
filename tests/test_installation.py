"""Bootstrap and storage migration checks without modifying real user profiles."""
import importlib.util
from contextlib import closing
import os
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest import mock
import _ctx
from smartpet import config

spec=importlib.util.spec_from_file_location('linedog_launcher',Path(_ctx.ROOT)/'run.py')
launcher=importlib.util.module_from_spec(spec);spec.loader.exec_module(launcher)


class InstallationTests(unittest.TestCase):
    def test_layout_and_source_resources_are_independent_of_working_directory(self):
        launcher.check_layout()
        self.assertEqual(Path(config.APP_DIR),Path(_ctx.ROOT)/'assets')
        self.assertEqual(Path(config.EXE_DIR),Path(_ctx.ROOT))
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(RuntimeError):launcher.check_layout(Path(tmp))

    def test_bootstrap_uses_local_environment_and_propagates_install_failure(self):
        with tempfile.TemporaryDirectory(prefix='安装 with spaces ') as tmp:
            root=Path(tmp)
            with mock.patch.object(launcher.venv,'EnvBuilder') as builder, mock.patch.object(launcher,'ready',side_effect=[False,True]), mock.patch.object(launcher.subprocess,'run') as call:
                python=launcher.setup(root)
                builder.return_value.create.assert_called_once_with(root/'.venv')
                args=call.call_args.args[0]
                self.assertEqual(args[0],str(python));self.assertEqual(args[-1],str(root/'requirements/runtime.txt'))
                self.assertTrue(call.call_args.kwargs['check'])

    def test_migration_captures_wal_and_keeps_existing_destination(self):
        with tempfile.TemporaryDirectory() as tmp:
            old=Path(tmp)/'old';new=Path(tmp)/'new';old.mkdir();new.mkdir()
            db=sqlite3.connect(old/'life.db')
            try:
                db.execute('PRAGMA journal_mode=WAL');db.execute('CREATE TABLE proof(value TEXT)')
                db.execute("INSERT INTO proof VALUES('committed WAL record')");db.commit()
                (old/'config.json').write_text('{"old":true}',encoding='utf-8')
                (new/'config.json').write_text('{"current":true}',encoding='utf-8')
                with mock.patch.dict(os.environ,{},clear=True), mock.patch.object(config,'_data_migrated',False), mock.patch.object(config,'_stable_data_dir',return_value=str(new)), mock.patch.object(config,'_legacy_data_dirs',return_value=[str(old)]):
                    config._migrate_legacy_data()
                with closing(sqlite3.connect(new/'life.db')) as restored:
                    self.assertEqual(restored.execute('SELECT value FROM proof').fetchone()[0],'committed WAL record')
                self.assertEqual((new/'config.json').read_text(encoding='utf-8'),'{"current":true}')
                self.assertTrue((old/'life.db').exists());self.assertFalse((new/'life.db-wal').exists())
            finally:db.close()

    def test_unwritable_user_directory_falls_back_to_data_not_source(self):
        with tempfile.TemporaryDirectory() as tmp:
            with mock.patch.dict(os.environ,{},clear=True), mock.patch.object(config,'DATA_ROOT',''), mock.patch.object(config,'EXE_DIR',tmp):
                self.assertEqual(Path(config._stable_data_dir()),Path(tmp)/'data/profile')

    def test_repository_release_and_portable_release_have_predictable_roots(self):
        root=Path(_ctx.ROOT)
        self.assertEqual(Path(config._find_project_root(root/'artifacts/release/LineDogPet')),root)
        with tempfile.TemporaryDirectory() as tmp:
            with mock.patch.object(config.os.path,'isfile',return_value=False):
                self.assertEqual(Path(config._find_project_root(tmp)),Path(tmp))
            with mock.patch.dict(os.environ,{},clear=True), mock.patch.object(config,'DATA_ROOT',''), mock.patch.object(config,'PROJECT_ROOT',tmp), mock.patch.object(config.sys,'frozen',True,create=True):
                self.assertEqual(Path(config._stable_data_dir()),Path(tmp)/'data/profile')

    def test_credential_fallback_and_explicit_profile_isolation(self):
        with mock.patch.object(config,'_stable_data_dir',return_value='new-profile'), mock.patch.dict(os.environ,{'APPDATA':'old-appdata'},clear=True), mock.patch('smartpet.credentials.CredentialVault.read',side_effect=['','existing-key']):
            self.assertEqual(config.read_ai_key(),'existing-key')
        with mock.patch.object(config,'_stable_data_dir',return_value='isolated'), mock.patch.dict(os.environ,{'LINEDOG_DATA_DIR':'isolated','APPDATA':'old-appdata'},clear=True), mock.patch('smartpet.credentials.CredentialVault.read',return_value='') as read:
            self.assertEqual(config.read_ai_key(),'');self.assertEqual(read.call_count,1)


if __name__=='__main__':unittest.main()
