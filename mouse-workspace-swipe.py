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
RESCAN_INTERVAL = 2.0       # seconds between device re-scans


def create_uinput():
    """Create UInput with hardcoded capabilities (independent of connected mice)."""
    caps = {
        ecodes.EV_KEY: [
            ecodes.BTN_LEFT, ecodes.BTN_RIGHT, ecodes.BTN_MIDDLE,
            ecodes.BTN_SIDE, ecodes.BTN_EXTRA,
            ecodes.KEY_LEFTCTRL, ecodes.KEY_LEFTALT,
            ecodes.KEY_LEFT, ecodes.KEY_RIGHT,
            ecodes.KEY_LEFTMETA, ecodes.KEY_A,
        ],
        ecodes.EV_REL: [
            ecodes.REL_X, ecodes.REL_Y,
            ecodes.REL_WHEEL, ecodes.REL_HWHEEL,
            ecodes.REL_WHEEL_HI_RES, ecodes.REL_HWHEEL_HI_RES,
        ],
    }
    return UInput(caps, name="mouse (workspace-swipe proxy)")


def remove_device(fd, fd_to_dev):
    """Safely ungrab/close a disconnected device and remove from tracking."""
    dev = fd_to_dev.pop(fd, None)
    if dev is None:
        return
    print(f"Removed device: {dev.name} ({dev.path})", file=sys.stderr)
    try:
        dev.ungrab()
    except OSError:
        pass
    try:
        dev.close()
    except OSError:
        pass


def scan_and_add_devices(fd_to_dev):
    """Re-scan /dev/input/event*, skip already-tracked paths, grab new mice."""
    tracked_paths = {dev.path for dev in fd_to_dev.values()}
    for path in evdev.list_devices():
        if path in tracked_paths:
            continue
        try:
            dev = evdev.InputDevice(path)
        except OSError:
            continue
        if "workspace-swipe proxy" in dev.name:
            dev.close()
            continue
        caps = dev.capabilities()
        if ecodes.EV_REL in caps and ecodes.EV_KEY in caps:
            key_caps = caps.get(ecodes.EV_KEY, [])
            if ecodes.BTN_LEFT in key_caps and MOUSE_BACK_BUTTON in key_caps:
                try:
                    dev.grab()
                except OSError:
                    dev.close()
                    continue
                fd_to_dev[dev.fd] = dev
                print(f"Added device: {dev.name} ({dev.path})", file=sys.stderr)
                continue
        dev.close()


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
    ui = create_uinput()
    fd_to_dev = {}

    # Initial scan — wait if no mice found
    scan_and_add_devices(fd_to_dev)
    if not fd_to_dev:
        print("No mouse with a back button found, waiting for one...", file=sys.stderr)

    back_held = False
    x_accum = 0
    y_accum = 0
    triggered = False
    last_switch = 0

    try:
        while True:
            if not fd_to_dev:
                time.sleep(RESCAN_INTERVAL)
                scan_and_add_devices(fd_to_dev)
                continue

            try:
                r, _, _ = select.select(fd_to_dev.keys(), [], [], RESCAN_INTERVAL)
            except OSError:
                # One or more fds went bad — probe and remove stale ones
                bad_fds = []
                for fd in list(fd_to_dev):
                    try:
                        select.select([fd], [], [], 0)
                    except OSError:
                        bad_fds.append(fd)
                for fd in bad_fds:
                    remove_device(fd, fd_to_dev)
                back_held = False
                x_accum = 0
                y_accum = 0
                triggered = False
                continue

            if not r:
                # Timeout — rescan for new devices
                scan_and_add_devices(fd_to_dev)
                continue

            for fd in r:
                dev = fd_to_dev.get(fd)
                if dev is None:
                    continue
                try:
                    events = list(dev.read())
                except OSError:
                    remove_device(fd, fd_to_dev)
                    back_held = False
                    x_accum = 0
                    y_accum = 0
                    triggered = False
                    continue

                for event in events:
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
        for fd in list(fd_to_dev):
            try:
                fd_to_dev[fd].ungrab()
            except OSError:
                pass
        ui.close()
        print("Stopped.", file=sys.stderr)


if __name__ == "__main__":
    main()
