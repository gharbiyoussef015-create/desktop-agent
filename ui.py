"""Notch shell UI as a mixin: window, views, transcript, composer, marker.

Pure presentation + input widgets. It calls back into the controller via
self.* (route_command, stop_all, ...) and owns no decision logic itself.
"""
import ctypes
import os
import tkinter as tk
from ctypes import wintypes

from theme import (
    ACCENT, ACCENT_DARK, BG, FG, FONT, MUTED, PANEL, TRANSPARENT_KEY,
)


class NotchUI:
    def _build_window(self):
        self.root.title("My-Clicky")
        self.root.configure(bg=BG)
        self.root.attributes("-topmost", True)
        self.root.protocol("WM_DELETE_WINDOW", self.close)
        self.view = "collapsed"        # separate from busy / pending / stopped

        # Slice C: borderless rounded notch. If transparency or borderless
        # behaviour fails (or MYCLICKY_FRAMED=1), fall back to a normal framed
        # window with the SAME controls and state.
        self._borderless = False
        if os.environ.get("MYCLICKY_FRAMED", "0") == "0":
            try:
                self.root.overrideredirect(True)
                self.root.attributes("-transparentcolor", TRANSPARENT_KEY)
                self._borderless = True
            except Exception:
                self._borderless = False
        if not self._borderless:
            try:
                self.root.overrideredirect(False)
            except Exception:
                pass
        self.root.minsize(120, 30)
        self.root.bind("<Escape>", lambda _e: self._set_view("collapsed"))

    @staticmethod
    def _win_work_area():
        """Primary monitor work area (taskbar excluded), physical pixels."""

        class RECT(ctypes.Structure):
            _fields_ = [("left", ctypes.c_long), ("top", ctypes.c_long),
                        ("right", ctypes.c_long), ("bottom", ctypes.c_long)]

        class MONITORINFO(ctypes.Structure):
            _fields_ = [("cbSize", wintypes.DWORD), ("rcMonitor", RECT),
                        ("rcWork", RECT), ("dwFlags", wintypes.DWORD)]

        class POINT(ctypes.Structure):
            _fields_ = [("x", ctypes.c_long), ("y", ctypes.c_long)]

        user32 = ctypes.windll.user32
        hmon = user32.MonitorFromPoint(POINT(0, 0), 1)   # MONITOR_DEFAULTTOPRIMARY
        info = MONITORINFO()
        info.cbSize = ctypes.sizeof(MONITORINFO)
        if not user32.GetMonitorInfoW(hmon, ctypes.byref(info)):
            raise OSError("GetMonitorInfoW failed")
        return info.rcWork.left, info.rcWork.top, info.rcWork.right, info.rcWork.bottom

    def _apply_view_geometry(self):
        """Top-center of the primary work area; pill/panel sizes, clamped.

        Same DPI context as Tk geometry (the app is system-DPI aware), so no
        manual scaling is applied. Secondary monitors are deferred: Tk treats
        negative offsets as edge-relative.
        """
        try:
            left, top, right, bottom = self._win_work_area()
        except Exception:
            left, top = 0, 0
            right, bottom = self.root.winfo_screenwidth(), self.root.winfo_screenheight()
        avail_w, avail_h = right - left, bottom - top
        if self.view == "collapsed":
            w, h = 220, 44
        else:
            w, h = 450, 520
        w = min(w, max(160, avail_w - 24))
        h = min(h, max(40, avail_h - 24))
        x = left + max(8, (avail_w - w) // 2)
        y = top + 8
        self.root.geometry("{}x{}+{}+{}".format(w, h, x, y))

    def _set_view(self, view, focus_composer=False):
        """Switch collapsed/expanded. NEVER approves, cancels or executes."""
        self.view = view
        if view == "expanded":
            self.pill.pack_forget()
            self.panel.pack(fill="both", expand=True, padx=16, pady=16)
            self.root.minsize(300, 240)
            if focus_composer:   # explicit click only
                # Borderless (overrideredirect) windows never get keyboard
                # focus from a click alone: force ourselves to the foreground
                # first, or typing/Escape would go to the app underneath.
                try:
                    get_ancestor = ctypes.windll.user32.GetAncestor
                    get_ancestor.argtypes = (wintypes.HWND, wintypes.UINT)
                    get_ancestor.restype = wintypes.HWND
                    hwnd = get_ancestor(self.root.winfo_id(), 2)  # GA_ROOT
                    self._bring_notch_forward(hwnd)
                except Exception:
                    pass
                try:
                    self.question.focus_force()
                except Exception:
                    pass
        else:
            self.panel.pack_forget()
            self.pill.pack(fill="both", expand=True, padx=16, pady=8)
            self.root.minsize(120, 30)
        self._apply_view_geometry()
        self._update_indicator()

    def _draw_silhouette(self, _event=None):
        """Rounded dark silhouette behind the content (outside = key colour)."""
        if not self._borderless:
            return
        c = self.shell
        w, h = c.winfo_width(), c.winfo_height()
        if w < 8 or h < 8:
            return
        c.delete("bgshape")
        r = 14
        c.create_rectangle(r, 0, w - r, h, fill=BG, outline="", tags="bgshape")
        c.create_rectangle(0, r, w, h - r, fill=BG, outline="", tags="bgshape")
        c.create_oval(0, 0, 2 * r, 2 * r, fill=BG, outline="", tags="bgshape")
        c.create_oval(w - 2 * r, 0, w, 2 * r, fill=BG, outline="", tags="bgshape")
        c.create_oval(0, h - 2 * r, 2 * r, h, fill=BG, outline="", tags="bgshape")
        c.create_oval(w - 2 * r, h - 2 * r, w, h, fill=BG, outline="", tags="bgshape")
        c.tag_lower("bgshape")

    def _update_indicator(self):
        """Pill indicator: approval (orange) > busy (blue) > idle (grey)."""
        if not hasattr(self, "pill_indicator"):
            return
        if self.pending_action is not None:
            text, color = "● approval", "#ffb020"
        elif self.recording:
            text, color = "● listening", ACCENT
        elif self.task_running or self.busy:
            status = self.status.cget("text").lower() if hasattr(self, "status") else ""
            if "accessible controls" in status:
                text = "● controls"
            elif "screen text" in status:
                text = "● reading"
            elif "screenshot with the local model" in status:
                text = "● looking"
            else:
                text = "● working"
            color = ACCENT
        else:
            text, color = "●", MUTED
        if getattr(self, "_indicator_state", None) != (text, color):
            self._indicator_state = (text, color)
            self.pill_indicator.configure(text=text, fg=color)

    def _build_widgets(self):
        # ---- notch shell: canvas + two PERSISTENT views (never rebuilt) ----
        self.shell = tk.Canvas(
            self.root,
            bg=TRANSPARENT_KEY if self._borderless else BG,
            highlightthickness=0, bd=0,
        )
        self.shell.pack(fill="both", expand=True)
        self.shell.bind("<Configure>", self._draw_silhouette)

        # collapsed pill
        self.pill = tk.Frame(self.shell, bg=BG)
        self.pill_label = tk.Label(self.pill, text="◉ My-Clicky", bg=BG, fg=FG,
                                  font=(FONT, 10, "bold"), cursor="hand2")
        self.pill_label.pack(side="left", padx=(6, 6), pady=6)
        self.pill_indicator = tk.Label(self.pill, text="●", bg=BG, fg=MUTED,
                                       font=(FONT, 8))
        self.pill_indicator.pack(side="left")
        self.pill_expand = tk.Button(
            self.pill, text="▸", command=lambda: self._set_view("expanded", focus_composer=True),
            bg=PANEL, fg=FG, activebackground="#3a3d43", activeforeground=FG,
            relief="flat", bd=0, padx=8, pady=2, cursor="hand2", font=(FONT, 9),
        )
        self.pill_expand.pack(side="right", padx=(4, 0))
        self.pill_stop = tk.Button(
            self.pill, text="⏹", command=self.stop_all,
            bg="#7a1f1f", fg="white", activebackground="#9a2a2a",
            activeforeground="white", relief="flat", bd=0, padx=8, pady=2,
            cursor="hand2", font=(FONT, 9, "bold"),
        )
        self.pill_stop.pack(side="right", padx=4)
        for _w in (self.pill, self.pill_label, self.pill_indicator):
            _w.bind("<Button-1>", lambda _e: self._set_view("expanded", focus_composer=True))

        # expanded panel (the existing chat lives in here)
        self.panel = tk.Frame(self.shell, bg=BG)

        header = tk.Frame(self.panel, bg=BG)
        header.pack(fill="x", padx=14, pady=(10, 2))

        tk.Label(header, text="My-Clicky", bg=BG, fg=FG,
                 font=(FONT, 13, "bold")).pack(side="left")

        tk.Button(
            header, text="▾ Collapse", command=lambda: self._set_view("collapsed"),
            bg=PANEL, fg=MUTED, activebackground="#3a3d43", activeforeground=FG,
            relief="flat", bd=0, padx=8, pady=2, cursor="hand2", font=(FONT, 8),
        ).pack(side="right")

        tk.Label(self.panel,
                 text="Local AI · web search uses your browser · Ctrl+Alt+V voice",
                 bg=BG, fg=MUTED, font=(FONT, 8)).pack(fill="x", padx=14, pady=(0, 4))

        # Confirm-clicks toggle (the detailed/short picker was removed:
        # answers are always detailed; the typed verbs route everything)
        toggle_row = tk.Frame(self.panel, bg=BG)
        toggle_row.pack(fill="x", padx=14, pady=(0, 4))
        self.confirm_chk = tk.Checkbutton(
            toggle_row, text="Confirm clicks", variable=self.confirm_var,
            command=self._on_confirm_toggle, bg=BG, fg=FG,
            activebackground=BG, selectcolor="#2b2d31", font=(FONT, 9),
        )
        self.confirm_chk.pack(side="right")
        self.speak_var = tk.BooleanVar(value=False)
        tk.Checkbutton(
            toggle_row, text="Speak answers", variable=self.speak_var,
            bg=BG, fg=FG, activebackground=BG, selectcolor="#2b2d31", font=(FONT, 9),
        ).pack(side="right", padx=(0, 10))
        tk.Checkbutton(
            toggle_row, text="Memory", variable=self.memory_var,
            command=self._on_memory_toggle, bg=BG, fg=FG,
            activebackground=BG, selectcolor="#2b2d31", font=(FONT, 9),
        ).pack(side="right", padx=(0, 10))

        body = tk.Frame(self.panel, bg=PANEL)
        body.pack(fill="both", expand=True, padx=14)

        # Phase 3 safety confirmation INSIDE this window (under the answer
        # box): no popup across the screen, no mouse travel to click Yes.
        confirm_row = tk.Frame(self.panel, bg=BG)
        confirm_row.pack(fill="x", padx=14, pady=(8, 0))
        self.confirm_label = tk.Label(
            confirm_row, text="🖱 Click confirmation: —", bg=BG, fg=MUTED,
            font=(FONT, 9), anchor="w",
        )
        self.confirm_yes_btn = tk.Button(
            confirm_row, text="✅ Yes, do it",
            command=lambda: self._answer_click_confirm(True),
            bg=ACCENT, fg="white", activebackground=ACCENT_DARK,
            activeforeground="white", disabledforeground="#6b7280",
            relief="flat", bd=0, padx=10, pady=4, cursor="hand2",
            font=(FONT, 9, "bold"), state="disabled",
        )
        self.confirm_yes_btn.pack(side="right")
        self.confirm_no_btn = tk.Button(
            confirm_row, text="❌ No",
            command=lambda: self._answer_click_confirm(False),
            bg=PANEL, fg=FG, activebackground="#3a3d43", activeforeground=FG,
            disabledforeground="#6b7280", relief="flat", bd=0,
            padx=10, pady=4, cursor="hand2", font=(FONT, 9), state="disabled",
        )
        self.confirm_no_btn.pack(side="right", padx=(0, 6))
        # Buttons reserve their space even when the action label is long.
        self.confirm_label.pack(side="left", fill="x", expand=True)

        # Slice B: a scrollable role-labelled TRANSCRIPT (append-only) instead
        # of one answer that gets overwritten.
        self.answer = tk.Text(
            body, wrap="word", bg=PANEL, fg=FG, bd=0, padx=12, pady=10,
            insertbackground=FG, font=(FONT, 10), spacing1=2, spacing3=6,
            highlightthickness=0, height=6,
        )
        for tag, color, weight in (
            ("user", ACCENT, "bold"),
            ("assistant", FG, "normal"),
            ("status", MUTED, "normal"),
            ("approval", "#ffb020", "bold"),
            ("error", "#ff6b6b", "normal"),
        ):
            self.answer.tag_configure(
                tag, foreground=color, font=(FONT, 10, weight),
                lmargin1=2, lmargin2=2,
            )
        scrollbar = tk.Scrollbar(body, command=self.answer.yview)
        self.answer.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side="right", fill="y")
        self.answer.pack(side="left", fill="both", expand=True)
        self.answer.configure(state="disabled")

        self.set_answer(
            "Hi! Tell me what you need, then press ▶ Do it or Enter.\n\n"
            "Try: launch Calculator · open Brave · point at Settings\n"
            "For steps, use semicolons: open Brave; wait 2; click search\n\n"
            "I use a local AI model. Web searches open your browser. "
            "Voice is reviewed before it runs. Use ⏹ Stop to cancel."
        )

        ask_row = tk.Frame(self.panel, bg=BG)
        ask_row.pack(fill="x", padx=14, pady=(10, 0))

        # Multiline composer: Enter sends, Shift+Enter inserts a newline.
        self.question = tk.Text(
            ask_row, bg=PANEL, fg=FG, insertbackground=FG, relief="flat", bd=0,
            font=(FONT, 10), highlightthickness=0, height=2, wrap="word",
            padx=8, pady=6,
        )
        self.question.bind("<Return>", self._on_enter)

        # Pack the button BEFORE the (expandable) composer so it always keeps
        # its space (learned the hard way with the confirm row too).
        self.ask_btn = tk.Button(
            ask_row, text="▶ Do it", command=self.route_command,
            bg=PANEL, fg=FG, activebackground="#3a3d43", activeforeground=FG,
            disabledforeground="#6b6f76", relief="flat", bd=0,
            padx=12, pady=6, cursor="hand2", font=(FONT, 10),
        )
        self.ask_btn.pack(side="right")
        self.question.pack(side="left", fill="both", expand=True, padx=(0, 8))

        footer = tk.Frame(self.panel, bg=BG)
        footer.pack(fill="x", padx=14, pady=(10, 12))

        self.status = tk.Label(footer, text="Ready.", bg=BG, fg=MUTED,
                               font=(FONT, 8), anchor="w")

        tk.Button(
            footer, text="Close", command=self.close,
            bg=PANEL, fg=MUTED, activebackground="#3a3d43", activeforeground=FG,
            relief="flat", bd=0, padx=12, pady=4, cursor="hand2", font=(FONT, 9),
        ).pack(side="right")

        self.stop_btn = tk.Button(
            footer, text="⏹ Stop", command=self.stop_all,
            bg="#7a1f1f", fg="white", activebackground="#9a2a2a",
            activeforeground="white", disabledforeground="#6b7280",
            relief="flat", bd=0, padx=10, pady=4, cursor="hand2",
            font=(FONT, 9, "bold"),
        )
        self.stop_btn.pack(side="right", padx=(0, 6))
        self.status.pack(side="left", fill="x", expand=True)

        # start collapsed (pill) - the panel is hidden, never rebuilt
        self._set_view("collapsed")

    # ---- helpers --------------------------------------------------------------

    def _append(self, role, text):
        """Append one entry to the transcript (never overwrites old ones)."""
        if not text:
            return
        at_bottom = self.answer.yview()[1] >= 0.999
        self.answer.configure(state="normal")
        prefix = {"user": "▸ You: ", "approval": "", "error": ""}.get(role, "")
        self.answer.insert("end", prefix + text.rstrip() + "\n", role)
        self.answer.configure(state="disabled")
        if at_bottom:
            self.answer.see("end")

    def set_answer(self, text):
        """Operational messages go into the transcript as status entries."""
        self._append("status", text)

    def _input_text(self):
        return self.question.get("1.0", "end-1c").strip()

    def _input_set(self, text):
        self.question.delete("1.0", "end")
        self.question.insert("1.0", text)

    def _input_clear(self):
        self.question.delete("1.0", "end")

    def _on_enter(self, event):
        if event.state & 0x0001:      # Shift held: default inserts a newline
            return None
        self.route_command()
        return "break"               # plain Enter sends

    def _set_buttons(self, enabled):
        # ▶ Do it stays available even while busy: pressing it with a new
        # order interrupts the current one (typed barge-in).
        self.ask_btn.configure(state="normal")

    def _set_confirm_enabled(self, enabled):
        state = "normal" if enabled else "disabled"
        self.confirm_yes_btn.configure(state=state)
        self.confirm_no_btn.configure(state=state)
        if not enabled:
            self.confirm_label.configure(text="🖱 Click confirmation: —")

    # ---- Slice A5: ONE approval path for every effect -------------------------
    # Every action that can change the system (click, type, key, close,
    # open-file, send) goes through _perform_action. The policy decides
    # whether it runs immediately or waits for an explicit Yes:
    #   * Confirm clicks ON -> clicks and typing ask
    #   * auto mode OFF-toggle -> ordinary clicks/typing run, but
    #     high-impact effects, task keys and search Enter always ask

    def _show_marker(self, x_frac, y_frac, label, duration_ms=5000):
        """Draw a red target circle (+label) fullscreen for a few seconds."""
        self._hide_marker()
        sw = self.root.winfo_screenwidth()
        sh = self.root.winfo_screenheight()
        transparent = "#ff00ff"                   # becomes see-through

        marker = tk.Toplevel(self.root)
        marker.overrideredirect(True)
        marker.attributes("-topmost", True)
        try:
            marker.attributes("-transparentcolor", transparent)
        except Exception:
            pass
        marker.geometry("{}x{}+0+0".format(sw, sh))
        marker.configure(bg=transparent)

        canvas = tk.Canvas(marker, width=sw, height=sh, bg=transparent,
                           highlightthickness=0, bd=0)
        canvas.pack()

        cx, cy, r = x_frac * sw, y_frac * sh, 26
        canvas.create_oval(cx - r, cy - r, cx + r, cy + r, outline="#ff2222", width=5)
        canvas.create_line(cx - r - 10, cy, cx + r + 10, cy, fill="#ff2222", width=3)
        canvas.create_line(cx, cy - r - 10, cx, cy + r + 10, fill="#ff2222", width=3)
        canvas.create_oval(cx - 4, cy - 4, cx + 4, cy + 4, fill="#ff2222", outline="")

        anchor = "w"
        tx = cx + r + 12
        if tx > sw - 190:
            tx, anchor = cx - r - 12, "e"
        text_id = canvas.create_text(
            tx, cy - r - 4, text=label, anchor=anchor,
            fill="white", font=(FONT, 12, "bold"),
        )
        bbox = canvas.bbox(text_id)
        if bbox:
            rect = canvas.create_rectangle(
                bbox[0] - 6, bbox[1] - 4, bbox[2] + 6, bbox[3] + 4,
                fill="#cc0000", outline="",
            )
            canvas.tag_raise(text_id)

        try:
            marker.attributes("-disabled", True)   # clicks pass through to apps below
        except Exception:
            pass

        self.marker = marker
        marker.after(duration_ms, self._hide_marker)

    def _hide_marker(self):
        if self.marker is not None:
            try:
                self.marker.destroy()
            except Exception:
                pass
            self.marker = None

    # ---- Ollama in the background ----------------------------------------------
