"""Gazebo(화면 없음) + 브리지 + 접점 흉내 + 실제 dock_robot 노드(퍼지 또는 정책) 전체를 시뮬레이션 시계로 실행.

ros2 launch gz_dock_test.launch.py controller:=fuzzy world:=clean
ros2 launch gz_dock_test.launch.py controller:=policy policy_path:=$HOME/gz_ws/policies/policy_C.npz world:=clutter

- dock_robot 패키지의 fuzzy.launch.py / policy.launch.py 를 그대로 포함함(패키지 파일은 고치지 않음).
  에이전트·라이다 드라이버는 끄고(use_agent/use_lidar false), 모든 노드에 use_sim_time=true를 줌(SetParameter).
- 라이다는 Gazebo에서 로봇 앞 = 0도, 반시계, 바퀴축 가운데 위 -> scan_yaw_offset 0, scan_flip false, laser_x/y 0.
- 기록기의 max_episode_sec는 실험_절차.md의 30초로 바꾼 설정 파일을 임시로 만들어 넘김(패키지 설정 파일은 그대로).
- world: clean(충전대가 벽에서 1.5m 이상, 실험 절차와 같음) / clutter(충전대 옆 물건 3개) / backwall(2D 시뮬레이터처럼 바로 뒤에 벽)
그다음 run_episodes.py 로 출발점마다 에피소드를 돌림. 접점은 sim_contact.py(정답 자세로 계산)가 /dock_contact로 보냄.
"""
import os
import tempfile

import yaml
from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, ExecuteProcess, IncludeLaunchDescription, OpaqueFunction
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node, SetParameter

HERE = os.path.dirname(os.path.abspath(__file__))
WORLDS = {'clean': 'dock_world.sdf', 'clutter': 'dock_world_clutter.sdf', 'backwall': 'dock_world_backwall.sdf'}


def _setup(context):
    LC = LaunchConfiguration
    controller = LC('controller').perform(context)
    world = LC('world').perform(context)
    if controller not in ('fuzzy', 'policy'):
        raise RuntimeError(f'controller는 fuzzy 또는 policy: {controller!r}')
    if world not in WORLDS:
        raise RuntimeError(f'world는 {list(WORLDS)} 중 하나: {world!r}')
    share = get_package_share_directory('dock_robot')

    # 패키지 설정 파일을 읽어 시험용으로 몇 값만 바꾼 임시 파일
    with open(os.path.join(share, 'config', 'dock_robot.yaml'), encoding='utf-8') as fh:
        params = yaml.safe_load(fh)
    params['episode_recorder']['ros__parameters']['max_episode_sec'] = float(LC('max_episode_sec').perform(context))
    fd, params_path = tempfile.mkstemp(prefix='dock_gz_params_', suffix='.yaml')
    with os.fdopen(fd, 'w', encoding='utf-8') as fh:
        yaml.safe_dump(params, fh, allow_unicode=True)

    args = {
        'use_lidar': 'false', 'use_agent': 'false', 'battery_shutdown': 'false',
        'data_dir': LC('data_dir').perform(context), 'params_file': params_path,
        'scan_yaw_offset': '0.0', 'scan_flip': 'false', 'laser_x': '0.0', 'laser_y': '0.0', 'laser_z': '0.12',
        'contact_offset': LC('contact_offset').perform(context),
        'speed_scale': LC('speed_scale').perform(context),
    }
    if controller == 'fuzzy':
        args['aim_ahead'] = LC('aim_ahead').perform(context)
    else:
        args['policy_path'] = os.path.expanduser(LC('policy_path').perform(context))

    world_file = os.path.join(HERE, WORLDS[world])
    return [
        SetParameter(name='use_sim_time', value=True),
        ExecuteProcess(cmd=['gz', 'sim', '-s', '-r', '--headless-rendering', world_file], output='screen'),
        Node(package='ros_gz_bridge', executable='parameter_bridge', name='gz_bridge', output='screen',
             parameters=[{'config_file': os.path.join(HERE, 'bridge.yaml')}]),
        ExecuteProcess(cmd=['python3', os.path.join(HERE, 'sim_contact.py'), '--ros-args', '-p', 'use_sim_time:=true'],
                       output='screen'),
        IncludeLaunchDescription(
            PythonLaunchDescriptionSource(os.path.join(share, 'launch', f'{controller}.launch.py')),
            launch_arguments=args.items()),
    ]


def generate_launch_description():
    return LaunchDescription([
        DeclareLaunchArgument('controller', default_value='fuzzy', description='fuzzy / policy'),
        DeclareLaunchArgument('policy_path', default_value='~/gz_ws/policies/policy_C.npz'),
        DeclareLaunchArgument('world', default_value='clean', description='clean / clutter / backwall'),
        DeclareLaunchArgument('data_dir', default_value='~/gz_data'),
        DeclareLaunchArgument('aim_ahead', default_value='true'),
        DeclareLaunchArgument('speed_scale', default_value='1.0'),
        DeclareLaunchArgument('contact_offset', default_value='0.12'),
        DeclareLaunchArgument('max_episode_sec', default_value='30.0'),
        OpaqueFunction(function=_setup),
    ])
