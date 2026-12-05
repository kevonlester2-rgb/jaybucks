PRADA DS4WINDOWS  -  Windows 10 / 11
=====================================
Reads any controller, applies your dead zones / curves / remaps / turbo, and shows
games a virtual Xbox 360 (or DualShock 4) controller.

SETUP (once)
 1. Install Python 3.10 or newer from python.org. Tick "Add python.exe to PATH".
 2. Double-click install.bat. It installs the libraries. One of them (vgamepad)
    starts the ViGEmBus driver installer - accept it, finish it, restart Windows if asked.
 3. Install HidHide (search "HidHide Nefarius" on GitHub). In HidHide:
      - Applications tab: add pythonw.exe (the Python you installed)
      - Devices tab: tick your REAL controller, turn "Enable device hiding" on
    This stops games seeing your real controller AND the virtual one (double input).
 4. Double-click run.bat.

USE
 - Controllers tab: your controller shows with its photo. Hover = lights up, pressing a
   button lights it. Click "Start output" -> games now see the virtual controller built
   from your profile. In the game, pick the controller as normal (it appears as an
   Xbox 360 controller).
 - Profiles tab: dead zone, max zone, anti-dead zone, max output, sensitivity, curves,
   square stick, rotation, fuzz, anti-snapback, offsets, invert, triggers (incl. hair
   trigger), remap any button (click it on the photo), turbo, rumble strength.
   Changes apply instantly. Press Save to keep them.
 - Controller Look: choose which picture a controller uses. Games see an Xbox 360
   controller (DualShock 4 for the PlayStation looks); drivers cannot show games an
   "Elite 2" identity, only the picture in this app changes.
 - Auto Profiles: switch profile when a program (for example game.exe) is running.
 - Settings: 31 themes, polling 125-1000 Hz, Xbox button / Elite paddle support.

LIMITS (honest list)
 - Written for and unit-tested on logic only. I could not test it with real controllers
   or the Windows driver, so report anything that misbehaves (Log tab shows errors).
 - Python polls up to ~1000 Hz, not 4000/8000 Hz. 250 Hz is plenty for games.
 - Xbox button and Elite paddles depend on SDL support for your controller; if they do
   not show, untick "Better Xbox support" in Settings.
 - Gyro, touchpad mouse and real lightbar LEDs are NOT in this version. The lightbar
   tab changes the color shown on your controller picture only. Xbox pads have no RGB.
 - Unknown controllers get a best-guess layout. Put a gamecontrollerdb.txt (SDL mapping
   list) next to app.py to teach it more.
 - DualShock 4 output: if sticks are up/down inverted in a game, tick "flip" in Settings.
 - ViGEmBus is no longer updated by its author but still works on current Windows.
 - Some anti-cheat games block virtual controllers. Use at your own risk online.

MAKE AN EXE (like DS4Windows): double-click "Make EXE.bat". It installs Python if needed,
builds PradaDS4Windows.exe and puts it on your Desktop. After that you only need the exe.
In HidHide, allow PradaDS4Windows.exe instead of pythonw.exe. Windows SmartScreen or your
antivirus may warn about the new exe (normal for home-made programs): choose "More info" > "Run anyway".
