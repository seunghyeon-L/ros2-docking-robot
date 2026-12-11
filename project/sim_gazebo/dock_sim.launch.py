"""Gazebo Harmonic(서버 전용, 화면 없음) + ros_gz_bridge 실행.
사용: ros2 launch /mnt/c/.../project/sim_gazebo/dock_sim.launch.py   (headless:=false 면 GUI)
"""
import os
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, ExecuteProcess
from launch.conditions import IfCondition, UnlessCondition
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node

HERE = os.path.dirname(os.path.abspath(__file__))


def generate_launch_description():
    world = os.path.join(HERE, "dock_world.sdf")
    headless = LaunchConfiguration("headless")
    return LaunchDescription([
        DeclareLaunchArgument("headless", default_value="true"),
        ExecuteProcess(cmd=["gz", "sim", "-s", "-r", "--headless-rendering", world],
                       output="screen", condition=IfCondition(headless)),
        ExecuteProcess(cmd=["gz", "sim", "-r", world],
                       output="screen", condition=UnlessCondition(headless)),
        Node(package="ros_gz_bridge", executable="parameter_bridge",
             parameters=[{"config_file": os.path.join(HERE, "bridge.yaml")}],
             output="screen"),
    ])
