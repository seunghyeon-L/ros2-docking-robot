# Gazebo 종단 시험: Pi용 ROS 2 노드를 Gazebo에 그대로 붙여 보기 (12/12, 데스크탑 WSL2)

> **모두 시뮬레이션 결과입니다. 실제 로봇 성능이 아닙니다.**
> 같은 출발점을 반복해도 라이다 잡음만 달라 대체로 같은 길로 갑니다. 그래서 횟수가 많아 보여도 통계(성공률)로 쓰면 안 됩니다.

## 0. 한눈에

- **무엇을 했나:** Pi에서 돌릴 `dock_robot` 패키지(인식, 퍼지, 정책, twist_mux, 기록기)를 **한 줄도 고치지 않고** Gazebo에 연결했습니다. 라이다·바퀴·오도메트리는 Gazebo가, 접점과 0.2초 명령 워치독은 ESP32 흉내 노드(`sim_esp32.py`)가 맡습니다.
- **2차 시험(12/12 오후, 이 문서의 중심):** 실물 실험과 같은 배치(충전대 뒤가 벽), `dock_robot` 9a768b7(본 시험 108번)과 326d256(안전 시험, 회귀 36번).
  - **깨끗함: 세 방식 모두 18/18.** **어지러움: 퍼지 18/18, 정책 A 7/18, 정책 C_sim 6/18.** 정책은 대부분 접점까지 가지만 **비뚤게** 닿습니다(옆 2cm 넘거나 10° 넘음).
  - **이유 하나를 찾음:** 학습은 라이다 180점으로 했는데 실물과 Gazebo는 한 바퀴 약 500점입니다. 같은 배치를 2D에서 500점으로 돌리면 C_sim이 274/300 → **171/300**로 떨어집니다(3장).
  - **정지·잠금·개입 시험 7개 중 6개 합격.** 불합격 1개: 접점 회로가 고장 나면 **바퀴가 헛도는 채로 충전대를 계속 밉니다**(4장).
  - **기록기 → 분석 스크립트 흐름은 동작**합니다. 108번 모두 이름·조건·출발점·결과 칸이 맞았습니다(5장).
- **1차 시험(12/12 오전):** 벽이 1.5m 이상 멀면 학습 정책이 많이 실패한다는 것을 찾았고, 그래서 실험 배치를 "벽에 붙임"으로 바꿨습니다(6장).

## 1. 파일

| 파일 | 내용 |
|---|---|
| `gz_geom.py` | 치수·판정 한곳 모음(충전대, 로봇, 성공 기준, 출발점 S1~S6, 물건 자리). `project/learning/dock_config.py`와 같은 값 |
| `make_world.py` | SDF 5개를 만듦(SDF를 직접 고치지 말고 이것을 고쳐 다시 실행). dock_config와 값이 같은지 확인함 |
| `dock_world_backwall.sdf` | **실물 실험 배치, 깨끗함**: 충전대 뒤가 벽(틈 9cm), 옆 벽 ±1.8m, 앞 벽 2.6m |
| `dock_world_backwall_clutter.sdf` | **실물 실험 배치, 어지러움**: 위 + 상자(왼쪽 14cm), 페트병(오른쪽 11cm), 의자(오른쪽 29cm). 접근 길은 비움 |
| `dock_world.sdf`, `dock_world_clutter.sdf` | 1차 시험 배치(사방 벽이 1.5m 이상) |
| `dockbot.sdf` | 로봇만 따로(월드 안에도 같은 모델이 들어 있음) |
| `bridge.yaml` | `/clock` `/scan` `/odom` `/ground_truth/odom`(Gazebo→ROS), `/cmd_vel_motor`(ROS→Gazebo 바퀴) |
| `sim_esp32.py` | ESP32 흉내: ① 정답 자세 → `/dock_contact`(50Hz, best-effort) ② `/cmd_vel`이 0.2초 끊기면 0(`/cmd_vel_motor`). `mute_contact`로 접점 고장 흉내 |
| `gz_dock_test.launch.py` | Gazebo + 브리지 + ESP32 흉내 + `dock_robot`의 `fuzzy.launch.py`/`policy.launch.py` |
| `run_episodes.py`, `run_gz_suite.sh` | 출발점마다 옮기고 `/episode/start`로 돌리고 정답 자세로 판정. 노드가 죽으면 그 에피소드를 버리고 이어서 돎 |
| `safety_tests.py` | 정지·잠금·개입 시험 7가지(4장) |
| `check_analysis.py` | 기록기 CSV → `analyze_trials.py` 흐름 확인(5장, Windows) |
| `compare_2d.py` | 같은 출발점·같은 물건 배치를 2D 시뮬레이터에서 50회씩(`--beams500` = 라이다 500점 입력) |
| `render_views.py`, `plot_results.py` | 카메라 화면 저장(WSL), 그림(Windows, 한글 글꼴) |
| `gz_env.sh` | ROS 도메인 42 + 이 PC 안에서만 통신(Pi와 섞이지 않게) |
| `results/run2/` | 2차: `{backwall,backwall_clutter}/results.csv`·`ep_*.npz`, `recorder/`(기록기가 쓴 CSV 원본), `safety/`(명령·자세 기록), `safety_all.json`(판마다 결과) |
| `results/run2_head/` | 패키지 326d256으로 한 회귀 시험 36번(판정·기록기 CSV) |
| `results/run1/`, `compare_2d*.csv`, `render/` | 1차 결과, 2D 비교(180점/500점), 카메라 원본 |
| `dock_sim.launch.py`, `episode_bench.py` | 시뮬레이터만 띄우기, 처음 속도 측정 |

## 2. 실행 방법 (WSL Ubuntu-24.04)

`/mnt/c` 안에서는 빌드하지 않습니다. 패키지는 WSL 쪽 `~/gz_ws`에 복사해서 빌드합니다.
```bash
# 1) 패키지 복사·빌드, 정책 복사, Gazebo 파일 복사 (패키지나 이 폴더가 바뀌면 다시)
mkdir -p ~/gz_ws/src ~/gz_ws/policies ~/gz_ws/sim_gazebo
rsync -a --delete --exclude .omc --exclude __pycache__ /mnt/c/Users/user/ros2-docking-robot/project/ros2_ws/src/dock_robot/ ~/gz_ws/src/dock_robot/
source /opt/ros/jazzy/setup.bash && cd ~/gz_ws && colcon build --packages-select dock_robot
cp /mnt/c/Users/user/ros2-docking-robot/project/learning/models/policy_{A,C}.npz ~/gz_ws/policies/
cp /mnt/c/Users/user/ros2-docking-robot/project/sim_gazebo/*.{py,yaml,sh,sdf} ~/gz_ws/sim_gazebo/
sed -i 's/\r$//' ~/gz_ws/sim_gazebo/*            # Windows 줄끝 제거

# 2) 한 묶음: "이름|fuzzy 또는 policy|정책 파일|월드|출발점|반복"  (18번 = 약 6분)
bash ~/gz_ws/sim_gazebo/run_gz_suite.sh ~/gz_results/run2 \
  "fuzzy|fuzzy|-|backwall|S1,S2,S3,S4,S5,S6|3" \
  "policy_C|policy|$HOME/gz_ws/policies/policy_C.npz|backwall_clutter|S1,S2,S3,S4,S5,S6|3"

# 3) 정지·잠금 시험 (약 3분): 터미널 두 개, 둘 다 먼저 source ~/gz_ws/sim_gazebo/gz_env.sh
ros2 launch ~/gz_ws/sim_gazebo/gz_dock_test.launch.py controller:=fuzzy world:=backwall data_dir:=$HOME/gz_results/safety_rec
python3 ~/gz_ws/sim_gazebo/safety_tests.py --out ~/gz_results/safety --data_dir ~/gz_results/safety_rec
```
Windows (그림, 분석 흐름 확인, 2D 비교):
```powershell
project\learning\.venv\Scripts\python.exe -B project\sim_gazebo\plot_results.py
project\learning\.venv\Scripts\python.exe -B project\sim_gazebo\check_analysis.py
project\learning\.venv\Scripts\python.exe -B project\sim_gazebo\compare_2d.py --n 50              # --beams500을 붙이면 500점 입력
```
- heading 0 = **충전대 축과 나란히** 충전대 쪽을 봄(실험 절차 12/12 확정과 같음).
- **launch에 `SetParameter(use_sim_time)`를 쓰지 마세요.** 그러면 `dock_robot.yaml`에 적힌 값이 launch 인자(`controller`, `speed_scale`, `aim_ahead`)를 덮어씁니다. 12/12에 기록 이름이 `none`으로 나와서 찾았습니다. 패키지를 평소처럼 띄우면 launch 인자가 제대로 먹는 것을 확인했습니다(`speed_scale:=0.5` → 0.5, `controller` → `fuzzy`/`policy_A`).

## 3. 2차 결과: 실물 실험과 같은 배치 (시뮬레이션)

판정은 정답 자세로 했습니다. 접점이 닿을 때(3번 연속) **옆 어긋남 ≤ 2cm, 방향 오차 ≤ 10°**이고, **그 전에 날개·물건에 닿지 않았으면** 성공입니다. 30초 제한. `policy_C` = C_sim(시뮬레이터 자동 교정, 사람 개입 아님).

### 깨끗함 (`backwall`)

세 방식 모두 출발점 6개 × 3번 = **18/18 성공**. 접점까지 10~15초, 옆 어긋남 최대 0.5cm, 방향 오차 최대 6°.

### 어지러움 (`backwall_clutter`, 상자·페트병·의자)

| 출발점 | 퍼지 | 정책 A | 정책 C_sim |
|---|---|---|---|
| S1 | 3/3 | 3/3 | 3/3 |
| S2 | 3/3 | 3/3 | **0/3** 비뚤게 닿음 (옆 -1.1~-0.9cm, +12.9~+13.5°) |
| S3 | 3/3 | **1/3** 비뚤게 닿음 (옆 +1.3~+1.4cm, -10.3~-10.2°) | **1/3** 비뚤게 닿음 (옆 +2.0cm, -10.5~-10.2°) |
| S4 | 3/3 | **0/3** 날개에 걸림 | **0/3** 비뚤게 닿음 (옆 +2.2~+2.5cm, -8.5~-8.1°) |
| S5 | 3/3 | **0/3** 날개 먼저 (옆 +2.4~+2.5cm, +5.3~+6.0°) | **2/3** 멈춰 섬 |
| S6 | 3/3 | **0/3** 비뚤게 닿음 (옆 -0.6~+0.1cm, +11.2~+11.5°) | **0/3** 비뚤게 닿음 (옆 -1.1~-0.7cm, +13.9~+15.1°) |
| **합계** | **18/18** | **7/18** | **6/18** |

- **반복 3번은 독립 시험이 아닙니다.** 라이다 잡음만 다릅니다. 그래도 C_sim의 어지러움은 같은 출발점에서도 결과가 갈립니다: 패키지를 최신으로 바꿔 1번씩 더 돌리니 C_sim 4/6, A 2/6, 퍼지 6/6(깨끗함은 모두 6/6, `results/run2_head/`).
- **이 물건 배치 하나의 결과입니다.** 물건 자리를 무작위로 바꾼 2D 평가에서는 C_sim이 500점 입력으로도 82%였습니다(`project/learning/README_learning.md`). 실물에서도 **물건 자리에 따라 결과가 크게 달라질 수 있으니** 사진을 남기고 같은 자리에 두세요.

**왜 2D와 다른가 (같은 배치를 2D 시뮬레이터에 그대로 넣음, 출발점마다 50회, `compare_2d.py`)**

| 방식 | 깨끗함, 180점 | 깨끗함, 500점 | 어지러움, 180점 | 어지러움, 500점 | Gazebo 어지러움 |
|---|---|---|---|---|---|
| 정책 C_sim | 300/300 | 300/300 | 274/300 | **171/300** | 6/18 |
| 정책 A | 178/300 | 184/300 | 126/300 | **85/300** | 7/18 |
| 퍼지 + 실제 ROS 인식기 | – | 300/300 | – | 300/300 | 18/18 |

- 180점 = 2D 학습 때 입력(칸마다 1점). 500점 = 실물 C1·Gazebo·`policy_node`의 입력(한 칸에 2~3점, 가장 가까운 값). 얇은 물건(의자 다리, 페트병) 근처에서 값이 달라집니다.
- 같은 자리에서 찍은 Gazebo 스캔은 2D 500점 스캔과 거의 같았습니다(10cm 넘게 다른 칸이 180칸 중 0~5칸).
- 500점으로도 Gazebo만큼 낮아지지는 않습니다. **나머지 차이의 원인은 아직 모릅니다(미확인).**
- **12/12 밤에 고침:** 학습도 500점으로 바꿔 다시 배웠습니다. 같은 물건 배치(Gazebo, 출발점 6 × 3회): 한 종류 방 C 18/18, A 12/18. **로봇에 올리는 여러 방 판**은 C 16/18(실패 2회 모두 S3: 비뚤게 1, 멈춤 1), A 13/18, 깨끗함은 C 18/18(`results/run3/`). 즉 라이다 점 수가 큰 원인이었습니다.

## 4. 정지·잠금·개입 시험 (시뮬레이션, 퍼지 노드, 각 1회)

그림 `figs/gz_safety_traces.png`, 기록 `results/run2/safety/`.

| 시험 | 기대 | 결과 | 근거 |
|---|---|---|---|
| 달리는 중 `dock_detector`를 죽임 | 멈추고 돌지 않음 | 합격 | 죽이기 전 v=0.050m/s. 0.39초 뒤부터 0만 나감(26번, 약 2초), 그 뒤 조용. 그 사이 2.3cm 더 감. 정지 뒤 9초 동안 이동 0.0mm, 회전 0.00도 |
| 달리는 중 `/dock/enable false` | 0 명령 1초 → 조용 | 합격 | 끄기 전 v=0.050m/s. 끈 뒤 /cmd_vel 0이 1.02초(15번) 이어지고 3.0초 조용. 0.5초 뒤부터 이동 0.0mm, 회전 0.00도 |
| `/dock_stop` 잠금 → 풀기 | 자동·사람 모두 막힘 → 풀면 이어 감 | 합격 | 잠긴 3.5초 동안 자동 50번·사람 15번 보냈지만 /cmd_vel 0번. 로봇 이동 0.0mm. 풀고 0.05초 뒤 자동 명령이 나가 2.5초에 12.1cm 감 |
| 사람 명령 2초 | 사람 값만 나감 → 0.5초 뒤 자동 | 합격 | 사람 명령 2초 동안 /cmd_vel 19번 모두 사람 값=True(그동안 자동도 29번 보냄). 마지막 사람 명령 0.55초 뒤 자동 복귀 → result=contact. 기록기: 개입 1번, 25칸, 개입 줄 cmd=사람 명령 True |
| 접점 닿음 | 정지, result=contact | 합격 | 접점 뒤 0.00초 안에 0 명령으로 바뀌고 0이 1.06초(17번), 그 뒤 조용. 접점 뒤 이동 1.2mm, 회전 0.01도. 기록기 result=contact, success_manual='' |
| 코앞에서 충전대 안 보임 + 접점 없음 | 직진 최대 3초 → 정지, 회전 없음 | 합격 | 놓친 뒤 0.04m/s 직진만 나감=True, 2.91초에 정지, 그 뒤 7초 동안 0만. 방향 변화 0.0도(찾기 회전 없음) |
| 접점 회로 고장, 인식은 됨 | 스스로 정지 | **불합격** | 판에 닿은 뒤 12초 동안 계속 밂(스스로 안 멈춤). 닿은 뒤 방향 변화 0.5도, 명령 최대 v=0.050m/s 회전 =0.05rad/s |

표는 최신 패키지(`dock_robot` 326d256) 결과입니다. 9a768b7도 같은 6개 합격, 1개 불합격이었습니다(`results/run2/safety_all.json`).

**불합격의 원인 (확인함):** 멈춤 감시(`dock_controller.py:186-214`)가 `/odom`만 봅니다. 바퀴가 헛돌면 로봇은 서 있어도 `/odom`은 계속 나갑니다(잰 값: `/odom` 0.047m/s, 라이다로 본 거리는 0.011m 그대로).
- 바퀴가 **막히는** 로봇(모터 힘을 0.05 N·m로 제한)에서는 감시가 1.6초에 세웠습니다(9a768b7). 즉 감시 자체는 동작합니다.
- **실물 모터가 막힐지 헛돌지는 미확인입니다.** 배선이 끝나면 로봇을 벽에 대고 `/cmd_vel` 0.05m/s를 2초만 줘 보면 알 수 있습니다(손은 스위치에).
- `/episode/start`로 시작하면 30초 시간 초과가 세웁니다. `dockon`(`/dock/enable`)만 쓰면 사람이 멈출 때까지 계속 밉니다.
- **고침(패키지에 넣음, 12/12 18시):** 8cm 가라고 했는데 라이다로 본 충전대 거리가 1cm도 안 변하면 정지합니다. 저장소 밖에서 시험해 7개 모두 합격(1.5초에 정지), 단위 시험 76개 통과, 에피소드 18번(세 방식)에서 헛작동 0번(A가 날개를 밀던 1번은 제대로 세움). 적용: `git apply project/sim_gazebo/proposed_dock_robot.patch`
- 같은 패치에 종료 오류 처리(`node_main.py:17`)도 들어 있습니다. launch를 Ctrl+C로 끌 때 8번 중 5번 나던 오류 출력이 0번이 됩니다(동작에는 영향 없는 겉보기 문제).

**알아 둘 것:** `/dock_stop` 잠금을 풀면 자동이 켜져 있던 로봇은 **바로(0.05초) 다시 움직입니다.** 그래서 `estop` 명령은 자동도 함께 끕니다. 사람 명령이 끝나면 약 0.5초 동안 명령이 비어 로봇이 잠깐 멈췄다가 이어 갑니다.

## 5. 기록기 → 분석 흐름

- **기록기 CSV:** 108번(+ 최신 패키지 36번) 모두 `controller`(`fuzzy`/`policy_A`/`policy_C`), `condition`(`clean`/`clutter`), `start_pose`가 맞고, 접점이 닿으면 `result=contact`에 `success_manual`은 빈칸, 실패하면 `fail`/`timeout`에 0이었습니다. 접점 뒤에는 0 명령이 1.00~1.07초 나가고 조용해집니다(접점 104번 모두).
- **분석:** 그 CSV를 임시 폴더에 복사해 `success_manual`을 정답 판정으로 채우고 `project/experiments/analyze_trials.py`에 넣었더니 **횟수와 성공 수가 정답과 모두 같았습니다**(`check_analysis.py`). 빈칸을 안 채우면 "접점은 닿았는데 빈칸: 104회"라고 알려 줍니다.
- **접점 ≠ 성공이 꼭 필요했습니다:** 어지러움에서 접점이 닿은 50번 중 19번이 실패 판정이었습니다.

| 분석 쪽에서 찾은 것 (줄 번호는 커밋 3388c70 기준, 저는 고치지 않음) | 어디 | 제안 |
|---|---|---|
| **6번 모두 성공(6/6)이면 그림을 그리다 죽음.** 한 라운드에서 방식 하나가 다 성공하면 바로 생김(21/21, 0/11 등도). 소수 계산 오차로 오차막대 길이가 아주 작은 음수가 됨. 표 파일은 저장되지만 그림과 화면 출력이 없음 | `analyze_trials.py:67` (죽는 곳 207) | `return p, min(p, max(0.0, c - h)), max(p, min(1.0, c + h))` (1~300번 모든 경우 확인) |
| 출력을 파일·파이프로 보내면 Windows(cp949)에서 `UnicodeEncodeError`로 멈춤. 표 파일은 이미 저장된 뒤라 결과는 남음(빈칸뿐일 때는 안내문이 안 나옴) | `analyze_trials.py:228`, `238` | `main()` 첫 줄에 `sys.stdout.reconfigure(encoding="utf-8")` |
| 안내된 `project/learning/.venv`에 scipy가 없어 **방식끼리의 p값이 안 나옴** | `analyze_trials.py:72` | `.venv`에 scipy 설치, 또는 `math.comb`로 직접 계산 |
| 기록기 CSV에는 `collision` 칸이 없어 **충돌이 늘 0으로 나옴**(실제로는 날개에 부딪힘 6번) | `analyze_trials.py:22` | 칸이 없으면 "–"로 표시하거나 `failure_cause`에서 세기. 순서표(`schedule_*.csv`)를 쓰면 문제없음 |

## 6. 1차 시험: 벽 위치가 정책 성패를 가름 (실험 배치를 바꾼 근거)

학습 정책은 충전대 뒤 1~25cm에 벽이 있는 방에서만 배웠습니다(`project/learning/sim2d.py:99`). 벽이 1.5m 이상 먼 방에서는 이렇게 됩니다.

| 방식 | Gazebo, 벽 가까이 | Gazebo, 벽 멀리 | 2D(출발점마다 50회), 벽 가까이 | 2D, 벽 멀리 |
|---|---|---|---|---|
| 퍼지(V자 인식) | 6/6 | 6/6 | 300/300 | 300/300 |
| 정책 C_sim | 6/6 | **4/6** | 300/300 | **185/300** |
| 정책 A | 6/6 | **2/6** | 192/300 | **63/300** |

- 벽이 먼 Gazebo에서 실패한 출발점(C: S5·S6, A: S2·S3·S5·S6)은 2D에서도 실패가 많은 출발점입니다. Gazebo 탓이 아니라 학습 때 못 본 방 모양 때문으로 봅니다.
- 벽 멀리 + 어지러움(S2, S6만): 퍼지 2/2, C_sim 1/2, A 1/2(S6은 둘 다 거의 멈춰 30초).
- 이때 "접점은 닿았지만 비뚤어진" 경우가 2번 있었고(방향 14.4°, 옆 2.7cm), 그래서 기록기가 접점을 성공으로 세지 않게 바뀌었습니다.
- 정책 A가 벽 가까운 Gazebo에서는 다 되는데 2D에서는 64%인 이유는, 2D에만 있는 무작위 요소(모터 지연, 바퀴 미끄러짐, 라이다 각도 오차) 때문으로 봅니다(추정). **실물은 2D 쪽에 더 가까울 수 있습니다.**
- 1차는 옛 패키지(e29c36b)와 옆 벽 ±1.5m로 했고, 자세한 값은 `results/run1/*/results.csv`에 있습니다.

## 7. 실제 로봇과 다른 점

| 항목 | Gazebo | 실제 |
|---|---|---|
| 라이다 | 500점/바퀴, 10Hz, 0.05~12m, 잡음 1cm(가정), 빠지는 빔 없음, 한순간에 찍음 | RPLIDAR C1: 돌면서 찍음, 잡음·빠짐·검은 면 반사 미확인, 차체가 가릴 수 있음 |
| 라이다 위치 | 바퀴축 가운데 바로 위, 높이 0.12m, 방향 0 | 실측 전(`scan_check`로 정함) |
| 바퀴·모터 | 명령 속도를 거의 그대로 냄. **힘이 무한이라 벽에 막히면 바퀴가 헛돎** | TT 모터(1:90): 막히면 멈출지 헛돌지 미확인 |
| 오도메트리 | 바퀴 회전으로 계산, 평소엔 거의 정확 | 엔코더, 미끄러짐·바퀴 간격 오차 |
| 접점 | 정답 자세로 계산: 블록 앞면이 판에서 4mm 안 + 블록 가운데가 판 폭 안 | 로봇 동테이프 2줄이 충전대 동테이프에 실제로 닿아야 함 |
| 워치독 | 0.2초(흉내) | 0.2초(펌웨어) |
| 통신 | 같은 PC 안. micro-ROS·직렬 통신 지연 없음 | ESP32 ↔ 에이전트 ↔ Pi |
| 무게·마찰·차체 폭 | 1.2kg, 마찰 1.0, 폭 0.15m (가정) | 미측정 |
| 계산 속도 | 데스크탑: 인식 평균 7.4ms(혼자 돌 때) | Pi 5에서는 미측정 |

## 8. 그림 (`figs/`, 모두 그림 안에 시뮬레이션이라고 적음)

| 파일 | 내용 |
|---|---|
| `gz_real_layout_trajectories.png` | **2차**: 실물 실험 배치, 깨끗함/어지러움 × 퍼지/A/C_sim 궤적 |
| `gz_safety_traces.png` | **2차**: 정지·잠금·개입 시험 7가지의 명령과 실제 속도 |
| `gz_layout_effect_2d.png` | 1차: 2D에서 벽 가까이 vs 멀리 성공률 |
| `gz_trajectories.png` | 1차: 벽 멀리/가까이/어지러움 궤적 |
| `gz_render_top.png`, `gz_render_persp.png` | 1차: Gazebo 카메라 화면(퍼지, 벽 멀리 + 어지러움, S6) |

실제 실습 사진으로 쓰지 마세요.

## 9. 시간과 한계

- 실시간 속도로 돌렸습니다(측정 0.98~1.00배). 에피소드 하나에 접점까지 10~24초, 옮기기·기다리기 포함 약 20초. 18번 묶음이 약 6분, 본 시험 108번이 약 38분입니다.
- 시험 중 다른 작업이 CPU를 많이 써서 인식 계산이 평균 24ms(최대 46ms)까지 늘었지만 라이다 주기(100ms)보다는 짧았습니다. 혼자 돌 때는 7.4ms였습니다.
- 본 시험 108번은 `dock_robot` 9a768b7로, 안전 시험과 회귀 36번은 그 뒤 나온 326d256으로 했습니다.
- 물리 값(무게, 마찰, 모터)과 라이다 잡음은 가정값이고, 로봇을 놓는 자리·각도 오차가 없습니다. 실물에서는 테이프에 맞춰도 몇 mm, 몇 도씩 달라집니다.
- 정지·잠금 시험은 퍼지 노드로 각 1번입니다. 정책 노드에서 라이다가 끊기는 경우(`scan_timeout`)와 실제 키보드 조종은 시험하지 않았습니다.
