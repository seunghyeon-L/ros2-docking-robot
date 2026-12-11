# dock_robot — 라이다 V자 충전대 도킹 ROS 2 패키지 (Jazzy, Python)

로봇의 Raspberry Pi 5(Ubuntu 24.04)에서 돌리는 패키지입니다. 12/12 작성.
**WSL2(Ubuntu 24.04, Jazzy)에서 빌드·시험만 했고, 실제 로봇·라이다·ESP32·Pi에서는 아직 안 돌려 봤습니다.**
아래 숫자는 모두 가짜 스캔(2D 시뮬레이션) 결과이고 실제 성능이 아닙니다.

## 1. 들어 있는 것

| 실행 이름 | 하는 일 | 받는 토픽 | 내는 토픽·서비스 |
|---|---|---|---|
| `dock_detector` | 라이다에서 V자 충전대를 찾음 | `/scan`, `/odom`(있으면 예측에 씀) | `/dock/pose`, `/dock/state` |
| `fuzzy_dock` | 퍼지 규칙 15개로 도킹 (README 8장과 같은 규칙) | `/dock/state`, `/dock_contact` | `/cmd_vel_auto` 15Hz, 서비스 `/dock/enable` |
| `policy_node` | 학습 정책(.npz, numpy)으로 도킹 | `/scan`, `/dock_contact` | `/cmd_vel_auto` 15Hz, 서비스 `/dock/enable` |
| `twist_mux` (설정만) | 사람 > 자동 > Nav2 중 하나를 골라 `/cmd_vel`로 | `/cmd_vel_teleop`(100), `/cmd_vel_auto`(50), `/cmd_vel_nav`(10) | `/cmd_vel` |
| `episode_recorder` | 실험 한 번(에피소드)을 10Hz로 기록 | `/scan`, `/cmd_vel`, `/cmd_vel_teleop`, `/dock_contact`, `/odom` | `~/dock_data/` 파일, 서비스 `/episode/*` |
| `odom_to_tf` | `/odom` → TF `odom→base_link`, 정적 TF `base_link→laser` | `/odom` | `/tf`, `/tf_static` |
| `battery_monitor` | 배터리 경고 (NaN 무시) | `/battery_voltage` | 로그 (자동 종료는 기본 꺼짐) |
| `scan_check` | 라이다 방향(scan_yaw_offset, scan_flip) 정하기 도구 | `/scan` | 로그 |
| `fake_scan_pub` | 하드웨어 없이 시험: 가짜 방·충전대·로봇 | `/cmd_vel` | `/scan`, `/odom`, `/dock_contact` |
| `make_random_policy` | 시험용 무작위 정책 파일 (도킹은 못 함) | - | .npz |
| `scripts/make_udev_rules.sh` | 라이다·ESP32에 고정 이름 `/dev/rplidar`, `/dev/esp32` | - | udev 규칙 |

`bringup.launch.py`는 **micro-ROS 에이전트, 라이다 드라이버**, odom_to_tf, twist_mux, battery_monitor, dock_detector, episode_recorder를 한 번에 띄웁니다.
`fuzzy.launch.py` / `policy.launch.py` = bringup + 컨트롤러 하나. `fake_test.launch.py` = 하드웨어 없이 전체 시험.

공통 모듈: `scan_preprocess.py`(180칸 전처리. 학습 쪽 `project/learning/datafmt.py`와 같은 결과인지 시험으로 확인),
`fuzzy.py`(원본 `project/sw/fuzzy_docking.py`와 같은 값인지 시험으로 확인), `v_detector.py`(인식), `mlp_policy.py`, `synthetic.py`(시험용 기하).

**퍼지 기준선 = 시뮬레이터와 같게 (12/12 결정, README 13장 4번):** `fuzzy_dock`은 2D 시뮬레이터의 `fuzzy_perceived`(`project/learning/policies.py` Perceived)와 같은 방식입니다.
- 규칙 15개 그대로 + **충전대 축 앞쪽 점 겨누기(`aim_ahead`, 기본 true)**: 판 가운데에서 충전대 축을 따라 `min(0.25, 0.6×d)` 앞의 점을 겨누고, d < 0.15m면 판 가운데를 겨눔(README 8-4). 겨누는 점·d·α 계산이 시뮬레이터 `vdetect.dock_to_inputs`와 같은지 시험으로 비교함.
- 충전대 축 방향은 `dock_detector`가 V의 두 팔 직선(+판)에 충전대 모양 전체를 맞춰서 구함.
- **오도메트리 누적 평균**: 인식값을 오도메트리로 옮겨 가며 지수 평균(새 값 비중 0.3), 0.15m 넘게 튄 값은 버리고 5번 연속이면 갈아탐, 못 봐도 3초까지는 오도메트리로 옮긴 값을 씀(모두 시뮬레이터 값). 그래도 못 찾으면 마지막 α 쪽으로 0.3rad/s 제자리 회전하며 찾음.
- 실물에서 다른 점: 처음 잡을 때 2번 연속 확인(시뮬레이터는 1번), 찾기 회전은 15초까지, 판 바로 앞(d<0.10m)에서 놓치면 천천히 직진(최대 2초), `/odom`이 없으면 0.3초만 유지.
- 기록기는 에피소드마다 컨트롤러가 알려 준 설정을 CSV `mode` 칸에 남김(예: `fuzzy15 aim_ahead(max=0.25 gain=0.6 center<0.15m) search_w=0.3 speed_scale=1.0`, 정책이면 `policy <파일 이름>`).

**QoS:** ESP32가 best-effort로 보내는 `/dock_contact`, `/battery_voltage`, `/esp32_status`, `/imu`는 모두 best-effort(SensorDataQoS)로 받습니다.
`/odom`(ESP32는 reliable)도 best-effort로 받습니다(둘 다 받아짐). twist_mux의 `/cmd_vel`은 reliable로 나가는데, reliable 발행은 ESP32의 best-effort 구독과 연결됩니다.

**twist_mux 주의(12/12 WSL에서 확인):** Jazzy의 twist_mux 4.5.0은 `use_stamped`를 안 적으면 **true(TwistStamped)** 로 동작해서, Twist를 쓰는 우리 노드·키보드·ESP32와 연결이 안 됩니다(명령이 하나도 안 나감). `config/twist_mux.yaml`에 `use_stamped: false`를 넣어 두었습니다. 지우지 마세요.

## 2. Pi에 올리기

Pi의 라이다 작업공간 `~/ros2_ws`(rplidar_ros가 있는 곳)에 같이 넣습니다. 데스크탑 Windows의 저장소 폴더에서:

```bash
scp -r project/ros2_ws/src/dock_robot dockbot:~/ros2_ws/src/
ssh dockbot
cd ~/ros2_ws
colcon build --packages-select dock_robot --symlink-install
source install/setup.bash          # ~/.bashrc에 이미 있으면 새 터미널에서는 저절로
```

- 필요한 꾸러미는 C-2에서 이미 깔았습니다(`ros-jazzy-twist-mux`, `ros-jazzy-teleop-twist-keyboard`, `python3-numpy`). 빠졌으면 `rosdep install --from-paths src --ignore-src -y`.
- 고친 뒤에는 다시 `scp` → `colcon build --packages-select dock_robot`. (`--symlink-install`이면 파이썬 파일만 고친 경우 다시 빌드 안 해도 되지만, 파일을 새로 더하면 빌드)
- **micro-ROS 에이전트**는 `project/sw/pi_setup/pi_microros_agent.sh`로 `~/uros_ws`에 빌드합니다(그 스크립트가 `~/.bashrc`에 `source ~/uros_ws/install/local_setup.bash`를 넣음).
  bringup이 에이전트를 같이 띄우므로, launch하는 터미널에서 `ros2 pkg list | grep micro_ros_agent`가 보여야 합니다. 안 보이면 `source ~/uros_ws/install/local_setup.bash`.
  에이전트 없이 띄우려면 `use_agent:=false` (그래도 에이전트가 없으면 그 줄만 오류가 나고 나머지는 뜸).

## 3. 처음 한 번: 라이다·ESP32 포트 이름 고정 (udev)

라이다 USB 어댑터와 ESP32 DevKitC가 둘 다 CP210x 칩(10c4:ea60)일 가능성이 커서 `/dev/ttyUSB0`·`1` 순서가 켤 때마다 바뀔 수 있습니다.
그래서 `/dev/rplidar`, `/dev/esp32`라는 고정 이름을 한 번 만들어 두고, launch 기본값도 이 이름입니다.

1. 라이다와 ESP32를 **둘 다** Pi USB에 꽂습니다(다른 USB 시리얼 장치는 빼기).
2. Pi 터미널에서 (sudo 비밀번호는 사용자가 입력):
   ```bash
   sudo bash ~/ros2_ws/src/dock_robot/scripts/make_udev_rules.sh
   ```
3. 스크립트가 꽂힌 장치(`/dev/ttyUSB*`), 제품 문자열, 일련번호, `/dev/serial/by-id`, `/dev/serial/by-path`를 보여 줍니다.
   - 제품 문자열로 추측이 되면(DevKitC는 보통 "CP2102N ...", 라이다 어댑터는 "CP2102 ..." — **미확인**) "맞습니까? [y/n]"를 묻습니다. 확실하지 않으면 `n`.
   - `n`이거나 추측이 안 되면: **"ESP32 USB 케이블만 뽑은 뒤 Enter"** → 남은 하나가 라이다 → **"같은 구멍에 다시 꽂은 뒤 Enter"** → 새로 생긴 것이 ESP32. (이 방법이 확실함)
4. 규칙 `/etc/udev/rules.d/99-dockbot.rules`를 씁니다:
   두 장치의 USB 일련번호가 있고 서로 다르면 일련번호로 맞추고(아무 구멍에 꽂아도 됨),
   아니면(값싼 CP2102는 일련번호가 모두 `0001`인 경우가 있음) **꽂은 USB 구멍**으로 맞춥니다(앞으로도 **같은 구멍**에 꽂아야 함).
   예전 규칙이 있으면 `.bak.날짜`로 백업하고, `udevadm control --reload`, `udevadm trigger`를 실행합니다.
5. 끝에 `ls -l /dev/rplidar /dev/esp32`가 각각 `ttyUSB?`를 가리키면 성공. 뽑았다 꽂거나 재부팅한 뒤에도 같은지 한 번 확인합니다.
- 어느 쪽인지 이미 알면: `sudo bash .../make_udev_rules.sh --esp32 /dev/ttyUSB1 --lidar /dev/ttyUSB0`. 쓰지 않고 보기만: `--dry-run`.
- 규칙 전에 급하면 launch에서 `lidar_port:=/dev/serial/by-id/<라이다> esp32_port:=/dev/serial/by-id/<ESP32>`로 직접 줘도 됩니다.

## 4. 실물에서 처음 할 순서

모든 터미널에서 `ROS_DOMAIN_ID=17`(Pi `~/.bashrc`에 있음). 번호는 0~101 안에서 씁니다(WSL에서 122로 시험했을 때 노드끼리 서로 못 찾음, 12/12).

> **실물 첫 단계: `scan_check`로 `scan_yaw_offset`과 `scan_flip` 두 값을 먼저 정한다.**
> RPLIDAR C1의 0° 방향(로봇 앞과 같은지)과 회전 방향(반시계/시계)은 **미확인**입니다.
> 이 두 값은 `dock_detector`·`policy_node`·`episode_recorder`·정적 TF가 모두 쓰므로, 아래의 **모든** launch 명령에 같은 값을 같이 줍니다.
> 틀리면 충전대를 엉뚱한 방향에서 찾고, 정책은 학습 때와 다른 스캔을 받아 엉뚱하게 움직입니다.

1. **라이다 방향 정하기** (로봇을 바닥에 두고, 바퀴는 안 돌림):
   ```bash
   ros2 launch rplidar_ros rplidar_c1_launch.py serial_port:=/dev/rplidar
   ros2 run dock_robot scan_check          # 다른 터미널
   ```
   ① **뒤집힘(flip) 먼저:** 상자를 로봇 **정면 30cm**에 두고 "가장 가까운 점 ... @ B deg"를 적고, 상자를 로봇 **왼쪽**으로 옮겨 다시 봅니다.
   왼쪽 값이 정면 값보다 약 +90 크면 `scan_flip=false`, 약 −90 작으면(시계 방향) `scan_flip=true`.
   ② **방향(offset):** 정한 flip으로 `ros2 run dock_robot scan_check --ros-args -p scan_flip:=<값> -p scan_yaw_offset:=0.0`을 돌리고 정면 상자의 각도 B를 봅니다.
   `scan_yaw_offset = (지금 offset) − B × π/180` (라디안). 이 값으로 다시 돌려 정면 0도, 왼쪽 +90도, 오른쪽 −90도가 나오면 끝.
   차체(Pi·케이블)가 가리는 방향은 `config/dock_robot.yaml`의 `mask_deg`(예: `'150,180; -180,-150'`)로 뺄 수 있습니다.
2. **퍼지 도킹 (처음엔 바퀴를 들고)**: 라이다 드라이버(1번)는 끄고
   ```bash
   ros2 launch dock_robot fuzzy.launch.py scan_yaw_offset:=<값> scan_flip:=<값> contact_offset:=<실측> speed_scale:=0.5
   ```
   이 하나로 에이전트(`/dev/esp32`)·라이다(`/dev/rplidar`)·나머지가 다 뜹니다.
   충전대 앞 0.5~1m에 두고 로그 `충전대 찾음: d=... alpha=... phi=...`가 줄자로 잰 값과 맞는지 먼저 봅니다.
   켜기: `ros2 service call /dock/enable std_srvs/srv/SetBool "{data: true}"`, 멈추기: `"{data: false}"`.
   접점이 닿으면(`/dock_contact`=true) 저절로 멈춥니다. **급할 때는 Ctrl+C로 launch를 끄면 명령이 끊겨 0.2초 뒤 ESP32 워치독이 멈춤.** (12/12 펌웨어부터 ESP32는 0 명령(|v|, |w| < 0.001)을 받으면 바로 출력 0·STBY LOW로 멈춥니다. `project/sw/esp32_pio/CHANGES_1212.md`)
3. **사람 개입(키보드)** — 다른 터미널(SSH도 됨):
   ```bash
   ros2 run teleop_twist_keyboard teleop_twist_keyboard --ros-args -r cmd_vel:=/cmd_vel_teleop -p speed:=0.1 -p turn:=0.5
   ```
   키를 누르는 동안 사람 명령이 자동 명령보다 먼저 나가고(twist_mux), 마지막 키 뒤 0.5초가 지나면 자동으로 돌아갑니다.
   기본 속도(0.5m/s, 1.0rad/s)는 이 로봇에 너무 빨라서 `speed`·`turn`을 꼭 줄입니다.
   **주의:** 이 키보드 노드는 키를 누를 때만 한 번씩 보냅니다. 꾹 누르면 반복 입력이 시작되기 전 잠깐 끊겨 ESP32 워치독(0.2초)이 멈출 수 있습니다(덜컥거림, 실물 미확인). 조이스틱 조종기를 만들면 10Hz 이상으로 계속 보내게 하세요.
4. **학습 정책** (1번에서 정한 두 값을 꼭 같이):
   ```bash
   ros2 launch dock_robot policy.launch.py scan_yaw_offset:=<값> scan_flip:=<값> contact_offset:=<실측> \
       policy_path:=$HOME/policies/policy_A.npz speed_scale:=0.5
   ```
   켜기·멈추기·접점 정지는 퍼지와 같음.

**`speed_scale`에 대해 (퍼지·정책 공통):** 처음 몇 번의 실물 시험은 **안전을 위해 일부러** `speed_scale:=0.5`로 돌립니다.
그런데 정책은 출력 그대로(1.0)의 속도로 학습했으므로, 0.5로 줄이면 로봇의 움직임(같은 스캔에서 같은 거리를 가는 데 걸리는 시간, 회전 반경)이 학습 때와 달라집니다. 퍼지도 규칙의 속도 값이 바뀌는 셈입니다.
그래서 **결과표에 넣는 시도는 `speed_scale:=1.0`으로 재거나, 적어도 시도마다 쓴 값을 기록**합니다(기록기 CSV `mode` 칸에 `speed_scale=...`이 저절로 남음). 0.5와 1.0 결과를 섞어 평균 내지 않습니다.

**Nav2를 쓸 때:** Nav2 controller_server 출력을 `/cmd_vel_nav`로 remap해야 twist_mux를 거칩니다(Twist로 내보내게 설정. 미확인).

## 5. 실험 기록 (에피소드)

```bash
ros2 param set /episode_recorder condition clutter     # clean / clutter
ros2 param set /episode_recorder start_pose P3
ros2 service call /episode/start std_srvs/srv/Trigger   # 기록 시작 + /dock/enable true
# 접점이 닿으면 저절로 '성공'으로 끝남. 아니면:
ros2 service call /episode/fail std_srvs/srv/Trigger    # 실패로 끝
ros2 service call /episode/success std_srvs/srv/Trigger # (접점 회로가 없을 때) 손으로 성공 처리
ros2 service call /episode/abort std_srvs/srv/Trigger   # 저장 안 하고 버림
```
60초가 지나면 `timeout` 실패로 끝납니다(`max_episode_sec`). 끝나면 `/dock/enable false`를 부릅니다.

저장 위치 `~/dock_data/` (launch 인자 `data_dir`):
- `episodes.csv`: episode, controller, mode(컨트롤러 설정), condition, start_pose, success, result, time_to_dock(초), interventions(개입 횟수), intervention_steps, n_steps, duration, file, start_time
- `episodes/ep_0001_<controller>_<condition>_<날짜>.npz`:
  - `scan` (N,180 float32, 학습과 같은 180칸), `cmd` (N,2 float32, 실제로 나간 `/cmd_vel` [v, ω]. 0.3초 넘게 명령이 없으면 0)
  - `meta` (N, 구조체) = `project/learning/datafmt.py`의 `META_DTYPE` 그대로(episode_id, source, condition, obstacle_seed=-1, t).
    source는 사람 개입 중인 줄이면 `real_interv`(학습 쪽 `<U16`에 맞게 짧게, 12/12), 아니면 `real_<controller>`. 개입 여부는 아래 `intervention` 배열이 기준입니다.
  - `intervention` (N bool: 최근 0.5초 안에 `/cmd_vel_teleop`이 왔는가), `contact` (N bool), `odom` (N,3 [x, y, yaw]), `t` (N, 시작부터 초), `info` (JSON 문자열)
  - 읽기: `datafmt.load_dataset(파일)`이 그대로 읽힘(WSL에서 확인). 나머지는 `np.load(파일)['intervention']`, `json.loads(str(np.load(파일)['info']))`.

## 6. 하드웨어 없이 시험 (WSL 등)

```bash
# 가짜 라이다는 로봇 앞 = 0도, 반시계로 달려 있으므로 scan_yaw_offset:=0.0 scan_flip:=false (실물 값을 쓰지 말 것)
ros2 launch dock_robot fake_test.launch.py scan_yaw_offset:=0.0 scan_flip:=false          # 퍼지 (에이전트·라이다 없이)
ros2 service call /episode/start std_srvs/srv/Trigger      # 가짜 로봇이 움직여 붙으면 성공 기록 (/tmp/dock_data_fake)
ros2 service call /fake/reset std_srvs/srv/Trigger         # 시작 자리로
ros2 run dock_robot make_random_policy /tmp/random_policy.npz
ros2 launch dock_robot fake_test.launch.py scan_yaw_offset:=0.0 scan_flip:=false controller:=policy policy_path:=/tmp/random_policy.npz
```
(정해진 값을 시험하려면 `fake_scan_pub`의 `laser_yaw_deg`, `laser_flip`으로 가짜 라이다를 돌려 달고 같은 값을 맞춰 넣으면 됨)
시험: `colcon test --packages-select dock_robot` (원본 퍼지·학습 전처리와 비교하려면 `DOCK_REPO_ROOT=<저장소 경로>`).

## 7. 실물에서 맞출 값

| 값 | 어디서 | 기본 | 어떻게 정함 |
|---|---|---|---|
| `lidar_port`, `esp32_port` | launch 인자 | `/dev/rplidar`, `/dev/esp32` | 3장 udev 규칙 |
| `scan_yaw_offset`, `scan_flip` | launch 인자 | 0, false | 4장 1번 `scan_check` |
| `contact_offset` | launch 인자 | **0.12 m** | 바퀴축 가운데(라이다 아래)~앞 접점 블록 끝. 12/12 결정값(범퍼 0.08 + 블록 0.04), **실물에서 재서 고침** |
| `laser_x`, `laser_y`, `laser_z` | launch 인자 | 0, 0, 0.12 | 라이다가 바퀴축 바로 위가 아니면 실측 |
| `plate_width`, `arm_length`, `half_opening_deg` | `config/dock_robot.yaml` | 0.08, 0.20, 60 | 만든 충전대 실측 |
| `verify_tol`, `split_dist` | 같은 곳 | 0.02, 0.02 | 실제 라이다 잡음이 커서 못 찾음이 많으면 0.03으로. 키우면 엉뚱한 V자도 늘어남 |
| `acquire_radius` (+`acquire_x/y`) | 같은 곳 | 0(끔) | 어지러운 환경에서 엉뚱한 것을 잡으면 0.5로 켬(로봇을 충전대 앞 약 1m에 세우고 시작) |
| `aim_ahead`, `ahead_max`, `ahead_gain`, `ahead_min_d` | launch 인자 / 설정 | **true**, 0.25, 0.6, 0.15 | 12/12 결정(시뮬레이터 기준선과 같게). 끄면 판 가운데만 겨눔(출발 각도가 그대로 남음, 8장) |
| `smoothing_alpha`, `gate_dist`, `switch_frames`, `hold_sec` | 설정(dock_detector) | 0.3, 0.15, 5, 3.0 | 시뮬레이터 값. 엔코더 부호가 틀리면 hold가 해로우니 `use_odom_prediction: false`(그러면 0.3초만 유지) |
| `search_w`, `search_max_sec` | 설정(fuzzy_dock) | 0.3, 15 | 못 찾을 때 제자리 회전 속도·시간. 0이면 회전 없이 정지 |
| `speed_scale` | launch 인자 | 1.0 | 처음 몇 번만 안전용으로 0.5. 학습과 움직임이 달라지므로 결과표는 1.0(또는 시도마다 값 기록, 4장) |
| `final_approach_dist/speed/sec` | 설정 | 0.10 m, 0.04 m/s, 2 s | 아주 가까워져 판이 안 보일 때 직진 |
| `warn_voltage`, `shutdown_voltage`, `shutdown_enabled` | 설정 / launch `battery_shutdown` | 10.5, 10.2, false | 분압(펌웨어 BATT_ENABLED) 연결 뒤. 자동 종료를 켜기 전 `systemctl poweroff`가 비밀번호 없이 되는지 Pi에서 확인(미확인) |

## 8. 시험 결과 (WSL, 가짜 스캔 — 실제 성능 아님)

- 가짜 라이다: 한 바퀴 500빔(0.72도), 거리 잡음 가우스, 빔 2% 빠짐. RPLIDAR C1의 실제 빔 수·잡음은 미확인. 접점 0.12m 기준.
- V자 인식(한 프레임): 잡음 1cm, 접점~판 0.05~1.2m, 축에서 ±25도·비켜봄 ±25도, 상자 0~4개 → **300/300**, 오차 중앙값 d 0.14cm, α 0.38도, φ 0.82도 (95%: d 0.56cm, φ 3.3도).
  잡음 2cm → 93%. 0.8~1.4m·축에서 ±35도 → 96%. 라이다를 돌리고 뒤집어 단 경우(파라미터 보정) → 100%. 상자가 일부 가려도 됨 → 95%(엉뚱한 곳 0).
- 오인식(충전대 없는 장면 각 100개, 한 프레임): 90도 방 모서리 1, 120도 긴 모서리 1, 상자만 5, 벽+상자 빽빽이 12.
  상자가 우연히 V자를 만들면 모양만으로는 못 가립니다 → `acquire_radius`, 그리고 원래 설계대로 "지도에 등록한 충전대 근처에서만 찾기"(아직 없음).
- 계산 시간(데스크탑 i5-13600K): 인식 평균 약 5~14ms, 정책 0.03~0.08ms. Pi 5에서는 미측정.
- 퍼지: 원본 `fuzzy_docking.py`와 25,521점에서 차이 0.
- 전체 흐름(가짜 라이다 → 인식 → 퍼지 → twist_mux → /cmd_vel → 가짜 로봇 → 접점 → 기록), `/cmd_vel_auto`·`/cmd_vel` 15Hz:
  - 지금 기본값(시뮬레이터 맞춤 추적, aim_ahead=true), 출발 (0.9, 0.15, 190도): 약 13초에 접점, 옆 어긋남 0.1cm, 각도 **3.9~4.2도**.
    같은 출발에서 aim_ahead=false: 각도 **9.9도**(출발 각도가 그대로 남음, README 8-4와 같은 현상).
  - 충전대가 안 보이는 쪽(110도)을 보고 출발: 제자리 회전으로 찾은 뒤 접점, 각도 5.3도.
  - 앞선 추적 기본값(새 값 비중 0.5, 유지 0.3초)으로 출발 (0.9, 0.25, 170도): aim_ahead=false 17.8도, true 7.5도, true + 사람 개입 5초 6.7도(개입 1번·45칸 기록).
  - 모두 1번씩만 돌린 값(통계 아님). 옆 어긋남은 모두 0.3cm 이하.
  - 실패·버림 기록, 정책 파일이 없을 때 켜기 거절, 끄면 `/cmd_vel_auto`가 멈춤, CSV `mode` 칸(퍼지 설정·정책 파일 이름·speed_scale) 확인.
  - 무작위 정책은 도킹 못 함(배선·주기만 확인용): 15Hz 발행, 계산 0.03~0.08ms.

## 9. 알려진 한계 (실물에서 볼 것)

- 실제 RPLIDAR C1 스캔에서 안 돌려 봄: 빔 수·잡음·각도 방향·최소 거리, 충전대 판의 반사(검은 면이면 반사가 없을 수 있음)는 미확인.
- 충전대에 아주 가까우면 판이 안 보일 수 있어 마지막 10cm는 직진(최대 2초)에 맡김.
- 차체 폭과 충전대 모양: 접점이 판에 닿기 전에 차체 앞 모서리가 팔에 닿는지 실물로 확인해야 함(이 코드는 접점 한 점만 봄).
- `/odom` 예측(3초 유지 포함)은 엔코더 부호·바퀴 간격이 맞을 때만 도움이 됨(H단계 전에는 `use_odom_prediction`을 false로 두는 것도 방법).
- 못 찾을 때 제자리 회전(최대 15초)은 주변에 사람·물건이 없는지 보고 켜 둘 것(`search_w: 0.0`이면 끔).
- 키보드 teleop은 덜컥거릴 수 있음(4장 3번). 사람 개입 데이터 품질은 조이스틱 조종기 쪽이 좋음.
- 미시험: `rplidar_ros` 포함 실행(WSL에 드라이버 없음), 에이전트 실제 연결(WSL에 에이전트 없음 — 없을 때 그 줄만 오류인 것은 확인), udev 스크립트의 실제 USB 장치 처리(WSL에 USB 없음 — 문법·장치 없음·`--dry-run` 경로만 확인), 배터리 자동 종료 권한.
