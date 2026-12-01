1. Grant access to USB (afterward connect the LIDAR)
(bash)
sudo usermod -aG dialout $USER
sudo reboot

2. Verify the connected USB for LIDAR
(bash)
ls /dev/ttyUSB*
ls -l /dev/ttyUSB0

3. Install driver and compiler for LIDAR
(bash)
mamba activate ros2_env
mkdir -p ~/ros2_ws/src
cd ~/ros2_ws/src
git clone https://github.com/Slamtec/sllidar_ros2.git
cd ~/ros2_ws
colcon build --symlink-install

4. (Optional) Automate environment activation and module installation
(bash)
echo "alias ros_lidar='mamba activate ros2_env && source ~/ros2_ws/install/setup.bash'" >> ~/.bashrc
source ~/.bashrc
```
