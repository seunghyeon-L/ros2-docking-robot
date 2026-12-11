"""bringup + 학습 정책 노드.

ros2 launch dock_robot policy.launch.py scan_yaw_offset:=<값> scan_flip:=<값> policy_path:=$HOME/policies/policy_A.npz
(먼저 scan_check로 두 값을 정함. speed_scale을 1.0이 아니게 두면 학습 때와 움직임이 달라짐 -> 결과표는 1.0)
기록 이름(controller)은 정책 파일 이름에서 나옴(policy_A.npz -> policy_A). 바꾸려면 controller_name:=policy_C
켜기: ros2 service call /dock/enable std_srvs/srv/SetBool "{data: true}"  (또는 /episode/start)
"""
import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, IncludeLaunchDescription
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration, PythonExpression
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue


def generate_launch_description():
    share = get_package_share_directory('dock_robot')
    LC = LaunchConfiguration
    common = {
        'scan_yaw_offset': ParameterValue(LC('scan_yaw_offset'), value_type=float),
        'scan_flip': ParameterValue(LC('scan_flip'), value_type=bool),
        'laser_x': ParameterValue(LC('laser_x'), value_type=float),
        'laser_y': ParameterValue(LC('laser_y'), value_type=float),
        'mask_deg': ParameterValue(LC('mask_deg'), value_type=str),
    }
    return LaunchDescription([
        DeclareLaunchArgument('params_file', default_value=os.path.join(share, 'config', 'dock_robot.yaml')),
        DeclareLaunchArgument('policy_path', description='정책 .npz 경로 (W1..b3, v_max, w_max, n_beams, range_min/max)'),
        # 기록(CSV controller 칸)에 남길 이름. 기본 = 정책 파일 이름에서 .npz를 뺀 것 (policy_A.npz -> policy_A)
        DeclareLaunchArgument('controller_name', default_value=PythonExpression([
            "__import__('os').path.splitext(__import__('os').path.basename('", LC('policy_path'), "'))[0]"])),
        DeclareLaunchArgument('speed_scale', default_value='1.0'),
        DeclareLaunchArgument('start_enabled', default_value='false'),
        DeclareLaunchArgument('scan_yaw_offset', default_value='0.0'),
        DeclareLaunchArgument('scan_flip', default_value='false'),
        DeclareLaunchArgument('laser_x', default_value='0.0'),
        DeclareLaunchArgument('laser_y', default_value='0.0'),
        DeclareLaunchArgument('mask_deg', default_value=''),
        IncludeLaunchDescription(
            PythonLaunchDescriptionSource(os.path.join(share, 'launch', 'bringup.launch.py')),
            launch_arguments={'controller': LC('controller_name')}.items()),
        Node(package='dock_robot', executable='policy_node', name='policy_node', output='screen',
             parameters=[LC('params_file'), common, {
                 'policy_path': LC('policy_path'),
                 'speed_scale': ParameterValue(LC('speed_scale'), value_type=float),
                 'start_enabled': ParameterValue(LC('start_enabled'), value_type=bool)}]),
    ])
