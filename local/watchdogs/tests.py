"""Exercise the actual transition logic without D-Bus writes or real sleep."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import runpy

mod = runpy.run_path(str(Path(__file__).with_name('reprise.py')))
transition = mod['transition']
ns = transition.__globals__
A, B = '1'*32, '2'*32

class Test(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.state = True
        self.operations = []
        self.failure = None
        self.s = set(mod['EXPECTED'])
        self.hw = True
        self.m = patch.dict(ns, RUN=self.root, cm5=lambda: self.hw,
                            watched=lambda:self.s, call=self.call)
        self.m.start()
        self.addCleanup(self.m.stop)
        t = patch('time.sleep', lambda _: None)
        t.start()
        self.addCleanup(t.stop)

    def call(self,args):
        if args[0]=='/usr/bin/systemd-run':
            assert '--on-active=45s' in args and '--collect' in args
            assert args[-2:] == ['rescue', A] and '--timer-property=AccuracySec=1s' in args
            assert '--property=ConditionPathExists='+str(self.root/('uc-reprise-'+A)) in args
            self.operations.append('arm')
            if self.failure=='arm':
                raise OSError()
            return ''
        if args[0]=='/usr/bin/systemctl':
            assert args[1]=='is-active'
            self.operations.append('armed')
            return ''
        assert args[:3]==mod['BUS'] and args[4:8]==mod['PROP']
        if args[3]=='get-property':
            return 'b '+str(self.state).lower()
        assert args[3]=='set-property' and args[-2]=='b'
        self.state=args[-1]=='true'
        self.operations.append(self.state)
        if self.failure==str(self.state):
            self.failure=None
            raise OSError()

    def test_suspend_resume(self):
        transition('before',A)
        self.assertEqual(self.operations,['arm','armed',False])
        transition('after',A)
        transition('after',A)
        transition('rescue',A)
        self.assertEqual(self.operations,['arm','armed',False,True])
        self.assertFalse(any(self.root.glob('uc-reprise-*')))

    def test_post_when_pre_refused(self):
        transition('after',A)
        self.assertEqual(self.operations,[])

    def test_external_policy(self):
        self.state=False
        transition('before',A)
        transition('after',A)
        self.assertFalse(self.state)
        self.assertEqual(self.operations,[])

    def test_unrelated_service(self):
        self.s.add('other.service')
        transition('before',A)
        self.assertEqual(self.operations,[])

    def test_other_kernel(self):
        self.hw=False
        transition('before',A)
        self.assertEqual(self.operations,[])

    def test_rescue_and_old_timer(self):
        transition('before',A)
        transition('rescue',B)
        self.assertFalse(self.state)
        transition('rescue',A)
        self.assertTrue(self.state)

    def test_arm_failure(self):
        self.failure='arm'
        transition('before',A)
        self.assertEqual(self.operations,['arm'])
        self.assertTrue(self.state)

    def test_partial_write(self):
        self.failure='False'
        with self.assertRaises(OSError):
            transition('before',A)
        self.assertTrue(self.state)

    def test_recovery_retry(self):
        transition('before',A)
        self.failure='True'
        with self.assertRaises(OSError):
            transition('after',A)
        transition('rescue',A)
        self.assertTrue(self.state)
        self.assertFalse(any(self.root.glob('uc-reprise-*')))

    def test_refuse_bad_invocation(self):
        with self.assertRaises(ValueError):
            transition('before','../etc')

    def test_offline_inventory(self):
        with patch.dict(ns,call=lambda args: 'a.service xyz' if 'list-units' in args else
                        'WatchdogUSec=3min\nId=systemd-logind.service\n\nWatchdogUSec=0\nId=a.service'):
            self.assertEqual(mod['watched'](),{'systemd-logind.service'})

if __name__=='__main__': unittest.main()
