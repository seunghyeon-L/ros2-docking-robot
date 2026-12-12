"""Gazebo 월드·로봇 SDF 만들기 (치수는 gz_geom.py, 12/12 결정값).

python3 make_world.py            -> dockbot.sdf, dock_world.sdf(깨끗함), dock_world_clutter.sdf(어지러움),
                                    (위 둘은 벽이 1.5m 이상 먼 1차 시험 배치)
                                    dock_world_backwall.sdf, dock_world_backwall_clutter.sdf
                                    (실물 실험 배치: 충전대 뒤가 벽, 틈 9cm. 깨끗함 / 물건 3개)
월드 이름은 모두 'dock_world' (서비스 이름 /world/dock_world/... 이 같게). 로봇은 월드 안에 직접 넣음(경로 문제 없음).
project/learning/dock_config.py 가 있으면 치수가 같은지 확인함.
"""
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import gz_geom as G  # noqa: E402


def check_dock_config():
    path = os.path.join(HERE, "..", "learning")
    if not os.path.exists(os.path.join(path, "dock_config.py")):
        print("dock_config.py 없음: 확인 건너뜀")
        return
    sys.path.insert(0, path)
    sys.dont_write_bytecode = True        # project/learning 에 __pycache__ 를 만들지 않음
    import dock_config as C
    pairs = [("PLATE_W", G.PLATE_W, C.PLATE_W), ("ARM_LEN", G.ARM_LEN, C.ARM_LEN),
             ("ARM_ANGLE_DEG", G.ARM_ANGLE_DEG, C.ARM_ANGLE_DEG), ("DOCK_H", G.DOCK_H, C.BOARD_H),
             ("CONTACT_X", G.CONTACT_X, C.CONTACT_X), ("BLOCK_HALF_W", G.BLOCK_HALF_W, C.BLOCK_HALF_W),
             ("BUMPER_FRONT", G.BUMPER_FRONT, C.BODY_FRONT), ("BODY_REAR", G.BODY_REAR, C.BODY_REAR),
             ("WHEEL_R", G.WHEEL_R, C.WHEEL_R), ("TRACK", G.TRACK, C.TRACK),
             ("SUCCESS_LAT", G.SUCCESS_LAT, C.SUCCESS_LAT), ("SUCCESS_HEAD_DEG", G.SUCCESS_HEAD_DEG, C.SUCCESS_HEAD_DEG)]
    bad = [(n, a, b) for n, a, b in pairs if abs(a - b) > 1e-9]
    if bad:
        raise SystemExit(f"dock_config.py와 다름: {bad}")
    print(f"dock_config.py와 같음 ({len(pairs)}개 값). 차체 폭: Gazebo 0.15m 한 덩어리, "
          f"2D 시뮬레이터는 바퀴 포함 {2 * C.BODY_HALF_W:.2f}m(바퀴축 뒤) 가정")


def f(v):
    return f"{v:.5f}".rstrip("0").rstrip(".") if abs(v) > 1e-12 else "0"


def pose(x, y, z, r=0.0, p=0.0, yw=0.0):
    return f"<pose>{f(x)} {f(y)} {f(z)} {f(r)} {f(p)} {f(yw)}</pose>"


def mat(r, g, b):
    return f"<material><ambient>{r} {g} {b} 1</ambient><diffuse>{r} {g} {b} 1</diffuse></material>"


def box(name, x, y, z, sx, sy, sz, yaw=0.0, color=(0.6, 0.6, 0.6), collide=True, visual=True):
    g = f"<geometry><box><size>{f(sx)} {f(sy)} {f(sz)}</size></box></geometry>"
    s = ""
    if collide:
        s += f'<collision name="{name}_c">{pose(x, y, z, yw=yaw)}{g}</collision>'
    if visual:
        s += f'<visual name="{name}_v">{pose(x, y, z, yw=yaw)}{g}{mat(*color)}</visual>'
    return s


def cyl(name, x, y, z, r, h, color=(0.6, 0.6, 0.6), collide=True):
    g = f"<geometry><cylinder><radius>{f(r)}</radius><length>{f(h)}</length></cylinder></geometry>"
    s = f'<visual name="{name}_v">{pose(x, y, z)}{g}{mat(*color)}</visual>'
    if collide:
        s = f'<collision name="{name}_c">{pose(x, y, z)}{g}</collision>' + s
    return s


# ------------------------------------------------------------------ 로봇
def robot_model(name="dockbot", x=0.8, y=0.0, yaw=math.pi):
    """모델 원점 = 바퀴축 가운데, 바퀴축 높이(바닥 위 WHEEL_R). 앞 = +x."""
    zr = G.WHEEL_R
    zc = 0.0175                      # 차체 가운데 높이(원점 기준): 바닥 위 0.03~0.07m
    body_len = G.BUMPER_REAR - G.BODY_REAR
    bump_len = G.BUMPER_FRONT - G.BUMPER_REAR
    blk_len = G.CONTACT_X - G.BUMPER_FRONT
    lidar_rel = G.LIDAR_Z - zr       # 라이다 스캔면 (원점 기준)
    s = f'<model name="{name}">{pose(x, y, zr, yw=yaw)}'
    s += '<link name="base_link">'
    s += ('<inertial><pose>-0.03 0 0.02 0 0 0</pose><mass>1.2</mass><inertia><ixx>0.004</ixx><iyy>0.006</iyy>'
          '<izz>0.008</izz><ixy>0</ixy><ixz>0</ixz><iyz>0</iyz></inertia></inertial>')
    s += box("chassis", (G.BODY_REAR + G.BUMPER_REAR) / 2, 0, zc, body_len, 2 * G.BODY_HALF_W, 0.04,
             color=(0.25, 0.25, 0.28))
    s += box("bumper", (G.BUMPER_REAR + G.BUMPER_FRONT) / 2, 0, zc, bump_len, 2 * G.BODY_HALF_W, 0.04,
             color=(0.85, 0.85, 0.85))
    # 접점 블록(폼 조각 + 동테이프): 범퍼 가운데 앞으로 4cm
    s += box("contact_block", (G.BUMPER_FRONT + G.CONTACT_X) / 2, 0, zc, blk_len, 2 * G.BLOCK_HALF_W, 0.04,
             color=(0.95, 0.55, 0.1))
    # 뒤 회전 바퀴(캐스터): 마찰 없는 공
    s += ('<collision name="caster_c"><pose>-0.105 0 -0.02 0 0 0</pose><geometry><sphere><radius>0.0125</radius>'
          '</sphere></geometry><surface><friction><ode><mu>0</mu><mu2>0</mu2></ode></friction></surface></collision>'
          '<visual name="caster_v"><pose>-0.105 0 -0.02 0 0 0</pose><geometry><sphere><radius>0.0125</radius>'
          f'</sphere></geometry>{mat(0.1, 0.1, 0.1)}</visual>')
    # 위층(Pi 층, 보기용): 스캔면보다 아래
    s += box("deck2", -0.03, 0, 0.065, 0.17, 0.14, 0.004, color=(0.9, 0.9, 0.95), collide=False)
    s += box("pi5", -0.06, 0, 0.078, 0.085, 0.056, 0.02, color=(0.1, 0.45, 0.2), collide=False)
    s += "</link>"
    for side, sy in (("left", 1), ("right", -1)):
        s += (f'<link name="{side}_wheel">{pose(0, sy * G.TRACK / 2, 0, -math.pi / 2, 0, 0)}'
              '<inertial><mass>0.05</mass><inertia><ixx>3e-5</ixx><iyy>3e-5</iyy><izz>5e-5</izz><ixy>0</ixy>'
              '<ixz>0</ixz><iyz>0</iyz></inertia></inertial>'
              f'<collision name="c"><geometry><cylinder><radius>{G.WHEEL_R}</radius><length>{G.WHEEL_W}</length>'
              '</cylinder></geometry><surface><friction><ode><mu>1.0</mu><mu2>1.0</mu2></ode></friction></surface>'
              '</collision>'
              f'<visual name="v"><geometry><cylinder><radius>{G.WHEEL_R}</radius><length>{G.WHEEL_W}</length>'
              f'</cylinder></geometry>{mat(0.05, 0.05, 0.05)}</visual></link>'
              f'<joint name="{side}_wheel_joint" type="revolute"><parent>base_link</parent><child>{side}_wheel</child>'
              '<axis><xyz>0 0 1</xyz><limit><lower>-1e16</lower><upper>1e16</upper></limit></axis></joint>')
    # 라이다: 바퀴축 가운데 위, 스캔면 높이 LIDAR_Z. RPLIDAR C1 근사 (360도, 약 500점, 10Hz, 0.05~12m)
    s += (f'<link name="lidar_link">{pose(0, 0, lidar_rel)}'
          '<inertial><mass>0.1</mass><inertia><ixx>1e-4</ixx><iyy>1e-4</iyy><izz>1e-4</izz><ixy>0</ixy><ixz>0</ixz>'
          '<iyz>0</iyz></inertia></inertial>'
          f'<visual name="v"><geometry><cylinder><radius>0.028</radius><length>0.035</length></cylinder></geometry>'
          f'{mat(0.08, 0.08, 0.08)}</visual>'
          '<sensor name="lidar" type="gpu_lidar"><topic>scan</topic><gz_frame_id>laser</gz_frame_id>'
          '<update_rate>10</update_rate><always_on>true</always_on><visualize>false</visualize>'
          '<lidar><scan><horizontal><samples>500</samples><resolution>1</resolution>'
          f'<min_angle>{f(-math.pi)}</min_angle><max_angle>{f(math.pi - 2 * math.pi / 500)}</max_angle>'
          '</horizontal></scan><range><min>0.05</min><max>12.0</max><resolution>0.01</resolution></range>'
          '<noise><type>gaussian</type><mean>0.0</mean><stddev>0.01</stddev></noise></lidar></sensor></link>'
          '<joint name="lidar_joint" type="fixed"><parent>base_link</parent><child>lidar_link</child></joint>')
    s += ('<plugin filename="gz-sim-diff-drive-system" name="gz::sim::systems::DiffDrive">'
          '<left_joint>left_wheel_joint</left_joint><right_joint>right_wheel_joint</right_joint>'
          f'<wheel_separation>{G.TRACK}</wheel_separation><wheel_radius>{G.WHEEL_R}</wheel_radius>'
          '<max_linear_acceleration>2.0</max_linear_acceleration>'
          '<topic>/cmd_vel</topic><odom_topic>/odom</odom_topic><frame_id>odom</frame_id>'
          '<child_frame_id>base_link</child_frame_id><odom_publisher_frequency>50</odom_publisher_frequency>'
          '<tf_topic>/model/dockbot/tf</tf_topic></plugin>')
    # 정답 자세(평가용, 실물에는 없음): 모델 원점(바퀴축 가운데)의 세계 자세
    s += ('<plugin filename="gz-sim-odometry-publisher-system" name="gz::sim::systems::OdometryPublisher">'
          '<odom_frame>world</odom_frame><robot_base_frame>dockbot_gt</robot_base_frame>'
          '<odom_publish_frequency>50</odom_publish_frequency><odom_topic>/ground_truth/odom</odom_topic>'
          '<tf_topic>/ground_truth/tf</tf_topic><dimensions>2</dimensions></plugin>')
    s += "</model>"
    return s


# ------------------------------------------------------------------ 충전대
def dock_model():
    t, h = G.DOCK_T, G.DOCK_H
    s = '<model name="dock"><static>true</static><link name="link">'
    # 접점판: 앞면이 x=0
    s += box("plate", -t / 2, 0, h / 2, t, G.PLATE_W + 2 * t, h, color=(0.85, 0.55, 0.2))
    for name, sgn in (("wing_left", 1), ("wing_right", -1)):
        a = math.radians(G.ARM_ANGLE_DEG) * sgn
        ux, uy = math.cos(a), math.sin(a)
        nx, ny = -math.sin(abs(math.radians(G.ARM_ANGLE_DEG))), sgn * math.cos(math.radians(G.ARM_ANGLE_DEG))
        x0, y0 = 0.0, sgn * G.PLATE_W / 2
        L = G.ARM_LEN + t                     # 판 쪽으로 t만큼 늘려 모서리 틈을 막음
        cx = x0 + ux * (G.ARM_LEN - t) / 2 + nx * t / 2
        cy = y0 + uy * (G.ARM_LEN - t) / 2 + ny * t / 2
        s += box(name, cx, cy, h / 2, L, t, h, yaw=a, color=(0.15, 0.35, 0.8))
    s += "</link></model>"
    return s


# ------------------------------------------------------------------ 방, 장애물, 카메라
def walls(x_back, x_front, y_half):
    t, h = 0.1, 0.4
    lx = x_front - x_back
    s = '<model name="walls"><static>true</static><link name="link">'
    s += box("back", x_back - t / 2, 0, h / 2, t, 2 * y_half + 2 * t, h, color=(0.8, 0.78, 0.72))
    s += box("front", x_front + t / 2, 0, h / 2, t, 2 * y_half + 2 * t, h, color=(0.8, 0.78, 0.72))
    s += box("left", (x_back + x_front) / 2, y_half + t / 2, h / 2, lx, t, h, color=(0.8, 0.78, 0.72))
    s += box("right", (x_back + x_front) / 2, -y_half - t / 2, h / 2, lx, t, h, color=(0.8, 0.78, 0.72))
    s += "</link></model>"
    return s


def clutter_models(items, seat):
    """실험_절차.md '어지러움': 충전대 옆 10~40cm에 물건 2~3개(상자, 페트병, 의자 다리), 접근 길은 열어 둠."""
    s = ""
    box_o, bottle = items[0], items[1]
    _, cx, cy, sx, sy, h, yw = box_o
    s += ('<model name="box1"><static>true</static><link name="link">'
          + box("b", cx, cy, h / 2, sx, sy, h, yaw=yw, color=(0.75, 0.55, 0.35)) + "</link></model>")
    _, cx, cy, r, h = bottle
    s += ('<model name="bottle"><static>true</static><link name="link">'
          + cyl("b", cx, cy, h / 2, r, h, color=(0.3, 0.7, 0.9)) + "</link></model>")
    legs = ""
    for i, (_, lx, ly, r, h) in enumerate(items[2:6]):
        legs += cyl(f"leg{i}", lx, ly, h / 2, r, h, color=(0.35, 0.25, 0.15))
    cx, cy, sx, sy, h = seat
    legs += box("seat", cx, cy, h, sx, sy, 0.03, color=(0.35, 0.25, 0.15))
    s += '<model name="chair"><static>true</static><link name="link">' + legs + "</link></model>"
    return s


def start_marks():
    """바닥 테이프 표시(보기용, 라이다는 못 봄): 출발점 S1~S6에 작은 십자."""
    s = '<model name="start_marks"><static>true</static><link name="link">'
    for k, (x, y, _) in G.TEST_STARTS.items():
        s += box(f"{k}_a", x, y, 0.0008, 0.06, 0.012, 0.0015, color=(0.95, 0.85, 0.2), collide=False)
        s += box(f"{k}_b", x, y, 0.0008, 0.012, 0.06, 0.0015, color=(0.95, 0.85, 0.2), collide=False)
    s += "</link></model>"
    return s


def camera(name, x, y, z, roll, pitch, yaw, w, h, hfov, topic):
    return (f'<model name="{name}"><static>true</static><link name="link">{pose(x, y, z, roll, pitch, yaw)}'
            f'<sensor name="cam" type="camera"><topic>{topic}</topic><update_rate>1</update_rate>'
            '<always_on>true</always_on>'
            f'<camera><horizontal_fov>{f(hfov)}</horizontal_fov><image><width>{w}</width><height>{h}</height>'
            '<format>R8G8B8</format></image><clip><near>0.05</near><far>20</far></clip>'
            '</camera></sensor></link></model>')


def world(variant, rtf=1.0):
    if variant.startswith("backwall"):   # 실험_절차.md(12/12 변경): 충전대 뒤는 벽(틈 10cm 이하), 옆·앞 1.5m 안에 벽 없음
        room = walls(G.WALL_BACK_X, 2.6, 1.8)
    else:                                # 1차 시험 배치: 사방 벽이 1.5m 이상
        room = walls(-1.6, 2.6, 1.8)
    clutter = {"clutter": (G.CLUTTER, G.CHAIR_SEAT), "backwall_clutter": (G.CLUTTER_WALL, G.CHAIR_SEAT_WALL)}.get(variant)
    sx, sy, sh = G.TEST_STARTS["S1"]
    # 카메라 2대(발표 그림용, 1Hz): 위에서 내려다봄 / 비스듬히
    d = (0.05 - 0.75, 0.0 + 0.55, 0.05 - 0.45)
    yaw_p = math.atan2(d[1], d[0])
    pitch_p = math.atan2(-d[2], math.hypot(d[0], d[1]))
    cams = (camera("cam_top", 0.45, 0.0, 2.0, 0, math.pi / 2, math.pi / 2, 1600, 1000, 1.0, "/cam/top")
            + camera("cam_persp", 0.75, -0.55, 0.45, 0, pitch_p, yaw_p, 1600, 1000, 0.9, "/cam/persp"))
    return f"""<?xml version="1.0"?>
<!-- make_world.py로 만든 파일 (직접 고치지 말고 make_world.py를 고친 뒤 다시 실행). 변형: {variant}
     좌표: 접점판 앞면 가운데 = 원점, 충전대 축 = +x. 치수는 gz_geom.py(12/12 결정, 실물 미측정).
     real_time_factor={rtf} (1 = 실제 시간과 같은 속도: ROS 노드 시험용) -->
<sdf version="1.9">
  <world name="dock_world">
    <physics name="4ms" type="ignored"><max_step_size>0.004</max_step_size><real_time_factor>{rtf}</real_time_factor></physics>
    <plugin filename="gz-sim-physics-system" name="gz::sim::systems::Physics"/>
    <plugin filename="gz-sim-user-commands-system" name="gz::sim::systems::UserCommands"/>
    <plugin filename="gz-sim-scene-broadcaster-system" name="gz::sim::systems::SceneBroadcaster"/>
    <plugin filename="gz-sim-sensors-system" name="gz::sim::systems::Sensors"><render_engine>ogre2</render_engine></plugin>
    <scene><ambient>0.55 0.55 0.55 1</ambient><background>0.9 0.9 0.92 1</background><grid>false</grid><shadows>false</shadows></scene>
    <light type="directional" name="sun"><cast_shadows>false</cast_shadows><pose>0 0 5 0 0 0</pose>
      <diffuse>0.85 0.85 0.85 1</diffuse><specular>0.1 0.1 0.1 1</specular><direction>-0.3 0.2 -1</direction></light>
    <model name="ground"><static>true</static><link name="link">
      <collision name="c"><geometry><plane><normal>0 0 1</normal><size>10 10</size></plane></geometry></collision>
      <visual name="v"><geometry><plane><normal>0 0 1</normal><size>10 10</size></plane></geometry>{mat(0.72, 0.72, 0.7)}</visual>
    </link></model>
    {room}
    {dock_model()}
    {clutter_models(*clutter) if clutter else ""}
    {start_marks()}
    {cams}
    {robot_model(x=sx, y=sy, yaw=G.start_yaw(sh))}
  </world>
</sdf>
"""


def main():
    check_dock_config()
    with open(os.path.join(HERE, "dockbot.sdf"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write('<?xml version="1.0"?>\n<!-- make_world.py로 만든 로봇 모델 (월드 파일 안에도 같은 내용이 들어 있음) -->\n'
                 f'<sdf version="1.9">{robot_model(x=0, y=0, yaw=0)}</sdf>\n')
    for variant, name in (("clean", "dock_world.sdf"), ("clutter", "dock_world_clutter.sdf"),
                          ("backwall", "dock_world_backwall.sdf"),
                          ("backwall_clutter", "dock_world_backwall_clutter.sdf")):
        with open(os.path.join(HERE, name), "w", encoding="utf-8", newline="\n") as fh:
            fh.write(world(variant))
        print("만듦:", name)


if __name__ == "__main__":
    main()
