# Gazebo 종단 시험: Pi용 ROS 2 노드를 Gazebo에 그대로 붙여 보기 (12/12, 데스크탑 WSL2)

> **시뮬레이션 결과입니다. 실제 로봇 성능이 아닙니다.** 출발점마다 1번씩만 돌린 점검(스모크 테스트)이라 통계가 아닙니다.

## 0. 한눈에

- **무엇을 했나:** Pi에서 돌릴 `dock_robot` 패키지(V자 인식 `dock_detector`, `fuzzy_dock`, `policy_node`, `twist_mux`, `episode_recorder`, `odom_to_tf`)를 **한 줄도 고치지 않고** Gazebo에 연결했습니다.
  라이다(`/scan`)·바퀴(`/cmd_vel`)·오도메트리(`/odom`)는 Gazebo가 내고, 접점(`/dock_contact`)은 정답 위치로 계산하는 작은 노드가 냅니다. 모든 노드는 시뮬레이션 시계(`use_sim_time`)로 돕니다.
- **결과:** Pi 쪽 흐름(라이다 → 인식 → 퍼지/정책 → twist_mux → 바퀴 → 접점 → 기록)이 **끝까지 동작**합니다. 퍼지는 14번 모두 성공(깨끗함 6, 뒤 벽 6, 어지러움 2).
- **가장 중요한 발견 (일요일 실험 전에 정해야 함):** 정책 A·C는 **충전대 바로 뒤(1~25cm)에 벽이 있는 방**에서만 배웠습니다(`project/learning/sim2d.py:99`).
  그런데 실험 절차는 충전대를 **벽에서 1.5m 이상** 떨어뜨립니다(`project/experiments/실험_절차.md:21`). 이 배치에서 정책이 많이 실패합니다.
  - Gazebo(출발점 6개 × 1회): 뒤 벽 가까이 C 6/6, A 6/6 → 벽 멀리 **C 4/6, A 2/6**. 퍼지는 둘 다 6/6.
  - 2D 시뮬레이터(같은 출발점 × 50회): C 300/300 → **185/300**, A 192/300 → **63/300**, 퍼지 300/300 → 300/300.
  - 고르는 방법: (가) 실물 실험에서 충전대를 **벽에 붙여**(틈 25cm 이하) 학습 환경과 맞춘다, (나) 2D 학습에 '먼 벽' 방을 섞어 다시 학습한다, (다) 그대로 두고 "학습 환경과 다른 배치"라고 밝힌다. **사용자 결정 필요.**

## 1. 파일

| 파일 | 내용 |
|---|---|
| `gz_geom.py` | 치수·판정 한곳 모음(충전대, 로봇, 성공 기준, 출발점 S1~S6, 어지러움 물건). `project/learning/dock_config.py`와 같은 값 |
| `make_world.py` | 아래 SDF 4개를 만듦(직접 고치지 말고 이것을 고쳐 다시 실행). dock_config와 값이 같은지 확인함 |
| `dock_world.sdf` | **깨끗함**: 충전대가 벽에서 1.5m 이상(실험 절차와 같음). 뒤 벽 x=−1.6, 앞 2.6, 옆 ±1.8m |
| `dock_world_backwall.sdf` | **뒤 벽**: 충전대 뒤 10cm에 벽(2D 학습 환경과 같음). 진단용 |
| `dock_world_clutter.sdf` | **어지러움**: 깨끗함 + 충전대 옆 상자·페트병·의자 다리(실험 절차 '옆 10~40cm에 2~3개') |
| `dockbot.sdf` | 로봇만 따로(월드 안에도 같은 모델이 들어 있음) |
| `bridge.yaml` | `/clock` `/scan` `/odom` `/ground_truth/odom`(Gazebo→ROS), `/cmd_vel`(ROS→Gazebo) |
| `sim_contact.py` | 접점 흉내 노드: 정답 자세 → `/dock_contact`(Bool, best-effort, ESP32와 같은 타입·QoS) + `/sim/dock_truth` |
| `gz_dock_test.launch.py` | Gazebo + 브리지 + 접점 흉내 + `dock_robot`의 `fuzzy.launch.py`/`policy.launch.py`를 시뮬레이션 시계로 |
| `run_episodes.py` | 출발점마다 로봇을 옮기고 `/episode/start`로 한 번씩 돌리고 판정·기록 |
| `run_gz_suite.sh` | (컨트롤러, 월드)마다 launch를 띄우고 `run_episodes.py`를 돌리는 묶음 |
| `gz_env.sh` | 환경: ROS 도메인 42 + `ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST`(Pi와 섞이지 않게), `GZ_IP=127.0.0.1` |
| `render_views.py` | Gazebo 카메라 2대(위·비스듬히)로 화면 저장(글자 없는 원본) |
| `plot_results.py` | 발표용 그림 4장(Windows, 한글 글꼴) |
| `compare_2d.py` | 같은 출발점을 2D 시뮬레이터에서 50회씩(뒤 벽 가까이/멀리) |
| `results/run1/{clean,backwall,clutter}/` | `results.csv`(판정), `ep_*.npz`(정답 자세 50Hz, `/dock/state`, `/cmd_vel` 기록) |
| `results/compare_2d.csv`, `results/render/` | 2D 비교, 카메라 원본 |
| `figs/` | 그림 4장(아래 7장) |
| `dock_sim.launch.py`, `episode_bench.py` | 처음 시험(속도 측정) 때 것. 월드 이름만 새것으로 |

## 2. 실행 방법 (WSL Ubuntu-24.04)

`/mnt/c` 안에서는 빌드하지 않습니다. 패키지는 WSL 쪽 `~/gz_ws`에 복사해서 빌드합니다.
```bash
# 1) 한 번: 패키지 복사·빌드, 정책 복사, Gazebo 파일 복사
mkdir -p ~/gz_ws/src ~/gz_ws/policies ~/gz_ws/sim_gazebo
rsync -a --delete --exclude .omc --exclude __pycache__ /mnt/c/Users/user/ros2-docking-robot/project/ros2_ws/src/dock_robot/ ~/gz_ws/src/dock_robot/
source /opt/ros/jazzy/setup.bash && cd ~/gz_ws && colcon build --packages-select dock_robot
cp /mnt/c/Users/user/ros2-docking-robot/project/learning/models/policy_{A,C}.npz ~/gz_ws/policies/
cp /mnt/c/Users/user/ros2-docking-robot/project/sim_gazebo/*.{py,yaml,sh,sdf} ~/gz_ws/sim_gazebo/
sed -i 's/\r$//' ~/gz_ws/sim_gazebo/*            # Windows 줄끝 제거

# 2) 한 묶음 돌리기 (launch를 띄우고, 출발점을 돌리고, 끔)
bash ~/gz_ws/sim_gazebo/run_gz_suite.sh ~/gz_results/run1 \
  "fuzzy|fuzzy|-|clean|S1,S2,S3,S4,S5,S6" \
  "policy_C|policy|$HOME/gz_ws/policies/policy_C.npz|clean|S1,S2,S3,S4,S5,S6"
# 결과: ~/gz_results/run1/clean/results.csv, 기록기 원본: ~/gz_results/run1/rec_<이름>_<월드>/

# 손으로 보기: launch만 띄우고 다른 터미널에서 서비스 호출 (다른 터미널도 source ~/gz_ws/sim_gazebo/gz_env.sh)
source ~/gz_ws/sim_gazebo/gz_env.sh
ros2 launch ~/gz_ws/sim_gazebo/gz_dock_test.launch.py controller:=fuzzy world:=clean
ros2 service call /episode/start std_srvs/srv/Trigger
ros2 topic echo /sim/dock_truth      # [contact, 접점 끝 x, 옆 어긋남, 방향 오차(도), 날개까지 거리, x, y, yaw]

# 3) 카메라 화면 (Gazebo를 따로 띄움. 위 launch가 떠 있으면 먼저 끌 것)
python3 ~/gz_ws/sim_gazebo/render_views.py --world clutter --episode ~/gz_results/run1/clutter/ep_002_fuzzy_clutter_S6.npz --out ~/gz_results/render
```
Windows (그림·2D 비교):
```powershell
project\learning\.venv\Scripts\python.exe -B project\sim_gazebo\compare_2d.py --n 50   # 약 35초
project\learning\.venv\Scripts\python.exe -B project\sim_gazebo\plot_results.py
```
- 로봇 옮기기는 `gz service .../set_pose`(파이썬 `gz.transport13`). 옮긴 뒤 4초 기다린 다음 시작합니다(인식기가 옛 자리를 잊도록, `hold_sec` 3초보다 길게).
- **heading 뜻(정할 것):** 여기서는 heading 0 = **충전대 축과 나란히** 충전대 쪽을 봄(2D 시뮬레이터와 같음). 실험 절차의 "충전대를 똑바로 보는 방향"이 '판 가운데를 겨눔'이라면 S2·S3·S6에서 약 11도 차이가 납니다. 테이프 화살표를 붙일 때 하나로 정하세요.

## 3. 무엇을 확인했나 (확인함)

| 항목 | 결과 |
|---|---|
| `use_sim_time` | launch에서 `SetParameter(use_sim_time=true)`로 모든 노드에 줌(패키지 launch 파일은 안 고침). `ros2 param get`으로 `fuzzy_dock`·`dock_detector`·`twist_mux`가 true인 것 확인 |
| 노드의 시계 | 모든 노드가 `self.get_clock()`을 씀 → 시뮬레이션 시계로 정상. 벽시계를 쓰는 곳은 계산 시간 재기(`time.perf_counter`)와 파일 이름(`datetime.now`)뿐이라 문제 없음. `odom_to_tf`의 시각 차이 경고 0번 |
| 시각 일치 | 기록기의 `time_to_dock`(시뮬레이션 초)과 정답 자세로 잰 접점 시각이 0.01초 안에서 같음(36번 모두) |
| 토픽 | `/scan` 10.0Hz, frame `laser`(정적 TF와 같음), `/odom` 50Hz(설정값, 따로 재지 않음), `/cmd_vel_auto`→twist_mux→`/cmd_vel` 15.0Hz(기록으로 잼) |
| 인식 | 처음 자리(S1)에서 인식 d=0.679m, 정답 0.680m. 깨끗함·어지러움 모두 에피소드 동안 찾은 비율 100%(퍼지) |
| 계산 시간 (데스크탑 i5-13600K) | 인식 평균 7.4ms, 최대 17.8ms (스캔 450개) / 정책 0.08ms. Pi 5에서는 미측정 |
| 접점 정지 | `/dock_contact`가 true가 되면 컨트롤러가 0을 보내고 멈춤, 기록기가 성공으로 끝냄 |
| 정책 파일 | `policy_A.npz`, `policy_C.npz`를 `policy_node`가 그대로 읽고 돌림 |

## 4. 결과 (출발점마다 1회)

판정 기준(실험 절차·README 8-4): 접점이 닿을 때 **옆 어긋남 ≤ 2cm, 방향 오차 ≤ 10°**, 그리고 **그 전에 날개에 닿지 않음**. 30초 안. 판정은 정답 자세로 함.
"기록기"는 `episode_recorder`가 CSV에 쓴 값(접점이 닿기만 하면 success).

### 깨끗함 (충전대가 벽에서 1.5m 이상, 실험 절차와 같은 배치)

| 출발점 | 퍼지 | 정책 C | 정책 A |
|---|---|---|---|
| S1 (0.8, 0, 0°) | 성공 12.1s, 옆 −0.05cm, 0.4° | 성공 14.2s, −0.31cm, −4.1° | 성공 12.6s, +1.13cm, 0.6° |
| S2 (0.8, +0.15, 0°) | 성공 12.5s, −0.03cm, 5.5° | 성공 17.0s, +0.05cm, 3.0° | **실패**: 옆으로 돌아 옆벽까지 감(기록기 fail) |
| S3 (0.8, −0.15, 0°) | 성공 12.4s, +0.03cm, −5.5° | 성공 14.7s, −0.33cm, −9.0° | **실패**: 오른쪽 날개 바깥에 부딪혀 멈춤(기록기 fail) |
| S4 (0.6, 0, +20°) | 성공 10.1s, −0.08cm, 0.1° | 성공 11.2s, −0.29cm, −3.7° | 성공 10.7s, −1.06cm, −0.7° |
| S5 (0.6, 0, −20°) | 성공 9.9s, −0.01cm, 0.6° | **실패**: 날개를 스치고 바로 접점, 방향 14.4°(**기록기는 success**) | **실패**: 7.6s에 날개에 닿은 뒤 미끄러져 접점, 옆 2.7cm(**기록기는 success**) |
| S6 (1.0, +0.2, −15°) | 성공 14.5s, +0.14cm, 5.2° | **실패**: 왼쪽 날개 끝에 부딪혀 멈춤(기록기 fail) | **실패**: 옆벽까지 감, 30초(기록기 timeout) |
| **합계** | **6/6** | **4/6** | **2/6** |

### 뒤 벽 (충전대 뒤 10cm에 벽, 2D 학습 환경과 같은 배치) — 진단용

| | 퍼지 | 정책 C | 정책 A |
|---|---|---|---|
| S1~S6 | **6/6** (옆 ≤0.15cm, 방향 ≤5.3°) | **6/6** (옆 ≤0.26cm, 방향 ≤5.0°) | **6/6** (옆 ≤0.38cm, 방향 ≤6.0°) |

### 어지러움 (충전대 옆 물건 3개, 벽 1.5m 이상)

| 출발점 | 퍼지 | 정책 C | 정책 A |
|---|---|---|---|
| S2 | 성공 12.5s, 0.0cm, 5.7° | 성공 14.6s, −0.14cm, 8.1° | 성공 13.0s, +1.05cm, 7.6° |
| S6 | 성공 14.5s, 0.0cm, 5.3° | **실패**: 5초 뒤부터 거의 멈춰 좌우로만 흔들림, 30초(timeout) | **실패**: 같은 모양, 30초(timeout) |

- 같은 출발점에서 퍼지는 거의 같은 길로 갑니다(잡음 1cm 말고는 무작위 요소가 없음). 그래서 이 표는 "될 수 있다/없다"만 보여 주고 성공률이 아닙니다.
- 정책 A가 뒤 벽 Gazebo에서 6/6인데 2D(뒤 벽)에서는 64%인 것은, Gazebo에는 2D의 모터 지연·바퀴 미끄러짐·라이다 각도 오차 무작위화가 없어서 더 쉽기 때문으로 봅니다(추정).

### 2D 시뮬레이터와 비교 (`compare_2d.py`, 깨끗함, 출발점마다 50회, 씨앗 2000000~)

| 방식 | 뒤 벽 1~25cm (학습과 같음) | 벽 1.5m 이상 (실험 절차) | 벽 멀리에서 주로 실패한 출발점 |
|---|---|---|---|
| 퍼지(V자 인식) | 300/300 | 300/300 | – |
| 정책 C | 300/300 | **185/300** | S6 0/50, S5 16/50, S2 20/50 (대부분 날개에 닿음) |
| 정책 A | 192/300 | **63/300** | S2·S3·S6 0/50 (벽 충돌·날개) |

Gazebo에서 실패한 출발점(C: S5·S6, A: S2·S3·S5·S6)이 2D '벽 멀리'에서 실패가 많은 출발점과 같습니다. 그래서 Gazebo 실패는 Gazebo만의 문제가 아니라 **학습 때 못 본 방 모양** 때문이라고 판단합니다(근거: 같은 정책·같은 출발점에서 벽 위치만 바꾸면 Gazebo 6/6↔4/6·2/6, 2D 300↔185, 192↔63).

## 5. ROS 노드에서 찾은 것 (코드는 고치지 않음)

`project/ros2_ws/src/dock_robot`은 다른 작업이 고치는 중이라 손대지 않았습니다. 시험한 판은 **커밋 HEAD(`dock_robot`은 e29c36b와 같음)**, 줄 번호도 그 판 기준입니다. 고치는 작업이 끝나면 2장의 명령으로 다시 돌려 볼 것(묶음 하나 약 2분).

| # | 정도 | 어디 | 무엇 | 제안 |
|---|---|---|---|---|
| 1 | **높음(실험 설계)** | `learning/sim2d.py:99` ↔ `experiments/실험_절차.md:21` | 정책은 뒤 벽 1~25cm 방에서만 배움, 실험은 벽 1.5m 이상 | 0장 (가)(나)(다) 중 결정 |
| 2 | 중간 | `episode_recorder_node.py:131-136` | 접점이 닿기만 하면 `success`. 방향 14.4°, 옆 2.7cm, 날개에 먼저 닿은 경우도 success로 기록(Gazebo에서 2번) | 실험 절차대로 사람이 '어긋남'을 따로 적어야 함. `analyze_trials.py`(4줄: 기록기 CSV도 받음)에 기록기 CSV만 넣으면 성공이 부풀려짐 → 결과 칸 이름을 `contact`로 바꾸거나 사람이 확인하는 칸을 따로 두기 |
| 3 | 중간 | `config/dock_robot.yaml:77` | `max_episode_sec: 60.0`인데 실험 절차는 30초 | 30.0으로 (Gazebo에서는 임시 설정 파일로 30을 줌) |
| 4 | 낮음 | `launch/policy.launch.py:38` | 정책 A·C 모두 기록기 `controller`가 `policy`로 같음 → CSV로 A·C 구분이 안 됨(`mode` 칸에 파일 이름만 있음) | launch 인자로 이름을 받거나(예: `controller:=policy_A`) 파일 이름에서 만들기. Gazebo에서는 `/episode_recorder/set_parameters`로 바꿈 |
| 5 | 낮음 | `dock_controller.py:93-95` + `episode_recorder_node.py:245` | 접점 순간 기록기가 바로 `/dock/enable false`를 불러 DOCKED가 1ms 안에 DISABLED로 바뀜 → `docked_stop_sec`(1초 동안 0 명령)이 0 명령 1번으로 줄어듦(접점이 닿은 36번 모두, 로그로 확인) | DOCKED일 때 끄기 요청을 받아도 남은 시간 동안 0을 보내기. ESP32는 0 명령·0.2초 워치독으로 멈추므로 위험은 낮음 |
| 6 | 낮음(겉보기) | `dock_detector_node.py:178-179` | Ctrl+C로 끌 때 가끔 `RCLError`(context invalid) 오류 출력(launch 끄기 11번 중 1번) | `except Exception: if rclpy.ok(): raise`를 더함(모든 노드 같은 모양) |

벽시계를 잘못 쓰는 곳은 **찾지 못했습니다**(3장). 고친 것은 이 폴더(`sim_gazebo`) 안의 시험 도구뿐입니다.

## 6. 실제 로봇과 다른 점

| 항목 | Gazebo | 실제 |
|---|---|---|
| 라이다 | gpu_lidar 500점/바퀴(0.72°), 10Hz, 0.05~12m, 가우스 잡음 1cm, 빠지는 빔 없음, 한순간에 찍음, 모든 면이 잘 반사 | RPLIDAR C1: 돌면서 찍음(움직이면 휘어짐), 잡음·빠짐·검은 면 반사 미확인, 차체(Pi·케이블)가 가릴 수 있음 |
| 라이다 위치 | 바퀴축 가운데 바로 위, 높이 0.12m, 방향 0·뒤집힘 없음 | 실측 전(`scan_check`로 정함) |
| 바퀴·모터 | DiffDrive: 명령 속도를 거의 그대로 냄(가속 2m/s² 제한), 지연·미끄러짐 없음 | ESP32 PI 제어, 모터 지연(TAU≈0.1s), 바닥 미끄러짐, 0.2초 워치독 |
| 오도메트리 | 바퀴 관절 적분(거의 정확) → 인식기의 오도메트리 예측이 실제보다 좋음 | 엔코더, 미끄러짐·바퀴 간격 오차 |
| 접점 | 정답 자세로 계산: 블록 앞면이 판에서 4mm 안 + 블록 가운데가 판 폭(±4cm) 안 | 동테이프 2줄이 실제로 닿아야 함(접점 회로 GPIO23). 4mm 여유만큼 약 0.1초 일찍 멈춤 |
| 날개에 닿음 | 물리 엔진이 밀어 줘서 날개를 따라 미끄러져 판까지 가기도 함(실패로 셈) | 실험 절차: 부딪히면 정지 후 실패 |
| 무게·마찰 | 1.2kg, 바퀴 마찰 1.0, 캐스터 마찰 0 (가정) | 미측정 |
| 통신 | 같은 PC 안 DDS. micro-ROS·직렬 통신 지연 없음 | ESP32 ↔ 에이전트 ↔ Pi |
| 차체 폭 | 0.15m 한 덩어리(바퀴 포함) | 2D 시뮬레이터는 바퀴 포함 0.19m(바퀴축 뒤) 가정, 실측 전 |
| 없음 | IMU, 배터리, 사람 개입(키보드) | 있음 |

## 7. 그림 (`figs/`)

| 파일 | 내용 |
|---|---|
| `gz_render_top.png` | Gazebo 카메라(위)로 찍은 화면에 퍼지·어지러움·S6 에피소드의 자세 7개를 겹친 그림 + 궤적 |
| `gz_render_persp.png` | Gazebo 카메라(비스듬히): 다가가는 중 / 접점 닿음 |
| `gz_trajectories.png` | 3줄(깨끗함 / 뒤 벽 / 어지러움) × 3칸(퍼지 / C / A) 궤적, 성공 파랑·실패 주황 점선 |
| `gz_layout_effect_2d.png` | 2D 시뮬레이터 50회 × 6출발점: 뒤 벽 가까이 vs 멀리 성공률(95% 신뢰구간) + Gazebo 결과 한 줄 |

모두 "시뮬레이션 화면/결과"라고 그림 안에 적었습니다. 실제 실습 사진으로 쓰지 마세요.

## 8. 시간

- 실시간 속도로 돌림(`real_time_factor=1`): ROS 노드의 주기·지연이 실제와 같게 하려고. 시뮬레이션 1초 = 벽시계 1초(측정 1.00배).
- 에피소드 하나: 성공은 접점까지 **10~17초**, 실패는 최대 31초. 여기에 옮기기·기다리기·저장 약 7초 → **에피소드당 벽시계 약 17~24초**.
- 묶음(launch 시작 약 10~15초 포함): 6번 모두 성공이면 약 **112초**, 실패가 섞이면 124~147초. 이번 전체(42번) 약 15분.
- 처음 시험(옛 충전대, 노드 없이 직진만, `real_time_factor=0`)에서는 실시간의 약 12배까지 나왔습니다(이 폴더의 예전 기록). 노드를 붙인 시험은 빠르게 돌리면 인식 계산(평균 7ms)이 시뮬레이션 시간으로 늘어나 실제와 달라지므로 1배로 했습니다.

## 9. 한계

- 출발점마다 1번(퍼지·정책은 결정적이라 반복해도 거의 같음). 성공률이 아님. 어지러움은 출발점 2개뿐.
- 물리 값(무게, 마찰, 모터)과 라이다 잡음은 가정값. 바닥 미끄러짐·모터 지연 무작위화 없음.
- 접점 판정은 정답 자세 계산(4mm 여유, 블록 가운데가 판 폭 안). 실제 동테이프 접촉과 다를 수 있음.
- `dock_robot`은 HEAD 판으로 시험함. 다른 작업이 고치는 중인 판(STOPPED 모드, 접점 debounce 등)은 시험하지 않음.
- GUI(WSLg)는 쓰지 않았고 카메라 센서로 화면을 찍음(headless 렌더링 동작 확인).
