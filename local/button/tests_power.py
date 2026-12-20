"""Essais du bouton AXP228. Aucun événement injecté, aucune action système."""
from pathlib import Path
import runpy
import unittest
from unittest.mock import Mock, patch
import contextlib, io

button = runpy.run_path(str(Path(__file__).with_name('power.py')))
press = button['short_press']
valid = {'User=1000', 'Active=yes', 'Type=wayland', 'LockedHint=no'}

class Marche(unittest.TestCase):
    def setUp(self):
        self.sp = Mock()
        self.sp.run.return_value.returncode = 1
        ctx = patch.dict(press.__globals__, subprocess=self.sp, time=Mock())
        ctx.start()
        self.addCleanup(ctx.stop)
        stdout = contextlib.redirect_stdout(io.StringIO())
        stdout.__enter__()
        self.addCleanup(stdout.__exit__, None, None, None)

    def actions(self):
        return [c.args[0] for c in self.sp.run.call_args_list]

    def test_deux_appuis(self):
        self.sp.check_output.side_effect = ['DSI-2 off','DSI-2 off','DSI-2 on','DSI-2 on']
        press(valid)
        self.assertEqual(self.actions(),[
            ['/usr/bin/wlopm','--on','DSI-2'],
            ['/usr/bin/systemctl','--user','try-restart','uc-veille-auto.service']])
        press(valid)
        self.assertEqual(self.actions()[-1][-1],'/usr/bin/pishutdown')
        self.assertEqual(len(self.actions()),4)

    def test_menu_deja_ouvert(self):
        self.sp.check_output.return_value = 'DSI-2 on'
        self.sp.run.return_value.returncode = 0
        press(valid)
        self.assertEqual([a[0] for a in self.actions()],['/usr/bin/pgrep'])

    def test_aucun_menu_sur_session_verrouillee(self):
        self.sp.check_output.return_value = 'DSI-2 on'
        press((valid-{'LockedHint=no'}) | {'LockedHint=yes'})
        self.assertFalse(self.actions())

    def test_aucune_autre_session(self):
        for k in ('Active=yes','Type=wayland','User=1000'):
            press(valid-{k})
        self.sp.check_output.assert_not_called()
        self.assertFalse(self.actions())

    def test_dalle_absente_ou_bloquee(self):
        self.sp.check_output.return_value = 'HDMI-A-1 on'
        with self.assertRaises(RuntimeError): press(valid)
        self.assertFalse(self.actions())
        self.sp.check_output.return_value = 'DSI-2 off'
        with self.assertRaises(RuntimeError): press(valid)
        self.assertEqual(self.actions(),[['/usr/bin/wlopm','--on','DSI-2']])

    def test_filtre_de_reprise(self):
        guard = button['blocked']
        marker = Mock()
        with patch.dict(guard.__globals__,flag=marker):
            marker.read_text.return_value = 'sleep'
            self.assertTrue(guard(9000000000))
            marker.read_text.return_value = '1000000000'
            self.assertTrue(guard(2199999999))
            self.assertFalse(guard(2200000000))
if __name__ == '__main__': unittest.main()
