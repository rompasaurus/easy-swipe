#!/bin/bash
set -e

echo "=== Easy Swipe Uninstaller ==="
echo ""

echo "Stopping and disabling service..."
systemctl --user stop mouse-workspace-swipe.service 2>/dev/null || true
systemctl --user disable mouse-workspace-swipe.service 2>/dev/null || true

echo "Removing files..."
rm -f "$HOME/.local/bin/mouse-workspace-swipe.py"
rm -f "$HOME/.config/systemd/user/mouse-workspace-swipe.service"
systemctl --user daemon-reload

echo ""
echo "=== Uninstalled successfully ==="
