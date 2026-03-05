#!/usr/bin/env python3
"""
Hold mouse back button + move left/right to switch GNOME workspaces,
move up to toggle Activities overview, or move down to show the app grid.
Similar to 3-finger swipe on Mac.
"""

import evdev
from evdev import InputDevice, ecodes, UInput
import select
import sys
import time

# --- Configuration ---
SWIPE_THRESHOLD = 300       # pixels of mouse movement to trigger switch
MOUSE_BACK_BUTTON = ecodes.BTN_SIDE  # back button (button 8 / code 275)
COOLDOWN = 0.4              # seconds between workspace switches


def find_mice():
    """Find all mouse devices with a back button."""
    mice = []
    for path in evdev.list_devices():
        dev = evdev.InputDevice(path)
        if "workspace-swipe proxy" in dev.name:
            continue
        caps = dev.capabilities()
        if ecodes.EV_REL in caps and ecodes.EV_KEY in caps:
            key_caps = caps.get(ecodes.EV_KEY, [])
            if ecodes.BTN_LEFT in key_caps and MOUSE_BACK_BUTTON in key_caps:
                mice.append(dev)
    return mice


def switch_workspace(direction, ui):
    """Switch workspace by simulating Ctrl+Alt+Arrow via UInput."""
    arrow = ecodes.KEY_RIGHT if direction == "right" else ecodes.KEY_LEFT
    ui.write(ecodes.EV_KEY, ecodes.KEY_LEFTCTRL, 1)
    ui.write(ecodes.EV_KEY, ecodes.KEY_LEFTALT, 1)
    ui.write(ecodes.EV_SYN, ecodes.SYN_REPORT, 0)
    ui.write(ecodes.EV_KEY, arrow, 1)
    ui.write(ecodes.EV_SYN, ecodes.SYN_REPORT, 0)
    ui.write(ecodes.EV_KEY, arrow, 0)
    ui.write(ecodes.EV_SYN, ecodes.SYN_REPORT, 0)
    ui.write(ecodes.EV_KEY, ecodes.KEY_LEFTALT, 0)
    ui.write(ecodes.EV_KEY, ecodes.KEY_LEFTCTRL, 0)
    ui.write(ecodes.EV_SYN, ecodes.SYN_REPORT, 0)


def toggle_overview(ui):
    """Toggle GNOME Activities overview by simulating Super key tap."""
    ui.write(ecodes.EV_KEY, ecodes.KEY_LEFTMETA, 1)
    ui.write(ecodes.EV_SYN, ecodes.SYN_REPORT, 0)
    ui.write(ecodes.EV_KEY, ecodes.KEY_LEFTMETA, 0)
    ui.write(ecodes.EV_SYN, ecodes.SYN_REPORT, 0)


def show_apps(ui):
    """Show GNOME app grid by simulating Super+A."""
    ui.write(ecodes.EV_KEY, ecodes.KEY_LEFTMETA, 1)
    ui.write(ecodes.EV_SYN, ecodes.SYN_REPORT, 0)
    ui.write(ecodes.EV_KEY, ecodes.KEY_A, 1)
    ui.write(ecodes.EV_SYN, ecodes.SYN_REPORT, 0)
    ui.write(ecodes.EV_KEY, ecodes.KEY_A, 0)
    ui.write(ecodes.EV_SYN, ecodes.SYN_REPORT, 0)
    ui.write(ecodes.EV_KEY, ecodes.KEY_LEFTMETA, 0)
    ui.write(ecodes.EV_SYN, ecodes.SYN_REPORT, 0)


def main():
    mice = find_mice()
    if not mice:
        print("ERROR: No mouse with a back button found!", file=sys.stderr)
        print("Available devices:", file=sys.stderr)
        for path in evdev.list_devices():
            dev = evdev.InputDevice(path)
            print(f"  {dev.path}: {dev.name}", file=sys.stderr)
        sys.exit(1)

    for m in mice:
        print(f"Listening on: {m.name} ({m.path})", file=sys.stderr)

    # Build combined capabilities from all mice + keyboard keys for shortcuts
    all_key_caps = set()
    base_caps = mice[0].capabilities()
    base_caps.pop(ecodes.EV_SYN, None)
    for m in mice:
        mcaps = m.capabilities()
        all_key_caps.update(mcaps.get(ecodes.EV_KEY, []))
    all_key_caps.update([ecodes.KEY_LEFTCTRL, ecodes.KEY_LEFTALT,
                         ecodes.KEY_LEFT, ecodes.KEY_RIGHT,
                         ecodes.KEY_LEFTMETA, ecodes.KEY_A])
    base_caps[ecodes.EV_KEY] = list(all_key_caps)

    ui = UInput(base_caps, name="mouse (workspace-swipe proxy)")

    # Grab all mice
    for m in mice:
        m.grab()

    # Map fd -> device for select loop
    fd_to_dev = {m.fd: m for m in mice}

    back_held = False
    x_accum = 0
    y_accum = 0
    triggered = False
    last_switch = 0

    try:
        while True:
            r, _, _ = select.select(fd_to_dev.keys(), [], [])
            for fd in r:
                dev = fd_to_dev[fd]
                for event in dev.read():
                    if event.type == ecodes.EV_KEY and event.code == MOUSE_BACK_BUTTON:
                        if event.value == 1:  # pressed
                            back_held = True
                            x_accum = 0
                            y_accum = 0
                            triggered = False
                        elif event.value == 0:  # released
                            back_held = False
                            if not triggered:
                                ui.write(ecodes.EV_KEY, MOUSE_BACK_BUTTON, 1)
                                ui.write(ecodes.EV_SYN, ecodes.SYN_REPORT, 0)
                                ui.write(ecodes.EV_KEY, MOUSE_BACK_BUTTON, 0)
                                ui.write(ecodes.EV_SYN, ecodes.SYN_REPORT, 0)
                            x_accum = 0
                            y_accum = 0
                            triggered = False
                        continue

                    if back_held and event.type == ecodes.EV_REL:
                        if event.code == ecodes.REL_X:
                            x_accum += event.value
                        elif event.code == ecodes.REL_Y:
                            y_accum += event.value

                        now = time.time()
                        if not triggered and (now - last_switch) > COOLDOWN:
                            if x_accum > SWIPE_THRESHOLD:
                                switch_workspace("right", ui)
                                triggered = True
                                last_switch = now
                                x_accum = 0
                                y_accum = 0
                            elif x_accum < -SWIPE_THRESHOLD:
                                switch_workspace("left", ui)
                                triggered = True
                                last_switch = now
                                x_accum = 0
                                y_accum = 0
                            elif y_accum < -SWIPE_THRESHOLD:  # up (negative Y)
                                toggle_overview(ui)
                                triggered = True
                                last_switch = now
                                x_accum = 0
                                y_accum = 0
                            elif y_accum > SWIPE_THRESHOLD:  # down (positive Y)
                                show_apps(ui)
                                triggered = True
                                last_switch = now
                                x_accum = 0
                                y_accum = 0

                        # Don't forward mouse movement while swiping
                        if abs(x_accum) > 30 or abs(y_accum) > 30:
                            continue

                    # Forward all other events
                    ui.write(event.type, event.code, event.value)

    except KeyboardInterrupt:
        pass
    finally:
        for m in mice:
            m.ungrab()
        ui.close()
        print("Stopped.", file=sys.stderr)


if __name__ == "__main__":
    main()
