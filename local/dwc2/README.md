# Optional DWC2 workaround for revision 9

[Issue 2](https://github.com/AleReb/uconsole-cm5-suspend/issues/2). Local snapshot for a CM5 Lite with only the internal hub and keyboard. The desktop notification specific to one account was omitted. The upstream installer does not install these files.

The systemd-suspend.service drop-in detaches DWC2 before sleep, then rebinds and checks the keyboard and IRQ activity. It tries recovery even on failed suspend. Never use with external devices or USB storage. A failed bind can leave input unavailable. Keep a second way to access the machine.

The script belongs under /usr/local/lib/uc-veille and the drop-in under /etc/systemd/system/systemd-suspend.service.d. Only the R9 kernel is allowed. Leave this disabled during upstream R10 tests. This is a workaround, not a driver fix.
