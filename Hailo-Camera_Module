A. Camera Detection
1. Connected camera detection
(bash) rpicam-hello --list-cameras
2. Live preview test
(bash) rpicam-hello --autofocus-mode=continuous -t 10000
3. Photo capture test
(bash) rpicam-jpeg -o test.jpg --autofocus-mode=continuous

B. Hailo Detection
1. Activate PCle through configuration (advanced-PCle-activate)
(bash) sudo raspi-config
2. Install Hailo package
(bash)
sudo apt update && sudo apt full-upgrade -y
sudo apt install hailo-all -y
sudo reboot
3. Check Hailo connection
(bash) hailortcli fw-control identify
4. Hailo Camera Vision Model
(bash)
ls /usr/share/rpi-camera-assets/hailo*.json
rpicam-hello -t 0 --post-process-file /usr/share/rpi-camera-assets/hailo_yolov8_inference.json
