# Focus Guard

A macOS desktop app that keeps you locked on one task. When you drift to the wrong app, a fullscreen overlay covers **all your monitors** and automatically forces you back after a short grace period.

![macOS](https://img.shields.io/badge/macOS-12%2B-blue) ![Python](https://img.shields.io/badge/Python-3.10%2B-green)

## What it does

- You declare **what you're working on** and **which app(s)** you should be in
- The moment you switch to any other app, a dark fullscreen overlay appears on every screen showing your task
- After ~1.2 seconds, it automatically activates your focus app and pulls you back
- Works across **multiple monitors** simultaneously

## Requirements

- macOS 12 or later
- Python 3.10+
- Tkinter (`brew install python-tk@3.x` — match your Python version)

## Install & run

```bash
# 1. Install Tkinter if you haven't already (match your Python version)
brew install python-tk@3.14    # or @3.13, @3.12, etc.

# 2. Clone the repo
git clone https://github.com/anil-spec-1/focus-guard.git
cd focus-guard

# 3. Run
python3 focus.py
```

## Usage

1. Type what you're working on — e.g. `Facebook header redesign`
2. Type the app(s) you should be in — e.g. `Figma` or `Figma, Chrome`
   - Separate multiple apps with `,` or `/`
3. Click **▶ Start Focusing**
4. Switch to any other app → overlay fires on all screens
5. It auto-returns you in ~1 second, every time

To stop a session click **■ Stop Focusing** (the control panel stays always-on-top).

## Making it easy to launch

Add a shell alias so you can type `focus` in any terminal:

```bash
echo 'alias focus="python3 ~/path/to/focus-guard/focus.py &"' >> ~/.zshrc
source ~/.zshrc
```

## How it works

- Polls the frontmost macOS app every 400 ms via `osascript`
- Detects all connected displays using the CoreGraphics framework (no extra dependencies)
- Creates a fullscreen `tkinter` overlay window on each display
- Forces you back using AppleScript `activate` — an OS-level call macOS always honours

## No extra Python packages needed

Everything uses the macOS system frameworks (`CoreGraphics` via `ctypes`, `osascript`) and the Python standard library. The only install is `python-tk` for the GUI.
