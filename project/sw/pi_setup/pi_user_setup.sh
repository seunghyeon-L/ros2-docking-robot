#!/bin/bash
# README C-1 끝부분(bashrc, rosdep update) + C-3(라이다 드라이버 빌드). robot 계정으로 실행, sudo 없음
set -e
log(){ echo; echo "===== [$(date +%H:%M:%S)] $*"; }
log "그룹, 커널"; id; uname -r
log "전원·온도 (vcgencmd)"; vcgencmd measure_temp; vcgencmd get_throttled; vcgencmd pmic_read_adc EXT5V_V || true
log "bashrc에 ROS 2 설정"
grep -q '/opt/ros/jazzy/setup.bash' ~/.bashrc || echo 'source /opt/ros/jazzy/setup.bash' >> ~/.bashrc
grep -q 'ROS_DOMAIN_ID' ~/.bashrc || echo 'export ROS_DOMAIN_ID=17' >> ~/.bashrc
source /opt/ros/jazzy/setup.bash
export ROS_DOMAIN_ID=17
log "rosdep update"; rosdep update
log "ROS 2 패키지 확인"; echo "패키지 수: $(ros2 pkg list | wc -l)"; ros2 pkg list | grep -E '^(slam_toolbox|nav2_bringup|twist_mux|teleop_twist_keyboard|robot_state_publisher)$' || true
log "라이다 드라이버 소스 (C-3)"
mkdir -p ~/ros2_ws/src
cd ~/ros2_ws/src
[ -d rplidar_ros ] || git clone -b ros2 https://github.com/Slamtec/rplidar_ros.git
cd rplidar_ros && git log --oneline -1
log "rosdep check (빠진 의존성이 있으면 sudo로 설치해야 함)"
cd ~/ros2_ws
rosdep check --from-paths src --ignore-src || echo "ROSDEP_MISSING"
log "colcon build"
colcon build --symlink-install 2>&1 | tail -n 20
grep -q 'ros2_ws/install/setup.bash' ~/.bashrc || echo 'source ~/ros2_ws/install/setup.bash' >> ~/.bashrc
source ~/ros2_ws/install/setup.bash
log "C1 실행 파일 확인"
ls ~/ros2_ws/install/rplidar_ros/share/rplidar_ros/launch/ | grep -i -E 'c1' || echo "C1 launch 없음"
log "USER_DONE"
