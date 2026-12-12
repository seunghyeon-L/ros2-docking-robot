"""하드웨어 없이 전체 시험: 가짜 라이다(+움직임) + bringup(라이다 빼고) + 퍼지 또는 정책.

ros2 launch dock_robot fake_test.launch.py                       # 퍼지
ros2 launch dock_robot fake_test.launch.py controller:=policy policy_path:=/tmp/random_policy.npz
그다음: ros2 service call /episode/start std_srvs/srv/Trigger   (접점이 닿으면 저절로 끝나고 result=contact 기록)
        ros2 service call /fake/reset std_srvs/srv/Trigger      (로봇을 시작 자리로)
기록 폴더 기본 /tmp/dock_data_fake.
"""
import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, IncludeLaunchDescription
from launch.conditions import IfCondition
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration, PythonExpression
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue


def generate_launch_description():
    share = get_package_share_directory('dock_robot')
    LC = LaunchConfiguration
    is_fuzzy = IfCondition(PythonExpression(["'", LC('controller'), "' == 'fuzzy'"]))
    is_policy = IfCondition(PythonExpression(["'", LC('controller'), "' == 'policy'"]))
    common = {'use_lidar': 'false', 'use_agent': 'false', 'data_dir': LC('data_dir'), 'battery_shutdown': 'false'}
    return LaunchDescription([
        DeclareLaunchArgument('controller', default_value='fuzzy', description='fuzzy / policy'),
        DeclareLaunchArgument('policy_path', default_value='/tmp/random_policy.npz'),
        DeclareLaunchArgument('data_dir', default_value='/tmp/dock_data_fake'),
        DeclareLaunchArgument('aim_ahead', default_value='true'),
        DeclareLaunchArgument('start_x', default_value='0.9'),
        DeclareLaunchArgument('start_y', default_value='0.15'),
        DeclareLaunchArgument('start_yaw_deg', default_value='190.0'),
        DeclareLaunchArgument('n_boxes', default_value='2'),
        DeclareLaunchArgument('noise', default_value='0.01'),
        IncludeLaunchDescription(
            PythonLaunchDescriptionSource(os.path.join(share, 'launch', 'fuzzy.launch.py')),
            launch_arguments=common.items(), condition=is_fuzzy),
        IncludeLaunchDescription(
            PythonLaunchDescriptionSource(os.path.join(share, 'launch', 'policy.launch.py')),
            launch_arguments=dict(common, policy_path=LC('policy_path')).items(), condition=is_policy),
        Node(package='dock_robot', executable='fake_scan_pub', name='fake_scan_pub', output='screen',
             parameters=[{
                 'start_x': ParameterValue(LC('start_x'), value_type=float),
                 'start_y': ParameterValue(LC('start_y'), value_type=float),
                 'start_yaw_deg': ParameterValue(LC('start_yaw_deg'), value_type=float),
                 'n_boxes': ParameterValue(LC('n_boxes'), value_type=int),
                 'noise': ParameterValue(LC('noise'), value_type=float)}]),
    ])
