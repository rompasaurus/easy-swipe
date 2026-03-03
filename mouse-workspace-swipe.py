#!/usr/bin/env python3
"""
Hold mouse back button + move left/right to switch GNOME workspaces.
Similar to 3-finger swipe on Mac.
"""

import evdev
from evdev import InputDevice, ecodes, UInput
import subprocess
import sys
import time

# --- Configuration ---
SWIPE_THRESHOLD = 300       # pixels of mouse movement to trigger switch
MOUSE_BACK_BUTTON = ecodes.BTN_SIDE  # back button (button 8 / code 275)
COOLDOWN = 0.4              # seconds between workspace switches


def find_mouse():
    """Find the primary mouse device (one with BTN_LEFT and relative axes)."""
    devices = [evdev.InputDevice(path) for path in evdev.list_devices()]
    for device in devices:
        caps = device.capabilities()
        has_rel = ecodes.EV_REL in caps
        has_keys = ecodes.EV_KEY in caps
        if has_rel and has_keys:
            key_caps = caps.get(ecodes.EV_KEY, [])
            if ecodes.BTN_LEFT in key_caps and MOUSE_BACK_BUTTON in key_caps:
                return device
    return None


def switch_workspace(direction):
    """Switch workspace using GNOME D-Bus interface."""
    if direction == "right":
        meta_dir = "Meta.MotionDirection.RIGHT"
    else:
        meta_dir = "Meta.MotionDirection.LEFT"

    js = (
        f"let ws = global.workspace_manager.get_active_workspace();"
        f"let neighbor = ws.get_neighbor({meta_dir});"
        f"if (neighbor !== ws) neighbor.activate(global.get_current_time());"
    )
    subprocess.run(
        ["gdbus", "call", "--session",
         "--dest", "org.gnome.Shell",
         "--object-path", "/org/gnome/Shell",
         "--method", "org.gnome.Shell.Eval", js],
        capture_output=True
    )


def main():
    mouse = find_mouse()
    if not mouse:
        print("ERROR: No mouse with a back button found!", file=sys.stderr)
        print("Available devices:", file=sys.stderr)
        for path in evdev.list_devices():
            dev = evdev.InputDevice(path)
            print(f"  {dev.path}: {dev.name}", file=sys.stderr)
        sys.exit(1)

    print(f"Listening on: {mouse.name} ({mouse.path})")

    # Grab the device so back button doesn't leak to apps,
    # and create a virtual device to forward all other events.
    caps = mouse.capabilities()
    # Remove EV_SYN as UInput adds it automatically
    caps.pop(ecodes.EV_SYN, None)
    ui = UInput(caps, name=f"{mouse.name} (workspace-swipe proxy)")
    mouse.grab()

    back_held = False
    x_accum = 0
    triggered = False
    last_switch = 0
    back_press_time = 0

    try:
        for event in mouse.read_loop():
            if event.type == ecodes.EV_KEY and event.code == MOUSE_BACK_BUTTON:
                if event.value == 1:  # pressed
                    back_held = True
                    x_accum = 0
                    triggered = False
                    back_press_time = time.time()
                elif event.value == 0:  # released
                    back_held = False
                    # If no swipe happened, forward the back button click
                    if not triggered:
                        ui.write(ecodes.EV_KEY, MOUSE_BACK_BUTTON, 1)
                        ui.write(ecodes.EV_SYN, ecodes.SYN_REPORT, 0)
                        ui.write(ecodes.EV_KEY, MOUSE_BACK_BUTTON, 0)
                        ui.write(ecodes.EV_SYN, ecodes.SYN_REPORT, 0)
                    x_accum = 0
                    triggered = False
                continue

            if event.type == ecodes.EV_REL and event.code == ecodes.REL_X and back_held:
                x_accum += event.value
                now = time.time()

                if not triggered and (now - last_switch) > COOLDOWN:
                    if x_accum > SWIPE_THRESHOLD:
                        switch_workspace("right")
                        triggered = True
                        last_switch = now
                        x_accum = 0
                    elif x_accum < -SWIPE_THRESHOLD:
                        switch_workspace("left")
                        triggered = True
                        last_switch = now
                        x_accum = 0

                # Don't forward mouse movement while back is held and swiping
                if abs(x_accum) > 30:
                    continue

            # Forward all other events to the virtual device
            ui.write(event.type, event.code, event.value)

    except KeyboardInterrupt:
        pass
    finally:
        mouse.ungrab()
        ui.close()
        print("Stopped.")


if __name__ == "__main__":
    main()
