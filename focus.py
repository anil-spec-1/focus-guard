#!/usr/bin/env python3
"""Focus Guard — overlay + auto-return on ALL screens when you drift."""

import tkinter as tk
import subprocess
import ctypes
import re

POLL_MS = 400
# Ticks in wrong app before auto-forcing back (3 × 400ms ≈ 1.2 s grace period)
FORCE_BACK_AFTER = 3

OWN_NAMES = {'python', 'python3', 'focus guard'}

# ── CoreGraphics helpers ──────────────────────────────────────────────────────

_CG = ctypes.CDLL('/System/Library/Frameworks/CoreGraphics.framework/CoreGraphics')

class _CGPoint(ctypes.Structure):
    _fields_ = [('x', ctypes.c_double), ('y', ctypes.c_double)]

class _CGSize(ctypes.Structure):
    _fields_ = [('width', ctypes.c_double), ('height', ctypes.c_double)]

class _CGRect(ctypes.Structure):
    _fields_ = [('origin', _CGPoint), ('size', _CGSize)]

_CG.CGDisplayBounds.restype = _CGRect


def get_all_screens():
    count = ctypes.c_uint32(0)
    _CG.CGGetActiveDisplayList(0, None, ctypes.byref(count))
    ids = (ctypes.c_uint32 * count.value)()
    _CG.CGGetActiveDisplayList(count.value, ids, ctypes.byref(count))
    screens = []
    for d in ids:
        r = _CG.CGDisplayBounds(d)
        screens.append((int(r.origin.x), int(r.origin.y),
                        int(r.size.width), int(r.size.height)))
    return screens


# ── Active-app detection ──────────────────────────────────────────────────────

def frontmost_app() -> str:
    try:
        result = subprocess.run(
            ['osascript', '-e',
             'tell application "System Events" to get name of '
             'first application process whose frontmost is true'],
            capture_output=True, text=True, timeout=2
        )
        return result.stdout.strip()
    except Exception:
        return ''


def activate_app(name: str):
    """Tell macOS to bring an app to front. Most reliable focus method."""
    subprocess.Popen(
        ['osascript', '-e', f'tell application "{name}" to activate'],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
    )


# ── Single-screen overlay ─────────────────────────────────────────────────────

class Overlay:
    def __init__(self, root: tk.Tk, task_var: tk.StringVar,
                 x: int, y: int, w: int, h: int, on_return_clicked,
                 is_primary: bool):
        self.win = tk.Toplevel(root)
        self.task_var = task_var
        self.visible = False

        self.win.geometry(f'{w}x{h}+{x}+{y}')
        self.win.overrideredirect(True)
        self.win.wm_attributes('-topmost', True)
        self.win.wm_attributes('-alpha', 0.0)
        self.win.configure(bg='#090909')

        # Block all mouse interaction with underlying apps
        for btn in ('<Button-1>', '<Button-2>', '<Button-3>',
                    '<ButtonRelease-1>', '<B1-Motion>'):
            self.win.bind(btn, lambda e: 'break')

        font_size = min(72, w // 12)
        self.task_label = tk.Label(
            self.win, text='',
            font=('Helvetica Neue', font_size, 'bold'),
            fg='#ffffff', bg='#090909',
            wraplength=w - 160, justify='center',
        )
        self.task_label.place(relx=0.5, rely=0.38, anchor='center')
        self.task_label.bind('<Button-1>', lambda e: 'break')

        self.sub_label = tk.Label(
            self.win, text='',
            font=('Helvetica Neue', min(20, w // 60)),
            fg='#666666', bg='#090909',
        )
        self.sub_label.place(relx=0.5, rely=0.57, anchor='center')

        if is_primary:
            tk.Button(
                self.win,
                text='↩  Return to focus app',
                font=('Helvetica Neue', 16, 'bold'),
                bg='#007AFF', fg='white',
                activebackground='#005FCC', activeforeground='white',
                relief='flat', padx=24, pady=10,
                cursor='hand2',
                command=on_return_clicked,
            ).place(relx=0.5, rely=0.68, anchor='center')

        self.win.withdraw()

    def show(self, task: str, countdown: int):
        self.task_label.config(text=f'Focus on:\n{task}')
        if countdown > 0:
            self.sub_label.config(text=f'Returning in {countdown}…')
        else:
            self.sub_label.config(text='You drifted. Come back.')

        if not self.visible:
            self.win.deiconify()
            self.win.wm_attributes('-alpha', 1.0)
            self.visible = True

        # Re-assert topmost and focus every tick to fight back against other apps
        self.win.lift()
        self.win.focus_force()

    def hide(self):
        if self.visible:
            self.win.wm_attributes('-alpha', 0.0)
            self.win.withdraw()
            self.visible = False


# ── Main app ──────────────────────────────────────────────────────────────────

class FocusGuard:
    def __init__(self):
        self.root = tk.Tk()
        self.root.title('Focus Guard')
        self.root.resizable(False, False)
        self.root.wm_attributes('-topmost', True)

        self.task_var = tk.StringVar()
        self.app_var = tk.StringVar()
        self.focusing = False
        self.overlays: list = []
        self.last_real_app = ''
        self._drift_ticks = 0      # consecutive ticks spent in wrong app

        self._build_ui()
        self.root.protocol('WM_DELETE_WINDOW', self.root.destroy)

    # ── helpers ──────────────────────────────────────────────────────────────

    def _get_allowed_apps(self) -> list:
        raw = self.app_var.get().strip()
        if raw.startswith('e.g.'):
            return []
        return [a.strip() for a in re.split(r'[/,]', raw) if a.strip()]

    def _first_focus_app(self) -> str:
        apps = self._get_allowed_apps()
        return apps[0] if apps else ''

    # ── UI ────────────────────────────────────────────────────────────────────

    def _build_ui(self):
        BIG = ('Helvetica Neue', 22, 'bold')
        MED = ('Helvetica Neue', 13, 'bold')
        REG = ('Helvetica Neue', 14)

        self.root.configure(padx=28, pady=22, bg='#f5f5f7')

        tk.Label(self.root, text='Focus Guard', font=BIG,
                 bg='#f5f5f7', fg='#1d1d1f').pack(anchor='w')
        tk.Label(self.root, text='One task. Stay locked in.',
                 font=('Helvetica Neue', 12), bg='#f5f5f7', fg='#888').pack(anchor='w', pady=(2, 18))

        tk.Label(self.root, text='What are you working on?',
                 font=MED, bg='#f5f5f7', fg='#1d1d1f').pack(anchor='w')
        self.task_entry = tk.Entry(
            self.root, textvariable=self.task_var,
            font=REG, width=34, relief='solid', bd=1, highlightthickness=0,
        )
        self.task_entry.pack(fill='x', ipady=6, pady=(4, 16))
        self.task_entry.configure(bg='white', foreground='black', insertbackground='black')
        self.task_entry.insert(0, 'e.g.  Facebook header redesign')
        self.task_entry.bind('<FocusIn>', lambda e: (
            self.task_entry.delete(0, 'end')
            if self.task_entry.get().startswith('e.g.') else None
        ))

        tk.Label(self.root, text='Which app should you be in?',
                 font=MED, bg='#f5f5f7', fg='#1d1d1f').pack(anchor='w')
        self.app_entry = tk.Entry(
            self.root, textvariable=self.app_var,
            font=REG, width=34, relief='solid', bd=1, highlightthickness=0,
        )
        self.app_entry.pack(fill='x', ipady=6, pady=(4, 20))
        self.app_entry.configure(bg='white', foreground='black', insertbackground='black')
        self.app_entry.insert(0, 'e.g.  Figma, Chrome  or  Figma / Chrome')
        self.app_entry.bind('<FocusIn>', lambda e: (
            self.app_entry.delete(0, 'end')
            if self.app_entry.get().startswith('e.g.') else None
        ))

        screens = get_all_screens()
        tk.Label(self.root,
                 text=f'Covering {len(screens)} screen{"s" if len(screens) != 1 else ""}',
                 font=('Helvetica Neue', 11), bg='#f5f5f7', fg='#30D158').pack(pady=(0, 6))

        self.status_var = tk.StringVar(value='')
        self.status = tk.Label(
            self.root, textvariable=self.status_var,
            font=('Helvetica Neue', 12), bg='#f5f5f7', fg='#888',
        )
        self.status.pack(pady=(0, 10))

        self.btn = tk.Button(
            self.root, text='▶  Start Focusing',
            font=('Helvetica Neue', 14, 'bold'),
            bg='#007AFF', fg='white',
            activebackground='#005FCC', activeforeground='white',
            relief='flat', padx=20, pady=10,
            command=self._toggle, cursor='hand2',
        )
        self.btn.pack(fill='x')

    # ── focus logic ───────────────────────────────────────────────────────────

    def _toggle(self):
        if self.focusing:
            self._stop()
        else:
            self._start()

    def _start(self):
        task = self.task_var.get().strip()
        if not task or task.startswith('e.g.'):
            self.status_var.set('Enter a task name first.')
            return
        if not self._get_allowed_apps():
            self.status_var.set('Enter the app(s) you should be using.')
            return

        self.focusing = True
        self._drift_ticks = 0
        self.btn.config(text='■  Stop Focusing',
                        bg='#FF3B30', activebackground='#C0001A')

        if not self.overlays:
            screens = get_all_screens()
            primary_x, primary_y = screens[0][0], screens[0][1]
            for (x, y, w, h) in screens:
                is_primary = (x == primary_x and y == primary_y)
                self.overlays.append(
                    Overlay(self.root, self.task_var, x, y, w, h,
                            on_return_clicked=self._return_now,
                            is_primary=is_primary)
                )

        self.root.lift()
        self._poll()

    def _return_now(self):
        """Button click: immediately jump back."""
        app = self._first_focus_app()
        if app:
            activate_app(app)

    def _stop(self):
        self.focusing = False
        self._drift_ticks = 0
        self.btn.config(text='▶  Start Focusing',
                        bg='#007AFF', activebackground='#005FCC')
        self.status_var.set('Session ended.')
        self.status.config(fg='#888')
        for ov in self.overlays:
            ov.hide()

    def _poll(self):
        if not self.focusing:
            return

        active = frontmost_app()
        if active and active.lower() not in OWN_NAMES:
            self.last_real_app = active

        current = self.last_real_app
        allowed = self._get_allowed_apps()
        in_focus = bool(allowed) and any(a.lower() in current.lower() for a in allowed)
        task = self.task_var.get().strip()

        if in_focus:
            self._drift_ticks = 0
            for ov in self.overlays:
                ov.hide()
            self.status_var.set(f'✓  In {current}  — keep going!')
            self.status.config(fg='#30D158')
        else:
            self._drift_ticks += 1
            ticks_left = max(0, FORCE_BACK_AFTER - self._drift_ticks)
            countdown = ticks_left if ticks_left > 0 else 0

            for ov in self.overlays:
                ov.show(task, countdown)

            if self._drift_ticks >= FORCE_BACK_AFTER:
                # Grace period over — force back via AppleScript (reliable OS-level call)
                app = self._first_focus_app()
                if app:
                    activate_app(app)
                self._drift_ticks = 0   # reset so it fires again if they go back

            self.status_var.set(f'⚠  You\'re in {current or "?"}')
            self.status.config(fg='#FF9F0A')

        self.root.after(POLL_MS, self._poll)

    def run(self):
        self.root.update_idletasks()
        w = self.root.winfo_reqwidth()
        sw = self.root.winfo_screenwidth()
        self.root.geometry(f'+{sw - w - 30}+40')
        self.root.mainloop()


if __name__ == '__main__':
    FocusGuard().run()
