"""Forward only the CM5 long press to the packaged R9 power handler."""
import os, re, runpy, sys, time, fcntl, struct
from pathlib import Path

def dispatch(ev, package):
    if ev[2:] != (1, 657, 1):
        return False
    return package['handle_event'](ev)

def main(name, test=False):
    if not re.fullmatch('event[0-9]+',name):
        raise ValueError(name)
    p=runpy.run_path('/usr/lib/uconsole-cm5-suspend/power-button')
    if not p['package_kernel']() or 'uconsole_suspend.manual' in Path('/proc/cmdline').read_text().split():
        return
    assert (p['SHORT_PRESS'],p['LONG_PRESS'])==(656,657)
    with open('/dev/input/'+name,'rb',buffering=0) as f:
        dev=os.fstat(f.fileno()).st_rdev
        path=(Path('/sys/dev/char')/f'{os.major(dev)}:{os.minor(dev)}'/'device').resolve(strict=True)
        if 'axp221-pek' not in path.parts or (path/'name').read_text().strip()!='axp20x-pek':
            raise RuntimeError('Unexpected input')
        fcntl.ioctl(f,p['EVIOCSCLOCKID'],struct.pack('@i',time.CLOCK_MONOTONIC))
        print('AXP228 long press ready',flush=True)
        if test: return
        fmt=p['INPUT_EVENT']
        while raw:=f.read(fmt.size):
            if dispatch(fmt.unpack(raw),p): break

if __name__=='__main__':
    main(sys.argv[1], sys.argv[2:]==['--check'])
