"""로봇 기본 실행: micro-ROS 에이전트(ESP32), 라이다(RPLIDAR C1), odom->TF, twist_mux, 배터리 감시, V자 인식, 에피소드 기록.

ros2 launch dock_robot bringup.launch.py scan_yaw_offset:=<값> scan_flip:=<값>   (먼저 scan_check로 두 값을 정함)
포트 기본값 /dev/rplidar, /dev/esp32 는 scripts/make_udev_rules.sh 로 한 번 만들어 둠 (둘 다 CP210x라 ttyUSB 순서가 바뀜).
에이전트는 ~/uros_ws (project/sw/pi_setup/pi_microros_agent.sh로 빌드)를 source한 터미널에서만 뜸. 없으면 use_agent:=false.
컨트롤러(퍼지/정책)는 fuzzy.launch.py / policy.launch.py 가 이 파일을 포함해서 띄움.
"""
import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, ExecuteProcess, IncludeLaunchDescription
from launch.conditions import IfCondition
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration, PathJoinSubstitution
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue
from launch_ros.substitutions import FindPackageShare


def generate_launch_description():
    share = get_package_share_directory('dock_robot')
    LC = LaunchConfiguration
    args = [
        DeclareLaunchArgument('use_lidar', default_value='true', description='rplidar_ros C1 드라이버 실행'),
        DeclareLaunchArgument('lidar_port', default_value='/dev/rplidar',
                              description='라이다 포트 (udev 고정 이름. 규칙 전이면 /dev/serial/by-id/...)'),
        DeclareLaunchArgument('use_agent', default_value='true', description='micro-ROS 에이전트(ESP32) 실행'),
        DeclareLaunchArgument('esp32_port', default_value='/dev/esp32',
                              description='ESP32 포트 (udev 고정 이름. 규칙 전이면 /dev/serial/by-id/...)'),
        DeclareLaunchArgument('agent_baud', default_value='921600', description='펌웨어 SERIAL_BAUD와 같아야 함'),
        DeclareLaunchArgument('scan_yaw_offset', default_value='0.0',
                              description='라이다 0도 -> 로봇 앞 각도 [rad] (scan_check로 확인)'),
        DeclareLaunchArgument('scan_flip', default_value='false', description='라이다를 뒤집어 달았으면 true'),
        DeclareLaunchArgument('mask_deg', default_value='',
                              description="차체가 가리는 방향(로봇 좌표, 도) 예: '150,180; -180,-150'. 인식·정책·기록에 같이 씀"),
        DeclareLaunchArgument('laser_x', default_value='0.0', description='바퀴축 가운데 -> 라이다 [m], 앞 +'),
        DeclareLaunchArgument('laser_y', default_value='0.0', description='[m], 왼쪽 +'),
        DeclareLaunchArgument('laser_z', default_value='0.12', description='바닥 -> 라이다 스캔면 높이 [m]'),
        DeclareLaunchArgument('contact_offset', default_value='0.12',
                              description='바퀴축 가운데 -> 앞 접점 [m]. 범퍼 0.08 + 접점 블록 0.04 (실물에서 재서 고침)'),
        DeclareLaunchArgument('params_file', default_value=os.path.join(share, 'config', 'dock_robot.yaml')),
        DeclareLaunchArgument('mux_config', default_value=os.path.join(share, 'config', 'twist_mux.yaml')),
        DeclareLaunchArgument('data_dir', default_value='~/dock_data', description='에피소드 저장 폴더'),
        DeclareLaunchArgument('controller', default_value='none', description='에피소드 기록에 적을 이름'),
        DeclareLaunchArgument('publish_odom_tf', default_value='true',
                              description='/odom -> TF odom->base_link (ESP32가 TF를 안 보내므로 true)'),
        DeclareLaunchArgument('battery_shutdown', default_value='false',
                              description='배터리 위험 때 systemctl poweroff (기본 끔)'),
    ]
    common = {
        'scan_yaw_offset': ParameterValue(LC('scan_yaw_offset'), value_type=float),
        'scan_flip': ParameterValue(LC('scan_flip'), value_type=bool),
        'laser_x': ParameterValue(LC('laser_x'), value_type=float),
        'laser_y': ParameterValue(LC('laser_y'), value_type=float),
        'contact_offset': ParameterValue(LC('contact_offset'), value_type=float),
        'mask_deg': ParameterValue(LC('mask_deg'), value_type=str),
    }
    params = LC('params_file')

    lidar = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(PathJoinSubstitution(
            [FindPackageShare('rplidar_ros'), 'launch', 'rplidar_c1_launch.py'])),
        launch_arguments={'serial_port': LC('lidar_port'), 'frame_id': 'laser'}.items(),
        condition=IfCondition(LC('use_lidar')),
    )
    # `ros2 run`으로 띄움: 에이전트 꾸러미가 없어도(소스 안 함) launch 전체가 죽지 않고 이 줄만 오류로 끝남
    agent = ExecuteProcess(
        cmd=['ros2', 'run', 'micro_ros_agent', 'micro_ros_agent', 'serial',
             '--dev', LC('esp32_port'), '-b', LC('agent_baud')],
        output='screen', condition=IfCondition(LC('use_agent')),
    )
    nodes = [
        Node(package='dock_robot', executable='odom_to_tf', name='odom_to_tf', output='screen',
             parameters=[params, common, {
                 'laser_z': ParameterValue(LC('laser_z'), value_type=float),
                 'publish_odom_tf': ParameterValue(LC('publish_odom_tf'), value_type=bool)}]),
        Node(package='twist_mux', executable='twist_mux', name='twist_mux', output='screen',
             parameters=[LC('mux_config')], remappings=[('cmd_vel_out', '/cmd_vel')]),
        Node(package='dock_robot', executable='battery_monitor', name='battery_monitor', output='screen',
             parameters=[params, {'shutdown_enabled': ParameterValue(LC('battery_shutdown'), value_type=bool)}]),
        Node(package='dock_robot', executable='dock_detector', name='dock_detector', output='screen',
             parameters=[params, common]),
        Node(package='dock_robot', executable='episode_recorder', name='episode_recorder', output='screen',
             parameters=[params, common, {'data_dir': LC('data_dir'), 'controller': LC('controller')}]),
    ]
    return LaunchDescription(args + [agent, lidar] + nodes)
