#!/bin/bash
set -euo pipefail
[[ $EUID == 0 && ${SUDO_UID:-} =~ ^[1-9][0-9]*$ ]] || { echo 'Use sudo bash install.sh from your desktop account.'; exit 1; }
(( SUDO_UID >= 1000 )) || exit 1
cd -- "$(dirname -- "$(realpath -- "$0")")"
target=/opt/study-shield
unit=/etc/systemd/system/study-shieldd.service
entry=/usr/share/applications/study-shield.desktop
for f in "$target" "$unit" "$entry" /etc/study-shield /etc/brave/policies/managed/study_shield.json; do
  if [[ -e "$f" || -L "$f" ]]; then echo "Existing installation or policy preserved at $f"; exit 1; fi
done
/usr/bin/python3 -I -c 'import gi,pyotp,qrcode; gi.require_version("Gtk","3.0"); from gi.repository import Gtk,GdkPixbuf' || {
  echo 'Install python3-gi gir1.2-gtk-3.0 python3-pyotp python3-qrcode first.'; exit 1; }
mkdir -m755 "$target"
cleanup() {
  systemctl disable --now study-shieldd.service || true
  rm -f "$unit" "$entry"
  rm -rf -- "$target"
  systemctl daemon-reload
}
trap cleanup ERR
install -m644 study_shield{_totp,_qr,d,_ui}.py study-shield.png "$target/"
printf 'SHIELD_OWNER=%s\n' "$SUDO_UID" > "$target/owner.conf"
install -m644 study-shield.desktop "$entry"
install -m644 study-shieldd.service "$unit"
systemctl daemon-reload
systemctl enable --now study-shieldd.service
systemctl is-active --quiet study-shieldd.service
echo 'Open Study Shield to pair your authenticator. Enforcement starts OFF.'
