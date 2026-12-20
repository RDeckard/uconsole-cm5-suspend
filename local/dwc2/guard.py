#!/usr/bin/python3 -I
"""Suspend only the uConsole CM5's built-in USB stack. No changes to the EEPROM."""
from pathlib import Path
import os, sys, time, subprocess
DEVICE="1000480000.usb"
DRIVER=Path("/sys/bus/platform/drivers/dwc2")
HW=Path("/sys/bus/platform/devices")/DEVICE
UNIT=Path("/run/uc-veille")
MARK=UNIT/"detached"
STAMP=UNIT/"transition"
RELEASE="7.3.7-uconsole-cm5-suspend"
EXPECTED=[("1","05e3","0608"), ("1.1","1eaf","0024")]
def read(p):
    return Path(p).read_text().strip()
def need(test, why):
    if not test: raise RuntimeError(why)
def check_nodes(rows):
    need(sorted(rows)==EXPECTED,"Veille annulée. Débranche les périphériques USB externes et vérifie le clavier.")
def inventory():
    base=HW.resolve(strict=True)
    devices=[]
    for p in Path('/sys/bus/usb/devices').iterdir():
        if p.name.startswith('usb') or ':' in p.name: continue
        need(p.resolve(strict=True).is_relative_to(base),'Veille annulée. Débranche les périphériques USB externes.')
        devices.append((p.name.split('-',1)[1],read(p/'idVendor'),read(p/'idProduct')))
    check_nodes(devices)
def irq():
    line=next(l for l in read('/proc/interrupts').splitlines() if DEVICE in l and 'dwc2_hsotg' in l)
    fields=line.split()
    num=fields[0].rstrip(':')
    dbg=Path('/sys/kernel/debug/irq/irqs')/num
    if dbg.exists():
        t=read(dbg)
        need('IRQS_SPURIOUS_DISABLED' not in t and 'IRQD_IRQ_DISABLED' not in t,'Interruption USB désactivée.')
    return sum(map(int,fields[1:5]))
def check():
    need('Raspberry Pi Compute Module 5' in read('/proc/device-tree/model'),'CM5 requis.')
    need('uconsole_suspend.manual' not in read('/proc/cmdline'),'Service de bouton requis.')
    need('[deep]' in read('/sys/power/mem_sleep'),'Veille profonde indisponible.')
    need((HW/'driver').resolve()==DRIVER,'Contrôleur DWC2 absent.')
    inventory()
    irq()
def before():
    check()
    need(not MARK.exists(),'Récupération USB en attente.')
    inventory()
    STAMP.write_text("sleep")
    MARK.write_text(DEVICE)
    (DRIVER/'unbind').write_text(DEVICE)
    need(not (HW/'driver').exists(),'Retrait du pilote impossible.')
    time.sleep(0.7)
    print("DWC2 detached before suspend",flush=True)
def after():
    if not MARK.exists(): return
    need(read(MARK)==DEVICE,'Marqueur USB inconnu.')
    for _ in range(3):
        if (HW/'driver').exists(): break
        try: (DRIVER/'bind').write_text(DEVICE)
        except OSError: time.sleep(0.5)
    need((HW/'driver').resolve()==DRIVER,'Rattachement USB impossible.')
    for _ in range(50):
        if any('clockworkpi uconsole keyboard' in read(p).lower() for p in Path('/sys/class/input').glob('input*/name')): break
        time.sleep(0.1)
    else: raise RuntimeError('Clavier absent après la reprise.')
    a=irq()
    time.sleep(.25)
    b=irq()
    need(b>a,'Interruption USB figée.')
    STAMP.write_text(str(time.monotonic_ns()))
    MARK.unlink()
    print("DWC2 reattached, keyboard detected, IRQ events %s -> %s"%(a,b),flush=True)
if __name__=="__main__":
    if os.uname().release!=RELEASE: sys.exit(0)
    op=sys.argv[1]
    if op=='check': check(); print('CM5, DWC2 et bus USB interne vérifiés.'); sys.exit(0)
    need(os.geteuid()==0,'Réservé au service de veille.')
    UNIT.mkdir(mode=0o755,exist_ok=True)
    need(UNIT.stat().st_uid==0 and not UNIT.is_symlink(),'Dossier de contrôle invalide.')
    UNIT.chmod(0o755)
    os.umask(0o022)
    try:
        if op=='before': before()
        elif op=='after': after()
        else: raise ValueError(op)
    except Exception as e:
        print('uConsole suspend:',e,file=sys.stderr)
        if op=='before' and MARK.exists(): after()

        sys.exit(1)
