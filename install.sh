#!/bin/bash
set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
INSTALL_PATH="$HOME/.local/bin/mouse-workspace-swipe.py"
SERVICE_PATH="$HOME/.config/systemd/user/mouse-workspace-swipe.service"

echo "=== Easy Swipe Installer ==="
echo ""

# Install python3-evdev
echo "[1/4] Installing python3-evdev..."
sudo apt-get install -y python3-evdev

# Add user to input group
echo "[2/4] Adding $USER to input group..."
sudo usermod -aG input "$USER"

# Install script
echo "[3/4] Installing swipe script..."
mkdir -p "$HOME/.local/bin"
cp "$SCRIPT_DIR/mouse-workspace-swipe.py" "$INSTALL_PATH"
chmod +x "$INSTALL_PATH"

# Install systemd service
echo "[4/4] Setting up systemd service..."
mkdir -p "$HOME/.config/systemd/user"
cat > "$SERVICE_PATH" <<EOF
[Unit]
Description=Mouse back button workspace swipe
After=graphical-session.target

[Service]
Type=simple
ExecStart=/usr/bin/sg input -c "/usr/bin/python3 $HOME/.local/bin/mouse-workspace-swipe.py"
Restart=on-failure
RestartSec=3

[Install]
WantedBy=graphical-session.target
EOF

systemctl --user daemon-reload
systemctl --user enable mouse-workspace-swipe.service

echo ""
echo "=== Installation complete! ==="
echo ""
echo "IMPORTANT: Log out and back in for the input group to take effect."
echo "The service will start automatically on your next login."
echo ""
echo "To start immediately (after re-login):"
echo "  systemctl --user start mouse-workspace-swipe.service"
