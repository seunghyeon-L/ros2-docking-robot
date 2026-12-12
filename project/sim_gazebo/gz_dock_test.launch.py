"""Gazebo(화면 없음) + 브리지 + ESP32 흉내 + 실제 dock_robot 노드(퍼지 또는 정책) 전체를 시뮬레이션 시계로 실행.

ros2 launch gz_dock_test.launch.py controller:=fuzzy world:=backwall
ros2 launch gz_dock_test.launch.py controller:=policy policy_path:=$HOME/gz_ws/policies/policy_C.npz world:=backwall_clutter

- dock_robot 패키지의 fuzzy.launch.py / policy.launch.py 를 그대로 포함함(패키지 파일은 고치지 않음).
  설정 파일(dock_robot.yaml), 기록 이름(controller)도 패키지 기본값 그대로라서 실물에서 쓸 흐름을 그대로 시험함.
  에이전트·라이다 드라이버만 끄고(use_agent/use_lidar false), 설정 파일 사본 끝에 use_sim_time=true만 붙여 넘김.
  주의: SetParameter(use_sim_time)를 쓰면 안 됨. '-p'가 맨 앞에 붙어 '/**' 값이 먼저 읽히고, 그 뒤 노드 이름으로 적힌
  dock_robot.yaml 값이 launch 인자(controller, speed_scale 등)를 덮어씀(12/12 확인: 기록 이름이 'none'으로 나옴).
- 라이다는 Gazebo에서 로봇 앞 = 0도, 반시계, 바퀴축 가운데 위 -> scan_yaw_offset 0, scan_flip false, laser_x/y 0.
- world: backwall / backwall_clutter = 실물 실험 배치(충전대 뒤가 벽, 실험_절차.md), 깨끗함 / 물건 3개
         clean / clutter = 1차 시험 배치(사방 벽이 1.5m 이상)
그다음 run_episodes.py 로 출발점마다 에피소드를 돌림. 접점과 0.2초 명령 워치독은 sim_esp32.py가 흉내 냄.
"""
import os
import tempfile

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, ExecuteProcess, IncludeLaunchDescription, OpaqueFunction
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node

HERE = os.path.dirname(os.path.abspath(__file__))
WORLDS = {'clean': 'dock_world.sdf', 'clutter': 'dock_world_clutter.sdf',
          'backwall': 'dock_world_backwall.sdf', 'backwall_clutter': 'dock_world_backwall_clutter.sdf'}


def _with_sim_time(path):
    """설정 파일 내용 그대로 + 맨 끝에 use_sim_time=true를 붙인 임시 사본."""
    with open(path, encoding='utf-8') as fh:
        text = fh.read()
    fd, out = tempfile.mkstemp(prefix='gz_', suffix='_' + os.path.basename(path))
    with os.fdopen(fd, 'w', encoding='utf-8') as fh:
        fh.write(text.rstrip('\n') + '\n\n/**:\n  ros__parameters:\n    use_sim_time: true\n')
    return out


def _setup(context):
    LC = LaunchConfiguration
    controller = LC('controller').perform(context)
    world = LC('world').perform(context)
    if controller not in ('fuzzy', 'policy'):
        raise RuntimeError(f'controller는 fuzzy 또는 policy: {controller!r}')
    if world not in WORLDS:
        raise RuntimeError(f'world는 {list(WORLDS)} 중 하나: {world!r}')
    share = get_package_share_directory('dock_robot')

    args = {
        'use_lidar': 'false', 'use_agent': 'false', 'battery_shutdown': 'false',
        'data_dir': LC('data_dir').perform(context),
        'params_file': _with_sim_time(os.path.join(share, 'config', 'dock_robot.yaml')),
        'mux_config': _with_sim_time(os.path.join(share, 'config', 'twist_mux.yaml')),
        'scan_yaw_offset': '0.0', 'scan_flip': 'false', 'laser_x': '0.0', 'laser_y': '0.0', 'laser_z': '0.12',
        'contact_offset': LC('contact_offset').perform(context),
        'speed_scale': LC('speed_scale').perform(context),
    }
    if controller == 'fuzzy':
        args['aim_ahead'] = LC('aim_ahead').perform(context)
    else:
        args['policy_path'] = os.path.expanduser(LC('policy_path').perform(context))

    return [
        ExecuteProcess(cmd=['gz', 'sim', '-s', '-r', '--headless-rendering', os.path.join(HERE, WORLDS[world])],
                       output='screen'),
        Node(package='ros_gz_bridge', executable='parameter_bridge', name='gz_bridge', output='screen',
             parameters=[{'config_file': os.path.join(HERE, 'bridge.yaml')}]),
        ExecuteProcess(cmd=['python3', os.path.join(HERE, 'sim_esp32.py'), '--ros-args', '-p', 'use_sim_time:=true'],
                       output='screen'),
        IncludeLaunchDescription(
            PythonLaunchDescriptionSource(os.path.join(share, 'launch', f'{controller}.launch.py')),
            launch_arguments=args.items()),
    ]


def generate_launch_description():
    return LaunchDescription([
        DeclareLaunchArgument('controller', default_value='fuzzy', description='fuzzy / policy'),
        DeclareLaunchArgument('policy_path', default_value='~/gz_ws/policies/policy_C.npz'),
        DeclareLaunchArgument('world', default_value='backwall',
                              description='backwall / backwall_clutter (실물 배치), clean / clutter (벽 멀리)'),
        DeclareLaunchArgument('data_dir', default_value='~/gz_data'),
        DeclareLaunchArgument('aim_ahead', default_value='true'),
        DeclareLaunchArgument('speed_scale', default_value='1.0'),
        DeclareLaunchArgument('contact_offset', default_value='0.12'),
        OpaqueFunction(function=_setup),
    ])
