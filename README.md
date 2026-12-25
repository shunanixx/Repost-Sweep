![Repost Sweep — remove TikTok reposts from your terminal](assets/banner.svg)

<p align="center">
  <strong>Linux · Python 3 · Android Debug Bridge</strong><br>
  <a href="#quick-start">Quick start</a> · <a href="#how-it-works">How it works</a> · <a href="#compatibility">Compatibility</a> · <a href="#troubleshooting">Troubleshooting</a>
</p>

Repost Sweep uses a USB connection to undo reposts in the TikTok app on your Android phone. It works with the account already signed in on the device. You can inspect the first menu, try a single removal, or run a batch of up to 500 taps.

> [!IMPORTANT]
> **Running without `--check` starts real removals.** Select your own account first. The script counts taps and skips post-removal verification. Refresh your profile to see what actually changed.

## Quick start

### 1. Prepare the computer

Download and extract this repository, then open a terminal in the folder containing `reposts.py`. On Debian or Ubuntu, install Python and ADB if needed.

```bash
sudo apt install python3 adb
```

The script uses only the Python standard library. If you already have Android Platform Tools, make sure `adb` is on your PATH.

### 2. Connect one phone

Enable **Developer options → USB debugging** on the phone. Connect a USB data cable, unlock the device and approve the debugging prompt on a trusted computer.

```bash
adb devices
```

Look for one row ending in `device`. Open TikTok in English, go to **Profile → Reposted videos** (two arrows) and leave the grid visible in portrait orientation. The script starts at the first fully visible row. Scroll to the top if you want to start with the newest reposts.

### 3. Check the menu

```bash
python3 reposts.py --check
```

This inspects the current video or opens one from the grid. It reports whether the repost is active. It sends no removal tap. Expect the message `Found Delete repost. No deletion requested.`

### 4. Choose a batch

Start from the repost grid, an open video or its Share menu. When starting inside a video, make sure you opened it from your own reposts. The player does not identify the source feed. Pick **one** command.

| Command | Action |
| --- | --- |
| `python3 reposts.py --limit 1` | Try one removal |
| `python3 reposts.py --limit 25` | Send up to 25 removal taps |
| `python3 reposts.py` | Run the default batch of up to 500 taps |

Keep the phone unlocked and leave TikTok in the foreground. Press **Ctrl+C** to stop. A tap already sent can still take effect. After a run, refresh the grid before choosing another batch.

## How it works

![Open a video, locate Share, match Delete repost, then swipe to the next video](assets/flow.svg)

1. **Read the grid.** Android UI Automator returns the interface as XML. The script checks the selected profile and repost tabs, then opens a visible tile.
2. **Find the action.** It reads the Share button's bounds, opens the menu and looks for both **Send to** and **Copy link**. It requires a single matching button labeled **Delete repost**. If the menu shows **Repost**, the script closes it and advances without tapping that button. After three consecutive swipes without an active repost, the run stops.
3. **Tap and move on.** ADB sends a tap, then swipes up for the next video. The script checks foreground focus before each input. It waits for the player before swiping. If Share fails to open, it retries once after locating the player again. It does not reopen the menu to verify success.

The next attempt starts as soon as the controls are ready. A four-tap Moto G05 trial measured 1.8–2.3 seconds between taps. Longer batches, network latency and different devices may change the pace. The script stops if controls stay unavailable.

### Fast reader

The script copies the included `reader.dex` to a temporary file in `/data/local/tmp`, runs it with Android’s `app_process` over ADB and removes it on normal exit. This helper reads accessibility labels and bounds through Android UI Automation. It opens no network port. If the helper is missing or you specify `--standard`, the script uses slower built-in UI Automator dumps. Use the full repository for fast mode.

To rebuild from `Reader.java` with JDK 21 and Android SDK Build Tools on PATH, run

```bash
javac --release 8 Reader.java
d8 --min-api 26 Reader.class
mv classes.dex reader.dex
```

### Privacy

The script reads UI labels and positions in memory. It takes no screenshots, writes no activity logs and makes no direct web requests. TikTok itself still connects to its service. USB debugging gives the computer broad device access. Turn it off when finished if you no longer need it.

## Compatibility

| Component | Target |
| --- | --- |
| Computer | Linux with Python 3.10+ and ADB on PATH |
| Phone layout | Motorola Moto G05, 720 × 1604, portrait |
| App | English TikTok, package `com.zhiliaoapp.musically` |

This is a layout-specific tool. Even at the same resolution, a TikTok update, different display scaling or a different language may change the controls. The original layout was exercised on a Moto G05. The fast reader was tested in short runs on this phone. See [verification notes](docs/verification.md).

## Troubleshooting

| Symptom | What to do |
| --- | --- |
| `unauthorized` | Unlock the phone and approve the USB debugging prompt. |
| No device listed | Check the data cable and USB permissions, then run `adb devices` again. |
| No complete video row | Open the repost grid and scroll until a full row is visible. |
| Share or Delete repost missing | Check the language and current video. If TikTok displays a restriction, stop and follow the in-app instructions. |
| Count differs after refresh | The counter records attempts. Check the remaining grid manually. |

## Development

Run the offline tests from the repository root. They simulate UI states and never require a connected phone.

```bash
python3 -m unittest -v
```

For compatibility reports, include your device model, display size, app language and the error message. Omit serial numbers and raw UI dumps.

Independent project. No affiliation with TikTok.
