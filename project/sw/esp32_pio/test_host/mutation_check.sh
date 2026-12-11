#!/usr/bin/env bash
# 시험이 정말 잡아내는지 확인 (12/12): main.cpp를 일부러 한 군데씩 망가뜨린 사본(/tmp)으로 호스트 시험을 돌려
# 실패하는 행이 나오는지 본다. 저장소의 main.cpp는 건드리지 않는다.
# 하나라도 살아남으면(실패 행 0, sed가 못 바꿈, 빌드 실패) 종료 코드 1.
#   wsl -d Ubuntu-24.04 -- bash -c "cd /mnt/c/Users/user/ros2-docking-robot/project/sw/esp32_pio/test_host && tr -d '\r' < mutation_check.sh | bash"
set -u
H="$(pwd)"
[ -f "$H/sim_firmware_test.cpp" ] || { echo "test_host 폴더에서 실행하세요"; exit 2; }
OUT="${TMPDIR:-/tmp}/esp32_host_test"; mkdir -p "$OUT"
F="-std=gnu++17 -O1 -DNO_MICROROS -I$H/stubs"
tr -d '\r' < "$H/../src/main.cpp" > "$OUT/main_orig.cpp"
BAD=0
mut() {  # 이름, sed 식
  sed "$2" "$OUT/main_orig.cpp" > "$OUT/mut_$1.cpp"
  if cmp -s "$OUT/mut_$1.cpp" "$OUT/main_orig.cpp"; then echo "$1: sed가 아무것도 안 바꿈 (식 확인) ← 문제"; BAD=1; return; fi
  g++ $F -DFW_SRC="\"$OUT/mut_$1.cpp\"" "$H/sim_firmware_test.cpp" -o "$OUT/mut_$1" 2>/dev/null || { echo "$1: 빌드 실패 ← 문제"; BAD=1; return; }
  "$OUT/mut_$1" > "$OUT/mut_$1.out"
  local n; n=$(grep -c '\*\*실패\*\*' "$OUT/mut_$1.out")
  printf '%s: 실패 행 수 = %s  (' "$1" "$n"
  grep '\*\*실패\*\*' "$OUT/mut_$1.out" | cut -d'|' -f2 | tr -d ' ' | tr '\n' ' '; echo ')'
  [ "$n" -gt 0 ] || { echo "  ↑ 살아남음: 이 망가짐을 잡는 시험이 없음"; BAD=1; }
}
mut no_fault        's/L.slow > RUN_N || R.slow > RUN_N/false/'                              # 폭주 감지 끔
mut pi_in_stop      's/if (m == DRV_PI) {$/if (m != DRV_RAW) {/'                             # 정지 중에도 PI
mut stby_never_low  's/else if (!run \&\& stby/else if (false \&\& stby/'                      # STBY를 안 내림
mut enc_ignored     's/int c = raw \* w.enc;/int c = raw;/'                                  # enc 부호 무시
mut raw_noclip      's/(float)constrain(l_in, -(double)RAW_U_MAX, (double)RAW_U_MAX)/(float)l_in/'   # /motor_test 안 자름
mut zero_not_stop   's/(es || fault || zero)/(es || fault)/'                                 # 0 명령을 정지 경로로 안 보냄
mut runaway_abs     's/(w.u > 0 ? w.v : -w.v) < RUN_V/fabsf(w.v) < RUN_V/'                   # 폭주 감지에서 방향(부호)을 안 봄
mut no_timeout      's/if (!estop \&\& (millis() - last_cmd_ms) > CMD_TIMEOUT_MS) estop = true;//'   # 통신 감시(0.2초) 없앰
if [ $BAD = 0 ]; then echo "모든 돌연변이가 잡힘"; else echo "살아남은 돌연변이가 있음"; fi
exit $BAD
