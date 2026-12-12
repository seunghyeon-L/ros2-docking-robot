"""Gazebo Harmonic(서버 전용, 화면 없음) + ros_gz_bridge만 실행 (ROS 노드 없이 시뮬레이터만 볼 때).
사용: ros2 launch dock_sim.launch.py world:=clean      (clean / clutter / backwall / backwall_clutter, headless:=false 면 GUI)
ROS 노드까지 같이 돌리는 종단 시험은 gz_dock_test.launch.py.
"""
import os

from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, OpaqueFunction
from launch.actions import ExecuteProcess
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node

HERE = os.path.dirname(os.path.abspath(__file__))
WORLDS = {'clean': 'dock_world.sdf', 'clutter': 'dock_world_clutter.sdf',
          'backwall': 'dock_world_backwall.sdf', 'backwall_clutter': 'dock_world_backwall_clutter.sdf'}


def _setup(context):
    world = os.path.join(HERE, WORLDS[LaunchConfiguration('world').perform(context)])
    headless = LaunchConfiguration('headless').perform(context).lower() == 'true'
    cmd = ['gz', 'sim', '-s', '-r', '--headless-rendering', world] if headless else ['gz', 'sim', '-r', world]
    return [
        ExecuteProcess(cmd=cmd, output='screen'),
        Node(package='ros_gz_bridge', executable='parameter_bridge',
             parameters=[{'config_file': os.path.join(HERE, 'bridge.yaml')}], output='screen'),
        # /cmd_vel -> /cmd_vel_motor(0.2초 워치독) -> Gazebo 바퀴, /dock_contact
        ExecuteProcess(cmd=['python3', os.path.join(HERE, 'sim_esp32.py'), '--ros-args', '-p', 'use_sim_time:=true'],
                       output='screen'),
    ]


def generate_launch_description():
    return LaunchDescription([
        DeclareLaunchArgument('headless', default_value='true'),
        DeclareLaunchArgument('world', default_value='clean'),
        OpaqueFunction(function=_setup),
    ])
