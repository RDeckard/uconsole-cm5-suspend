#!/usr/bin/python3 -I
"""Listen only to the AXP228 power button on the CM5 test kernel."""
from pathlib import Path
import fcntl, os, struct, subprocess, time, sys
event=struct.Struct('@llHHi')
flag=Path('/run/uc-veille/transition')
def blocked(stamp):
    try: state=flag.read_text().strip()
    except FileNotFoundError: return False
    return not state.isdigit() or stamp<int(state)+1_200_000_000
PANEL = 'DSI-2'
WAYLAND = 'wayland-0'

def panel_on():
    lines = subprocess.check_output(
        ['/usr/bin/wlopm'], env=dict(os.environ, WAYLAND_DISPLAY=WAYLAND),
        text=True, timeout=2).splitlines()
    if PANEL + ' off' in lines:
        return False
    if PANEL + ' on' in lines:
        return True
    raise RuntimeError('État de la dalle DSI-2 inconnu')

def short_press(session):
    if not {'User=1000', 'Type=wayland', 'Active=yes'} <= session:
        return
    if not panel_on():
        # Consume this press, including when a menu was already open.
        subprocess.run(['/usr/bin/wlopm', '--on', PANEL],
                       env=dict(os.environ, WAYLAND_DISPLAY=WAYLAND),
                       check=True, timeout=3)
        for _ in range(10):
            if panel_on():
                break
            time.sleep(.1)
        else:
            raise RuntimeError('La dalle est restée éteinte')
        print('Power button: display on', flush=True)
        # AXP228 is separate from the Wayland seat. Start a fresh inactivity
        # interval, leaving the independent suspend blocker untouched.
        subprocess.run(['/usr/bin/systemctl', '--user', 'try-restart',
                        'uc-veille-auto.service'], check=True, timeout=10)
        return
    if 'LockedHint=no' not in session:
        return
    if subprocess.run(['/usr/bin/pgrep','-u',str(os.getuid()),'-x','pishutdown'],
                      stdout=subprocess.DEVNULL).returncode == 1:
        print('Power menu requested', flush=True)
        subprocess.run(['/usr/bin/systemd-run','--user','--quiet','--collect',
                        '--unit=uc-menu-arret','--setenv=WAYLAND_DISPLAY='+WAYLAND,
                        '--setenv=GDK_BACKEND=wayland','/usr/bin/pishutdown'],
                       check=True, timeout=4)

def run():
    for _ in range(50):
        entries=[p.parent.parent for p in Path('/sys/class/input').glob('event*/device/name') if p.read_text().strip()=='axp20x-pek' and 'axp221-pek' in p.resolve().parts]
        if len(entries)==1: break
        time.sleep(.2)
    else: raise RuntimeError('AXP228 absent')
    p=entries[0]
    if os.getuid()!=1000 or os.geteuid()!=1000:
        raise RuntimeError("Ce bouton doit tourner sous le compte du bureau")
    if len(sys.argv)!=2 or (sys.argv[1]!='--check' and sys.argv[1]!='/dev/input/'+p.name):
        raise RuntimeError("Seul le bouton AXP228 est autorisé")
    with open('/dev/input/'+p.name,'rb',buffering=0) as f:
        # Validate the opened device before reading a single event.
        dev=os.fstat(f.fileno()).st_rdev
        name=Path('/sys/dev/char')/f'{os.major(dev)}:{os.minor(dev)}'/'device/name'
        if name.read_text().strip()!='axp20x-pek' or 'axp221-pek' not in name.resolve().parts:
            raise RuntimeError('Périphérique inattendu')
        fcntl.ioctl(f,0x400445A0,struct.pack('@i',time.CLOCK_MONOTONIC))
        print('AXP228 ready',flush=True)
        if '--check' in sys.argv: return
        previous=0
        while raw:=f.read(event.size):
            sec,usec,kind,code,value=event.unpack(raw)
            if (kind,code,value)!=(1,656,1): continue
            stamp=sec*1000000000+usec*1000
            if blocked(stamp) or stamp-previous<1_200_000_000: continue
            previous=stamp
            desktop=subprocess.run(['/usr/bin/loginctl','show-user','1000','-p','Display','--value'],capture_output=True,text=True).stdout.strip()
            if not desktop: continue
            sess=subprocess.run(['/usr/bin/loginctl','show-session',desktop,'-p','Active','-p','LockedHint','-p','Type','-p','User'],capture_output=True,text=True)
            try:
                short_press(set(sess.stdout.splitlines()))
            except (OSError, RuntimeError, subprocess.SubprocessError) as exc:
                print('Power button:', exc, file=sys.stderr, flush=True)
if __name__=='__main__':
    if os.uname().release!='7.3.7-uconsole-cm5-suspend' or 'uconsole_suspend.manual' in Path('/proc/cmdline').read_text():
        sys.exit(0)
    run()
