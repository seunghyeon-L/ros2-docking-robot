#!/bin/bash
# Pi에서 ESP32에 새 펌웨어를 올림 (USB를 데스크탑으로 옮겨 꽂지 않으려고). 데스크탑의 flash_via_pi.ps1이 부름.
#   bash pi_flash_esp32.sh firmware.bin          올리고 다시 확인한 뒤 에이전트를 켬
#   bash pi_flash_esp32.sh firmware.bin verify   쓰지 않고, 지금 ESP32 안의 것과 같은지만 봄
# 앱(0x10000)만 쓴다. 부트로더와 파티션은 첫 업로드(flash_from_windows.ps1) 것 그대로.
# 처음 한 번 준비: python3 -m venv --without-pip ~/esptool_env 뒤 get-pip.py, pip install esptool==4.8.1 (12/13 함)
set -eo pipefail
BIN="$1"; MODE="${2:-write}"; ET="$HOME/esptool_env/bin/esptool.py"
[ -s "$BIN" ] || { echo "펌웨어 파일이 없음: $BIN"; exit 1; }
[ -x "$ET" ] || { echo "esptool이 없음: $ET"; exit 1; }
DEV=/dev/esp32
if [ ! -e "$DEV" ]; then P=(/dev/ttyUSB*); [ ${#P[@]} = 1 ] && [ -e "${P[0]}" ] && DEV="${P[0]}" || { echo "ESP32를 못 정함(장치: ${P[*]}). 라이다 USB를 뽑고 다시."; exit 1; }; fi
pkill -x micro_ros_agent || true; sleep 1
E=("$ET" --chip esp32 --port "$DEV" --baud 460800 --before default_reset --after hard_reset)
if [ "$MODE" = verify ]; then "${E[@]}" verify_flash --flash_mode keep --flash_freq keep --flash_size keep 0x10000 "$BIN" | tail -3
else "${E[@]}" write_flash -z --flash_mode keep --flash_freq keep --flash_size keep 0x10000 "$BIN" | grep -vE '^(Writing at|Connecting)' | tail -6; fi
source /opt/ros/jazzy/setup.bash; source "$HOME/uros_ws/install/local_setup.bash"; source "$HOME/ros2_ws/install/local_setup.bash"; export ROS_DOMAIN_ID=17
sleep 1; python3 "$HOME/deploy/pi_setup/esp32_reset.py" "$DEV"; setsid nohup ros2 run micro_ros_agent micro_ros_agent serial --dev "$DEV" -b 921600 > "$HOME/agent_run.log" 2>&1 < /dev/null &
for _ in $(seq 1 20); do sleep 1; grep -q 'session established' "$HOME/agent_run.log" && break; done
ros2 run dock_robot motor_check status && echo FLASH_DONE
