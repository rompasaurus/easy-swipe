# Easy Swipe

Mac-like mouse gestures for GNOME on Wayland. Hold your mouse back button and swipe to switch workspaces, open the Activities overview, or show the app grid.

## How It Works

- **Hold back button + swipe right** → next workspace
- **Hold back button + swipe left** → previous workspace
- **Hold back button + swipe up** → toggle Activities overview (expose all windows)
- **Hold back button + swipe down** → show app grid (all applications)
- **Click back button** (no swipe) → normal back button behavior

The script grabs all matching mouse devices, detects swipe gestures, and simulates keyboard shortcuts (Ctrl+Alt+Arrow for workspaces, Super for overview, Super+A for app grid) via a virtual input device. All other mouse events are forwarded transparently.

The daemon handles device hotplug — if a mouse is disconnected (e.g. via KVM switch), it automatically detects the removal and re-grabs the device when it reappears. No restart required.

## Requirements

- Ubuntu (or any distro with GNOME on Wayland)
- Python 3
- A mouse with a back/side button

## Install

```bash
chmod +x install.sh
./install.sh
```

Then **reboot** for the `input` group permission to take effect (a simple log out/in may not be sufficient as the systemd user instance can persist).

## Uninstall

```bash
chmod +x uninstall.sh
./uninstall.sh
```

## Manual Service Control

```bash
# Check status
systemctl --user status mouse-workspace-swipe.service

# Stop
systemctl --user stop mouse-workspace-swipe.service

# Start
systemctl --user start mouse-workspace-swipe.service

# View logs
journalctl --user -u mouse-workspace-swipe.service -f
```

## Configuration

Edit `mouse-workspace-swipe.py` (installed at `~/.local/bin/mouse-workspace-swipe.py`) to tweak:

| Variable | Default | Description |
|---|---|---|
| `SWIPE_THRESHOLD` | `300` | Pixels of mouse movement needed to trigger a switch. Lower = more sensitive. |
| `COOLDOWN` | `0.4` | Seconds between workspace switches to prevent rapid firing. |
| `MOUSE_BACK_BUTTON` | `BTN_SIDE` | The mouse button to hold. Change to `BTN_EXTRA` for the forward button. |
| `RESCAN_INTERVAL` | `2.0` | Seconds between scans for new/reconnected mice. |

After editing, restart the service:

```bash
systemctl --user restart mouse-workspace-swipe.service
```

## License

MIT
