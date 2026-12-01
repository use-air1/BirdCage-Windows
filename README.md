# Birdcage for Windows

A Windows system tray app that cages Twitter / `x.com`, Instagram, Facebook, and TikTok with one click and forces you through an unskippable, humiliating 5-stage Walk of Shame to unblock it.

Windows port of [mrnugget/birdcage](https://github.com/mrnugget/birdcage).

## Origin

Ported from the original macOS app built from this prompt:

> dude, I need a fucking tool that stops me from opening twitter/x.com when I have it activated. I need a button in the menu bar that lets me block it. and then when I unblock it, it needs to make fun of me and it needs to be a fucking unskippable hassle. Like, I dont' want to block it for all eternity, but I need to stop cmd-tabbing to it. I need to focus on what my goals are for the day and get to those and not cmd-tab to twitter everytime I wait for an agent.

## What it does

- **Per-site toggle buttons:** Pick exactly which platforms to cage (**X / Twitter**, **Instagram**, **Facebook**, **TikTok**) right in the tray popover — e.g. leave Facebook open for work while locking the rest. While caged, you can add extra sites to the cage on the fly, but unchecking an already-caged site requires surviving the Walk of Shame.
- **1-click blocking from the Windows system tray:** Writes IPv4 + IPv6 entries (one host per line to comply with Windows DNS resolver limits) for `x.com`, `twitter.com`, `instagram.com`, `facebook.com`, `fb.com`, `tiktok.com`, and their subdomains to `C:\Windows\System32\drivers\etc\hosts` and flushes the Windows DNS cache (`ipconfig /flushdns`).
- **Active browser tab watchdog:** Watches your active browser (Chrome, Edge, Brave, Firefox, Arc, Opera, Vivaldi, Zen) via Windows UI Automation + title fallback and immediately redirects any X/Twitter tab to a local focus page (`http://127.0.0.1:48912/blocked`) displaying your goals for the day (with working checkboxes) and a roast — even if DNS-over-HTTPS is enabled.
- **No sneaky exit (with clean reboot recovery):** While caged, `Quit` is disabled and roasts you if clicked. On Windows shutdown, restart, or logoff, Birdcage immediately clears its `hosts` entries. As a second fail-safe (even after a power outage or hard reset), Birdcage automatically registers a `SYSTEM` boot-time task (`BirdcageBootCleanup`) that strips any leftover Birdcage entries from `hosts` on Windows startup — so platforms are **only** blocked while Birdcage is actively running. (If your PC ever loses power mid-session, double-click `reset_hosts.bat` to clear `hosts` in one click.)
- **Optional 1-click Elevated Auto-Start:** Registers a Windows Scheduled Task (`BirdcageAutoStart`) with highest privileges so Birdcage starts at login with zero UAC prompts.
- **Daily goals & scoreboard:** Track today's goals right in the tray popover. They stare back at you on the blocked browser page and inside the unblock gauntlet.

## What's New in v6 (Hostile UX Comedy Pack)

- **7-Stage Walk of Shame:** Now includes **The Shame CAPTCHA** (3×3 trap grid where every excuse fails until you click the tiny honest link at the bottom) and **Speed-Limited Terms of Surrender** (scrollbar dragging & speed-scrolling disabled).
- **Hostage Bird:** A pixel-art bird in the tray popover that levels up as you stay caged (coffee at 15m, shades at 45m, crown at 2h), panics when you open the gauntlet, and replaces itself with a formal resignation letter if you unblock.
- **Goldfish Memory & Repeat-Offender Escalation:** Peeking within 60 seconds of locking unlocks a Goldfish banner on the blocked page. A 2nd unblock in one day doubles confession length, shrinks/speeds up the dodging button (8 catches), adds a 4th math problem, and extends the hold to 25s. A 3rd+ unblock mutates your system tray icon into a **Clown Bird** for the rest of the day and shakes the gauntlet window on wrong math answers.
- **Daily Shame Receipt PNG:** Click **Shame Receipt** in the popover to render a dark-mode thermal receipt PNG (with your Dignity Score, per-site peeks, Goldfish record, and last excuse) straight to your clipboard.

## The 7-Stage Walk of Shame

Every step has a big, inviting green **Never Mind — Back To Work** escape hatch. To actually unblock X, you have to survive all five stages:

### Step 1: Confront Your Goals
Shows how long you lasted, how many times you were caught peeking, your unfinished goals for the day, a roast, 4 pathetic excuses to pick from, and a 10-second mandatory timer that pauses if you Alt-Tab away from the window.

### Step 2: Type Your Confession
Character-for-character humiliating confession with live green/red diff highlighting. `Ctrl+V`, `Shift+Insert`, right-click Paste, and drag-and-drop are all blocked and roast you if you try.

### Step 3: Chase Your Dignity
Catch a tiny red target button 5 times inside a box while it dodges your cursor.

### Step 4: Wake Up Your Prefrontal Cortex
Solve 3 two-step mental arithmetic problems in a row. Wrong answers roast you and replace the problem with a fresh one.

### Step 5: The 15-Second Hold of Shame
Press and hold for 15 unbroken seconds while staring at your unfinished goals and live roasts. Letting go or switching windows resets the bar to `0.0s`. Surviving unlocks either a **15-Minute Pass (auto-relocks)** with a live tray tooltip countdown or a **Full Unblock**.

## Build Standalone Windows App (`Birdcage.exe`)

Want a single clickable `Birdcage.exe` that runs on any Windows 10/11 PC **without Python installed**?

### Option A: Build locally in 1 click
Double-click **`build_exe.bat`**. It runs the tests, bundles Python + PySide6 + the Birdcage icon + UAC admin manifest via PyInstaller, and outputs:

```text
dist\Birdcage.exe
```

### Option B: Auto-build on GitHub (zero local setup)
This repo includes `.github/workflows/build-windows.yml`. Every push to `main` builds `Birdcage.exe` on GitHub's Windows runner under **Actions → Build Birdcage.exe (Windows) → Artifacts**. Pushing a version tag (e.g. `v1.0.0`) automatically publishes `Birdcage.exe` as a GitHub Release download.

## Install & Run (From Source)

Requires **Windows 10 / 11** and **Python 3.10+**.

```bat
git clone https://github.com/YOUR_USERNAME/birdcage-windows.git
cd birdcage-windows
launch_birdcage.bat
```

On first run, `launch_birdcage.bat` creates `.venv`, installs `PySide6` and `uiautomation`, and prompts UAC once so Birdcage can edit the Windows `hosts` file.

To run the unit tests:

```bat
python -m unittest discover -s tests -v
```

## Uninstall

1. Unblock X through the Walk of Shame (or remove the `# >>> BIRDCAGE-START >>>` block from `C:\Windows\System32\drivers\etc\hosts`).
2. If you enabled Auto-Start, click **Auto-Start: On** in the popover (or run `schtasks /Delete /F /TN BirdcageAutoStart` in an elevated terminal).
3. Delete the folder and optionally `%APPDATA%\Birdcage`.

## Credits

Original macOS concept, roasts, and 5-stage Walk of Shame design by [Thorsten Ball (`mrnugget/birdcage`)](https://github.com/mrnugget/birdcage).
