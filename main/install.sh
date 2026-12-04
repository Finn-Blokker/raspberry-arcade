#!/bin/bash
# Installs everything Pi Tetris needs on Raspberry Pi OS (64-bit).
# Safe to run again (for example after an update that added DOOM).
set -e
sudo apt update
sudo apt install -y python3-pygame python3-gpiozero python3-lgpio

# DOOM (a base game, see doom/doom_launcher.py): the Chocolate Doom engine,
# the free Freedoom game files, and python3-evdev so the arcade can type the
# stick and buttons into Doom as keys. If this part fails the other games
# still work; DOOM then says what is missing.
if sudo apt install -y chocolate-doom freedoom python3-evdev; then
    # Let the arcade use the virtual keyboard (/dev/uinput) without sudo.
    echo 'KERNEL=="uinput", GROUP="input", MODE="0660", OPTIONS+="static_node=uinput"' \
        | sudo tee /etc/udev/rules.d/60-picade-uinput.rules >/dev/null
    echo uinput | sudo tee /etc/modules-load.d/picade-uinput.conf >/dev/null
    sudo modprobe uinput || true
    sudo udevadm control --reload-rules || true
    if [ -e /dev/uinput ]; then
        sudo chgrp input /dev/uinput && sudo chmod 0660 /dev/uinput
    fi
    if ! id -nG "$USER" | grep -qw input; then
        sudo usermod -aG input "$USER"
        echo "Added $USER to the 'input' group: restart the Pi once for DOOM's controls."
    fi
else
    echo "DOOM could not be installed (no internet?) - the other games work fine."
fi

chmod +x run.sh
echo
echo "Done! Start the game with:  ./run.sh"
