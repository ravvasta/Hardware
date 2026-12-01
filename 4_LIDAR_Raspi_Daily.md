A. DAILY PROCEDURE

1. Connect LIDAR and check the connection
(bash)
mamba activate ros2_env
source ~/ros2_ws/install/setup.bash
// could be done through optional automation bash

2. Launch LIDAR
(bash)
ros2 launch sllidar_ros2 view_sllidar_a1_launch.py //with RViz2 GUI
ros2 launch sllidar_ros2 sllidar_a1_launch.py //without GUI

3. Check Frequency
(bash)
mamba activate ros2_env
ros2 topic hz /scan

4. Close LIDAR Operation through ctrl+C in terminal, and terminate:
(bash) mamba deactivate

B. TROUBLESHOOTING (RViz2 not detect the LIDAR Reading): Possible issue with tailscale

1. Check the "scan" topic
(bash)
mamba activate ros2_env
ros2 topic list
ros2 topic info /scan -v

2. Reconfigure to local discovery
(bash)
export ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST
export FASTDDS_BUILTIN_TRANSPORTS=UDPv4
ros2 daemon stop
source ~/ros2_ws/install/setup.bash
ros2 launch sllidar_ros2 sllidar_a1_launch.py

3. (Open new terminal) Add "scan" topic to reconfigured daemon
(bash)
mamba activate ros2_env
export ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST
export FASTDDS_BUILTIN_TRANSPORTS=UDPv4
ros2 topic list --no-daemon
ros2 topic hz /scan

4. Terminate all remaining scan procedure  through other terminal, and run Rviz2
(bash) ros2 launch sllidar_ros2 view_sllidar_a1_launch.py
