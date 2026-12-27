# Software changes for the new version

Nothing in the software was edited. Paths start at `Desk Buddy/software/`. Line numbers are from 27 December 2026.
**Must** = wrong or blank without it. **Should** = works, but badly. **Test** = decide with the real part.

## 1. Settings and limits

| Where | Change | Why | |
|---|---|---|---|
| `deskbuddy/config.py` 134, 135 | pan 450 → 300, tilt 700 → 600; `le=900` → `le=600` | keeps the worst case at 23.7 W instead of 29.7 W | Must |
| `deskbuddy/edge/motion.py` 174 | `keep(servo, d.CURRENT_LIMIT, 900)` → `keep(servo, d.CURRENT_LIMIT, current)` | the limit then also holds if the program crashes. Line 175 (Goal Current) stays and must not be higher | Must |
| `deskbuddy/config.py` 157, 158 | lights 56 → 70; brightness 0.35 → 0.25, `le=1` → `le=0.4` | longer ring, less power | Must |
| `config/buddy.example.yaml` 37 | `ring: { leds: 70, brightness: 0.25 }` | same. The number must be even: the strip is cut every two lights | Must |
| `deskbuddy/config.py` 116 and where the voice is played (`Mouth`, made in `deskbuddy/edge/assemble.py` 198) | a fixed ceiling on loudness, set by measurement | volume 1.0 can go past the 2 W in the budget. Set it with a steady tone: 0.30 A or less on the 12 V wire to the microphone board | Should |
| `deskbuddy/edge/board.py` 27, 33 to 37 | chime tones 880, 1175, 1480 Hz → between 3500 and 4200 Hz, duty 0.4 → 0.5 | the Adafruit 160 is loudest near 4 kHz and is only described as good from 2 to 10 kHz. In PRIVATE it is the only sound left | Should |
| same file, only if still too quiet | drive GPIO18 and GPIO23 (pin 16) in opposition with one waveform, not with two separate PWM outputs, which would drift apart | about double the volume | Later |
| `deskbuddy/edge/calibrate.py` 31 | nothing now; later scan only IDs 1 and 2 | arm servos on the same line would be found too. Give them IDs from 11 up | Later |

`deskbuddy/edge/lights.py` needs no change: 70 lights are 720 bytes and 2.4 ms per picture (calculated), and the count comes from the settings.

## 2. Installing the screen (`deploy/install.sh`)

| Lines | Change | Why | |
|---|---|---|---|
| 54, 55 | remove the DSI overlay and its comment | the screen is HDMI now; the old overlay would wait for a panel that is not there | Must |
| 47 to 63 | the block is skipped if "Desk Buddy" is already in the file: replace the old block instead | a card from the round version would keep the DSI line | Must |
| after 63 | install the EDID file, the start-up image hook and the two `cmdline.txt` settings (below) | the panel reportedly gives no usable description of itself | Must |
| after 57 | `usb_max_current_enable=1` | no USB-C agreement when fed through the pins | Should |
| 60 | keep `arm_freq=1800` | in the power budget | Keep |
| 25 | add `kanshi wlr-randr`; `ddcutil` for the test | turning the picture, darkening | Should |
| 41 | comment "the screen's lamp" | there is no such lamp file for this screen | Should |

What it should put in place:

```
# 1. the file made by make_edid.py
/usr/lib/firmware/edid/buddy-1440x2560.bin

# 2. /etc/initramfs-tools/hooks/buddy-edid (executable), then: sudo update-initramfs -u
#!/bin/sh
[ "$1" = prereqs ] && exit 0
. /usr/share/initramfs-tools/hook-functions
copy_file firmware /usr/lib/firmware/edid/buddy-1440x2560.bin

# 3. added to the END OF THE ONE LINE in /boot/firmware/cmdline.txt (keep a copy; never add a second line)
drm.edid_firmware=HDMI-A-1:edid/buddy-1440x2560.bin video=HDMI-A-1:1440x2560@50

# 4. ~/.config/kanshi/config
profile { output HDMI-A-1 enable mode 1440x2560@50Hz position 0,0 scale 2 transform 90 }
```

Decide with the real screen:

- Port name: `ls /sys/class/drm`. If it says `HDMI-A-2`, change it everywhere.
- No picture although the file is loaded: write `1440x2560@50D` (D = treat as connected).
- `transform 90` or `270`, by which way up the picture stands.
- Check with `wlr-randr`, `edid-decode` and `dmesg | grep -i edid`.
- Control Centre writes to the same kanshi file. Use one of the two.

## 3. Touch (`deploy/99-deskbuddy.rules`)

| Line | Change | Why | |
|---|---|---|---|
| 10 | remove the backlight rule, unless the PWM pad is used | no `/sys/class/backlight` entry is expected for this screen | Should |
| new | only if touch is still turned after choosing the touchscreen in Control Centre: `ENV{ID_INPUT_TOUCHSCREEN}=="1", ENV{LIBINPUT_CALIBRATION_MATRIX}="0 -1 1 1 0 0"` for 90, or `"0 1 0 -1 0 1"` for 270 | maker's values. Two corrections at once turn it twice | Test |

## 4. Dark at night

| Where | Change | Why | |
|---|---|---|---|
| `deskbuddy/edge/board.py` 45 to 64 | keep `Backlight` for a PWM lamp; add a second class with the same `towards(value)`: it dims the page and, at the *asleep* level, runs `wlr-randr --output HDMI-A-1 --off` (and `--on`) | `Backlight.find()` returns nothing here, so the three brightness settings would silently do nothing and the screen would shine all night | Must |
| `deskbuddy/edge/assemble.py` 113 to 116 | choose between the two | same | Must |
| `deskbuddy/edge/robot.py` 672 to 686 | also tell the page the level; switch the output on before a confirmation is shown | `_brightness()` already picks the right level | Must |
| `deskbuddy/edge/ui/app.js` 153 and `style.css` | a black layer with changing strength over the face | the dimming itself | Must |
| `deploy/deskbuddy.service` | it needs `WAYLAND_DISPLAY` and `XDG_RUNTIME_DIR` to run `wlr-randr` | it is a service, not a desktop program | Test |
| none yet | does touch still arrive with the output off? If not, wake by voice, camera or a head push only | | Test |

## 5. The picture is wide, not round

At scale 2 the page has 1280 × 720 units. Every line below assumes a circle of 800.

| File | Lines |
|---|---|
| `deskbuddy/edge/ui/index.html` | 6 (viewport), 15 (canvas) |
| `deskbuddy/edge/ui/style.css` | 1, 27 (the glass), 42, 43 (the sheet), 66, 67 (round buttons on the rim) |
| `deskbuddy/edge/ui/face.js` | 178, 186, 209, 213, 290 to 333 (centre 400, rim, fills) |
| `deskbuddy/edge/ui/cards.js` | 5 to 16 (`C`, `TOP`, `LEFT`, `rim`, `widthAt`) and every use of them |
| `deskbuddy/edge/ui/sim.css`, `sim.js` | 7, 11, 12, 16; 47 (the robot on the PC) |
| `deskbuddy/edge/screen.py`, `deskbuddy/hub/brain/persona.py`, `deskbuddy/hub/self_control.py` | 1; 10; 22 (words "round screen") |
| `deskbuddy/__main__.py` | 256 to 259: browser flags. With kanshi's `scale 2` try no extra flag first; otherwise `--force-device-scale-factor=2` |

## 6. Checks and tests

| Where | Change |
|---|---|
| `deskbuddy/check.py` 35 to 47 | add lines for the screen (mode 1440x2560), the touchscreen, the USB hub and `vcgencmd get_throttled` |
| `tests/test_body.py` 378 to 384 | 56 → 70. At 90 degrees the brightest light is then 17 or 18, not 14 |
| `tests/test_ui.py` 1, 43, 136 to 142, 152 | window 1280 × 720; the "inside the circle" check becomes "inside the glass" |
| `tests/test_setup.py` 184 to 198 | keep; add one for the new screen light |
| `docs/SPEC.md`, test U-1 (outside `software/`) | "55 frames a second or more" cannot pass at 50 Hz: use 45 |

## 7. Camera program (Espressif `usb_webcam`, guide step for the camera)

No change. It must stay in its normal device mode **without** a sensing pin: do not turn on `self_powered` or `vbus_monitor_io`. With them the camera would wait for a 5 V signal that no pin of the XIAO carries.

## 8. Spare USB port

No code change. Port 4 of the hub stays empty. The three devices are found by their maker numbers, not by port (`deploy/99-deskbuddy.rules` 5 and 7), so a fourth does not disturb them.
