#!/bin/bash
# Pi에서 실행됨(데스크탑 deploy_to_pi.ps1이 부름). sudo 없음. 여러 번 돌려도 됨.
#   ~/deploy/{ros,policies,pi_setup} 를 제자리에 놓고 dock_robot을 빌드한 뒤 무엇이 되어 있고 무엇이 남았는지 보여 줌.
set -eo pipefail
D="$HOME/deploy"
log(){ echo; echo "===== $*"; }
ok(){ echo "  [됨]   $*"; }
no(){ echo "  [아직] $*"; }

log "1/4 파일 놓기"
[ -d "$D/ros/dock_robot" ] || { echo "ERROR: $D/ros/dock_robot 없음"; exit 1; }
mkdir -p "$HOME/ros2_ws/src" "$HOME/policies" "$HOME/backup"
if [ -d "$HOME/ros2_ws/src/dock_robot" ] && ! diff -rq -x __pycache__ "$D/ros/dock_robot" "$HOME/ros2_ws/src/dock_robot" >/dev/null; then
  B="$HOME/backup/dock_robot_$(date +%m%d_%H%M%S)"; cp -a "$HOME/ros2_ws/src/dock_robot" "$B"; echo "  예전 패키지는 $B 로 백업"
fi
rm -rf "$HOME/ros2_ws/src/dock_robot"; cp -a "$D/ros/dock_robot" "$HOME/ros2_ws/src/"
cp -a "$D"/policies/*.npz "$HOME/policies/"
if [ ! -f "$HOME/dock_params.env" ]; then
  cat > "$HOME/dock_params.env" <<'ENV'
# 이 로봇의 실측값. 여기만 고치면 모든 명령(bringup, fuzzy, policy ...)이 같은 값을 씀. '=' 앞뒤에 빈칸 없이.
SCAN_YAW=            # scan_check로 정한 라이다 방향 [라디안], 소수점 있게. 예: 3.1416 또는 0.0
SCAN_FLIP=           # true 또는 false
CONTACT_OFFSET=0.12  # 바퀴축 가운데 ~ 접점 블록 끝 [m], 실측 전 가정값
LASER_Z=0.12         # 바닥 ~ 라이다 창 가운데 [m], 실측 전 가정값
LASER_X=0.0          # 바퀴축 ~ 라이다 가운데 [m], 라이다가 앞이면 +, 뒤면 -
MASK_DEG=            # 차체가 라이다를 가리는 방향이 있으면. 예: "150,180; -180,-150"
ENV
fi
grep -q 'deploy/pi_setup/dock_aliases.sh' "$HOME/.bashrc" || echo '[ -f ~/deploy/pi_setup/dock_aliases.sh ] && source ~/deploy/pi_setup/dock_aliases.sh' >> "$HOME/.bashrc"

log "2/4 dock_robot 빌드"
source /opt/ros/jazzy/setup.bash
[ -f "$HOME/uros_ws/install/local_setup.bash" ] && source "$HOME/uros_ws/install/local_setup.bash"
cd "$HOME/ros2_ws"
colcon build --packages-select dock_robot --symlink-install 2>&1 | tail -n 8
source install/setup.bash
[ "$(ros2 pkg executables dock_robot | wc -l)" -ge 8 ] || { echo "ERROR: 빌드가 안 됨"; exit 1; }

log "3/4 정책 파일 확인"
python3 - <<'PY'
import glob, os, numpy as np
for f in sorted(glob.glob(os.path.expanduser('~/policies/*.npz'))):
    z = np.load(f)
    assert z['W1'].shape[0] == 180 and z['W3'].shape[1] == 2 and int(z['n_beams']) == 180, f
    print('  ', os.path.basename(f), 'W1', z['W1'].shape, 'v_max', round(float(z['v_max']), 3), 'w_max', round(float(z['w_max']), 3))
PY

log "4/4 점검표"
PK="$(ros2 pkg list 2>/dev/null)"   # 파이프+pipefail로 grep -q를 쓰면 SIGPIPE 때문에 거짓이 될 수 있어 먼저 받아 둠
ok "dock_robot 빌드 ($(cat "$D/COMMIT" 2>/dev/null || echo '커밋 모름'))"
if grep -qx micro_ros_agent <<<"$PK"; then ok "micro-ROS 에이전트"; else no "micro-ROS 에이전트 -> bash ~/deploy/pi_setup/pi_microros_agent.sh (sudo 비밀번호 필요)"; fi
if grep -qx rplidar_ros <<<"$PK"; then ok "라이다 드라이버"; else no "라이다 드라이버 -> bash ~/deploy/pi_setup/pi_user_setup.sh"; fi
if [ -e /dev/rplidar ] && [ -e /dev/esp32 ]; then ok "포트 이름 /dev/rplidar, /dev/esp32"; else no "포트 이름 -> 라이다와 ESP32를 꽂고 sudo bash ~/ros2_ws/src/dock_robot/scripts/make_udev_rules.sh"; fi
V="$(dpkg-query -W -f '${Version}' ros-jazzy-teleop-twist-keyboard 2>/dev/null || true)"
if [ -n "$V" ] && dpkg --compare-versions "$V" ge 2.4.1; then ok "키보드 조종 $V (속도 설정이 먹음)"; else no "키보드 조종 ${V:-없음} -> 2.4.1 미만이면 켤 때 속도를 x, c 키로 줄여야 함"; fi
if grep -qE '^SCAN_YAW=-?[0-9]' "$HOME/dock_params.env" && grep -qE '^SCAN_FLIP=(true|false)' "$HOME/dock_params.env"; then ok "라이다 방향 값"; else no "라이다 방향 -> lidar, scancheck 로 정한 뒤 ~/dock_params.env"; fi
grep -q 'ROS_DOMAIN_ID=17' "$HOME/.bashrc" && ok "ROS_DOMAIN_ID=17" || no "~/.bashrc에 export ROS_DOMAIN_ID=17"
echo; echo "DEPLOY_DONE  (새 명령을 쓰려면 다시 접속하거나: source ~/.bashrc)"
