# Optional R9 menu behavior

Local profile for Rex Debian, labwc, DSI-2, wayland-0 and desktop UID 1000. No automatic installation. Leave the upstream unit alone for the original direct suspend behavior.

The two drop-ins for uconsole-suspend-button@.service select the menu profile. The 80 override runs power.py as the desktop user. The 85 dependency starts uc-long@.service alongside it. Both scripts reside in /usr/local/lib/uc-veille. Short presses wake a dark panel or show pishutdown. Long presses are forwarded to the packaged handler, which requests an orderly poweroff. It cannot recover an unresponsive kernel.

The optional local DWC2 guard supplies a transition marker. Without it the extra debounce after resume is unavailable. The user idle service is optional. Do not copy the R9 overrides into the R10 trial. Run python3 -IB local/button/tests_power.py to exercise the menu without sending input.
