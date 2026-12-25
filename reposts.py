#!/usr/bin/env python3
import argparse
import fcntl
import re
import subprocess
import sys
import time
import xml.etree.ElementTree as ET

PKG = "com.zhiliaoapp.musically"
adb = "adb"


def preflight():
    try:
        size = run("shell", "wm", "size")
    except FileNotFoundError:
        raise RuntimeError(
            "Install Android Platform Tools and add adb to PATH."
        ) from None
    sizes = re.findall(r"size: (\d+x\d+)", size)
    check(sizes and sizes[-1] == "720x1604", "This layout requires a 720x1604 display.")


def run(*args):
    return subprocess.check_output([adb, "-d", *map(str, args)], timeout=18).decode()


def check(ok, why):
    if not ok:
        raise RuntimeError(why)


def screen():
    time.sleep(0.25)
    xml = run("exec-out", "uiautomator", "dump", "/dev/tty")
    check("</hierarchy>" in xml, "Android did not return a UI tree")
    root = ET.fromstring(xml.split("</hierarchy>")[0] + "</hierarchy>")
    check(
        root.get("rotation") == "0"
        and all(n.get("package") == PKG for n in root.iter("node")),
        "Open TikTok in portrait mode",
    )
    return root


def command(*args):
    focus = run("shell", "dumpsys", "window")
    check(
        any(
            "mCurrentFocus=" in line and " " + PKG + "/" in line
            for line in focus.splitlines()
        ),
        "TikTok lost focus",
    )
    run("shell", "input", *args)


def tap(x, y):
    command("tap", x, y)


def bounds(n):
    x, y, u, v = map(int, re.findall(r"-?\d+", n.get("bounds")))
    check(0 <= x < u <= 720 and 0 <= y < v <= 1604, "Unexpected screen dimensions")
    return x, y, u, v


def center(n):
    x, y, u, v = bounds(n)
    return (x + u) // 2, (y + v) // 2


def label(n):
    return n.get("content-desc") or n.get("text", "")


def clickable(n):
    return n.get("package") == PKG and n.get("clickable") == n.get("enabled") == "true"


def one(nodes, why):
    check(len(nodes) == 1, why)
    return nodes[0]


def action(root, want):
    nodes = list(root.iter("node"))
    check({"Send to", "Copy link"} <= set(map(label, nodes)), "Unrecognized Share menu")
    button = one(
        [
            n
            for n in nodes
            if clickable(n)
            and n.get("class") == "android.widget.Button"
            and label(n) in ("Delete repost", "Repost")
        ],
        "Expected one repost button",
    )
    check(
        label(button) == want and center(button)[1] > 800, "Expected the button " + want
    )
    return center(button)


def share():
    root = screen()
    button = one(
        [
            n
            for n in root.iter("node")
            if clickable(n) and label(n).startswith("Share video.")
        ],
        "Share video not found",
    )
    x, y = center(button)
    check(x > 580, "Unexpected Share position")
    tap(x, y)
    return screen()


def delay(last, now):
    return max(0, last + 5 - now)


def remove(root, press):
    press(*action(root, "Delete repost"))


def next_menu():
    command("swipe", 350, 1150, 350, 350, 240)
    return share()


def batch(limit, step, report):
    if not 1 <= limit <= 500:
        raise ValueError("Limit must be between 1 and 500")
    for i in range(limit):
        step()
        report(i + 1)


def start():
    root = screen()
    selected = {label(n) for n in root.iter("node") if n.get("selected") == "true"}
    check({"Profile", "Reposted videos"} <= selected, "Open Profile → Reposted videos")
    tiles = [
        n
        for n in root.iter("node")
        if clickable(n)
        and n.get("resource-id", "").endswith("/gq0")
        and bounds(n)[0] == 1
        and bounds(n)[3] - bounds(n)[1] >= 290
        and bounds(n)[2] == 239
    ]
    check(tiles, "No complete video row found")
    tap(*center(tiles[0]))


def main():
    p = argparse.ArgumentParser(
        description="Remove TikTok reposts over USB. Without --check this sends real taps."
    )
    p.add_argument(
        "--limit", type=int, default=500, help="maximum taps, 1–500 (default 500)"
    )
    p.add_argument(
        "--check", action="store_true", help="inspect the first menu without deleting"
    )
    args = p.parse_args()
    with open(__file__, "rb") as lock:
        execute(args, lock)


def execute(args, lock):
    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    check(1 <= args.limit <= 500, "Limit must be between 1 and 500")
    preflight()
    start()
    if args.check:
        action(share(), "Delete repost")
        print("Found Delete repost. No deletion requested.")
        command("keyevent", 4)
        time.sleep(0.5)
        command("keyevent", 4)
        return
    last = None

    def step():
        nonlocal last
        menu = share() if last is None else next_menu()
        if last is not None:
            time.sleep(delay(last, time.monotonic()))
        now = time.monotonic()
        remove(menu, tap)
        if last is not None:
            print(f"Interval {now - last:.1f} s", end="  ")
        last = now

    batch(args.limit, step, lambda i: print(f"Taps {i}/{args.limit}", flush=True))
    time.sleep(0.7)
    command("keyevent", 4)


if __name__ == "__main__":
    try:
        main()
    except (
        RuntimeError,
        OSError,
        subprocess.SubprocessError,
        ET.ParseError,
        ValueError,
        KeyboardInterrupt,
    ) as exc:
        sys.exit(f"Stopped. {exc} Check the last video manually.")
