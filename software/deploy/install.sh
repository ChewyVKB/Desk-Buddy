#!/usr/bin/env bash
# Installs Desk Buddy on the robot: a Compute Module 5 (or Pi 5) with the 64-bit Raspberry Pi OS (Debian 13, with desktop).
# Run it as your normal user, from the software folder:   bash deploy/install.sh
# It is safe to run again: your settings, cards and keys are never overwritten.
set -euo pipefail

say()  { printf '\n\033[1;35m== %s\033[0m\n' "$*"; }
stop() { printf '\n\033[1;31m%s\033[0m\n' "$*" >&2; exit 1; }

here="$(cd "$(dirname "$0")/.." && pwd)"
home="$HOME/.local/share/deskbuddy"
settings="$HOME/.config/deskbuddy"
boot=/boot/firmware/config.txt

[ "$(id -u)" -ne 0 ] || stop "Run this as your normal user, without sudo. It asks for your password when it needs to."
[ "$(uname -m)" = aarch64 ] || stop "This needs the 64-bit Raspberry Pi OS."
# shellcheck source=/dev/null
. /etc/os-release
[ "${VERSION_ID:-0}" = 13 ] || stop "This was made for Raspberry Pi OS based on Debian 13; this is ${PRETTY_NAME:-something else}."
free_gb=$(( $(df --output=avail -k "$HOME" | tail -1) / 1048576 ))
[ "$free_gb" -ge 6 ] || stop "Only ${free_gb} GB is free. Desk Buddy needs about 6 GB while installing."

say "System packages"
sudo apt-get update
sudo apt-get install -y python3-venv python3-gpiozero python3-lgpio libportaudio2 libusb-1.0-0 chromium pulseaudio-utils v4l-utils \
  kanshi wlr-randr edid-decode

say "Its own Python"
mkdir -p "$home" "$settings/secrets"
chmod 700 "$settings" "$settings/secrets"
# The driver for the switch and the buzzer comes with the system, so this environment may look there.
[ -x "$home/venv/bin/python" ] || python3 -m venv --system-site-packages "$home/venv"
"$home/venv/bin/pip" install --quiet --upgrade pip
"$home/venv/bin/pip" install --require-hashes --only-binary :all: -r "$here/deploy/robot.lock"
"$home/venv/bin/pip" install --quiet --no-deps --no-build-isolation --force-reinstall "$here"
mkdir -p "$HOME/.local/bin"
ln -sf "$home/venv/bin/deskbuddy" "$HOME/.local/bin/deskbuddy"

say "Settings"
[ -e "$settings/buddy.yaml" ] || cp "$here/config/buddy.example.yaml" "$settings/buddy.yaml"

say "Permission to use the neck, the lights and the microphones"
sudo install -m 644 "$here/deploy/99-deskbuddy.rules" /etc/udev/rules.d/99-deskbuddy.rules
sudo usermod -aG dialout,plugdev,video,audio,spi,gpio "$USER"
sudo udevadm control --reload
sudo udevadm trigger

say "The lights and the neck in $boot (a copy stays in $boot.before-deskbuddy)"
[ -e "$boot.before-deskbuddy" ] || sudo cp "$boot" "$boot.before-deskbuddy"
sudo sed -i '/^# --- Desk Buddy ---$/,/^# --- end ---$/d' "$boot"
sudo tee -a "$boot" >/dev/null <<'EOF'

# --- Desk Buddy ---
[all]
# The glow ring (GPIO 10) and the neck's serial line (GPIO 14 and 15).
dtparam=spi=on
dtparam=uart0=on
# Cooler and quieter inside a small head.
arm_freq=1800
# Fed through its pins there is nobody to ask, so say it here: the supply is strong enough for the USB devices.
usb_max_current_enable=1
# --- end ---
EOF

say "The screen: 1440 x 2560, turned on its side"
# The panel doesn't describe itself properly, so its description comes from a file, already at start-up.
sudo install -D -m 644 "$here/deploy/buddy-1440x2560.bin" /usr/lib/firmware/edid/buddy-1440x2560.bin
sudo install -D -m 755 "$here/deploy/buddy-edid" /etc/initramfs-tools/hooks/buddy-edid
if command -v update-initramfs >/dev/null; then sudo update-initramfs -u; fi
line="$(dirname "$boot")/cmdline.txt"
if ! grep -q "edid/buddy-1440x2560.bin" "$line"; then
  [ -e "$line.before-deskbuddy" ] || sudo cp "$line" "$line.before-deskbuddy"
  # Everything in this file must stay on one line.
  sudo sed -i '1s|[[:space:]]*$| drm.edid_firmware=HDMI-A-1:edid/buddy-1440x2560.bin video=HDMI-A-1:1440x2560@50|' "$line"
fi
turn="$HOME/.config/kanshi/config"
if [ -e "$turn" ] && ! grep -q "Desk Buddy" "$turn"; then mv "$turn" "$turn.before-deskbuddy"; fi
if [ ! -e "$turn" ]; then
  mkdir -p "$(dirname "$turn")"
  cat > "$turn" <<'EOF'
# Desk Buddy. If the picture stands on its head, write 270 instead of 90.
profile {
  output HDMI-A-1 enable mode 1440x2560@50Hz position 0,0 scale 2 transform 90
}
EOF
fi

say "Speech and face models (about 1 GB, once)"
"$home/venv/bin/deskbuddy" fetch robot

say "Starting by itself"
mkdir -p "$HOME/.config/systemd/user" "$HOME/.config/autostart"
install -m 644 "$here/deploy/deskbuddy.service" "$HOME/.config/systemd/user/deskbuddy.service"
sed "s|@DESKBUDDY@|$home/venv/bin/deskbuddy|" "$here/deploy/deskbuddy-screen.desktop" > "$HOME/.config/autostart/deskbuddy-screen.desktop"
systemctl --user daemon-reload
systemctl --user enable deskbuddy.service

cat <<EOF

Installed. What is left:
  1. Your name, town and time zone in   $settings/buddy.yaml
  2. Restart:                           sudo reboot
  3. Meet the hub (skip it to run the robot alone):   deskbuddy pair
  4. Test every part:                   deskbuddy check
EOF
