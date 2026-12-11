#!/bin/bash
# Pi 5 (Ubuntu 24.04) 설정: README B단계 6·8번 + C단계 C-1·C-2. root로 실행 (sudo bash setup_root.sh)
set -euo pipefail
export DEBIAN_FRONTEND=noninteractive
export NEEDRESTART_MODE=a
APT_OPTS=(-y -o DPkg::Lock::Timeout=3600 -o Dpkg::Options::=--force-confdef -o Dpkg::Options::=--force-confold)
log(){ echo; echo "===== [$(date +%H:%M:%S)] $*"; }
# 켤 때 저절로 도는 보안 업데이트(unattended-upgrades)가 apt 잠금을 잡고 있으면 끝날 때까지 기다림 (12/12 첫 실행이 이것 때문에 멈춤)
wait_apt(){ local n=0; while fuser /var/lib/dpkg/lock-frontend /var/lib/dpkg/lock /var/lib/apt/lists/lock >/dev/null 2>&1; do
  if [ $((n % 6)) -eq 0 ]; then echo "다른 업데이트가 끝나길 기다리는 중... $((n*10))초 ($(date +%H:%M:%S))"; fi; n=$((n+1)); sleep 10; done; }

log "0/6 Ubuntu 저장소에 noble-updates, noble-backports 넣기 (12/12: 이 카드에는 noble, noble-security만 있어 liblz4-dev 버전 충돌)"
SRC=/etc/apt/sources.list.d/ubuntu.sources
if grep -q 'noble-updates' "$SRC"; then
  echo "이미 있음"
else
  cp "$SRC" /root/ubuntu.sources.bak-1212
  sed -i -E '0,/^Suites: noble$/s//Suites: noble noble-updates noble-backports/' "$SRC"
fi
grep '^Suites' "$SRC"

log "1/6 업데이트: apt update + full-upgrade (B단계 6)"
wait_apt
apt-get update
apt-get "${APT_OPTS[@]}" full-upgrade

log "2/6 robot 계정에 video, dialout 그룹 추가 (B단계 8: vcgencmd, 시리얼 포트)"
usermod -aG video,dialout robot
id robot

log "3/6 로케일, universe 저장소 (C-1)"
wait_apt
apt-get install "${APT_OPTS[@]}" locales software-properties-common curl
locale-gen en_US en_US.UTF-8
update-locale LC_ALL=en_US.UTF-8 LANG=en_US.UTF-8
add-apt-repository -y universe

log "4/6 ROS 2 apt 소스 (ros2-apt-source 패키지, C-1)"
V=$(curl -fsSL https://api.github.com/repos/ros-infrastructure/ros-apt-source/releases/latest | grep -F '"tag_name"' | awk -F'"' '{print $4}')
echo "ros-apt-source 버전: ${V}"
[ -n "${V}" ] || { echo "버전을 못 받음"; exit 1; }
CODENAME=$(. /etc/os-release && echo "${UBUNTU_CODENAME:-$VERSION_CODENAME}")
curl -fL -o /tmp/ros2-apt-source.deb "https://github.com/ros-infrastructure/ros-apt-source/releases/download/${V}/ros2-apt-source_${V}.${CODENAME}_all.deb"
dpkg -i /tmp/ros2-apt-source.deb

log "5/6 ROS 2 Jazzy ros-base + 개발 도구 + 로봇 패키지 (C-1, C-2)"
wait_apt
apt-get update
apt-get "${APT_OPTS[@]}" upgrade
apt-get install "${APT_OPTS[@]}" ros-jazzy-ros-base ros-dev-tools
apt-get install "${APT_OPTS[@]}" ros-jazzy-slam-toolbox ros-jazzy-navigation2 ros-jazzy-nav2-bringup \
  ros-jazzy-twist-mux ros-jazzy-teleop-twist-keyboard ros-jazzy-robot-state-publisher \
  ros-jazzy-tf2-tools python3-numpy

log "6/6 rosdep init"
[ -f /etc/ros/rosdep/sources.list.d/20-default.list ] || rosdep init

if [ -f /var/run/reboot-required ]; then
  log "DONE. 새 커널 등으로 재부팅 필요 → 1분 뒤 자동 재부팅"
  shutdown -r +1 "setup_root.sh finished"
else
  log "DONE. 재부팅 필요 없음"
fi
