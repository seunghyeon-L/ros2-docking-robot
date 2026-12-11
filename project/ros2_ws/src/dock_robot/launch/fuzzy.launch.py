"""bringup + 퍼지 도킹 노드.

ros2 launch dock_robot fuzzy.launch.py scan_yaw_offset:=<값> scan_flip:=<값>
(먼저 scan_check로 두 값을 정함. aim_ahead 기본 true, 포트 기본 /dev/rplidar, /dev/esp32)
켜기: ros2 service call /dock/enable std_srvs/srv/SetBool "{data: true}"
      (에피소드로 기록하려면 대신 ros2 service call /episode/start std_srvs/srv/Trigger)
사람 개입(다른 터미널):
  ros2 run teleop_twist_keyboard teleop_twist_keyboard --ros-args -r cmd_vel:=/cmd_vel_teleop -p speed:=0.1 -p turn:=0.5
"""
import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, IncludeLaunchDescription
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue


def generate_launch_description():
    share = get_package_share_directory('dock_robot')
    LC = LaunchConfiguration
    return LaunchDescription([
        DeclareLaunchArgument('params_file', default_value=os.path.join(share, 'config', 'dock_robot.yaml')),
        DeclareLaunchArgument('aim_ahead', default_value='true', description='충전대 축 앞쪽 점 겨누기 (12/12 기본 true)'),
        DeclareLaunchArgument('speed_scale', default_value='1.0', description='퍼지 출력에 곱함 (처음엔 0.5 권장)'),
        DeclareLaunchArgument('start_enabled', default_value='false', description='true면 켜자마자 움직임'),
        IncludeLaunchDescription(
            PythonLaunchDescriptionSource(os.path.join(share, 'launch', 'bringup.launch.py')),
            launch_arguments={'controller': 'fuzzy'}.items()),
        Node(package='dock_robot', executable='fuzzy_dock', name='fuzzy_dock', output='screen',
             parameters=[LC('params_file'), {
                 'aim_ahead': ParameterValue(LC('aim_ahead'), value_type=bool),
                 'speed_scale': ParameterValue(LC('speed_scale'), value_type=float),
                 'start_enabled': ParameterValue(LC('start_enabled'), value_type=bool)}]),
    ])
