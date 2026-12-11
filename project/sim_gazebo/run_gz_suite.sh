#!/bin/bash
# Gazebo 종단 시험 묶음: (컨트롤러, 월드)마다 launch를 띄우고 run_episodes.py로 출발점을 돌린 뒤 끔.
# 사용 (WSL):  bash run_gz_suite.sh <결과폴더> "<label>|<controller>|<policy 파일 또는 ->|<world>|<출발점들>" ...
# 예:          bash run_gz_suite.sh ~/gz_results/run1 "fuzzy|fuzzy|-|clean|S1,S2,S3,S4,S5,S6" \
#                  "policy_C|policy|$HOME/gz_ws/policies/policy_C.npz|clean|S1,S2"
HERE="$(cd "$(dirname "$0")" && pwd)"
source "$HERE/gz_env.sh"
OUT="$1"; shift
mkdir -p "$OUT"
for spec in "$@"; do
  IFS='|' read -r LABEL CTRL POLICY WORLD STARTS <<< "$spec"
  DATA="$OUT/rec_${LABEL}_${WORLD}"
  LOG="$OUT/launch_${LABEL}_${WORLD}.log"
  EXTRA=""
  [ "$CTRL" = "policy" ] && EXTRA="policy_path:=$POLICY"
  echo "=== $LABEL ($CTRL) world=$WORLD starts=$STARTS  $(date +%T)"
  setsid ros2 launch "$HERE/gz_dock_test.launch.py" controller:=$CTRL world:=$WORLD data_dir:=$DATA $EXTRA > "$LOG" 2>&1 &
  LPID=$!
  T0=$(date +%s)
  python3 "$HERE/run_episodes.py" --label "$LABEL" --condition "$WORLD" --starts "$STARTS" \
      --out "$OUT/$WORLD" --data_dir "$DATA" 2>&1 | grep -v "^\s*$"
  echo "    (이 묶음 벽시계 $(( $(date +%s) - T0 ))초, launch 포함)"
  kill -INT -$LPID 2>/dev/null; sleep 4; kill -9 -$LPID 2>/dev/null
  pkill -9 -f "gz sim -s" 2>/dev/null; pkill -9 -f parameter_bridge 2>/dev/null; sleep 2
done
