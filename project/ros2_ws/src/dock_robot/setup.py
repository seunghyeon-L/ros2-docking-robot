from glob import glob

from setuptools import setup

package_name = 'dock_robot'

setup(
    name=package_name,
    version='0.1.0',
    packages=[package_name],
    data_files=[
        ('share/ament_index/resource_index/packages', ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml', 'README_dock_robot.md']),
        ('share/' + package_name + '/launch', glob('launch/*.launch.py')),
        ('share/' + package_name + '/config', glob('config/*.yaml')),
        ('share/' + package_name + '/scripts', glob('scripts/*.sh')),
    ],
    install_requires=['setuptools'],
    zip_safe=True,
    maintainer='seunghyeon-L',
    maintainer_email='215770170+seunghyeon-L@users.noreply.github.com',
    description='Lidar V-dock docking robot nodes',
    license='TODO',
    extras_require={'test': ['pytest']},
    entry_points={
        'console_scripts': [
            'dock_detector = dock_robot.dock_detector_node:main',
            'fuzzy_dock = dock_robot.fuzzy_dock_node:main',
            'policy_node = dock_robot.policy_node:main',
            'episode_recorder = dock_robot.episode_recorder_node:main',
            'odom_to_tf = dock_robot.odom_to_tf_node:main',
            'battery_monitor = dock_robot.battery_monitor_node:main',
            'fake_scan_pub = dock_robot.fake_scan_pub_node:main',
            'scan_check = dock_robot.scan_check_node:main',
            'make_random_policy = dock_robot.mlp_policy:main',
            'trial_runner = dock_robot.trial_runner:main',
            'motor_check = dock_robot.motor_check:main',
            'drive = dock_robot.drive_keys:main',
            'drive_web = dock_robot.drive_web:main',
        ],
    },
)
