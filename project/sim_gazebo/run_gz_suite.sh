#!/bin/bash
# Gazebo 종단 시험 묶음: (컨트롤러, 월드)마다 launch를 띄우고 run_episodes.py로 출발점을 돌린 뒤 끔.
# 사용 (WSL):  bash run_gz_suite.sh <결과폴더> "<label>|<controller>|<policy 파일 또는 ->|<world>|<출발점들>|<반복>" ...
# 예:          bash run_gz_suite.sh ~/gz_results/run2 "fuzzy|fuzzy|-|backwall|S1,S2,S3,S4,S5,S6|3" \
#                  "policy_C|policy|$HOME/gz_ws/policies/policy_C.npz|backwall_clutter|S1,S2|1"
HERE="$(cd "$(dirname "$0")" && pwd)"
source "$HERE/gz_env.sh"
OUT="$1"; shift
mkdir -p "$OUT"
for spec in "$@"; do
  IFS='|' read -r LABEL CTRL POLICY WORLD STARTS REP <<< "$spec"
  DATA="$OUT/rec_${LABEL}_${WORLD}"
  LOG="$OUT/launch_${LABEL}_${WORLD}.log"
  EXTRA=""
  [ "$CTRL" = "policy" ] && EXTRA="policy_path:=$POLICY"
  for TRY in 1 2 3 4 5; do          # 노드가 죽어 끊기면 launch부터 다시 띄워 남은 것만 이어서
  echo "=== (시도 $TRY) $LABEL ($CTRL) world=$WORLD starts=$STARTS x${REP:-1}  $(date +%T)"
  setsid ros2 launch "$HERE/gz_dock_test.launch.py" controller:=$CTRL world:=$WORLD data_dir:=$DATA $EXTRA >> "$LOG" 2>&1 &
  LPID=$!
  T0=$(date +%s)
  python3 "$HERE/run_episodes.py" --label "$LABEL" --world "$WORLD" --starts "$STARTS" --repeat "${REP:-1}" \
      --out "$OUT/$WORLD" --data_dir "$DATA" 2>&1 | grep --line-buffered -v "^\s*$"
  RC=${PIPESTATUS[0]}
  echo "    (이 묶음 벽시계 $(( $(date +%s) - T0 ))초, launch 포함)"
  kill -INT -$LPID 2>/dev/null; sleep 4; kill -9 -$LPID 2>/dev/null
  # 이 폴더에서 띄운 것만 끔 (같은 WSL에서 다른 작업이 ROS 노드를 돌릴 수 있으므로 넓은 패턴 금지)
  pkill -9 -f "gz sim .*$HERE/" 2>/dev/null; pkill -9 -f "parameter_bridge .*__node:=gz_bridge" 2>/dev/null; sleep 2
  [ "$RC" = 0 ] && break
  echo "    끊김(종료 코드 $RC) -> 다시"
  done
done
