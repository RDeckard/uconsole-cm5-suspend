#!/usr/bin/python3 -I
"""Keep CM5 RTC polling from tripping systemd service watchdogs in deep sleep."""
import fcntl
import os
from pathlib import Path
import re
import subprocess
import sys
import time

RUN = Path('/run')
HERE = '/usr/local/lib/uc-veille/reprise.py'
BUS = ['/usr/bin/busctl', '--system', '--timeout=3s']
PROP = ['org.freedesktop.systemd1', '/org/freedesktop/systemd1',
        'org.freedesktop.systemd1.Manager', 'ServiceWatchdogs']
KERNEL = '7.3.7-uconsole-cm5-suspend'
EXPECTED = {'systemd-' + name + '.service' for name in
            ('journald', 'logind', 'timesyncd', 'udevd')}


def call(args):
    return subprocess.check_output(args, timeout=6, text=True).strip()


def enabled():
    result = call(BUS + ['get-property'] + PROP)
    if result not in ('b true', 'b false'):
        raise RuntimeError('État des watchdogs non reconnu')
    return result == 'b true'


def switch(on):
    call(BUS + ['set-property'] + PROP + ['b', 'true' if on else 'false'])
    if enabled() != on:
        raise RuntimeError('Échec de la bascule des watchdogs logiciels')


def cm5():
    return (os.uname().release == KERNEL and
            'Raspberry Pi Compute Module 5 Lite' in Path('/proc/device-tree/model').read_text() and
            '[deep]' in Path('/sys/power/mem_sleep').read_text())


def watched():
    # ServiceWatchdogs is manager-wide. Leave other installations untouched.
    cmd = ['/usr/bin/systemctl', '--system', '--no-pager']
    rows = call(cmd + ['list-units', '--plain', '--no-legend',
                       '--type=service', '--state=active,activating,reloading'])
    names = [row.split()[0] for row in rows.splitlines() if row.strip()]
    if not names:
        raise RuntimeError('Aucun service détecté')
    props = call(cmd + ['show', '--property=Id,WatchdogUSec', '--'] + names)
    found = set()
    for block in props.split('\n\n'):
        fields = dict(line.split('=', 1) for line in block.splitlines())
        if fields['WatchdogUSec'] not in ('0', 'infinity'):
            found.add(fields['Id'])
    return found


def arm(cycle, marker):
    # This independent timer runs only for this invocation. It does not wake
    # the CM5. If already due on resume, defer to PID 1's expired timers first.
    unit = 'uc-reprise-' + cycle
    call(['/usr/bin/systemd-run', '--quiet', '--collect', '--unit=' + unit,
          '--on-active=45s', '--timer-property=AccuracySec=1s',
          '--property=ConditionPathExists=' + str(marker),
          '--property=Type=oneshot', '--property=Restart=on-failure',
          '--property=RestartSec=3s',
          '/usr/bin/python3', '-IBS', HERE, 'rescue', cycle])
    call(['/usr/bin/systemctl', 'is-active', '--quiet', unit + '.timer'])


def restore(marker, source):
    if not marker.exists():
        return
    if not enabled():
        switch(True)
    marker.unlink()
    print('UC reprise : surveillance des services rétablie (' + source + ').', flush=True)


def transition(phase, cycle):
    if not re.fullmatch('[0-9a-f]{32}', cycle):
        raise ValueError('Identifiant systemd invalide')
    marker = RUN / ('uc-reprise-' + cycle)
    if phase == 'rescue':
        time.sleep(3)
    with (RUN / 'uc-reprise.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        if phase in ('after', 'rescue'):
            restore(marker, phase)
            return
        if phase != 'before':
            raise ValueError(phase)
        if not cm5() or not enabled():
            return
        try:
            services = watched()
        except (OSError, KeyError, ValueError, RuntimeError, subprocess.SubprocessError) as err:
            print('UC reprise : inventaire indisponible, aucun changement.', type(err).__name__, flush=True)
            return
        if 'systemd-logind.service' not in services or not services <= EXPECTED:
            print('UC reprise : périmètre des services différent, aucun changement.', flush=True)
            return
        try:
            arm(cycle, marker)
        except (OSError, subprocess.SubprocessError) as err:
            print('UC reprise : secours indisponible, aucun changement.', type(err).__name__, flush=True)
            return
        marker.touch(mode=0o600, exist_ok=False)
        try:
            switch(False)
        except Exception:
            restore(marker, 'annulation')
            raise
        print('UC reprise : protection anti-expiration pendant la veille, secours armé.', flush=True)


if __name__ == '__main__':
    os.umask(0o077)
    if sys.argv[1:] == ['check']:
        print('CM5 deep', cm5(), 'ServiceWatchdogs', enabled(), 'services', sorted(watched()))
    elif os.geteuid() == 0 and sys.argv[1:] in (['before'], ['after']):
        transition(sys.argv[1], os.environ['INVOCATION_ID'])
    elif os.geteuid() == 0 and len(sys.argv) == 3 and sys.argv[1] == 'rescue':
        transition('rescue', sys.argv[2])
    else:
        sys.exit(2)
