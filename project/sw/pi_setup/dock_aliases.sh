# Pi용 짧은 명령 모음 (pi_deploy_remote.sh가 ~/.bashrc에 "source ~/deploy/pi_setup/dock_aliases.sh"를 한 번 넣음)
# 로봇마다 다른 값은 ~/dock_params.env 한 곳에만 적음 -> 모든 launch가 같은 값을 씀.
DOCK_ENV="$HOME/dock_params.env"

_dock_args(){   # 모든 launch에 같이 주는 실측값. 라이다 방향을 아직 안 정했으면 멈춤
  local SCAN_YAW="" SCAN_FLIP="" CONTACT_OFFSET="" MASK_DEG="" LASER_Z=""
  [ -f "$DOCK_ENV" ] && . "$DOCK_ENV"
  if [ -z "$SCAN_YAW" ] || [ -z "$SCAN_FLIP" ]; then
    echo "라이다 방향이 아직 안 정해졌습니다. 'scancheck'로 정한 뒤 'nano ~/dock_params.env'에 SCAN_YAW, SCAN_FLIP을 적으세요." >&2
    return 1
  fi
  [[ "$SCAN_YAW" =~ ^-?[0-9]+$ ]] && SCAN_YAW="$SCAN_YAW.0"          # 정수로 적으면 ROS가 형식 오류를 냄
  if ! [[ "$SCAN_YAW" =~ ^-?[0-9]+\.[0-9]+$ ]] || ! [[ "$SCAN_FLIP" =~ ^(true|false)$ ]]; then
    echo "~/dock_params.env 값이 이상합니다: SCAN_YAW='$SCAN_YAW' (예: 3.1416), SCAN_FLIP='$SCAN_FLIP' (true/false)" >&2; return 1
  fi
  DOCK_ARGS=("scan_yaw_offset:=$SCAN_YAW" "scan_flip:=$SCAN_FLIP" "contact_offset:=${CONTACT_OFFSET:-0.12}" "laser_z:=${LASER_Z:-0.12}")
  [ -n "$MASK_DEG" ] && DOCK_ARGS+=("mask_deg:='$MASK_DEG'")
  return 0
}

# ---- 멈추기 (가장 중요)
stop(){   ros2 service call /dock/enable std_srvs/srv/SetBool "{data: false}"; }                  # 자동 도킹 끄기
estop(){  ros2 topic pub -t 3 /dock_stop std_msgs/msg/Bool "{data: true}"; stop; }                # 모든 명령 잠금
unlock(){ ros2 topic pub -t 3 /dock_stop std_msgs/msg/Bool "{data: false}"; }                     # 잠금 풀기

# ---- 켜기
lidar(){      ros2 launch rplidar_ros rplidar_c1_launch.py serial_port:=/dev/rplidar; }           # 라이다만
agent(){      ros2 run micro_ros_agent micro_ros_agent serial --dev /dev/esp32 -b 921600; }       # ESP32만
scancheck(){  ros2 run dock_robot scan_check --ros-args -p scan_flip:="${1:-false}" -p scan_yaw_offset:="${2:-0.0}"; }
bringup(){    _dock_args && ros2 launch dock_robot bringup.launch.py "${DOCK_ARGS[@]}" "$@"; }    # 컨트롤러 빼고 전부
fuzzy(){      _dock_args && ros2 launch dock_robot fuzzy.launch.py "${DOCK_ARGS[@]}" "$@"; }      # 예: fuzzy speed_scale:=0.5
policy(){     # 예: policy A speed_scale:=0.5   (A, C, C_real)
  local f="$HOME/policies/policy_$1.npz"; [ $# -gt 0 ] && shift
  [ -f "$f" ] || { echo "정책 파일이 없습니다: $f  (있는 것: $(ls "$HOME/policies" 2>/dev/null | tr '\n' ' '))" >&2; return 1; }
  _dock_args && ros2 launch dock_robot policy.launch.py policy_path:="$f" "${DOCK_ARGS[@]}" "$@"; }
dockon(){     ros2 service call /dock/enable std_srvs/srv/SetBool "{data: true}"; }                # 자동 도킹 켜기
teleop(){     echo "켜질 때 'speed 0.1  turn 0.5'가 나와야 합니다. 0.5로 나오면 x를 16번, c를 7번 눌러 줄이세요."
  ros2 run teleop_twist_keyboard teleop_twist_keyboard --ros-args -r cmd_vel:=/cmd_vel_teleop -p speed:=0.1 -p turn:=0.5; }

# ---- 보기
status(){     ros2 topic echo --qos-reliability best_effort --once /esp32_status; }                # ESP32 상태 17칸
power(){      vcgencmd get_throttled; vcgencmd measure_temp; vcgencmd pmic_read_adc EXT5V_V; }     # 0x0이어야 정상
