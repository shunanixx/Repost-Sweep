#!/usr/bin/env python3
import argparse
import fcntl
import re
import secrets
import select
import subprocess
import sys
import time
import xml.etree.ElementTree as ET
from contextlib import contextmanager
from pathlib import Path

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


reader = None


@contextmanager
def session():
    global reader
    dex = Path(__file__).with_name("reader.dex")
    if not dex.exists():
        yield
        return
    remote = "/data/local/tmp/sweep_" + secrets.token_hex(8) + ".dex"
    try:
        run("push", dex, remote)
        run("shell", "chmod", "400", remote)
        with subprocess.Popen(
            [
                adb,
                "-d",
                "shell",
                "-T",
                "CLASSPATH=" + remote,
                "app_process",
                "/",
                "Reader",
            ],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
        ) as proc:
            reader = proc
            try:
                yield
            finally:
                reader = None
                proc.stdin.close()
                try:
                    proc.wait(timeout=2)
                except subprocess.TimeoutExpired:
                    proc.kill()
    finally:
        run("shell", "rm", "-f", remote)


def screen(video=False):
    if reader:
        reader.stdin.write(b"video\n" if video else b"read\n")
        reader.stdin.flush()
        check(select.select([reader.stdout], [], [], 5)[0], "Reader timeout")
        raw = reader.stdout.readline()
        check(
            raw.startswith(b"<hierarchy>"),
            "Reader stopped. Check TikTok or use --standard.",
        )
        return ET.fromstring(raw)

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
    focus = run("shell", "dumpsys", "window", "displays")
    check(
        "mRotation=0 mDeferredRotationPauseCount" in focus,
        "Keep the device in portrait mode",
    )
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


def ready(find, timeout=8):
    end = time.monotonic() + timeout
    while True:
        root = screen(find is video_point)
        try:
            return find(root)
        except RuntimeError:
            if time.monotonic() >= end:
                raise
            time.sleep(0.06)


def delete_point(root):
    return action(root, "Delete repost")


def menu_state(root):
    labels = {label(n) for n in root.iter("node")}
    want = "Delete repost" if "Delete repost" in labels else "Repost"
    action(root, want)
    return "delete" if want == "Delete repost" else "skip"


def video_point(root):
    check(
        not any(label(n) in ("Send to", "Copy link") for n in root.iter("node")),
        "Share menu still open",
    )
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
    return x, y


def share():
    tap(*ready(video_point))

    def menu(root):
        menu_state(root)
        return root

    try:
        return ready(menu, timeout=2)
    except RuntimeError:
        # Only retry Share when a fresh full tree still shows the player.
        def retry_point(root):
            return video_point(root)

        tap(*ready(retry_point, timeout=2))
        return ready(menu)


def remove(root, press):
    press(*action(root, "Delete repost"))


def next_menu():
    for attempt in range(3):
        # Do not swipe while TikTok is still dismissing the share sheet.
        ready(video_point)
        command("swipe", 350, 1150, 350, 350, 220)
        time.sleep(0.32)
        root = share()
        if menu_state(root) == "delete":
            return root
        command("keyevent", 4)
        print("Repost already off. Moving on.", flush=True)
    raise RuntimeError("No active repost after three swipes")


def batch(limit, step, report):
    if not 1 <= limit <= 500:
        raise ValueError("Limit must be between 1 and 500")
    for i in range(limit):
        step()
        report(i + 1)


def start():
    def detect(root):
        labels = {label(n) for n in root.iter("node")}
        if {"Send to", "Copy link"} <= labels:
            return menu_state(root), None
        if any(t.startswith("Share video.") for t in labels):
            video_point(root)
            return "video", None
        return "grid", tile_point(root)

    state, point = ready(detect)
    if point:
        tap(*point)
    return state


def tile_point(root):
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
    return center(tiles[0])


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
    p.add_argument(
        "--standard", action="store_true", help="use built-in UI Automator only"
    )
    args = p.parse_args()
    with open(__file__, "rb") as lock:
        execute(args, lock)


def execute(args, lock):
    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    check(1 <= args.limit <= 500, "Limit must be between 1 and 500")
    preflight()
    if args.standard:
        process(args)
    else:
        with session():
            process(args)


def process(args):
    origin = start()
    if origin in ("skip", "delete"):
        # Refresh an existing sheet before any destructive tap.
        command("keyevent", 4)
        ready(video_point)
    first = None if origin == "skip" else share()
    if args.check:
        state = origin if first is None else menu_state(first)
        print(
            "Found Delete repost." if state == "delete" else "Repost already off.",
            "No deletion requested.",
        )
        if first is not None:
            command("keyevent", 4)
        if origin == "grid":
            time.sleep(0.5)
            command("keyevent", 4)
        return
    if first is None or menu_state(first) == "skip":
        if first is not None:
            command("keyevent", 4)
        first = next_menu()
    last = None

    def step():
        nonlocal last
        menu = first if last is None else next_menu()
        now = time.monotonic()
        remove(menu, tap)
        if last is not None:
            print(f"Interval {now - last:.1f} s", end="  ")
        last = now
        time.sleep(0.18)

    batch(args.limit, step, lambda i: print(f"Taps {i}/{args.limit}", flush=True))
    if origin == "grid":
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
