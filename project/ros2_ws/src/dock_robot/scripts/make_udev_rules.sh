#!/bin/bash
# 라이다(RPLIDAR C1)와 ESP32에 고정 이름 /dev/rplidar, /dev/esp32 를 만드는 udev 규칙을 씀 (Pi에서 한 번만).
#
# 왜: 둘 다 CP210x USB 칩(10c4:ea60)이라 /dev/ttyUSB0·1 순서가 켤 때·다시 꽂을 때마다 바뀔 수 있음.
# 실행 (라이다와 ESP32를 둘 다 Pi에 꽂은 채, 터미널에서 사용자가 sudo 비밀번호 입력):
#   sudo bash ~/ros2_ws/src/dock_robot/scripts/make_udev_rules.sh
# 선택:
#   --dry-run                 규칙 내용만 보여 주고 쓰지 않음
#   --esp32 /dev/ttyUSBx --lidar /dev/ttyUSBy   어느 쪽인지 알면 묻지 않고 바로 씀
#
# 어느 쪽이 ESP32인지 정하는 법:
#   1) 제품 문자열로 추측(DevKitC는 보통 "CP2102N ...", 라이다 어댑터는 "CP2102 ..." - 미확인) -> 맞는지 물어봄
#   2) 아니면(또는 'n') ESP32 USB 케이블만 뽑았다가 같은 구멍에 다시 꽂게 해서 정함 (확실한 방법)
# 규칙: 두 장치의 USB 일련번호(serial)가 있고 서로 다르면 일련번호로, 아니면 꽂은 USB 구멍(KERNELS)으로 맞춤.
#       구멍으로 맞춘 경우 앞으로도 같은 구멍에 꽂아야 함.
set -e
RULES=/etc/udev/rules.d/99-dockbot.rules
DRY=0
ESP=""
LID=""
while [ $# -gt 0 ]; do
  case "$1" in
    --dry-run) DRY=1 ;;
    --esp32) ESP="$2"; shift ;;
    --lidar) LID="$2"; shift ;;
    -h|--help) sed -n '2,17p' "$0"; exit 0 ;;
    *) echo "모르는 옵션: $1"; exit 1 ;;
  esac
  shift
done
if [ "$DRY" = 0 ] && [ "$(id -u)" != 0 ]; then
  echo "sudo로 실행하세요: sudo bash $0"; exit 1
fi

ports() { ls /dev/ttyUSB* /dev/ttyACM* 2>/dev/null || true; }
prop() { udevadm info -q property -n "$1" 2>/dev/null | sed -n "s/^$2=//p"; }
# tty의 USB 인터페이스 이름 (예: 1-1.2:1.0) = 꽂은 구멍
port_kernels() { basename "$(dirname "$(readlink -f "/sys/class/tty/$(basename "$1")/device")")"; }

show() {
  echo "---- 지금 꽂힌 시리얼 장치 ----"
  for d in $(ports); do
    echo "$d  VID:PID=$(prop "$d" ID_VENDOR_ID):$(prop "$d" ID_MODEL_ID)  제품='$(prop "$d" ID_MODEL)'" \
         " serial='$(prop "$d" ID_SERIAL_SHORT)'  구멍=$(port_kernels "$d")"
  done
  echo "by-id:";   ls -l /dev/serial/by-id/ 2>/dev/null | sed -n 's/.* \(.*\) -> .*\/\(.*\)/  \1 -> \2/p' || true
  echo "by-path:"; ls -l /dev/serial/by-path/ 2>/dev/null | sed -n 's/.* \(.*\) -> .*\/\(.*\)/  \1 -> \2/p' || true
  echo "-------------------------------"
}

show
if [ -z "$ESP" ] || [ -z "$LID" ]; then
  mapfile -t P < <(ports)
  if [ "${#P[@]}" -ne 2 ]; then
    echo "시리얼 장치가 ${#P[@]}개입니다. 라이다와 ESP32 둘만 꽂고 다시 실행하세요."
    echo "(하나도 안 보이면: 케이블이 충전 전용인지, 'sudo dmesg | tail'에 cp210x가 나오는지 확인)"
    exit 1
  fi
  m0="$(prop "${P[0]}" ID_MODEL)"; m1="$(prop "${P[1]}" ID_MODEL)"
  guess_e=""; guess_l=""
  if [[ "$m0" == *CP2102N* && "$m1" != *CP2102N* ]]; then guess_e=${P[0]}; guess_l=${P[1]}; fi
  if [[ "$m1" == *CP2102N* && "$m0" != *CP2102N* ]]; then guess_e=${P[1]}; guess_l=${P[0]}; fi
  if [ -n "$guess_e" ]; then
    read -r -p "제품 문자열로 추측: ESP32=$guess_e, 라이다=$guess_l. 맞습니까? (확실하지 않으면 n) [y/n] " ans
    if [ "$ans" = y ] || [ "$ans" = Y ]; then ESP=$guess_e; LID=$guess_l; fi
  fi
  if [ -z "$ESP" ]; then
    echo
    read -r -p "ESP32(DevKitC) USB 케이블만 Pi에서 뽑은 뒤 Enter (라이다는 그대로) " _
    sleep 2
    mapfile -t R < <(ports)
    if [ "${#R[@]}" -ne 1 ]; then echo "남은 장치가 ${#R[@]}개입니다. 처음부터 다시 하세요."; exit 1; fi
    LID=${R[0]}
    lid_serial="$(prop "$LID" ID_SERIAL_SHORT)"; lid_k="$(port_kernels "$LID")"
    read -r -p "이제 ESP32를 아까와 같은 USB 구멍에 다시 꽂은 뒤 Enter " _
    for _ in 1 2 3 4 5 6 7 8 9 10; do
      mapfile -t A < <(ports)
      [ "${#A[@]}" -eq 2 ] && break
      sleep 1
    done
    ESP=""
    for d in "${A[@]}"; do [ "$d" != "$LID" ] && ESP=$d; done
    if [ -z "$ESP" ]; then echo "ESP32가 다시 안 보입니다."; exit 1; fi
    # 라이다 이름이 바뀌지 않았는지 (같은 구멍인지) 확인
    if [ "$(port_kernels "$LID")" != "$lid_k" ] || [ "$(prop "$LID" ID_SERIAL_SHORT)" != "$lid_serial" ]; then
      echo "장치 이름이 바뀌었습니다. 처음부터 다시 하세요."; exit 1
    fi
  fi
fi

[ -e "$ESP" ] || { echo "$ESP 없음"; exit 1; }
[ -e "$LID" ] || { echo "$LID 없음"; exit 1; }
[ "$ESP" != "$LID" ] || { echo "ESP32와 라이다가 같은 장치로 지정됨"; exit 1; }
es="$(prop "$ESP" ID_SERIAL_SHORT)"; ls_="$(prop "$LID" ID_SERIAL_SHORT)"
ek="$(port_kernels "$ESP")"; lk="$(port_kernels "$LID")"
if { [ -z "$es" ] || [ "$es" = "$ls_" ]; } && [ "$ek" = "$lk" ]; then
  echo "두 장치를 구분할 수 없습니다 (일련번호가 없거나 같고, 구멍 이름도 같음: $ek). 규칙을 쓰지 않습니다."
  exit 1
fi

rule() {  # $1 이름, $2 serial, $3 구멍, $4 다른 장치 serial
  if [ -n "$2" ] && [ "$2" != "$4" ]; then
    echo "SUBSYSTEM==\"tty\", ATTRS{idVendor}==\"$(prop "$5" ID_VENDOR_ID)\", ATTRS{idProduct}==\"$(prop "$5" ID_MODEL_ID)\", ATTRS{serial}==\"$2\", SYMLINK+=\"$1\", GROUP=\"dialout\", MODE=\"0666\""
  else
    echo "SUBSYSTEM==\"tty\", KERNELS==\"$3\", SYMLINK+=\"$1\", GROUP=\"dialout\", MODE=\"0666\""
  fi
}
TEXT="# dock_robot: make_udev_rules.sh 가 $(date '+%Y-%m-%d %H:%M') 에 만듦. 다시 만들려면 스크립트를 다시 실행.
# 일련번호(serial)로 맞춘 줄은 아무 구멍에 꽂아도 되고, KERNELS로 맞춘 줄은 같은 USB 구멍에 꽂아야 함.
$(rule esp32 "$es" "$ek" "$ls_" "$ESP")
$(rule rplidar "$ls_" "$lk" "$es" "$LID")"

echo
echo "ESP32 = $ESP (serial='$es', 구멍=$ek),  라이다 = $LID (serial='$ls_', 구멍=$lk)"
echo "==== $RULES ===="
echo "$TEXT"
echo "================"
if [ "$DRY" = 1 ]; then echo "(--dry-run: 쓰지 않음)"; exit 0; fi
[ -f "$RULES" ] && cp "$RULES" "$RULES.bak.$(date +%m%d%H%M)" && echo "예전 규칙 백업: $RULES.bak.*"
echo "$TEXT" > "$RULES"
udevadm control --reload
udevadm trigger --subsystem-match=tty
sleep 2
echo
ls -l /dev/rplidar /dev/esp32 || { echo "링크가 안 생겼습니다. 케이블을 뽑았다 꽂아 보고, 그래도 안 되면 규칙 파일을 확인하세요."; exit 1; }
echo "완료: 이제 lidar_port:=/dev/rplidar, esp32_port:=/dev/esp32 (bringup 기본값)"
