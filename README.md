# Easy Swipe

Switch GNOME workspaces by holding your mouse back button and swiping left or right — like the 3-finger swipe on Mac.

## How It Works

- **Hold back button + swipe mouse right** → next workspace
- **Hold back button + swipe mouse left** → previous workspace
- **Click back button** (no swipe) → normal back button behavior

The script grabs your mouse input, detects the swipe gesture, and triggers workspace switching via GNOME's D-Bus interface. All other mouse events are forwarded transparently through a virtual input device.

## Requirements

- Ubuntu (or any distro with GNOME on Wayland)
- Python 3
- A mouse with a back/side button

## Install

```bash
chmod +x install.sh
./install.sh
```

Then **log out and back in** for the `input` group permission to take effect.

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

After editing, restart the service:

```bash
systemctl --user restart mouse-workspace-swipe.service
```

## License

MIT
