# Gazebo 시험용 환경 (source gz_env.sh). WSL Ubuntu 24.04, ROS 2 Jazzy, Gazebo Harmonic.
# ROS 통신은 이 PC 안에서만(다른 기기, 특히 Pi와 섞이지 않게): 도메인 42 + LOCALHOST.
source /opt/ros/jazzy/setup.bash
GZ_WS="${GZ_WS:-$HOME/gz_ws}"      # 다른 작업공간으로 시험하려면 GZ_WS=... 를 먼저 정함
[ -f "$GZ_WS/install/setup.bash" ] && source "$GZ_WS/install/setup.bash"
export ROS_DOMAIN_ID=42
export ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST
export GZ_IP=127.0.0.1
export GZ_PARTITION=dockgz
