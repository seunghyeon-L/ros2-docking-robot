#!/bin/bash
# 도킹 프로그램을 하나만 깨끗하게 켜기. 사용: bash ~/dockup.sh fuzzy|A|C [속도배율]
source ~/env17.sh; source ~/deploy/pi_setup/dock_aliases.sh
pkill -INT -x ros2; sleep 2
for n in micro_ros_agent rplidar_node twist_mux dock_detector fuzzy_dock policy_dock policy_node odom_to_tf battery_monitor episode_recorder drive_web ros2; do pkill -x "${n:0:15}"; done; sleep 1.5
for n in micro_ros_agent rplidar_node twist_mux dock_detector fuzzy_dock odom_to_tf battery_monitor episode_recorder; do pkill -9 -x "${n:0:15}"; done
ps -eo pid,comm,args | grep -E "dock_robot|rplidar|micro_ros|twist_mux" | grep -v grep | cut -c1-140
for i in $(seq 1 20); do timedatectl | grep -q "synchronized: yes" && break; sleep 1; done; date
_dock_args || exit 1; _esp_wake
if [ "$1" = fuzzy ]; then L=(fuzzy.launch.py); else L=(policy.launch.py "policy_path:=$HOME/policies/policy_$1.npz"); fi
setsid nohup ros2 launch dock_robot "${L[@]}" "${DOCK_ARGS[@]}" speed_scale:=${2:-1.0} > ~/fuzzy.log 2>&1 < /dev/null &
sleep 18; ros2 node list; pgrep -c -x micro_ros_agent
