# Pi용 짧은 명령 모음 (pi_deploy_remote.sh가 ~/.bashrc에 "source ~/deploy/pi_setup/dock_aliases.sh"를 한 번 넣음)
# 로봇마다 다른 값은 ~/dock_params.env 한 곳에만 적음 -> 모든 launch가 같은 값을 씀.
unalias stop estop unlock lidar agent motor drive phone bringup fuzzy policy teleop status live power practice dockon scancheck 2>/dev/null   # 같은 이름의 alias가 있으면 아래 함수 정의가 문법 오류가 남
DOCK_ENV="$HOME/dock_params.env"

_dock_args(){   # 모든 launch에 같이 주는 실측값. 라이다 방향을 아직 안 정했으면 멈춤
  local SCAN_YAW="" SCAN_FLIP="" CONTACT_OFFSET="" MASK_DEG="" LASER_Z="" LASER_X=""
  [ -f "$DOCK_ENV" ] && . "$DOCK_ENV"
  if [ -z "$SCAN_YAW" ] || [ -z "$SCAN_FLIP" ]; then
    echo "라이다 방향이 아직 안 정해졌습니다. 'scancheck'로 정한 뒤 'nano ~/dock_params.env'에 SCAN_YAW, SCAN_FLIP을 적으세요." >&2
    return 1
  fi
  [[ "$SCAN_YAW" =~ ^-?[0-9]+$ ]] && SCAN_YAW="$SCAN_YAW.0"          # 정수로 적으면 ROS가 형식 오류를 냄
  if ! [[ "$SCAN_YAW" =~ ^-?[0-9]+\.[0-9]+$ ]] || ! [[ "$SCAN_FLIP" =~ ^(true|false)$ ]]; then
    echo "~/dock_params.env 값이 이상합니다: SCAN_YAW='$SCAN_YAW' (예: 3.1416), SCAN_FLIP='$SCAN_FLIP' (true/false)" >&2; return 1
  fi
  DOCK_ARGS=("scan_yaw_offset:=$SCAN_YAW" "scan_flip:=$SCAN_FLIP" "contact_offset:=${CONTACT_OFFSET:-0.12}" "laser_z:=${LASER_Z:-0.12}" "laser_x:=${LASER_X:-0.0}")
  [ -n "$MASK_DEG" ] && DOCK_ARGS+=("mask_deg:=$MASK_DEG")
  return 0
}

# ---- 멈추기 (가장 중요)
# 급하면 이것보다 launch 창의 Ctrl+C나 로커 스위치가 빠름(stop·estop은 데스크탑에서도 2~4초 걸림, Pi 미측정).
# 컨트롤러가 죽어 있으면 service call이 끝없이 기다리므로 timeout을 둠(12/12 재검토에서 확인)
_dock_enable(){ timeout 5 ros2 service call /dock/enable std_srvs/srv/SetBool "{data: $1}" || echo "컨트롤러(fuzzy/policy)가 대답하지 않습니다. 움직이고 있으면 estop 또는 로커 스위치." >&2; }
stop(){   _dock_enable false; }                                                                    # 자동 도킹 끄기
estop(){  timeout 15 ros2 topic pub -t 3 /dock_stop std_msgs/msg/Bool "{data: true}" || echo "잠금을 받을 프로그램(twist_mux)이 없습니다. 로커 스위치나 Ctrl+C." >&2; _dock_enable false; }   # 잠금을 먼저 보냄: 모든 명령이 막힘
unlock(){ _dock_enable false; timeout 15 ros2 topic pub -t 3 /dock_stop std_msgs/msg/Bool "{data: false}"; }   # 자동을 끈 뒤에 풂(안 끄면 푸는 순간 출발함)

# ---- 켜기
_esp_wake(){ pgrep -x micro_ros_agent >/dev/null || [ ! -e "${1:-/dev/esp32}" ] || python3 "$HOME/deploy/pi_setup/esp32_reset.py" "${1:-/dev/esp32}"; }   # 에이전트가 없을 때만
lidar(){      ros2 launch rplidar_ros rplidar_c1_launch.py serial_port:=/dev/rplidar; }           # 라이다만
# ESP32만. 이름(/dev/esp32)을 아직 안 정했으면, 시리얼 장치가 하나뿐일 때만 그것을 씀(라이다 USB는 뽑은 채).
# 전기를 새로 넣은 뒤 첫 연결이 안 되는 일이 있어, 켜기 전에 ESP32를 한 번 다시 시작시킴(esp32_reset.py). 그래도 안 붙으면 EN 버튼
agent(){
  local dev=/dev/esp32 p=(/dev/ttyUSB*)
  if [ ! -e "$dev" ]; then
    [ ${#p[@]} = 1 ] && [ -e "${p[0]}" ] || { echo "ESP32를 못 찾거나 장치가 여러 개입니다: ${p[*]}. ESP32 보드의 USB 구멍에 꽂았는지(쉴드 구멍 아님) 보거나 make_udev_rules.sh로 이름을 정하세요." >&2; return 1; }
    dev="${p[0]}"; echo "/dev/esp32가 없어 $dev 를 씁니다."
  fi
  _esp_wake "$dev"; ros2 run micro_ros_agent micro_ros_agent serial --dev "$dev" -b 921600; }
motor(){      ros2 run dock_robot motor_check "$@"; }   # 첫 모터 시험: motor status, motor hand, motor spin left ...
drive(){      ros2 run dock_robot drive "$@"; }   # 방향키로 몰기(누르는 동안만). 자동 도킹과 같이 쓰지 않음
phone(){      ros2 run dock_robot drive_web "$@"; }   # 휴대폰으로 몰기: 같은 Wi-Fi의 휴대폰에서 http://<Pi 주소>:8080 (비밀번호 없음)
scancheck(){  ros2 run dock_robot scan_check --ros-args -p scan_flip:="${1:-false}" -p scan_yaw_offset:="${2:-0.0}"; }
bringup(){    _dock_args && _esp_wake; _dock_args && ros2 launch dock_robot bringup.launch.py "${DOCK_ARGS[@]}" "$@"; }    # 컨트롤러 빼고 전부
fuzzy(){      _dock_args && _esp_wake; _dock_args && ros2 launch dock_robot fuzzy.launch.py "${DOCK_ARGS[@]}" "$@"; }      # 예: fuzzy speed_scale:=0.5
policy(){     # 예: policy A speed_scale:=0.5   (A, C, C_real)
  local f="$HOME/policies/policy_$1.npz"; [ $# -gt 0 ] && shift
  [ -f "$f" ] || { echo "정책 파일이 없습니다: $f  (있는 것: $(ls "$HOME/policies" 2>/dev/null | tr '\n' ' '))" >&2; return 1; }
  _dock_args && _esp_wake; _dock_args && ros2 launch dock_robot policy.launch.py policy_path:="$f" "${DOCK_ARGS[@]}" "$@"; }
dockon(){     _dock_enable true; }                # 자동 도킹 켜기
teleop(){     echo "켜질 때 'speed 0.10  turn 0.50'이 나와야 합니다. 0.5로 나오면 x를 16번, c를 7번 눌러 줄이세요."
  ros2 run teleop_twist_keyboard teleop_twist_keyboard --ros-args -r cmd_vel:=/cmd_vel_teleop -p speed:=0.1 -p turn:=0.5; }

# ---- 연습 (바퀴·라이다 없이 가짜 로봇으로 dockon, stop, estop, unlock, teleop을 쳐 봄)
practice(){   ros2 launch dock_robot fake_test.launch.py scan_yaw_offset:=0.0 scan_flip:=false; }

# ---- 보기
live(){       ros2 topic echo --qos-reliability best_effort /esp32_status; }                       # ESP32 상태 17칸을 계속 보기(맨 위가 [0]). 끝내기 Ctrl+C
status(){     ros2 topic echo --qos-reliability best_effort --once /esp32_status; }                # ESP32 상태 17칸
power(){      vcgencmd get_throttled; vcgencmd measure_temp; vcgencmd pmic_read_adc EXT5V_V; }     # 0x0이어야 정상
