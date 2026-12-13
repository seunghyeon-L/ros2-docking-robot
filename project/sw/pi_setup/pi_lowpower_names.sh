#!/bin/bash
# Pi에서 한 번(sudo): ① 배터리로 켤 때를 위해 전기를 덜 쓰게 ② 라이다와 ESP32에 고정 이름(/dev/rplidar, /dev/esp32)
#   ssh -t dockbot "sudo bash ~/deploy/pi_setup/pi_lowpower_names.sh"
# 왜: 12/13 배터리(DFR0884 → USB 선)로 켜니 EXT5V_V가 4.78~4.83V로 떨어지고 전압 부족 경고가 남(기준 4.9V).
#     우리 프로그램은 가벼워서 CPU를 1.5GHz로 묶어도 되고, 안 쓰는 서비스는 꺼도 됨. 모두 우리 microSD에만 적용.
# 되돌리기: sudo bash pi_lowpower_names.sh undo
set -e
[ "$(id -u)" = 0 ] || { echo "sudo로 실행하세요"; exit 1; }
CFG=/boot/firmware/config.txt; T=/etc/tmpfiles.d/dock-lowpower.conf; F=/sys/devices/system/cpu/cpufreq/policy0
SV=(ModemManager.service unattended-upgrades.service apt-daily.timer apt-daily-upgrade.timer lttng-sessiond.service snapd.socket snapd.service udisks2.service rpi-eeprom-update.service)
if [ "${1:-}" = undo ]; then
  rm -f "$T"; sed -i '/# dock-lowpower$/d' "$CFG"; cat $F/cpuinfo_max_freq > $F/scaling_max_freq
  for s in "${SV[@]}"; do systemctl enable --now "$s" 2>/dev/null || true; done; echo "되돌림"; exit 0
fi
echo "1) CPU 최고 속도 1.5GHz"
echo "w $F/scaling_max_freq - - - - 1500000" > "$T"; echo 1500000 > $F/scaling_max_freq
cp -n "$CFG" "$CFG.before_lowpower"
grep -q 'dock-lowpower$' "$CFG" || printf '[all] # dock-lowpower\narm_freq=1500 # dock-lowpower\n' >> "$CFG"
echo "2) 안 쓰는 서비스 끄기"
for s in "${SV[@]}"; do systemctl list-unit-files "$s" --no-legend 2>/dev/null | grep -q . && systemctl disable --now "$s" 2>/dev/null && echo "   끔: $s" || true; done
echo "3) USB 이름"
E=$(readlink -f /dev/serial/by-id/*CP2102_USB_to_UART*_0001-if00-port0 2>/dev/null || true); L=$(readlink -f /dev/serial/by-id/*CP2102N_USB_to_UART* 2>/dev/null || true)
if [ -e "$E" ] && [ -e "$L" ]; then bash "$(dirname "$0")/../ros/dock_robot/scripts/make_udev_rules.sh" --esp32 "$E" --lidar "$L"; else echo "   라이다와 ESP32가 둘 다 안 보여 건너뜀"; fi
sleep 1; ls -l /dev/rplidar /dev/esp32 2>&1 || true
echo "LOWPOWER_DONE $(cat $F/scaling_max_freq)"
