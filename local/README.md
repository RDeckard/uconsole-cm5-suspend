# CM5 Lite local profiles

These opt-in files preserve a tested revision 9 setup alongside the unmodified upstream revision 10 sources. They are not part of the Debian package. Each directory has its own scope and limitations.

- [DWC2 guard](dwc2/) for intermittent loss of the USB host IRQ
- [Long suspend](watchdogs/) for systemd service watchdog timeouts
- [Power button](button/) for the labwc menu and separate long-press handler

For [issue 2](https://github.com/AleReb/uconsole-cm5-suspend/issues/2#issuecomment-7783023077), first test upstream revision 10 with default asynchronous resume and no local USB workaround. Repeat several 20-second RTC cycles, recording the IRQ, kernel log and actual trackball response. Only if the IRQ fails again, reboot into revision 10 and repeat with pm_async disabled for that boot.
