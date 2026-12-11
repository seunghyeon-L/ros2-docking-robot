#!/usr/bin/env bash
# 펌웨어 호스트 시험 (12/12). WSL Ubuntu(또는 Linux)에서 g++로 빌드해 돌린다. 보드·모터는 필요 없음.
#   Windows 저장소에서 바로:  wsl -d Ubuntu-24.04 -- bash /mnt/c/Users/user/ros2-docking-robot/project/sw/esp32_pio/test_host/run_tests.sh
#   (줄바꿈이 CRLF로 바뀌어 안 되면: tr -d '\r' < run_tests.sh | bash -s)
# 1) 새 펌웨어(../src/main.cpp) 시험 → 통과/실패 표, 하나라도 실패면 종료 코드 1
# 2) 비교용: 12/12 수정 전 펌웨어(커밋 7ce6cde)를 같은 모형으로 → 리뷰가 지적한 문제를 모형이 재현하는지
# 빌드 결과물은 저장소 밖(/tmp/esp32_host_test)에 만든다.
set -u
HERE="$(cd "$(dirname "${BASH_SOURCE[0]:-$0}")" 2>/dev/null && pwd)"
[ -f "$HERE/sim_firmware_test.cpp" ] || HERE="$(pwd)"
OUT="${TMPDIR:-/tmp}/esp32_host_test"
mkdir -p "$OUT"
CXX="${CXX:-g++}"
FLAGS="-std=gnu++17 -O1 -Wall -Wextra -Wshadow -DNO_MICROROS -I$HERE/stubs"

tr -d '\r' < "$HERE/../src/main.cpp" > "$OUT/main_new.cpp"
$CXX $FLAGS -DFW_SRC="\"$OUT/main_new.cpp\"" "$HERE/sim_firmware_test.cpp" -o "$OUT/sim_new" || { echo "빌드 실패 (새 펌웨어)"; exit 2; }

OLD_OK=0
if git -c safe.directory='*' -C "$HERE" show 7ce6cde:project/sw/esp32_pio/src/main.cpp 2>/dev/null | tr -d '\r' > "$OUT/main_old.cpp" && [ -s "$OUT/main_old.cpp" ]; then
  $CXX $FLAGS -DFW_OLD -DFW_SRC="\"$OUT/main_old.cpp\"" "$HERE/sim_firmware_test.cpp" -o "$OUT/sim_old" && OLD_OK=1
fi

"$OUT/sim_new"; RC=$?
if [ $OLD_OK = 1 ]; then "$OUT/sim_old"; else echo "(수정 전 펌웨어 비교는 건너뜀: git에서 7ce6cde를 못 읽음)"; fi
exit $RC
