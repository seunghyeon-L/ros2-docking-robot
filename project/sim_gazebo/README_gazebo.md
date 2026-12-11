# Gazebo(Harmonic) 시도 기록 (12/12, 데스크탑 WSL2)

목적: 도킹 로봇을 Gazebo에서 돌릴 수 있는지 몇 시간 안에 확인하는 시험. 결과는 이 PC(WSL2, headless)에서 잰 것이며, 실제 로봇 성능이 아니다.
치수 대부분은 README 기준 가정값이다(바퀴 반지름 0.0325, 윤거 0.125, 판 0.21x0.15, 라이다 높이 0.13, V자 팔 0.15m·±35도). 질량·마찰·관성은 임의값이다.

## 파일
| 파일 | 내용 |
|---|---|
| `dock_world.sdf` | 바닥, 4x4m 벽, V자 충전대(원점, 축 +x), 상자 장애물 3개, 로봇 배치(충전대에서 1m, 충전대를 봄) |
| `dockbot.sdf` | 차동 구동 로봇, 뒤 캐스터, 앞 접점, 360도 gpu_lidar(720빔, 0.05~12m, 10Hz, 잡음 1cm), DiffDrive 플러그인(`/cmd_vel`, `/odom`) |
| `bridge.yaml` | ros_gz_bridge 설정: `/clock` `/scan` `/odom`(Gazebo→ROS), `/cmd_vel`(ROS→Gazebo) |
| `dock_sim.launch.py` | gz 서버(화면 없음) + 브리지 실행 |
| `episode_bench.py` | 에피소드 반복 측정(set_pose로 무작위 위치에 놓고 직진, 속도 측정) |

주의: `dock_world.sdf` 안의 로봇 경로가 `file:///mnt/c/Users/user/ros2-docking-robot/...`로 박혀 있다(WSL 기준). 다른 곳에서 쓰려면 고쳐야 한다.

## 실행 방법 (WSL Ubuntu-24.04)
```bash
sudo apt install ros-jazzy-ros-gz        # 이미 설치됨. gz sim --version = 8.15.0 (Harmonic)
source /opt/ros/jazzy/setup.bash
ros2 launch /mnt/c/Users/user/ros2-docking-robot/project/sim_gazebo/dock_sim.launch.py
# 다른 터미널
ros2 topic pub -r 20 /cmd_vel geometry_msgs/msg/Twist "{linear: {x: 0.1}}"
ros2 topic echo /odom --once
python3 /mnt/c/Users/user/ros2-docking-robot/project/sim_gazebo/episode_bench.py 20 8   # 에피소드 20개, 각 8초
```
로봇 옮기기(텔레포트): `gz service -s /world/dock_world/set_pose --reqtype gz.msgs.Pose --reptype gz.msgs.Boolean --timeout 2000 --req 'name: "dockbot", position: {x: 1.0, y: 0.2, z: 0.0325}, orientation: {x:0,y:0,z:1,w:0}'`
(파이썬에서는 `gz.transport13`의 `Node.request`로 같은 서비스를 부르면 호출당 약 1ms).

## 된 것 (확인함)
- `ros-jazzy-ros-gz` 설치와 `gz sim --version` 8.15.0 확인. 설치 시간은 **못 쟀다**(첫 설치를 백그라운드로 돌렸고 로그가 사라짐. 전체 작업 중 몇 분 안쪽이었다는 정도만 안다).
- `gz sim -s -r --headless-rendering`으로 서버 전용 실행. **gpu_lidar가 WSL headless에서 동작**(cpu 대체 불필요). 가속이 GPU인지 소프트웨어 렌더링인지는 미확인.
- ROS 2에서 `/scan`(720빔, -180~180도, 0.05~12m, 약 10Hz 시뮬레이션 시간 기준), `/odom`(약 50Hz), `/clock` 수신, `/cmd_vel`로 구동 확인. launch 파일도 한 번 동작 확인.
- 충전대로 직진시키면 V자 팔에 막혀 멈춘다(gz 실제 위치 x≈0.20, y≈0). 즉 충돌은 된다. 접점이 닿았는지(`/dock_contact`에 해당)는 만들지 않았다(미구현).
- 텔레포트: `set_pose`가 정확히 동작(y=0.2로 놓고 gz 위치로 확인). 호출당 약 0~1ms(첫 호출만 200ms).

## 속도 (이 PC, 장면 단순, 라이다 10Hz·720빔, 물리 스텝 4ms)
- 실시간 대비 약 **11~13배** (gz stats의 real_time_factor 9~14, `/clock` 주파수로도 12배 정도). 제한을 풀어 둔 값(`real_time_factor=0`). CPU를 약 3코어분 쓴다.
- 에피소드(시뮬 8초, 직진만) 100개 = 벽시계 66초(에피소드당 약 0.66초). 리셋 비용은 거의 없음.
- 즉 시뮬 시간 1시간 = 벽시계 약 5분. 퍼지 제어기를 ROS 노드로 붙이면(`/scan`→인식→`/cmd_vel`) 노드 처리와 DDS 때문에 더 느려질 수 있다(미측정).

## 문제·한계
- `/odom`은 바퀴 적분값이라 `set_pose`로 옮겨도 **리셋되지 않는다**(에피소드가 이어지며 값이 계속 쌓임). 매 에피소드 시작 때 현재 `/odom`을 기준으로 빼서 쓰거나, 모델을 지웠다 다시 만들어야 한다(후자는 미시험). 충전대에 막혀도 바퀴가 헛돌아 odom은 계속 증가한다.
- 정답 위치(ground truth)는 `/world/dock_world/pose/info`로 나오는데 약 250Hz×12배로 쏟아져 파이썬에서 구독하면 서비스 호출이 시간초과가 났다. 필요할 때만 한 번씩 읽어야 한다(스크립트는 처음 3개만 읽음).
- `gz_frame_id` 경고가 뜬다(무시 가능). `/scan`의 frame_id는 `lidar_link`.
- 시험 중 벽시계 `time.time()`이 음수로 뒤로 가는 현상이 한 번 있었다(WSL 시계 동기). 스크립트는 `monotonic`을 쓴다.
- 화면(GUI)과 스크린샷은 **시도하지 않았다**(WSLg 미확인). 카메라 센서도 넣지 않았다.
- 접점 센서, 충전대 접점판 전기 모델, 배터리, 로봇 바퀴 슬립 실측 보정 모두 없음. 라이다 잡음·지연·모터 응답(TAU=0.1초)은 실제와 맞춰 보지 않았다.
- 실제 ESP32 펌웨어의 가속 제한(`max_linear_acceleration` 2.0)은 임의값.

## 판단 (근거 있는 것과 추정을 구분)
- (a) 학습용 에피소드 수천 개: **가능은 하다**. 측정상 에피소드당 약 0.7초(8초짜리)면 수천 개가 1시간 안쪽이다. 하지만 지금 파이썬 2D 시뮬은 단순 운동학이라 이것보다 훨씬 빠를 것이다(미측정, 추정). 라이다 원시 데이터와 충돌까지 필요한 모방학습이면 Gazebo가 의미 있고, (d, a)만 넣는 퍼지·간단한 정책이면 2D 시뮬이 훨씬 싸다. 시뮬-실제 차이는 Gazebo도 마찬가지로 남는다(마찰·지연 보정 안 됨).
- (b) 발표용 시각 자료: 모델과 월드는 있어서 **가능성은 높지만 미확인**. GUI/WSLg 동작과 캡처를 아직 안 해 봤다. headless에서는 카메라 센서를 추가해 `/camera` 이미지를 저장하는 방법이 있다(미시험).
- (c) 실제 ROS 2 노드 종단 시험: 이 부분이 가장 쓸모 있다. 토픽 이름과 타입(`/scan`, `/odom`, `/cmd_vel`)이 실제 로봇과 같아서 Pi의 퍼지 노드를 그대로 붙일 수 있다(퍼지 노드를 붙여 보지는 않았음). 부족한 것: `/dock_contact`, `/imu`, `/battery_voltage`, `/esp32_status`, odom→base_link TF 브리지(`/model/dockbot/tf`는 gz에 있으나 브리지에 안 넣음), `use_sim_time` 설정 확인.

## 다음에 할 만한 것 (시간 있으면)
1. 접점 닿음 판정(Contact 센서 또는 `/dock_contact` 흉내 노드)과 성공 판정을 넣고, 퍼지 노드를 붙여 2D 시뮬 결과와 비교.
2. GUI/스크린샷(WSLg) 확인, 카메라 센서로 영상 저장.
3. 매 에피소드 `/odom` 기준 처리 또는 모델 재생성 방식 정하기.
