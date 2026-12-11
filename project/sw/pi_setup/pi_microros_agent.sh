#!/bin/bash
# Pi에 micro-ROS 에이전트를 소스로 빌드 (README F-4/F-5: ESP32 펌웨어와 USB 시리얼 921600으로 통신)
# 실행(데스크탑 터미널, sudo 비밀번호는 사용자가 입력):
#   ssh -t dockbot "sudo -v && bash ~/pi_microros_agent.sh 2>&1 | tee ~/agent_build.log"
# sudo -v로 먼저 비밀번호를 한 번 받아 두면, 중간에 rosdep이 apt로 빠진 꾸러미를 깔 때 다시 묻지 않음(15분 안).
set -e
log(){ echo; echo "===== [$(date +%H:%M:%S)] $*"; }
source /opt/ros/jazzy/setup.bash

log "1/4 micro_ros_setup 내려받기 (jazzy 브랜치)"
mkdir -p ~/uros_ws/src
cd ~/uros_ws
[ -d src/micro_ros_setup ] || git clone -b jazzy https://github.com/micro-ROS/micro_ros_setup.git src/micro_ros_setup
(cd src/micro_ros_setup && git log --oneline -1)

log "2/4 의존성 (rosdep)"
rosdep update
rosdep install --from-paths src --ignore-src -y

log "3/4 micro_ros_setup 빌드"
colcon build
source install/local_setup.bash

log "4/4 에이전트 작업공간 만들고 빌드 (몇 분 걸림)"
ros2 run micro_ros_setup create_agent_ws.sh
ros2 run micro_ros_setup build_agent.sh
source install/local_setup.bash
grep -q 'uros_ws/install/local_setup.bash' ~/.bashrc || echo 'source ~/uros_ws/install/local_setup.bash' >> ~/.bashrc
ros2 pkg list | grep -E '^micro_ros_agent$' && echo "AGENT_BUILD_DONE"
echo "실행: ros2 run micro_ros_agent micro_ros_agent serial --dev /dev/serial/by-id/<ESP32 이름> -b 921600"
