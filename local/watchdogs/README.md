# Long deep sleep on a CM5 Lite running R9

Experimental local systemd 257 workaround for service watchdog timeouts after long RTC polling. These files are not installed automatically. The 95 drop-in for systemd-suspend.service calls /usr/local/lib/uc-veille/reprise.py.

ServiceWatchdogs affects the entire manager while disabled. The script checks the monitored services, arms a fallback timer, and restores monitoring on exit. The hardware watchdog remains enabled. Do not deploy on other systems without reviewing the service inventory and recovery path. Keep disabled for R10 baseline tests.

Run python3 -IB local/watchdogs/tests.py for mocked transitions.
