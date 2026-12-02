A. Daily Connection

1. Get IP from tailscale
2. Input Tailscale IP to VNC
3. login trough VNC using Raspi Username and Password

B. TROUBLESHOOTING (VNC Crashed Login)

1. Repair Folder Access
(bash)
sudo chown -R ravvasta:ravvasta /home/ravvasta
sudo raspi-config nonint do_boot_behaviour B4

2. Check Error LOG
(bash) sudo tail -n 25 /var/log/lightdm/lightdm.log

3. Check Session
(bash) ls /usr/share/wayland-sessions /usr/share/xsessions

4. Reconfigure the labwc
(bash)
sudo sed -i 's/LXDE-pi-labwc/labwc/g' /etc/lightdm/lightdm.conf
grep -E "user-session|autologin-session" /etc/lightdm/lightdm.conf

5. Reboot
(bash) sudo reboot

6. Added Step (Anticipation) reinstall wayland
(bash) sudo apt update && sudo apt install --reinstall rpd-wayland-core rpd-common -y
