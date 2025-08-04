#!/usr/bin/env python3
import os
import xacro

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.substitutions import LaunchConfiguration
from launch.actions import DeclareLaunchArgument
from launch_ros.actions import Node

def generate_launch_description():
    use_sim_time = LaunchConfiguration("use_sim_time")

    pkg_path = get_package_share_directory("my_depth_slam")
    xacro_file = os.path.join(pkg_path, "urdf", "base_with_cam.urdf.xacro")
    lua_file = "my_cartographer.lua"
    lua_config = os.path.join(pkg_path, "config")

    robot_description_config = xacro.process_file(xacro_file)
    robot_description = {"robot_description": robot_description_config.toxml()}

    return LaunchDescription([
        # ───── launch 인자 ─────
        DeclareLaunchArgument(
            name="use_sim_time",
            default_value="false",
            description="Use simulation clock if true"
        ),

        # ───── 로봇 모델 퍼블리셔 ─────
        Node(
            package="joint_state_publisher",
            executable="joint_state_publisher",
            name="joint_state_publisher",
            output="screen",
            parameters=[{"use_sim_time": use_sim_time}]
        ),

        Node(
            package="robot_state_publisher",
            executable="robot_state_publisher",
            output="screen",
            parameters=[robot_description, {"use_sim_time": use_sim_time}]
        ),

        # ───── SL-LiDAR A2M12 노드 ─────
        Node(
            package="sllidar_ros2",
            executable="sllidar_node",
            name="sllidar_a2m12",
            output="screen",
            parameters=[{
                "serial_port": "/dev/ttyUSB0",
                "serial_baudrate": 256000,
                "frame_id": "laser",
                "inverted": False,
                "angle_compensate": True
            }]
        ),

        # ───── RealSense D435i IMU Only ─────
        Node(
            package="realsense2_camera",
            executable="realsense2_camera_node",
            namespace="camera",
            name="d435i",
            output="screen",
            parameters=[{
                "camera_name": "d435i",
                "device_type": "d435i",
                "enable_accel": True,
                "enable_gyro": True,
                "enable_depth": False,
                "enable_color": False,
                "enable_infra1": False,
                "enable_infra2": False,
                "unite_imu_method": 1
            }],
            arguments=["--ros-args", "--log-level", "error"],
            emulate_tty=True
        ),  
    
        #───── IMU Madgwick Filter (camera IMU → filtered) ─────
        Node(
            package="imu_filter_madgwick",
            executable="imu_filter_madgwick_node",
            name="imu_filter_madgwick",
            output="screen",
            parameters=[{
                "use_mag": False,
                "publish_tf": False,
                "fixed_frame": "imu_link    "
            }],
            remappings=[
                ("imu/data_raw", "/camera/d435i/imu")
            ]
        ),


        # ───── Cartographer 노드 ─────
        Node(
            package="cartographer_ros",
            executable="cartographer_node",
            name="cartographer_node",
            output="screen",
            parameters=[{"use_sim_time": use_sim_time}],
            arguments=[
                "-configuration_directory", lua_config,
                "-configuration_basename", lua_file
            ],
            remappings=[
                ("scan", "/scan")
            ]
        ),
        
        Node(
            package='cartographer_ros', 
            executable='cartographer_occupancy_grid_node',
            name='cartographer_occupancy_grid_node',
            output='screen',    
            parameters=[
                {'resolution': 0.05, 'publish_period_sec': 1.0, 'trajectory_id': 0}
            ]
        ),


        # ───── static transform: base_footprint → laser ─────
        Node(
            package='tf2_ros',
            executable='static_transform_publisher',
            name='laser_to_base',
            arguments=['0', '0', '0.2', '0', '0', '0', 'base_link', 'laser']
        ),

        # ───── RViz2 ─────
        Node(
            package='rviz2',
            executable='rviz2',
            name='rviz2',
            output='screen',
            parameters=[{'use_sim_time': use_sim_time}]
        ),
    ])
