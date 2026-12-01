1. Install Miniforge for RaspberyPi
(bash) 
wget "https://github.com/conda-forge/miniforge/releases/latest/download/Miniforge3-Linux-aarch64.sh"
bash Miniforge3-Linux-aarch64.sh

2. Create environment for ROS2_jazzy
(bash) mamba create -n ros2_env ros-jazzy-desktop -c robostack-jazzy -c conda-forge --no-channel-priority --override-channels -y

3. Activate ROS
(bash) 
mamba activate ros2_env
ros2 --help

4. Deactivate ROS2
(bash) mamba deactivate

5. Remove (base) headline in linux command line
(bash) conda config --set auto_activate_base false
