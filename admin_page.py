
import os
import json
import math
import time
import threading
import tkinter as tk
from datetime import datetime
from tkinter import messagebox, filedialog
import ttkbootstrap as tb

from PIL import Image, ImageTk

import branding
import cloud_sync
from branding import (
    get_logo_path,
    get_logo_photo,
    load_logo_pil,
    get_circle_avatar_photo,
    save_avatar_file,
    initials_of
)

from database import (
    create_announcement,
    get_announcements,
    update_announcement,
    delete_announcement,
    get_content,
    add_content,
    get_students,
    delete_admin_log,
    add_student,
    set_student_password,
    set_student_blocked,
    get_admin_logs,
    change_admin_password,
    get_connection,
    get_admin,
    get_admins,
    create_admin_account,
    set_admin_role,
    delete_admin,
    set_admin_profile_picture,
    touch_admin_session,
    log_admin_action,
    delete_notifications_for_item,
    get_quiz_questions,
    get_quiz_subject_summary,
    add_quiz_question,
    delete_quiz_questions,
    get_all_quiz_results,
    QUIZ_SUBJECTS,
    get_setting,
    save_setting
)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
SETTINGS_FILE = os.path.join(BASE_DIR, "settings.json")

BG = "#101522"
CARD = "#1D293D"
WHITE = "#FFFFFF"
MUTED = "#AAB4C8"
BORDER = "#344563"
ACCENT = "#35E8FF"

_FONT_CACHE = {"mtime": None, "size": 12}


def _ui_font_size():
    """Read font size from the app settings.json (shared with main.py)."""

    try:
        mtime = os.path.getmtime(SETTINGS_FILE)
        if _FONT_CACHE["mtime"] == mtime:
            return _FONT_CACHE["size"]
        with open(SETTINGS_FILE, "r", encoding="utf-8") as file:
            data = json.load(file)
        if isinstance(data, dict) and "font_size" in data:
            size = max(9, min(int(data["font_size"]), 20))
            _FONT_CACHE["mtime"] = mtime
            _FONT_CACHE["size"] = size
            return size
    except Exception:
        pass

    try:
        size = max(9, min(int(get_setting("font_size", 12)), 20))
        return size
    except Exception:
        return 12


def app_font(size=10, weight="normal", family="Segoe UI"):
    font_size = _ui_font_size()
    adjusted_size = max(7, size + (font_size - 12))
    return (family, adjusted_size, weight)


def parse_timestamp(value):
    if not value:
        return None

    text = str(value).strip().replace("T", " ")

    for fmt, length in (
        ("%Y-%m-%d %H:%M:%S:%f", 26),
        ("%Y-%m-%d %H:%M:%S", 19),
        ("%Y-%m-%d %H:%M", 16),
        ("%Y-%m-%d", 10),
    ):
        try:
            return datetime.strptime(text[:length], fmt)
        except ValueError:
            continue

    return None


def is_recently_online(last_seen, window_seconds=150):
    stamp = parse_timestamp(last_seen)
    if stamp is None:
        return False
    return abs((datetime.now() - stamp).total_seconds()) <= window_seconds


def friendly_time(value):
    stamp = parse_timestamp(value)
    if stamp is None:
        return "Never"

    now = datetime.now()
    seconds = (now - stamp).total_seconds()

    if seconds < 60:
        return "Just now"
    if seconds < 3600:
        return f"{int(seconds // 60)} min ago"
    if seconds < 86400:
        return f"{int(seconds // 3600)} hr ago"
    if seconds < 86400 * 7:
        return f"{int(seconds // 86400)} day(s) ago"

    return stamp.strftime("%d %b %Y")


AVATAR_PALETTE = [
    "#7950E8", "#2389FF", "#0EA5E9", "#0891B2",
    "#16A34A", "#D97706", "#DC7044", "#DB2777",
]


_SEARCH_ICON_PIL_CACHE = {}


def _search_icon_pil(color, size):
    key = (color, int(size))
    if key in _SEARCH_ICON_PIL_CACHE:
        return _SEARCH_ICON_PIL_CACHE[key]

    from PIL import ImageDraw

    scale = 6
    side = max(8, int(size))
    big = side * scale
    image = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)

    stroke = max(2, int(round(big * 0.085)))
    radius = big * 0.255
    cx = cy = big * 0.415

    draw.ellipse(
        (cx - radius, cy - radius, cx + radius, cy + radius),
        outline=color,
        width=stroke
    )

    cap = stroke / 2.0
    inner_x = cx + radius * 0.7071
    inner_y = cy + radius * 0.7071
    outer_x = big * 0.87
    outer_y = big * 0.87
    draw.line(
        (inner_x, inner_y, outer_x, outer_y),
        fill=color,
        width=stroke
    )
    draw.ellipse(
        (inner_x - cap, inner_y - cap, inner_x + cap, inner_y + cap),
        fill=color
    )
    draw.ellipse(
        (outer_x - cap, outer_y - cap, outer_x + cap, outer_y + cap),
        fill=color
    )

    image = image.resize((side, side), Image.Resampling.LANCZOS)
    _SEARCH_ICON_PIL_CACHE[key] = image
    return image


def search_icon_widget(parent, bg, color="#35E8FF", size=26):
    """Smooth anti-aliased magnifier search icon (PIL rendered)."""

    icon = tk.Canvas(
        parent,
        width=size,
        height=size,
        bg=bg,
        highlightthickness=0,
        bd=0
    )

    try:
        photo = ImageTk.PhotoImage(_search_icon_pil(color, size), master=icon)
        icon.create_image(size / 2, size / 2, image=photo)
        icon.image = photo
        return icon
    except Exception:
        pass

    radius = size * 0.28
    center_x = size * 0.42
    center_y = size * 0.42

    icon.create_oval(
        center_x - radius,
        center_y - radius,
        center_x + radius,
        center_y + radius,
        outline=color,
        width=2
    )
    icon.create_line(
        center_x + radius * 0.72,
        center_y + radius * 0.72,
        size * 0.9,
        size * 0.9,
        fill=color,
        width=2,
        capstyle="round"
    )

    return icon


def avatar_widget(parent, name, picture_path, size=54, bg=None):
    """Smooth circular avatar: uploaded photo if present, otherwise initials."""

    container_bg = bg or CARD

    holder = tk.Frame(parent, bg=container_bg)

    photo = None
    try:
        photo = get_circle_avatar_photo(
            picture_path or "",
            name,
            size,
            ring="#FFFFFF",
            ring_width=max(2, int(round(size * 0.05))),
            master=parent
        )
    except Exception:
        photo = None

    if photo is not None:
        label = tk.Label(holder, image=photo, bg=container_bg, bd=0)
        label.image = photo
        label.pack()
        return holder

    canvas = tk.Canvas(
        holder,
        width=size,
        height=size,
        bg=container_bg,
        highlightthickness=0,
        bd=0
    )
    canvas.pack()

    color_seed = sum(ord(ch) for ch in str(name or "U"))
    color = AVATAR_PALETTE[color_seed % len(AVATAR_PALETTE)]

    canvas.create_oval(
        1, 1, size - 1, size - 1,
        fill=color,
        outline="#FFFFFF",
        width=2
    )
    canvas.create_text(
        size / 2, size / 2,
        text=initials_of(name),
        fill="#FFFFFF",
        font=("Segoe UI", max(9, int(size * 0.34)), "bold")
    )
    return holder


def rounded_points(x1, y1, x2, y2, radius):
    r = min(radius, (x2 - x1) / 2, (y2 - y1) / 2)

    return [
        x1+r, y1, x2-r, y1,
        x2, y1, x2, y1+r,
        x2, y2-r, x2, y2,
        x2-r, y2, x1+r, y2,
        x1, y2, x1, y2-r,
        x1, y1+r, x1, y1
    ]



def rounded_input(parent, label, variable, width=380):

    wrapper = tk.Frame(parent, bg=BG)

    tk.Label(
        wrapper,
        text=label,
        font=app_font(10, "bold"),
        fg=WHITE,
        bg=BG
    ).pack(anchor="w", pady=(0, 7))

    canvas = tk.Canvas(
        wrapper,
        width=width,
        height=48,
        bg=BG,
        highlightthickness=0
    )
    canvas.pack(fill="x")

    shape = canvas.create_polygon(
        rounded_points(2, 2, width-2, 46, 13),
        smooth=True,
        splinesteps=24,
        fill=CARD,
        outline=BORDER,
        width=1
    )

    entry = tk.Entry(
        canvas,
        textvariable=variable,
        bg=CARD,
        fg=WHITE,
        insertbackground=WHITE,
        relief="flat",
        bd=0,
        font=app_font(11)
    )

    canvas.create_window(
        15, 24,
        anchor="w",
        window=entry,
        width=width-30
    )

    def on_enter(event=None):
        canvas.itemconfig(shape, outline=ACCENT, width=2)

    def on_leave(event=None):
        canvas.itemconfig(shape, outline=BORDER, width=1)

    entry.bind("<FocusIn>", on_enter)
    entry.bind("<FocusOut>", on_leave)

    return wrapper, entry


def glowing_button(parent, text, command,
                   width=180, color="#7950E8"):

    button = tk.Canvas(
        parent,
        width=width,
        height=46,
        bg=parent.cget("bg"),
        highlightthickness=0,
        cursor="hand2"
    )

    shape = button.create_polygon(
        rounded_points(2, 2, width-2, 44, 14),
        smooth=True,
        splinesteps=24,
        fill=color,
        outline=color,
        width=1
    )

    button.create_text(
        width/2,
        23,
        text=text,
        fill=WHITE,
        font=app_font(10, "bold")
    )

    def on_enter(event=None):
        button.itemconfig(
            shape,
            fill="#35E8FF",
            outline="#35E8FF"
        )

    def on_leave(event=None):
        button.itemconfig(
            shape,
            fill=color,
            outline=color
        )

    button.bind("<Enter>", on_enter)
    button.bind("<Leave>", on_leave)
    button.bind("<Button-1>", lambda event: command())

    return button


def rounded_dropdown(parent, variable, values, width=420, bg=None, on_change=None):

    canvas_bg = bg or BG
    fill_color = CARD if bg else "#1D293D"

    dropdown = tk.Canvas(
        parent,
        width=width,
        height=48,
        bg=canvas_bg,
        highlightthickness=0,
        cursor="hand2"
    )

    shape = dropdown.create_polygon(
        rounded_points(2, 2, width-2, 46, 14),
        smooth=True,
        splinesteps=24,
        fill=fill_color,
        outline=BORDER,
        width=1
    )

    text_id = dropdown.create_text(
        18, 24,
        anchor="w",
        text=variable.get(),
        fill=WHITE,
        font=app_font(11)
    )

    arrow_id = dropdown.create_text(
        width-22, 24,
        text="▾",
        fill=ACCENT,
        font=app_font(15, "bold")
    )

    menu = tk.Menu(
        dropdown,
        tearoff=0,
        bg=fill_color,
        fg=WHITE,
        activebackground="#7950E8",
        activeforeground="#FFFFFF",
        font=app_font(10)
    )

    def choose(value):
        variable.set(value)
        dropdown.itemconfig(text_id, text=value)
        if callable(on_change):
            try:
                on_change(value)
            except Exception as error:
                print("DROPDOWN CALLBACK ERROR:", error)

    for value in values:
        menu.add_command(
            label=value,
            command=lambda v=value: choose(v)
        )

    def open_menu(event=None):
        dropdown.itemconfig(shape, outline=ACCENT, width=2)
        menu.tk_popup(
            dropdown.winfo_rootx(),
            dropdown.winfo_rooty() + 48
        )
        dropdown.after_idle(
            lambda: dropdown.itemconfig(
                shape,
                outline=BORDER,
                width=1
            )
        )

    dropdown.bind("<Button-1>", open_menu)
    dropdown.bind("<Enter>", lambda e: dropdown.itemconfig(
        shape, outline=ACCENT, width=2
    ))
    dropdown.bind("<Leave>", lambda e: dropdown.itemconfig(
        shape, outline=BORDER, width=1
    ))
    dropdown.set_label = lambda text: dropdown.itemconfig(text_id, text=text)

    return dropdown


class ScrollableTab(tk.Frame):

    def __init__(self, parent, bg=BG, padx=22, pady=22):
        super().__init__(parent, bg=bg)

        self.canvas = tk.Canvas(
            self,
            bg=bg,
            highlightthickness=0,
            borderwidth=0
        )
        self._wheel_accum = 0.0

        self.v_scroll = tb.Scrollbar(
            self,
            orient="vertical",
            command=self.canvas.yview,
            bootstyle="info-round"
        )

        self.h_scroll = tb.Scrollbar(
            self,
            orient="horizontal",
            command=self.canvas.xview,
            bootstyle="primary-round"
        )

        self.canvas.configure(
            yscrollcommand=self.v_scroll.set,
            xscrollcommand=self.h_scroll.set
        )

        self.v_scroll.pack(side="right", fill="y")
        self.h_scroll.pack(side="bottom", fill="x")
        self.canvas.pack(side="left", fill="both", expand=True)

        self.content = tk.Frame(
            self.canvas,
            bg=bg,
            padx=padx,
            pady=pady
        )

        self.window_id = self.canvas.create_window(
            (0, 0),
            window=self.content,
            anchor="nw"
        )

        self.content.bind(
            "<Configure>",
            self.update_scroll_region
        )

        self.canvas.bind(
            "<Configure>",
            self.resize_content
        )

        # Mouse wheel
        self.bind_all(
            "<MouseWheel>",
            self.mouse_scroll,
            add="+"
        )

        self.bind_all(
            "<Shift-MouseWheel>",
            self.horizontal_scroll,
            add="+"
        )

        self.bind_all(
            "<Button-4>",
            self.mouse_scroll_linux,
            add="+"
        )

        self.bind_all(
            "<Button-5>",
            self.mouse_scroll_linux,
            add="+"
        )

        try:
            self.bind_all(
                "<TouchpadScroll>",
                self.touchpad_scroll,
                add="+"
            )
        except tk.TclError:
            pass

        # Keyboard
        for key in (
            "<Up>", "<Down>", "<Left>", "<Right>",
            "<Prior>", "<Next>", "<Home>", "<End>"
        ):
            self.bind_all(
                key,
                self.keyboard_scroll,
                add="+"
            )

    def update_scroll_region(self, event=None):

        self.canvas.configure(
            scrollregion=self.canvas.bbox("all")
        )

    def resize_content(self, event):

        self.canvas.itemconfigure(
            self.window_id,
            width=event.width
        )

        self.update_scroll_region()

    def pointer_is_inside(self):

        try:
            widget = self.winfo_containing(
                self.winfo_pointerx(),
                self.winfo_pointery()
            )

            while widget is not None:

                if widget == self:
                    return True

                widget = widget.master

        except Exception:
            pass

        return False

    def scroll_pixels(self, dy=0, dx=0):
        """Scroll the tab canvas by an exact pixel amount (wheel / touchpad)."""

        moved = False
        try:
            if dy:
                first, last = self.canvas.yview()
                span = last - first
                if 0 < span < 0.999:
                    view_height = self.canvas.winfo_height()
                    if view_height > 1:
                        new_first = first + (dy * span / view_height)
                        new_first = max(0.0, min(1.0 - span, new_first))
                        if abs(new_first - first) > 1e-9:
                            self.canvas.yview_moveto(new_first)
                        moved = True
            if dx:
                first, last = self.canvas.xview()
                span = last - first
                if 0 < span < 0.999:
                    view_width = self.canvas.winfo_width()
                    if view_width > 1:
                        new_first = first + (dx * span / view_width)
                        new_first = max(0.0, min(1.0 - span, new_first))
                        if abs(new_first - first) > 1e-9:
                            self.canvas.xview_moveto(new_first)
                        moved = True
        except tk.TclError:
            pass
        return moved

    def _native_scrollbar_event(self, event):
        widget = getattr(event, "widget", None)
        try:
            return widget is not None and widget.winfo_class() in (
                "Scrollbar",
                "TScrollbar"
            )
        except Exception:
            return False

    def mouse_scroll(self, event):

        if self._native_scrollbar_event(event):
            return

        if not self.pointer_is_inside():
            return

        delta = getattr(event, "delta", 0)
        if not delta:
            return "break"

        # 72 px per full wheel notch; fine touchpad deltas accumulate smoothly.
        accum = self._wheel_accum + delta * 0.6
        pixels = int(accum)
        self._wheel_accum = accum - pixels

        if pixels:
            if not self.scroll_pixels(dy=-pixels):
                self.scroll_pixels(dx=-pixels)

        return "break"

    def horizontal_scroll(self, event):

        if self._native_scrollbar_event(event):
            return

        if not self.pointer_is_inside():
            return

        delta = getattr(event, "delta", 0)
        if not delta:
            return "break"

        accum = self._wheel_accum + delta * 0.6
        pixels = int(accum)
        self._wheel_accum = accum - pixels

        if pixels:
            self.scroll_pixels(dx=-pixels)

        return "break"

    def mouse_scroll_linux(self, event):

        if self._native_scrollbar_event(event):
            return

        if not self.pointer_is_inside():
            return

        direction = -1 if event.num == 4 else 1

        self.scroll_pixels(dy=direction * 72)

        return "break"

    def touchpad_scroll(self, event):
        # Tk 9 sends laptop two-finger scrolling as <TouchpadScroll>; the
        # pixel deltas are packed into one int (dx high word, dy low word).
        if self._native_scrollbar_event(event):
            return

        if not self.pointer_is_inside():
            return

        try:
            packed = int(getattr(event, "delta", 0) or 0)
        except (TypeError, ValueError):
            return "break"

        dx = packed >> 16
        low = packed & 0xFFFF
        dy = low if low < 0x8000 else low - 0x10000

        if dy:
            self.scroll_pixels(dy=-dy)
        if dx:
            self.scroll_pixels(dx=-dx)

        return "break"

    def keyboard_scroll(self, event):

        if not self.pointer_is_inside():
            return

        focused = self.focus_get()

        if focused is not None:

            widget_type = focused.winfo_class()

            if widget_type in (
                "Entry",
                "Text",
                "Listbox",
                "TEntry",
                "TCombobox",
                "Combobox"
            ):
                return

        if event.keysym == "Up":
            self.scroll_pixels(dy=-48)

        elif event.keysym == "Down":
            self.scroll_pixels(dy=48)

        elif event.keysym == "Left":
            self.scroll_pixels(dx=-48)

        elif event.keysym == "Right":
            self.scroll_pixels(dx=48)

        elif event.keysym == "Prior":
            self.canvas.yview_scroll(-1, "pages")

        elif event.keysym == "Next":
            self.canvas.yview_scroll(1, "pages")

        elif event.keysym == "Home":
            self.canvas.yview_moveto(0)

        elif event.keysym == "End":
            self.canvas.yview_moveto(1)

        else:
            return

        return "break"


class AdminPage(tk.Frame):

    def __init__(self, parent, username, on_logout=None, palette=None,
                 on_brand_changed=None, on_avatar_changed=None):

        global BG, CARD, WHITE, MUTED, BORDER

        if palette:
            BG = palette.get("BG", BG)
            CARD = palette.get("CARD", CARD)
            WHITE = palette.get("WHITE", WHITE)
            MUTED = palette.get("MUTED", MUTED)
            BORDER = palette.get("BORDER", BORDER)

        super().__init__(parent, bg=BG)

        self.is_light = bool(palette and palette.get("BG") == "#F1F5F9")
        self.username = username
        self.on_logout = on_logout
        self.on_brand_changed = on_brand_changed
        self.on_avatar_changed = on_avatar_changed

        self.admin_data = get_admin(username) or {}
        self.role = self.admin_data.get("role") or "admin"

        self.selected_file = tk.StringVar()
        self.material_type = tk.StringVar(value="exam")

        self.students_tab = None
        self.student_cards = []
        self.selected_student_ids = set()
        self.header_avatar_holder = None
        self.quiz_questions_cache = []
        self.quiz_result_records = []
        self.overview_stat_cards = []
        self._stat_anim_job = None

        self.pack(fill="both", expand=True)
        self.build_interface()

    def heading(self, parent, title):
        tk.Label(
            parent,
            text=title,
            font=app_font(20, "bold"),
            fg=WHITE,
            bg=BG
        ).pack(anchor="w", pady=(0, 15))

    def select_tab(self, title):
        target = str(title or "").strip().strip("•").strip().lower()
        if not target:
            return False
        for tab_id in self.notebook.tabs():
            label = str(self.notebook.tab(tab_id, "text")).strip().lower()
            if label == target:
                self.notebook.select(tab_id)
                return True
        return False

    def bind_list_controls(self, listbox):
        """Enable Ctrl+A select-all, mouse wheel and 4-arrow scrolling."""

        def select_all(event=None):
            listbox.selection_set(0, "end")
            return "break"

        wheel_accum = [0.0]

        def mouse_wheel(event):
            delta = getattr(event, "delta", 0)
            if delta:
                # 3 lines per full wheel notch; fine touchpad deltas accumulate.
                accum = wheel_accum[0] + delta * 0.025
                lines = int(accum)
                wheel_accum[0] = accum - lines
                if lines:
                    listbox.yview_scroll(-lines, "units")
            return "break"

        def linux_wheel(event):
            listbox.yview_scroll(
                -3 if event.num == 4 else 3,
                "units"
            )
            return "break"

        def keyboard_scroll(event):
            actions = {
                "Up": lambda: listbox.yview_scroll(-1, "units"),
                "Down": lambda: listbox.yview_scroll(1, "units"),
                "Left": lambda: listbox.xview_scroll(-2, "units"),
                "Right": lambda: listbox.xview_scroll(2, "units"),
                "Prior": lambda: listbox.yview_scroll(-1, "pages"),
                "Next": lambda: listbox.yview_scroll(1, "pages"),
                "Home": lambda: listbox.yview_moveto(0),
                "End": lambda: listbox.yview_moveto(1)
            }

            action = actions.get(event.keysym)

            if action:
                action()

            return "break"

        listbox.bind("<Control-a>", select_all)
        listbox.bind("<Control-A>", select_all)
        listbox.bind("<MouseWheel>", mouse_wheel)
        listbox.bind("<Button-4>", linux_wheel)
        listbox.bind("<Button-5>", linux_wheel)

        for key in (
            "<Up>", "<Down>", "<Left>", "<Right>",
            "<Prior>", "<Next>", "<Home>", "<End>"
        ):
            listbox.bind(key, keyboard_scroll)


    
    def build_interface(self):

        banner = tk.Frame(
            self,
            bg=CARD,
            highlightthickness=1,
            highlightbackground=BORDER
        )
        banner.pack(fill="x", padx=25, pady=(18, 8))

        accent_line = tk.Frame(banner, bg="#7950E8", height=4)
        accent_line.pack(fill="x", side="top")

        header = tk.Frame(banner, bg=CARD, padx=22, pady=14)
        header.pack(fill="x")

        title_block = tk.Frame(header, bg=CARD)
        title_block.pack(side="left")

        tk.Label(
            title_block,
            text="✦  ADMIN CONTROL CENTER",
            font=app_font(21, "bold"),
            fg=WHITE,
            bg=CARD
        ).pack(anchor="w")

        role_name = (
            "SUPER ADMIN"
            if self.role == "super_admin"
            else "ADMIN"
        )

        tk.Label(
            title_block,
            text=f"NECTA BOX PRO  •  {role_name}  •  {self.username}",
            font=app_font(8, "bold"),
            fg=ACCENT,
            bg=CARD
        ).pack(anchor="w", pady=(2, 0))

        logout_btn = glowing_button(
            header,
            text="LOGOUT",
            command=self.on_logout,
            width=135,
            color="#E54865"
        )
        logout_btn.pack(side="right", padx=(12, 0))

        self.header_avatar_holder = tk.Frame(header, bg=CARD)
        self.header_avatar_holder.pack(side="right", padx=(14, 0))
        self.refresh_header_avatar()

        self.notebook = tb.Notebook(
            self,
            bootstyle="default"
        )

        self.notebook.pack(
            fill="both",
            expand=True,
            padx=25,
            pady=(8, 16)
        )

        # Create scrollable tabs
        self.overview_tab = self.make_tab("Overview")
        self.materials_tab = self.make_tab("Materials")
        self.upload_tab = self.make_tab("Upload")
        self.students_tab = self.make_tab("Students")
        self.quizzes_tab = self.make_tab("Quizzes")
        self.announcements_tab = self.make_tab("Announcements")
        self.admins_tab = self.make_tab("Manage Admins")
        self.password_tab = self.make_tab("Password")
        self.logs_tab = self.make_tab("Activity Logs")
        self.branding_tab = self.make_tab("Branding")
        self.cloud_tab = self.make_tab("Cloud Sync")

        # Build tab contents
        self.build_overview()
        self.build_materials()
        self.build_upload()
        self.build_students()
        self.build_quizzes()
        self.build_announcements()
        self.build_admins()
        self.build_password()
        self.build_logs()
        self.build_branding()
        self.build_cloud_sync()

    def refresh_header_avatar(self):
        holder = self.header_avatar_holder

        if holder is None:
            return

        try:
            if not holder.winfo_exists():
                return
        except Exception:
            return

        for child in holder.winfo_children():
            child.destroy()

        try:
            self.admin_data = get_admin(self.username) or self.admin_data or {}
        except Exception:
            pass

        display_name = (
            self.admin_data.get("nickname")
            or self.username
        )

        avatar_widget(
            holder,
            display_name,
            self.admin_data.get("profile_picture") or "",
            size=48,
            bg=CARD
        ).pack(side="left")

        info = tk.Frame(holder, bg=CARD)
        info.pack(side="left", padx=(10, 0))

        tk.Label(
            info,
            text=display_name,
            font=app_font(11, "bold"),
            fg=WHITE,
            bg=CARD
        ).pack(anchor="e")

        tk.Label(
            info,
            text=(
                "Super Administrator"
                if self.role == "super_admin"
                else "Administrator"
            ),
            font=app_font(8, "bold"),
            fg=ACCENT,
            bg=CARD
        ).pack(anchor="e")


    def make_tab(self, title):

        tab = ScrollableTab(
            self.notebook,
            bg=BG,
            padx=22,
            pady=22
        )

        self.notebook.add(
            tab,
            text=f"  {title}  "
        )

        return tab.content

    def open_tab(self, title):
        self.select_tab(title)

    def input_bg(self):
        return "#EEF2F7" if getattr(self, "is_light", False) else "#111B2D"

    # =================================
    # OVERVIEW TAB
    # =================================

    def make_section_card(self, title, subtitle=None):
        card = tk.Frame(
            self.overview_tab,
            bg=CARD,
            highlightthickness=1,
            highlightbackground=BORDER
        )
        card.pack(fill="x", pady=8)

        head = tk.Frame(card, bg=CARD)
        head.pack(fill="x", padx=16, pady=(12, 6))

        tk.Label(
            head,
            text=title,
            font=app_font(12, "bold"),
            fg=ACCENT,
            bg=CARD
        ).pack(side="left")

        if subtitle:
            tk.Label(
                head,
                text=subtitle,
                font=app_font(8),
                fg=MUTED,
                bg=CARD
            ).pack(side="right")

        body = tk.Frame(card, bg=CARD)
        body.pack(fill="x", padx=16, pady=(0, 12))

        return body

    @staticmethod
    def blend_hex(color_a, color_b, ratio):
        ratio = max(0.0, min(1.0, float(ratio)))
        try:
            a = tuple(int(color_a[index:index + 2], 16) for index in (1, 3, 5))
            b = tuple(int(color_b[index:index + 2], 16) for index in (1, 3, 5))
            return "#%02x%02x%02x" % tuple(
                int(round(a[i] + (b[i] - a[i]) * ratio)) for i in range(3)
            )
        except Exception:
            return color_b

    def draw_stat_card(self, state):
        card = state["card"]

        try:
            if not card.winfo_exists():
                return
            width = int(card.winfo_width())
        except Exception:
            return

        if width <= 1:
            width = int(float(card.cget("width")))
        height = int(float(card.cget("height")))

        accent = state["accent"]
        hovered = state["hover"]
        flash = max(0.0, min(1.0, state["flash"]))
        phase = state["phase"]

        card.delete("all")

        lift = 2 if hovered else 0
        top = 2 - lift
        bottom = height - 3 - lift
        panel_fill = "#26354F" if (hovered and not self.is_light) else CARD
        if hovered:
            panel_outline = accent
        elif flash > 0.05:
            panel_outline = self.blend_hex(BORDER, accent, flash)
        else:
            panel_outline = BORDER

        card.create_polygon(
            rounded_points(4, top + 5, width - 1, bottom + 4, 18),
            smooth=True,
            splinesteps=24,
            fill="#D7E0EE" if self.is_light else "#070C18",
            outline=""
        )
        card.create_polygon(
            rounded_points(2, top, width - 3, bottom, 18),
            smooth=True,
            splinesteps=24,
            fill=panel_fill,
            outline=panel_outline,
            width=2 if hovered else 1
        )
        # Glass glare + top gloss highlight
        card.create_polygon(
            rounded_points(
                8, top + 5, width - 9, top + (bottom - top) // 2 + 6, 14
            ),
            smooth=True,
            splinesteps=24,
            fill=self.blend_hex(
                panel_fill, accent, 0.22 if hovered else 0.14
            ),
            outline=""
        )
        card.create_line(
            20, top + 4, width - 20, top + 4,
            fill=self.blend_hex(panel_fill, "#FFFFFF", 0.34),
            width=1
        )
        card.create_polygon(
            rounded_points(2, top, 11, bottom, 5),
            smooth=True,
            splinesteps=12,
            fill=accent,
            outline=accent
        )

        radius = 22 if hovered else 19
        center_x = width - 42 - (4 if hovered else 0)
        center_y = top + 30

        ripple = (math.sin(phase) + 1) / 2
        ripple_radius = radius + 3 + ripple * 9
        card.create_oval(
            center_x - ripple_radius,
            center_y - ripple_radius,
            center_x + ripple_radius,
            center_y + ripple_radius,
            outline=self.blend_hex(accent, panel_fill, 0.35 + ripple * 0.55),
            width=2
        )
        card.create_oval(
            center_x - radius,
            center_y - radius,
            center_x + radius,
            center_y + radius,
            fill=accent,
            outline=""
        )
        card.create_text(
            center_x, center_y,
            text=state["symbol"],
            fill="#FFFFFF",
            font=("Segoe UI Symbol", 14, "bold")
        )

        card.create_text(
            22, top + 31,
            anchor="w",
            text=str(int(round(state["shown"]))),
            fill=self.blend_hex(WHITE, accent, flash),
            font=app_font(20, "bold")
        )
        card.create_text(
            22, top + 69,
            anchor="w",
            text=state["title"],
            fill=accent if hovered else MUTED,
            font=app_font(8, "bold")
        )

    def set_stat_hover(self, state, hovered):
        state["hover"] = bool(hovered)
        try:
            state["card"].configure(cursor="hand2" if hovered else "")
        except Exception:
            pass
        self.draw_stat_card(state)

    def ensure_stat_animation(self):
        if self._stat_anim_job is not None:
            return
        try:
            self._stat_anim_job = self.overview_tab.after(
                50, self._tick_stat_animation
            )
        except Exception:
            self._stat_anim_job = None

    def _tick_stat_animation(self):
        self._stat_anim_job = None

        try:
            if not self.overview_tab.winfo_exists():
                return
            visible = bool(self.overview_tab.winfo_viewable())
        except Exception:
            return

        active = False

        for state in self.overview_stat_cards:
            if state.get("dead"):
                continue

            card = state["card"]

            try:
                if not card.winfo_exists():
                    state["dead"] = True
                    continue
            except Exception:
                state["dead"] = True
                continue

            active = True

            if not visible:
                continue

            difference = state["target"] - state["shown"]

            if abs(difference) > 0.01:
                state["shown"] += difference * 0.24
                if abs(state["target"] - state["shown"]) < 0.06:
                    state["shown"] = float(state["target"])
            else:
                state["shown"] = float(state["target"])

            if state["flash"] > 0.01:
                state["flash"] *= 0.88
            else:
                state["flash"] = 0.0

            state["phase"] += 0.11
            if state["phase"] > math.pi * 2:
                state["phase"] -= math.pi * 2

            self.draw_stat_card(state)

        if active:
            try:
                delay = 50 if visible else 400
                self._stat_anim_job = self.overview_tab.after(
                    delay, self._tick_stat_animation
                )
            except Exception:
                self._stat_anim_job = None

    def build_overview(self):

        self.heading(
            self.overview_tab,
            "OVERVIEW"
        )

        tk.Label(
            self.overview_tab,
            text=(
                "Live snapshot of NECTA BOX PRO: students online, library size, "
                "quiz questions and recent system activity."
            ),
            font=app_font(10),
            fg=MUTED,
            bg=BG,
            wraplength=860,
            justify="left"
        ).pack(anchor="w", pady=(0, 10))

        actions = tk.Frame(self.overview_tab, bg=BG)
        actions.pack(fill="x", pady=(0, 10))

        glowing_button(
            actions,
            "↻  REFRESH OVERVIEW",
            self.refresh_overview,
            width=215,
            color="#2563EB"
        ).pack(side="left", padx=(0, 10))

        glowing_button(
            actions,
            "👥  OPEN STUDENTS",
            lambda: self.open_tab("Students"),
            width=200,
            color="#7950E8"
        ).pack(side="left", padx=(0, 10))

        glowing_button(
            actions,
            "📝  OPEN QUIZZES",
            lambda: self.open_tab("Quizzes"),
            width=195,
            color="#168653"
        ).pack(side="left", padx=(0, 10))

        glowing_button(
            actions,
            "🎨  BRANDING",
            lambda: self.open_tab("Branding"),
            width=165,
            color="#B7791F"
        ).pack(side="left")

        self.overview_stat_cards = []

        stats_grid = tk.Frame(self.overview_tab, bg=BG)
        stats_grid.pack(fill="x", pady=(0, 8))

        for column in range(4):
            stats_grid.columnconfigure(column, weight=1, uniform="overview_stat")

        card_defs = [
            ("TOTAL STUDENTS", "👥", "#7950E8", "Students"),
            ("ONLINE NOW", "●", "#22C55E", "Students"),
            ("BLOCKED STUDENTS", "⛔", "#EF4444", "Students"),
            ("MATERIALS", "▤", "#2389FF", "Materials"),
            ("QUIZ QUESTIONS", "📝", "#F3980B", "Quizzes"),
            ("QUIZ ATTEMPTS", "★", "#DB2777", "Quizzes"),
            ("ANNOUNCEMENTS", "📢", "#0EA5C9", "Announcements"),
            ("ADMINS ONLINE", "🛡", "#0E9BBF", "Manage Admins"),
        ]

        for index, (title, symbol, accent, target_tab) in enumerate(card_defs):
            card = tk.Canvas(
                stats_grid,
                width=210,
                height=96,
                bg=BG,
                highlightthickness=0,
                bd=0
            )
            card.grid(
                row=index // 4,
                column=index % 4,
                padx=5,
                pady=5,
                sticky="ew"
            )
            state = {
                "card": card,
                "title": title,
                "symbol": symbol,
                "accent": accent,
                "tab": target_tab,
                "target": 0.0,
                "shown": 0.0,
                "flash": 0.0,
                "phase": index * 0.8,
                "hover": False,
                "dead": False
            }
            self.overview_stat_cards.append(state)
            card.bind(
                "<Enter>",
                lambda event, st=state: self.set_stat_hover(st, True)
            )
            card.bind(
                "<Leave>",
                lambda event, st=state: self.set_stat_hover(st, False)
            )
            card.bind(
                "<Button-1>",
                lambda event, st=state: self.open_tab(st["tab"])
            )

        self.overview_online_list = self.make_section_card(
            "●  STUDENTS ONLINE NOW",
            "auto refresh"
        )
        self.overview_joined_list = self.make_section_card(
            "🆕  RECENTLY ADDED STUDENTS  •  START DATES"
        )
        self.overview_activity_list = self.make_section_card(
            "✦  RECENT ADMIN ACTIVITY"
        )

        self.refresh_overview()

    def refresh_overview(self):

        try:
            students = get_students() or []
        except Exception:
            students = []

        try:
            materials = get_content() or []
        except Exception:
            materials = []

        try:
            quiz_summary = get_quiz_subject_summary() or []
        except Exception:
            quiz_summary = []

        try:
            quiz_attempts = len(get_all_quiz_results(limit=500) or [])
        except Exception:
            quiz_attempts = 0

        try:
            announcements_count = len(get_announcements() or [])
        except Exception:
            announcements_count = 0

        try:
            active_admins = [
                a for a in (get_admins() or []) if a.get("is_active")
            ]
        except Exception:
            active_admins = []

        admins_online = [
            a for a in active_admins
            if is_recently_online(a.get("last_seen"))
        ]

        online_students = [
            s for s in students
            if is_recently_online(s.get("last_seen"))
        ]
        blocked_count = sum(1 for s in students if s.get("is_blocked"))
        total_questions = sum(
            int(row["total_questions"] or 0)
            for row in quiz_summary
        )

        values = [
            len(students),
            len(online_students),
            blocked_count,
            len(materials),
            total_questions,
            quiz_attempts,
            announcements_count,
            len(admins_online)
        ]

        for state, value in zip(
            self.overview_stat_cards, values
        ):
            try:
                if not state["card"].winfo_exists():
                    continue
                new_target = float(value)
                if new_target != state["target"]:
                    state["flash"] = 1.0
                    state["target"] = new_target
                self.draw_stat_card(state)
            except Exception:
                pass

        self.ensure_stat_animation()

        # ONLINE STUDENTS
        for child in self.overview_online_list.winfo_children():
            child.destroy()

        if not online_students:
            tk.Label(
                self.overview_online_list,
                text="No students are online right now. They appear here as soon as they login.",
                font=app_font(9),
                fg=MUTED,
                bg=CARD
            ).pack(anchor="w", pady=4)
        else:
            for student in online_students[:6]:
                row = tk.Frame(self.overview_online_list, bg=CARD)
                row.pack(fill="x", pady=4)

                avatar_widget(
                    row,
                    student.get("full_name"),
                    student.get("profile_picture") or "",
                    size=36,
                    bg=CARD
                ).pack(side="left")

                info = tk.Frame(row, bg=CARD)
                info.pack(side="left", padx=(10, 0), fill="x", expand=True)

                tk.Label(
                    info,
                    text=student.get("full_name") or student.get("student_id"),
                    font=app_font(10, "bold"),
                    fg=WHITE,
                    bg=CARD
                ).pack(anchor="w")

                tk.Label(
                    info,
                    text=(
                        f'{student.get("student_id")}  •  '
                        f'{student.get("class_name") or "No class"}  •  '
                        f'last seen {friendly_time(student.get("last_seen"))}'
                    ),
                    font=app_font(8),
                    fg=MUTED,
                    bg=CARD
                ).pack(anchor="w")

                tk.Label(
                    row,
                    text="● ONLINE",
                    font=app_font(8, "bold"),
                    fg="#22C55E",
                    bg=CARD
                ).pack(side="right", padx=(8, 0))

        # RECENTLY ADDED STUDENTS
        for child in self.overview_joined_list.winfo_children():
            child.destroy()

        sorted_students = sorted(
            students,
            key=lambda s: str(s.get("date_created") or ""),
            reverse=True
        )

        if not sorted_students:
            tk.Label(
                self.overview_joined_list,
                text="No students registered yet.",
                font=app_font(9),
                fg=MUTED,
                bg=CARD
            ).pack(anchor="w", pady=4)
        else:
            for student in sorted_students[:5]:
                row = tk.Frame(self.overview_joined_list, bg=CARD)
                row.pack(fill="x", pady=3)

                tk.Label(
                    row,
                    text=f'👤  {student.get("full_name") or student.get("student_id")}',
                    font=app_font(10, "bold"),
                    fg=WHITE,
                    bg=CARD
                ).pack(side="left")

                tk.Label(
                    row,
                    text=(
                        f'  •  {student.get("student_id")}  •  '
                        f'{student.get("class_name") or "No class"}'
                    ),
                    font=app_font(9),
                    fg=MUTED,
                    bg=CARD
                ).pack(side="left")

                started = parse_timestamp(student.get("date_created"))
                started_text = (
                    started.strftime("%d %b %Y") if started else "Unknown"
                )

                tk.Label(
                    row,
                    text=f"STARTED: {started_text}",
                    font=app_font(8, "bold"),
                    fg=ACCENT,
                    bg=CARD
                ).pack(side="right")

        # RECENT ADMIN ACTIVITY
        for child in self.overview_activity_list.winfo_children():
            child.destroy()

        try:
            logs = get_admin_logs() or []
        except Exception:
            logs = []

        if not logs:
            tk.Label(
                self.overview_activity_list,
                text="No admin activity recorded yet.",
                font=app_font(9),
                fg=MUTED,
                bg=CARD
            ).pack(anchor="w", pady=4)
        else:
            for log in logs[:6]:
                row = tk.Frame(self.overview_activity_list, bg=CARD)
                row.pack(fill="x", pady=3)

                tk.Label(
                    row,
                    text=f'✦  {log.get("action")}',
                    font=app_font(9, "bold"),
                    fg=WHITE,
                    bg=CARD
                ).pack(side="left")

                tk.Label(
                    row,
                    text=f'  {log.get("details") or ""}  —  {log.get("username")}',
                    font=app_font(8),
                    fg=MUTED,
                    bg=CARD
                ).pack(side="left", fill="x", expand=True)

                tk.Label(
                    row,
                    text=friendly_time(log.get("action_date")),
                    font=app_font(8, "bold"),
                    fg=ACCENT,
                    bg=CARD
                ).pack(side="right")

    # =================================
    # QUIZZES TAB (PRACTICE EXAMS QUESTIONS)
    # =================================

    def build_quizzes(self):

        self.heading(
            self.quizzes_tab,
            "PRACTICE EXAMS — QUIZ QUESTIONS"
        )

        tk.Label(
            self.quizzes_tab,
            text=(
                "Add multiple-choice quiz questions for any subject and Form 1 – 4. "
                "Students answer them under Practice Exams and their marks are saved in My Results."
            ),
            font=app_font(10),
            fg=MUTED,
            bg=BG,
            wraplength=860,
            justify="left"
        ).pack(anchor="w", pady=(0, 10))

        form_card = tk.Frame(
            self.quizzes_tab,
            bg=CARD,
            padx=18,
            pady=16,
            highlightthickness=1,
            highlightbackground=BORDER
        )
        form_card.pack(fill="x", pady=(0, 12))

        tk.Label(
            form_card,
            text="✦  ADD NEW QUIZ QUESTION",
            font=app_font(13, "bold"),
            fg=ACCENT,
            bg=CARD
        ).pack(anchor="w", pady=(0, 12))

        self.quiz_subject_var = tk.StringVar(value=QUIZ_SUBJECTS[0])
        self.quiz_form_var = tk.StringVar(value="Form 1")
        self.quiz_correct_var = tk.StringVar(value="A")
        self.quiz_option_vars = [tk.StringVar() for _ in range(4)]
        self.quiz_explanation_var = tk.StringVar()

        top_row = tk.Frame(form_card, bg=CARD)
        top_row.pack(fill="x")

        subject_col = tk.Frame(top_row, bg=CARD)
        subject_col.pack(side="left", padx=(0, 14))

        tk.Label(
            subject_col,
            text="Subject",
            font=app_font(10, "bold"),
            fg=WHITE,
            bg=CARD
        ).pack(anchor="w", pady=(0, 4))

        rounded_dropdown(
            subject_col,
            self.quiz_subject_var,
            list(QUIZ_SUBJECTS),
            width=340,
            bg=CARD
        ).pack(anchor="w")

        form_col = tk.Frame(top_row, bg=CARD)
        form_col.pack(side="left")

        tk.Label(
            form_col,
            text="Form level",
            font=app_font(10, "bold"),
            fg=WHITE,
            bg=CARD
        ).pack(anchor="w", pady=(0, 4))

        rounded_dropdown(
            form_col,
            self.quiz_form_var,
            ["Form 1", "Form 2", "Form 3", "Form 4"],
            width=160,
            bg=CARD
        ).pack(anchor="w")

        tk.Label(
            form_card,
            text="Question",
            font=app_font(10, "bold"),
            fg=WHITE,
            bg=CARD
        ).pack(anchor="w", pady=(12, 4))

        self.quiz_question_text = tk.Text(
            form_card,
            height=3,
            bg=self.input_bg(),
            fg=WHITE,
            insertbackground=ACCENT,
            relief="flat",
            bd=0,
            font=app_font(10),
            wrap="word",
            highlightthickness=1,
            highlightbackground=BORDER,
            highlightcolor=ACCENT,
            padx=8,
            pady=6
        )
        self.quiz_question_text.pack(fill="x")

        options_frame = tk.Frame(form_card, bg=CARD)
        options_frame.pack(fill="x", pady=(10, 0))
        options_frame.columnconfigure(0, weight=1)
        options_frame.columnconfigure(1, weight=1)

        for index, letter in enumerate(["A", "B", "C", "D"]):
            cell = tk.Frame(options_frame, bg=CARD)
            cell.grid(
                row=index // 2,
                column=index % 2,
                sticky="ew",
                padx=(0, 12) if index % 2 == 0 else (0, 0),
                pady=(0, 8)
            )

            tk.Label(
                cell,
                text=f"Option {letter}",
                font=app_font(10, "bold"),
                fg=WHITE,
                bg=CARD
            ).pack(anchor="w", pady=(0, 4))

            tb.Entry(
                cell,
                textvariable=self.quiz_option_vars[index],
                font=app_font(10)
            ).pack(fill="x", ipady=5)

        last_row = tk.Frame(form_card, bg=CARD)
        last_row.pack(fill="x", pady=(4, 0))

        correct_col = tk.Frame(last_row, bg=CARD)
        correct_col.pack(side="left", padx=(0, 14))

        tk.Label(
            correct_col,
            text="Correct answer",
            font=app_font(10, "bold"),
            fg=WHITE,
            bg=CARD
        ).pack(anchor="w", pady=(0, 4))

        rounded_dropdown(
            correct_col,
            self.quiz_correct_var,
            ["A", "B", "C", "D"],
            width=130,
            bg=CARD
        ).pack(anchor="w")

        explanation_col = tk.Frame(last_row, bg=CARD)
        explanation_col.pack(side="left", fill="x", expand=True)

        tk.Label(
            explanation_col,
            text="Explanation (optional)",
            font=app_font(10, "bold"),
            fg=WHITE,
            bg=CARD
        ).pack(anchor="w", pady=(0, 4))

        tb.Entry(
            explanation_col,
            textvariable=self.quiz_explanation_var,
            font=app_font(10)
        ).pack(fill="x", ipady=5)

        quiz_buttons = tk.Frame(form_card, bg=CARD)
        quiz_buttons.pack(fill="x", pady=(14, 0))

        glowing_button(
            quiz_buttons,
            "＋  ADD QUESTION",
            self.add_quiz_question_action,
            width=215,
            color="#15803D"
        ).pack(side="left", padx=(0, 10))

        glowing_button(
            quiz_buttons,
            "🧹  CLEAR FORM",
            self.clear_quiz_form,
            width=180,
            color="#3B4A6B"
        ).pack(side="left", padx=(0, 10))

        glowing_button(
            quiz_buttons,
            "📊  QUIZ RESULTS",
            self.open_admin_quiz_results,
            width=195,
            color="#7950E8"
        ).pack(side="left")

        # QUESTION BANK CARD
        list_card = tk.Frame(
            self.quizzes_tab,
            bg=CARD,
            padx=18,
            pady=16,
            highlightthickness=1,
            highlightbackground=BORDER
        )
        list_card.pack(fill="both", expand=True, pady=(0, 8))

        tk.Label(
            list_card,
            text="✦  QUESTION BANK",
            font=app_font(13, "bold"),
            fg=ACCENT,
            bg=CARD
        ).pack(anchor="w", pady=(0, 10))

        filter_row = tk.Frame(list_card, bg=CARD)
        filter_row.pack(fill="x", pady=(0, 10))

        tk.Label(
            filter_row,
            text="Filter:",
            font=app_font(10, "bold"),
            fg=WHITE,
            bg=CARD
        ).pack(side="left", padx=(0, 8))

        self.quiz_filter_subject = tk.StringVar(value="All Subjects")
        self.quiz_filter_form = tk.StringVar(value="All Forms")

        rounded_dropdown(
            filter_row,
            self.quiz_filter_subject,
            ["All Subjects"] + list(QUIZ_SUBJECTS),
            width=250,
            bg=CARD,
            on_change=lambda _value=None: self.refresh_quiz_questions()
        ).pack(side="left", padx=(0, 10))

        rounded_dropdown(
            filter_row,
            self.quiz_filter_form,
            ["All Forms", "Form 1", "Form 2", "Form 3", "Form 4"],
            width=150,
            bg=CARD,
            on_change=lambda _value=None: self.refresh_quiz_questions()
        ).pack(side="left", padx=(0, 10))

        self.quiz_search_var = tk.StringVar()
        search_entry = tb.Entry(
            filter_row,
            textvariable=self.quiz_search_var,
            font=app_font(10)
        )
        search_entry.pack(side="left", fill="x", expand=True, ipady=5)

        self.quiz_count_label = tk.Label(
            list_card,
            text="",
            font=app_font(9, "bold"),
            fg=ACCENT,
            bg=CARD
        )
        self.quiz_count_label.pack(anchor="w", pady=(0, 6))

        list_frame = tk.Frame(list_card, bg=CARD)
        list_frame.pack(fill="both", expand=True)

        v_scroll = tb.Scrollbar(
            list_frame,
            orient="vertical",
            bootstyle="info-round"
        )
        v_scroll.pack(side="right", fill="y", padx=(5, 0))

        h_scroll = tb.Scrollbar(
            list_frame,
            orient="horizontal",
            bootstyle="primary-round"
        )
        h_scroll.pack(side="bottom", fill="x", pady=(5, 0))

        self.quiz_list = tk.Listbox(
            list_frame,
            bg=BG,
            fg=WHITE,
            selectbackground="#7950E8",
            selectforeground="#FFFFFF",
            selectmode="extended",
            font=app_font(10),
            height=9,
            relief="flat",
            borderwidth=0,
            highlightthickness=1,
            highlightbackground=BORDER,
            highlightcolor="#7950E8",
            activestyle="none",
            yscrollcommand=v_scroll.set,
            xscrollcommand=h_scroll.set
        )
        self.quiz_list.pack(side="left", fill="both", expand=True)

        v_scroll.configure(command=self.quiz_list.yview)
        h_scroll.configure(command=self.quiz_list.xview)

        self.bind_list_controls(self.quiz_list)

        quiz_list_buttons = tk.Frame(list_card, bg=CARD)
        quiz_list_buttons.pack(fill="x", pady=(12, 0))

        glowing_button(
            quiz_list_buttons,
            "↻  REFRESH",
            self.refresh_quiz_questions,
            width=150,
            color="#2563EB"
        ).pack(side="left", padx=(0, 10))

        glowing_button(
            quiz_list_buttons,
            "☑  SELECT ALL",
            lambda: self.quiz_list.selection_set(0, "end"),
            width=175,
            color="#7C3AED"
        ).pack(side="left", padx=(0, 10))

        glowing_button(
            quiz_list_buttons,
            "✕  DELETE SELECTED",
            self.delete_selected_quiz_questions,
            width=215,
            color="#7F1D1D"
        ).pack(side="left")

        self.quiz_search_var.trace_add(
            "write",
            lambda *_: self.refresh_quiz_questions()
        )

        self.quiz_visible_ids = []
        self.refresh_quiz_questions()

    def clear_quiz_form(self):
        self.quiz_question_text.delete("1.0", "end")
        for variable in self.quiz_option_vars:
            variable.set("")
        self.quiz_explanation_var.set("")
        self.quiz_correct_var.set("A")

    def add_quiz_question_action(self):
        question = self.quiz_question_text.get("1.0", "end").strip()
        options = [variable.get().strip() for variable in self.quiz_option_vars]

        if len(question) < 4:
            messagebox.showwarning(
                "Quiz Question",
                "Enter the question text first."
            )
            return

        if any(not option for option in options):
            messagebox.showwarning(
                "Quiz Question",
                "All four options (A, B, C, D) are required."
            )
            return

        form_level = int(self.quiz_form_var.get().split()[-1])

        try:
            add_quiz_question(
                self.quiz_subject_var.get(),
                form_level,
                question,
                options[0],
                options[1],
                options[2],
                options[3],
                self.quiz_correct_var.get(),
                self.quiz_explanation_var.get().strip()
            )
        except Exception as error:
            messagebox.showerror("Quiz Question", str(error))
            return

        self.clear_quiz_form()
        self.refresh_quiz_questions()

        try:
            self.refresh_overview()
        except Exception:
            pass

        messagebox.showinfo(
            "Quiz Question",
            "Question added successfully.\nStudents can now see it in Practice Exams."
        )

    def refresh_quiz_questions(self):
        if not hasattr(self, "quiz_list"):
            return

        try:
            questions = get_quiz_questions() or []
        except Exception as error:
            print("QUIZ LOAD ERROR:", error)
            questions = []

        subject_filter = self.quiz_filter_subject.get().strip()
        form_filter = self.quiz_filter_form.get().strip()
        search_text = self.quiz_search_var.get().strip().lower()

        form_level = None
        if form_filter.startswith("Form "):
            try:
                form_level = int(form_filter.split()[-1])
            except ValueError:
                form_level = None

        self.quiz_list.delete(0, "end")
        self.quiz_visible_ids = []
        self.quiz_visible_records = []

        for question in questions:
            if subject_filter != "All Subjects":
                if str(question.get("subject", "")).strip().lower() != subject_filter.lower():
                    continue

            if form_level is not None:
                if int(question.get("form_level") or 0) != form_level:
                    continue

            text_line = (
                f'[{question.get("subject")} • Form {question.get("form_level")}]  '
                f'{str(question.get("question") or "").strip()}  '
                f'(Ans: {question.get("correct_option")})'
            )

            if search_text and search_text not in text_line.lower():
                continue

            self.quiz_visible_ids.append(question.get("id"))
            self.quiz_visible_records.append(question)
            self.quiz_list.insert("end", text_line)

        if hasattr(self, "quiz_count_label"):
            self.quiz_count_label.config(
                text=(
                    f"{len(self.quiz_visible_ids)} question(s) shown  •  "
                    f"{len(questions)} total in bank"
                )
            )

    def delete_selected_quiz_questions(self):
        selected = self.quiz_list.curselection()

        if not selected:
            messagebox.showwarning(
                "Quiz Questions",
                "Select at least one question to delete."
            )
            return

        selected_ids = [
            self.quiz_visible_ids[index]
            for index in selected
            if index < len(self.quiz_visible_ids)
        ]

        if not messagebox.askyesno(
            "Delete Questions",
            (
                "Delete this quiz question?"
                if len(selected_ids) == 1
                else f"Delete these {len(selected_ids)} quiz questions?"
            )
        ):
            return

        try:
            delete_quiz_questions(selected_ids)
        except Exception as error:
            messagebox.showerror("Quiz Questions", str(error))
            return

        self.refresh_quiz_questions()

        try:
            self.refresh_overview()
        except Exception:
            pass

        messagebox.showinfo(
            "Quiz Questions",
            f"{len(selected_ids)} question(s) deleted."
        )

    def open_admin_quiz_results(self):
        try:
            results = get_all_quiz_results(limit=100) or []
        except Exception as error:
            messagebox.showerror("Quiz Results", str(error))
            return

        self.quiz_result_records = results

        window = tk.Toplevel(self)
        window.title("QUIZ RESULTS — NECTA BOX PRO")
        window.geometry("860x560")
        window.configure(bg=BG)
        window.transient(self.winfo_toplevel())

        try:
            window.iconbitmap(branding.APP_ICON_ICO)
        except Exception:
            pass

        tk.Label(
            window,
            text="📊  STUDENT QUIZ RESULTS",
            font=app_font(17, "bold"),
            fg=WHITE,
            bg=BG
        ).pack(anchor="w", padx=20, pady=(16, 2))

        tk.Label(
            window,
            text="Latest 100 attempts from all students.",
            font=app_font(9),
            fg=MUTED,
            bg=BG
        ).pack(anchor="w", padx=20, pady=(0, 10))

        frame = tk.Frame(window, bg=BG)
        frame.pack(fill="both", expand=True, padx=20, pady=(0, 16))

        scrollbar = tb.Scrollbar(
            frame,
            orient="vertical",
            bootstyle="info-round"
        )
        scrollbar.pack(side="right", fill="y")

        results_list = tk.Listbox(
            frame,
            bg=CARD,
            fg=WHITE,
            selectbackground="#7950E8",
            selectforeground="#FFFFFF",
            font=app_font(10),
            relief="flat",
            borderwidth=0,
            highlightthickness=1,
            highlightbackground=BORDER,
            activestyle="none",
            yscrollcommand=scrollbar.set
        )
        results_list.pack(side="left", fill="both", expand=True)
        scrollbar.configure(command=results_list.yview)

        if not results:
            results_list.insert(
                "end",
                "No quiz attempts recorded yet."
            )
        else:
            for row in results:
                results_list.insert(
                    "end",
                    f'{row.get("date_taken")}  |  '
                    f'{row.get("full_name") or row.get("student_id")} '
                    f'({row.get("student_id")})  |  '
                    f'{row.get("subject")} • Form {row.get("form_level")}  |  '
                    f'{row.get("score")}/{row.get("total")}  •  '
                    f'{row.get("percentage")}%'
                )

        self.bind_list_controls(results_list)

    # =================================
    # BRANDING TAB (LOGO + ADMIN PICTURE)
    # =================================

    def build_branding(self):

        self.heading(
            self.branding_tab,
            "LOGO & BRANDING"
        )

        tk.Label(
            self.branding_tab,
            text=(
                "Change the application logo and your admin profile picture. "
                "The same logo is used in the taskbar, desktop icon, splash screen, "
                "login screen, sidebar, notifications and video end screen."
            ),
            font=app_font(10),
            fg=MUTED,
            bg=BG,
            wraplength=860,
            justify="left"
        ).pack(anchor="w", pady=(0, 12))

        # APPLICATION LOGO CARD
        logo_card = tk.Frame(
            self.branding_tab,
            bg=CARD,
            padx=18,
            pady=16,
            highlightthickness=1,
            highlightbackground=BORDER
        )
        logo_card.pack(fill="x", pady=(0, 12))

        tk.Label(
            logo_card,
            text="✦  APPLICATION LOGO",
            font=app_font(13, "bold"),
            fg=ACCENT,
            bg=CARD
        ).pack(anchor="w", pady=(0, 10))

        logo_row = tk.Frame(logo_card, bg=CARD)
        logo_row.pack(fill="x")

        self.brand_logo_preview_holder = tk.Frame(
            logo_row,
            bg=CARD,
            width=112,
            height=112
        )
        self.brand_logo_preview_holder.pack(side="left", padx=(0, 18))
        self.brand_logo_preview_holder.pack_propagate(False)

        logo_info = tk.Frame(logo_row, bg=CARD)
        logo_info.pack(side="left", fill="x", expand=True)

        tk.Label(
            logo_info,
            text="Current logo file",
            font=app_font(10, "bold"),
            fg=WHITE,
            bg=CARD
        ).pack(anchor="w")

        self.brand_logo_path_label = tk.Label(
            logo_info,
            text="",
            font=app_font(9),
            fg=MUTED,
            bg=CARD,
            wraplength=560,
            justify="left"
        )
        self.brand_logo_path_label.pack(anchor="w", pady=(2, 12))

        logo_buttons = tk.Frame(logo_info, bg=CARD)
        logo_buttons.pack(anchor="w")

        glowing_button(
            logo_buttons,
            "🖼  CHANGE APP LOGO",
            self.change_app_logo,
            width=225,
            color="#7950E8"
        ).pack(side="left", padx=(0, 10))

        glowing_button(
            logo_buttons,
            "↺  RESET TO DEFAULT",
            self.reset_app_logo,
            width=210,
            color="#3B4A6B"
        ).pack(side="left")

        tk.Label(
            logo_info,
            text="Recommended: square PNG image, at least 256 x 256 pixels.",
            font=app_font(8),
            fg=MUTED,
            bg=CARD
        ).pack(anchor="w", pady=(10, 0))

        # ADMIN PROFILE PICTURE CARD
        profile_card = tk.Frame(
            self.branding_tab,
            bg=CARD,
            padx=18,
            pady=16,
            highlightthickness=1,
            highlightbackground=BORDER
        )
        profile_card.pack(fill="x", pady=(0, 12))

        tk.Label(
            profile_card,
            text="👤  MY ADMIN PROFILE PICTURE",
            font=app_font(13, "bold"),
            fg=ACCENT,
            bg=CARD
        ).pack(anchor="w", pady=(0, 10))

        profile_row = tk.Frame(profile_card, bg=CARD)
        profile_row.pack(fill="x")

        self.brand_avatar_preview_holder = tk.Frame(
            profile_row,
            bg=CARD,
            width=112,
            height=112
        )
        self.brand_avatar_preview_holder.pack(side="left", padx=(0, 18))
        self.brand_avatar_preview_holder.pack_propagate(False)

        profile_info = tk.Frame(profile_row, bg=CARD)
        profile_info.pack(side="left", fill="x", expand=True)

        tk.Label(
            profile_info,
            text="This picture appears in the top-right profile chip and in the admin panel.",
            font=app_font(9),
            fg=MUTED,
            bg=CARD,
            wraplength=560,
            justify="left"
        ).pack(anchor="w", pady=(0, 12))

        profile_buttons = tk.Frame(profile_info, bg=CARD)
        profile_buttons.pack(anchor="w")

        glowing_button(
            profile_buttons,
            "📷  CHANGE PROFILE PICTURE",
            self.change_admin_picture,
            width=265,
            color="#168653"
        ).pack(side="left", padx=(0, 10))

        glowing_button(
            profile_buttons,
            "🗑  REMOVE PICTURE",
            self.remove_admin_picture,
            width=200,
            color="#7F1D1D"
        ).pack(side="left")

        self.refresh_branding_previews()

    def refresh_branding_previews(self):

        try:
            if not self.brand_logo_preview_holder.winfo_exists():
                return
        except Exception:
            return

        for child in self.brand_logo_preview_holder.winfo_children():
            child.destroy()

        logo_photo = get_logo_photo(104, True, master=self.brand_logo_preview_holder)

        if logo_photo is not None:
            logo_label = tk.Label(
                self.brand_logo_preview_holder,
                image=logo_photo,
                bg=CARD,
                bd=0
            )
            logo_label.image = logo_photo
            logo_label.pack()
        else:
            tk.Label(
                self.brand_logo_preview_holder,
                text="✦",
                font=("Segoe UI Symbol", 40, "bold"),
                fg=ACCENT,
                bg=CARD
            ).pack()

        try:
            path = get_logo_path() or ""
            name = os.path.basename(path) if path else "No logo file found"
            self.brand_logo_path_label.config(text=name)
        except Exception:
            pass

        for child in self.brand_avatar_preview_holder.winfo_children():
            child.destroy()

        try:
            self.admin_data = get_admin(self.username) or self.admin_data or {}
        except Exception:
            pass

        display_name = self.admin_data.get("nickname") or self.username

        avatar_widget(
            self.brand_avatar_preview_holder,
            display_name,
            self.admin_data.get("profile_picture") or "",
            size=104,
            bg=CARD
        ).pack()

    def apply_brand_change(self):
        try:
            self.winfo_toplevel().iconbitmap(branding.APP_ICON_ICO)
        except Exception:
            pass

        if callable(self.on_brand_changed):
            try:
                self.on_brand_changed()
            except Exception as error:
                print("BRAND CALLBACK ERROR:", error)
        else:
            try:
                import __main__
                for function_name in (
                    "refresh_all_window_icons",
                    "refresh_sidebar_brand_logo"
                ):
                    function = getattr(__main__, function_name, None)
                    if callable(function):
                        function()
            except Exception:
                pass

    def change_app_logo(self):
        path = filedialog.askopenfilename(
            title="Choose a new app logo",
            filetypes=[
                ("Image files", "*.png *.jpg *.jpeg *.bmp *.webp *.gif"),
                ("All files", "*.*")
            ]
        )

        if not path:
            return

        try:
            branding.set_custom_logo(path)
        except Exception as error:
            messagebox.showerror(
                "App Logo",
                f"Could not change the logo:\n{error}"
            )
            return

        self.apply_brand_change()
        self.refresh_branding_previews()

        messagebox.showinfo(
            "App Logo",
            "App logo updated successfully.\nThe new logo is now used everywhere in the app."
        )

    def reset_app_logo(self):
        if not messagebox.askyesno(
            "Reset Logo",
            "Restore the default NECTA BOX PRO logo?"
        ):
            return

        try:
            branding.reset_custom_logo()
        except Exception as error:
            messagebox.showerror("App Logo", str(error))
            return

        self.apply_brand_change()
        self.refresh_branding_previews()

        messagebox.showinfo(
            "App Logo",
            "Default NECTA BOX PRO logo restored."
        )

    def change_admin_picture(self):
        path = filedialog.askopenfilename(
            title="Choose your profile picture",
            filetypes=[
                ("Image files", "*.png *.jpg *.jpeg *.bmp *.webp *.gif"),
                ("All files", "*.*")
            ]
        )

        if not path:
            return

        try:
            saved_path = save_avatar_file(path, "admin", self.username)
            set_admin_profile_picture(self.username, saved_path)
            log_admin_action(
                self.username,
                "UPDATE PROFILE PICTURE",
                "Changed admin profile picture"
            )
        except Exception as error:
            messagebox.showerror("Profile Picture", str(error))
            return

        self.after_admin_avatar_changed()
        messagebox.showinfo("Profile Picture", "Profile picture updated successfully.")

    def remove_admin_picture(self):
        if not messagebox.askyesno(
            "Profile Picture",
            "Remove your profile picture?"
        ):
            return

        try:
            set_admin_profile_picture(self.username, "")
        except Exception as error:
            messagebox.showerror("Profile Picture", str(error))
            return

        self.after_admin_avatar_changed()

    def after_admin_avatar_changed(self):
        try:
            self.admin_data = get_admin(self.username) or self.admin_data or {}
        except Exception:
            pass

        self.refresh_header_avatar()

        try:
            self.refresh_branding_previews()
        except Exception:
            pass

        if callable(self.on_avatar_changed):
            try:
                self.on_avatar_changed()
            except Exception as error:
                print("AVATAR CALLBACK ERROR:", error)


    # ACTIVITY LOGS - PREMIUM UI

    def build_logs(self):

        self.heading(
            self.logs_tab,
            "ADMIN ACTIVITY LOGS"
        )

        card = tk.Frame(
            self.logs_tab,
            bg=CARD,
            padx=18,
            pady=18,
            highlightthickness=1,
            highlightbackground=MUTED
        )
        card.pack(fill="both", expand=True, pady=10)

        tk.Label(
            card,
            text="✦  SYSTEM ACTIVITY HISTORY",
            font=app_font(13, "bold"),
            fg="#35E8FF",
            bg=CARD
        ).pack(anchor="w", pady=(0, 14))

        # PREMIUM SEARCH BAR
        self.log_search_var = tk.StringVar()

        search_frame = tk.Frame(
            card,
            bg="#111B2D",
            highlightthickness=1,
            highlightbackground="#35E8FF",
            highlightcolor="#35E8FF"
        )
        search_frame.pack(
            fill="x",
            pady=(0, 12),
            ipady=3
        )

        search_icon_widget(
            search_frame,
            "#111B2D",
            "#35E8FF",
            26
        ).pack(side="left", padx=(14, 8))

        self.log_search_entry = tk.Entry(
            search_frame,
            textvariable=self.log_search_var,
            bg="#111B2D",
            fg=WHITE,
            insertbackground="#35E8FF",
            relief="flat",
            bd=0,
            font=app_font(11)
        )
        self.log_search_entry.pack(
            side="left",
            fill="both",
            expand=True,
            padx=(0, 12),
            pady=12
        )

        # LIVE SEARCH
        self.log_search_var.trace_add(
            "write",
            lambda *_: self.refresh_logs()
        )

        # LOG LIST FRAME
        list_frame = tk.Frame(card, bg=CARD)
        list_frame.pack(fill="both", expand=True)

        v_scroll = tb.Scrollbar(
            list_frame,
            orient="vertical",
            bootstyle="info-round"
        )
        v_scroll.pack(side="right", fill="y", padx=(5, 0))

        h_scroll = tb.Scrollbar(
            list_frame,
            orient="horizontal",
            bootstyle="primary-round"
        )
        h_scroll.pack(side="bottom", fill="x", pady=(5, 0))

        self.log_list = tk.Listbox(
            list_frame,
            bg=CARD,
            fg=WHITE,
            font=app_font(10),
            selectbackground="#7950E8",
            selectforeground=WHITE,
            selectmode="extended",
            activestyle="none",
            borderwidth=0,
            highlightthickness=1,
            highlightbackground=MUTED,
            highlightcolor="#7950E8",
            yscrollcommand=v_scroll.set,
            xscrollcommand=h_scroll.set
        )
        self.log_list.pack(
            side="left",
            fill="both",
            expand=True
        )

        v_scroll.configure(command=self.log_list.yview)
        h_scroll.configure(command=self.log_list.xview)

        # PREMIUM ACTION BUTTONS
        buttons_frame = tk.Frame(card, bg=CARD)
        buttons_frame.pack(fill="x", pady=(15, 0))

        glowing_button(
            buttons_frame,
            "↻  REFRESH LOGS",
            self.refresh_logs,
            width=190,
            color="#2563EB"
        ).pack(side="left", padx=(0, 12))

        glowing_button(
            buttons_frame,
            "☑  SELECT ALL",
            lambda: self.log_list.selection_set(0, "end"),
            width=185,
            color="#7C3AED"
        ).pack(side="left", padx=(0, 12))

        glowing_button(
            buttons_frame,
            "✕  DELETE SELECTED",
            self.delete_selected_logs,
            width=210,
            color="#7F1D1D"
        ).pack(side="left")

        self.bind_list_controls(self.log_list)

        self.refresh_logs()


 
    
    
    def refresh_logs(self):

        self.log_list.delete(0, "end")

        all_logs = list(reversed(get_admin_logs()))

        search_text = self.log_search_var.get().strip().lower()

        self.log_records = [
            log for log in all_logs
            if search_text in (
                str(log["action_date"]) + " " +
                str(log["username"]) + " " +
                str(log["action"]) + " " +
                str(log["details"])
            ).lower()
        ]

        for log in self.log_records:

            log_text = (
                f'{log["action_date"]} | '
                f'{log["username"]} | '
                f'{log["action"]} | '
                f'{log["details"]}'
            )

            self.log_list.insert("end", log_text)


    def delete_selected_logs(self):

        selected = self.log_list.curselection()

        if not selected:
            messagebox.showwarning(
                "Activity Logs",
                "Please select logs to delete."
            )
            return

        if not messagebox.askyesno(
            "Confirm Delete",
            "Are you sure you want to delete selected logs?"
        ):
            return

        try:
            for index in reversed(selected):
                log_id = self.log_records[index]["id"]
                delete_admin_log(log_id)

            self.refresh_logs()

            messagebox.showinfo(
                "Activity Logs",
                "Selected logs deleted successfully."
            )

        except Exception as error:
            messagebox.showerror(
                "Activity Logs",
                str(error)
            )
    
    
    def build_materials(self):

        self.heading(
            self.materials_tab,
            "UPLOADED MATERIALS"
        )

        # PREMIUM MATERIALS CARD
        card = tk.Frame(
            self.materials_tab,
            bg=CARD,
            padx=18,
            pady=18,
            highlightthickness=1,
            highlightbackground=MUTED
        )
        card.pack(fill="both", expand=True, pady=10)

        # SECTION TITLE
        tk.Label(
            card,
            text="✦  MATERIAL LIBRARY",
            font=app_font(13, "bold"),
            fg="#35E8FF",
            bg=CARD
        ).pack(anchor="w", pady=(0, 12))

        # PREMIUM SEARCH BAR
        self.material_search_var = tk.StringVar()

        search_frame = tk.Frame(
            card,
            bg="#111B2D",
            highlightthickness=1,
            highlightbackground="#35E8FF",
            highlightcolor="#35E8FF"
        )
        search_frame.pack(
            fill="x",
            pady=(0, 12),
            ipady=3
        )

        search_icon_widget(
            search_frame,
            "#111B2D",
            "#35E8FF",
            26
        ).pack(side="left", padx=(14, 8))

        self.material_search_entry = tk.Entry(
            search_frame,
            textvariable=self.material_search_var,
            bg="#111B2D",
            fg=WHITE,
            insertbackground="#35E8FF",
            relief="flat",
            bd=0,
            font=app_font(11)
        )
        self.material_search_entry.pack(
            side="left",
            fill="both",
            expand=True,
            padx=(0, 12),
            pady=12
        )

        # LIVE SEARCH
        self.material_search_var.trace_add(
            "write",
            lambda *_: self.refresh_materials()
        )

        # LIST FRAME
        list_frame = tk.Frame(card, bg=CARD)
        list_frame.pack(fill="both", expand=True)

        vertical_scroll = tb.Scrollbar(
            list_frame,
            orient="vertical",
            bootstyle="info-round"
        )
        vertical_scroll.pack(side="right", fill="y", padx=(5, 0))

        horizontal_scroll = tb.Scrollbar(
            list_frame,
            orient="horizontal",
            bootstyle="primary-round"
        )
        horizontal_scroll.pack(side="bottom", fill="x", pady=(5, 0))

        self.material_list = tk.Listbox(
            list_frame,
            bg=BG,
            fg=WHITE,
            selectbackground="#7950E8",
            selectforeground=WHITE,
            selectmode="extended",
            font=app_font(10),
            relief="flat",
            borderwidth=0,
            highlightthickness=1,
            highlightbackground=MUTED,
            highlightcolor="#7950E8",
            activestyle="none",
            yscrollcommand=vertical_scroll.set,
            xscrollcommand=horizontal_scroll.set
        )

        self.material_list.pack(
            side="left",
            fill="both",
            expand=True
        )

        vertical_scroll.configure(
            command=self.material_list.yview
        )
        horizontal_scroll.configure(
            command=self.material_list.xview
        )

        self.bind_list_controls(self.material_list)

        # PREMIUM BUTTON AREA
        buttons = tk.Frame(card, bg=CARD)
        buttons.pack(fill="x", pady=(16, 0))

        glowing_button(
            buttons,
            "↻  REFRESH",
            self.refresh_materials,
            width=165,
            color="#2563EB"
        ).pack(side="left", padx=(0, 12))

        glowing_button(
            buttons,
            "☑  SELECT ALL",
            lambda: self.material_list.selection_set(0, "end"),
            width=185,
            color="#7C3AED"
        ).pack(side="left", padx=(0, 12))

        glowing_button(
            buttons,
            "✕  DELETE SELECTED",
            self.delete_material,
            width=205,
            color="#7F1D1D"
        ).pack(side="left")

        self.refresh_materials()

    
    
    def refresh_materials(self):

        self.material_list.delete(0, "end")
        self.material_ids = []

        search_text = self.material_search_var.get().strip().lower()

        for item in get_content():

            material_text = (
                f'{item["title"]} | '
                f'{item["category"]} | '
                f'{item["content_type"].upper()} | '
                f'{item["date_added"]}'
            )

            if search_text in material_text.lower():

                self.material_ids.append(item["id"])

                self.material_list.insert(
                    "end",
                    material_text
                )


    def delete_material(self):

        selected = self.material_list.curselection()

        if not selected:
            messagebox.showwarning(
                "Materials",
                "Select at least one material."
            )
            return

        selected_ids = [
            self.material_ids[index]
            for index in selected
        ]

        count = len(selected_ids)

        if not messagebox.askyesno(
            "Confirm deletion",
            (
                "Remove this material from the database?"
                if count == 1
                else f"Remove these {count} materials from the database?"
            )
        ):
            return

        try:
            with get_connection() as connection:
                for material_id in selected_ids:
                    delete_notifications_for_item(
                        connection,
                        "material",
                        material_id
                    )

                connection.execute(
                    "DELETE FROM content WHERE id IN (%s)"
                    % ",".join("?" for _ in selected_ids),
                    selected_ids
                )
                connection.commit()

            try:
                log_admin_action(
                    self.username,
                    "DELETE MATERIAL",
                    f"Deleted {count} material(s)"
                )
            except Exception:
                pass

            self.refresh_materials()
            messagebox.showinfo(
                "Materials",
                f"{count} material(s) deleted."
            )

        except Exception as error:
            messagebox.showerror("Materials", str(error))

    # UPLOAD

    
    def build_upload(self):

        self.heading(
            self.upload_tab,
            "ADD LEARNING MATERIAL"
        )

        self.title_var = tk.StringVar()
        self.category_var = tk.StringVar()

        # MATERIAL TITLE
        self.field(
            self.upload_tab,
            "Material title",
            self.title_var
        )

        # SUBJECT / CATEGORY
        self.field(
            self.upload_tab,
            "Subject / Category",
            self.category_var
        )

        # MATERIAL TYPE
        tk.Label(
            self.upload_tab,
            text="Material type",
            font=app_font(10, "bold"),
            fg=WHITE,
            bg=BG
        ).pack(anchor="w", pady=(12, 5))

        type_box = rounded_dropdown(
            self.upload_tab,
            self.material_type,
            ["exam", "note", "video"],
            width=420
)

        type_box.pack(anchor="w", pady=(0, 12))

       
        # SELECTED FILE
        file_row = tk.Frame(
            self.upload_tab,
            bg=BG
        )
        file_row.pack(fill="x", pady=10)

        file_wrapper, file_entry = rounded_input(
            file_row,
            "Selected file",
            self.selected_file,
            width=420
        )

        file_wrapper.pack(
            side="left",
            fill="x",
            expand=True
        )

        file_entry.config(state="readonly")

        # BROWSE BUTTON
        browse_btn = glowing_button(
            file_row,
            text="BROWSE",
            command=self.browse_file,
            width=125,
            color="#168FC5"
        )

        browse_btn.pack(
            side="right",
            padx=(12, 0),
            pady=(25, 0)
        )

        # SAVE MATERIAL BUTTON
        save_btn = glowing_button(
            self.upload_tab,
            text="SAVE MATERIAL",
            command=self.save_material,
            width=220,
            color="#168B68"
        )

        save_btn.pack(
            pady=25,
            anchor="center"
        )



    def field(self, parent, label, variable):

        tk.Label(
            parent,
            text=label,
            font=app_font(10),
            fg=WHITE,
            bg=BG
        ).pack(anchor="w", pady=(12, 5))

        tb.Entry(
            parent,
            textvariable=variable,
            font=app_font(10)
        ).pack(fill="x", ipady=5)

    def browse_file(self):

        path = filedialog.askopenfilename(
            filetypes=[
                (
                    "PDF and video files",
                    "*.pdf *.mp4 *.avi *.mkv *.mov"
                ),
                ("All files", "*.*")
            ]
        )

        if path:
            self.selected_file.set(path)

    def save_material(self):

        try:
            if not self.title_var.get().strip():
                messagebox.showwarning(
                    "Upload",
                    "Enter the material title."
                )
                return

            if not self.category_var.get().strip():
                messagebox.showwarning(
                    "Upload",
                    "Enter the subject or category."
                )
                return

            if not self.selected_file.get():
                messagebox.showwarning(
                    "Upload",
                    "Select a file."
                )
                return

            add_content(
                self.title_var.get().strip(),
                self.category_var.get().strip(),
                self.material_type.get(),
                self.selected_file.get()
            )

            self.title_var.set("")
            self.category_var.set("")
            self.selected_file.set("")

            self.refresh_materials()

            messagebox.showinfo(
                "Upload",
                "Material saved successfully."
            )

        except Exception as error:
            messagebox.showerror(
                "Upload error",
                str(error)
            )

    
    
    # STUDENTS - PREMIUM CARD GALLERY (PICTURES, CLASSES, DATES, ONLINE STATUS)

    def build_students(self):

        self.heading(
            self.students_tab,
            "STUDENT MANAGEMENT"
        )

        self.student_id_var = tk.StringVar()
        self.student_name_var = tk.StringVar()
        self.student_class_var = tk.StringVar()
        self.student_search_var = tk.StringVar()
        self.student_password_var = tk.StringVar()
        self.selected_student_ids = set()
        self.student_cards = []

        # PREMIUM FORM CARD
        form_card = tk.Frame(
            self.students_tab,
            bg=CARD,
            padx=18,
            pady=16,
            highlightthickness=1,
            highlightbackground=BORDER
        )
        form_card.pack(fill="x", pady=(0, 14))

        tk.Label(
            form_card,
            text="✦  ADD NEW STUDENT",
            font=app_font(13, "bold"),
            fg=ACCENT,
            bg=CARD
        ).pack(anchor="w", pady=(0, 8))

        form_grid = tk.Frame(form_card, bg=CARD)
        form_grid.pack(fill="x")
        form_grid.columnconfigure(0, weight=1)
        form_grid.columnconfigure(1, weight=1)
        form_grid.columnconfigure(2, weight=1)

        for column, (label, variable) in enumerate((
            ("Student ID", self.student_id_var),
            ("Full name", self.student_name_var),
            ("Class (e.g. Form 1)", self.student_class_var),
        )):
            cell = tk.Frame(form_grid, bg=CARD)
            cell.grid(
                row=0,
                column=column,
                sticky="ew",
                padx=(0, 12) if column < 2 else (0, 0)
            )

            tk.Label(
                cell,
                text=label,
                font=app_font(10, "bold"),
                fg=WHITE,
                bg=CARD
            ).pack(anchor="w", pady=(0, 4))

            tb.Entry(
                cell,
                textvariable=variable,
                font=app_font(10)
            ).pack(fill="x", ipady=5)

        add_row = tk.Frame(form_card, bg=CARD)
        add_row.pack(fill="x", pady=(12, 0))

        glowing_button(
            add_row,
            "＋  ADD STUDENT",
            self.add_new_student,
            width=190,
            color="#15803D"
        ).pack(side="left", padx=(0, 10))

        tk.Label(
            add_row,
            text="New students login with the ID you enter here.",
            font=app_font(9),
            fg=MUTED,
            bg=CARD
        ).pack(side="left")

        # STUDENTS GALLERY CARD
        list_card = tk.Frame(
            self.students_tab,
            bg=CARD,
            padx=16,
            pady=16,
            highlightthickness=1,
            highlightbackground=BORDER
        )
        list_card.pack(fill="both", expand=True, pady=5)

        gallery_head = tk.Frame(list_card, bg=CARD)
        gallery_head.pack(fill="x", pady=(0, 10))

        tk.Label(
            gallery_head,
            text="✦  REGISTERED STUDENTS",
            font=app_font(12, "bold"),
            fg=ACCENT,
            bg=CARD
        ).pack(side="left")

        self.student_count_label = tk.Label(
            gallery_head,
            text="",
            font=app_font(9, "bold"),
            fg=ACCENT,
            bg=CARD
        )
        self.student_count_label.pack(side="right")

        # SEARCH BAR
        search_frame = tk.Frame(
            list_card,
            bg=self.input_bg(),
            highlightthickness=1,
            highlightbackground=ACCENT,
            highlightcolor=ACCENT
        )
        search_frame.pack(fill="x", pady=(0, 10), ipady=2)

        search_icon_widget(
            search_frame,
            self.input_bg(),
            ACCENT,
            26
        ).pack(side="left", padx=(14, 8))

        self.student_search_entry = tk.Entry(
            search_frame,
            textvariable=self.student_search_var,
            bg=self.input_bg(),
            fg=WHITE,
            insertbackground=ACCENT,
            relief="flat",
            bd=0,
            font=app_font(11)
        )
        self.student_search_entry.pack(
            side="left",
            fill="both",
            expand=True,
            padx=(0, 12),
            pady=10
        )

        # ACTION BUTTONS
        buttons = tk.Frame(list_card, bg=CARD)
        buttons.pack(fill="x", pady=(0, 10))

        glowing_button(
            buttons,
            "☑  SELECT ALL",
            self.select_all_students,
            width=170,
            color="#7C3AED"
        ).pack(side="left", padx=(0, 8))

        glowing_button(
            buttons,
            "⛔  BLOCK SELECTED",
            lambda: self.update_student_status(True),
            width=200,
            color="#991B1B"
        ).pack(side="left", padx=(0, 8))

        glowing_button(
            buttons,
            "✓  UNBLOCK SELECTED",
            lambda: self.update_student_status(False),
            width=210,
            color="#15803D"
        ).pack(side="left", padx=(0, 8))

        glowing_button(
            buttons,
            "🔑  SET PASSWORD",
            self.set_selected_student_password,
            width=190,
            color="#7950E8"
        ).pack(side="left", padx=(0, 8))

        glowing_button(
            buttons,
            "↻  REFRESH",
            self.refresh_students,
            width=140,
            color="#2563EB"
        ).pack(side="left")

        password_row = tk.Frame(list_card, bg=CARD)
        password_row.pack(fill="x", pady=(0, 12))

        tk.Label(
            password_row,
            text="New student password:",
            font=app_font(10, "bold"),
            fg=WHITE,
            bg=CARD
        ).pack(side="left", padx=(0, 8))

        tb.Entry(
            password_row,
            textvariable=self.student_password_var,
            show="*",
            font=app_font(10),
            width=26
        ).pack(side="left", ipady=4)

        tk.Label(
            password_row,
            text="   (min 8 characters — used with SET PASSWORD above)",
            font=app_font(8),
            fg=MUTED,
            bg=CARD
        ).pack(side="left")

        # CARDS CONTAINER
        self.student_cards_frame = tk.Frame(list_card, bg=CARD)
        self.student_cards_frame.pack(fill="both", expand=True)

        self.student_search_var.trace_add(
            "write",
            lambda *_: self.refresh_students()
        )

        self.students_tab.bind("<Control-a>", self.select_all_students)
        self.students_tab.bind("<Control-A>", self.select_all_students)
        self.student_cards_frame.bind("<Control-a>", self.select_all_students)

        self.refresh_students()

    def select_all_students(self, event=None):
        visible_ids = {
            card["student"]["student_id"]
            for card in self.student_cards
        }

        if not visible_ids:
            return "break"

        if visible_ids.issubset(self.selected_student_ids):
            self.selected_student_ids.difference_update(visible_ids)
        else:
            self.selected_student_ids.update(visible_ids)

        self.apply_student_selection_styles()
        return "break"

    def apply_student_selection_styles(self):
        for card in self.student_cards:
            student_id = card["student"]["student_id"]
            selected = student_id in self.selected_student_ids

            try:
                card["check"].config(
                    text="☑" if selected else "☐",
                    fg=ACCENT if selected else MUTED
                )
                card["frame"].config(
                    highlightbackground="#7950E8" if selected else BORDER,
                    highlightthickness=2 if selected else 1
                )
            except Exception:
                pass

    def toggle_student_selection(self, student_id):
        if student_id in self.selected_student_ids:
            self.selected_student_ids.discard(student_id)
        else:
            self.selected_student_ids.add(student_id)

        self.apply_student_selection_styles()

    def refresh_students(self):

        if not hasattr(self, "student_cards_frame"):
            return

        try:
            if not self.student_cards_frame.winfo_exists():
                return
        except Exception:
            return

        for child in self.student_cards_frame.winfo_children():
            child.destroy()

        self.student_cards = []

        try:
            all_students = get_students() or []
        except Exception as error:
            print("STUDENTS LOAD ERROR:", error)
            all_students = []

        self.student_records = all_students
        search_text = self.student_search_var.get().strip().lower()

        visible = []
        for student in all_students:
            haystack = " ".join(
                str(student.get(key) or "")
                for key in ("student_id", "full_name", "class_name")
            ).lower()

            if not search_text or search_text in haystack:
                visible.append(student)

        valid_ids = {
            student["student_id"]
            for student in all_students
        }
        self.selected_student_ids.intersection_update(valid_ids)

        if hasattr(self, "student_count_label"):
            online_count = sum(
                1 for student in all_students
                if is_recently_online(student.get("last_seen"))
            )
            self.student_count_label.config(
                text=(
                    f"{len(visible)} shown  •  {online_count} online  •  "
                    f"{len(all_students)} total"
                )
            )

        if not visible:
            tk.Label(
                self.student_cards_frame,
                text=(
                    "No students match your search."
                    if search_text
                    else "No students registered yet. Add the first student using the form above."
                ),
                font=app_font(10),
                fg=MUTED,
                bg=CARD
            ).pack(anchor="w", pady=14)
            return

        for student in visible:
            self.create_student_card(student)

        self.apply_student_selection_styles()

    def create_student_card(self, student):
        student_id = student.get("student_id") or ""
        full_name = student.get("full_name") or student_id
        class_name = student.get("class_name") or "No class"
        profile_picture = student.get("profile_picture") or ""
        is_blocked = bool(student.get("is_blocked"))
        online = is_recently_online(student.get("last_seen"))
        selected = student_id in self.selected_student_ids

        card_bg = "#F8FAFC" if self.is_light else "#172238"

        card = tk.Frame(
            self.student_cards_frame,
            bg=card_bg,
            highlightthickness=2 if selected else 1,
            highlightbackground="#7950E8" if selected else BORDER
        )
        card.pack(fill="x", pady=4)

        check = tk.Label(
            card,
            text="☑" if selected else "☐",
            font=("Segoe UI", 16, "bold"),
            fg=ACCENT if selected else MUTED,
            bg=card_bg,
            cursor="hand2"
        )
        check.pack(side="left", padx=(12, 4), pady=10)
        check.bind(
            "<Button-1>",
            lambda event, sid=student_id: self.toggle_student_selection(sid)
        )

        avatar_holder = avatar_widget(
            card,
            full_name,
            profile_picture,
            size=56,
            bg=card_bg
        )
        avatar_holder.pack(side="left", padx=(4, 12), pady=8)

        for widget in (avatar_holder,) + tuple(avatar_holder.winfo_children()):
            try:
                widget.bind(
                    "<Button-1>",
                    lambda event, sid=student_id: self.toggle_student_selection(sid)
                )
            except Exception:
                pass

        details = tk.Frame(card, bg=card_bg)
        details.pack(side="left", fill="x", expand=True, pady=8)

        name_row = tk.Frame(details, bg=card_bg)
        name_row.pack(anchor="w")

        tk.Label(
            name_row,
            text=full_name,
            font=app_font(12, "bold"),
            fg=WHITE,
            bg=card_bg
        ).pack(side="left")

        status_text = "BLOCKED" if is_blocked else "ACTIVE"
        status_color = "#EF4444" if is_blocked else "#22C55E"

        tk.Label(
            name_row,
            text=status_text,
            font=app_font(8, "bold"),
            fg="#FFFFFF",
            bg=status_color,
            padx=8,
            pady=2
        ).pack(side="left", padx=(10, 0))

        tk.Label(
            name_row,
            text="● ONLINE" if (online and not is_blocked) else "○ OFFLINE",
            font=app_font(8, "bold"),
            fg="#22C55E" if (online and not is_blocked) else MUTED,
            bg=card_bg
        ).pack(side="left", padx=(8, 0))

        tk.Label(
            details,
            text=f"ID: {student_id}   •   Class: {class_name}",
            font=app_font(9, "bold"),
            fg=ACCENT,
            bg=card_bg
        ).pack(anchor="w", pady=(3, 0))

        started = parse_timestamp(student.get("date_created"))
        started_text = started.strftime("%d %b %Y") if started else "Unknown"

        last_login = parse_timestamp(student.get("last_login"))
        last_login_text = (
            last_login.strftime("%d %b %Y  %H:%M") if last_login else "Never"
        )

        tk.Label(
            details,
            text=(
                f"Started: {started_text}   •   Last login: {last_login_text}"
                f"   •   Last seen: {friendly_time(student.get('last_seen'))}"
            ),
            font=app_font(8),
            fg=MUTED,
            bg=card_bg
        ).pack(anchor="w", pady=(2, 0))

        actions = tk.Frame(card, bg=card_bg)
        actions.pack(side="right", padx=(10, 12), pady=8)

        quick_button = tk.Label(
            actions,
            text="✓  UNBLOCK" if is_blocked else "⛔  BLOCK",
            font=app_font(9, "bold"),
            fg="#FFFFFF",
            bg="#15803D" if is_blocked else "#991B1B",
            padx=12,
            pady=6,
            cursor="hand2"
        )
        quick_button.pack(anchor="e")
        quick_button.bind(
            "<Button-1>",
            lambda event, sid=student_id, block=not is_blocked: self.block_single_student(sid, block)
        )

        tk.Label(
            actions,
            text="Tap the card to select",
            font=app_font(7),
            fg=MUTED,
            bg=card_bg
        ).pack(anchor="e", pady=(4, 0))

        self.student_cards.append({
            "student": student,
            "frame": card,
            "check": check
        })

        for widget in (card, details, name_row):
            widget.bind(
                "<Button-1>",
                lambda event, sid=student_id: self.toggle_student_selection(sid)
            )

    def block_single_student(self, student_id, blocked):
        try:
            set_student_blocked(student_id, blocked)
        except Exception as error:
            messagebox.showerror("Students", str(error))
            return

        try:
            log_admin_action(
                self.username,
                "BLOCK STUDENT" if blocked else "UNBLOCK STUDENT",
                f"{'Blocked' if blocked else 'Unblocked'} student: {student_id}"
            )
        except Exception:
            pass

        self.refresh_students()

        try:
            self.refresh_overview()
        except Exception:
            pass

    def add_new_student(self):

        try:
            add_student(
                self.student_id_var.get(),
                self.student_name_var.get(),
                self.student_class_var.get()
            )

            new_id = self.student_id_var.get().strip()

            self.student_id_var.set("")
            self.student_name_var.set("")
            self.student_class_var.set("")

            try:
                log_admin_action(
                    self.username,
                    "ADD STUDENT",
                    f"Added student: {new_id}"
                )
            except Exception:
                pass

            self.refresh_students()

            try:
                self.refresh_overview()
            except Exception:
                pass

            messagebox.showinfo(
                "Students",
                "Student added successfully."
            )

        except Exception as error:

            messagebox.showerror(
                "Students",
                str(error)
            )

    def set_selected_student_password(self):

        selected_ids = sorted(self.selected_student_ids)

        if not selected_ids:
            messagebox.showwarning(
                "Student Password",
                "Select a student card first (tap the card or the ☐ box)."
            )
            return

        new_password = self.student_password_var.get()

        if not new_password:
            messagebox.showwarning(
                "Student Password",
                "Enter the new password in the password box."
            )
            return

        if len(new_password) < 8:
            messagebox.showwarning(
                "Student Password",
                "Password must contain at least 8 characters."
            )
            return

        student_id = selected_ids[0]

        try:
            set_student_password(
                student_id,
                new_password
            )

            self.student_password_var.set("")

            messagebox.showinfo(
                "Student Password",
                f"Password set successfully for {student_id}."
            )

        except Exception as error:
            messagebox.showerror(
                "Student Password",
                str(error)
            )

    def update_student_status(self, blocked):

        selected_ids = sorted(self.selected_student_ids)

        if not selected_ids:

            messagebox.showwarning(
                "Students",
                "Select at least one student card first."
            )
            return

        try:
            for student_id in selected_ids:
                set_student_blocked(
                    student_id,
                    blocked
                )

            action = "blocked" if blocked else "unblocked"

            try:
                log_admin_action(
                    self.username,
                    "BLOCK STUDENT" if blocked else "UNBLOCK STUDENT",
                    f"{action.title()}: {', '.join(selected_ids)}"
                )
            except Exception:
                pass

            self.selected_student_ids.clear()
            self.refresh_students()

            try:
                self.refresh_overview()
            except Exception:
                pass

            messagebox.showinfo(
                "Students",
                (
                    f"Student {action}."
                    if len(selected_ids) == 1
                    else f"{len(selected_ids)} students {action}."
                )
            )

        except Exception as error:

            messagebox.showerror(
                "Students",
                str(error)
            )


    # PASSWORD - PREMIUM UI

    def build_password(self):

        self.heading(
            self.password_tab,
            "CHANGE ADMIN PASSWORD"
        )

        self.old_password = tk.StringVar()
        self.new_password = tk.StringVar()
        self.confirm_password = tk.StringVar()

        # PREMIUM PASSWORD CARD
        card = tk.Frame(
            self.password_tab,
            bg=CARD,
            padx=25,
            pady=24,
            highlightthickness=1,
            highlightbackground=MUTED
        )
        card.pack(
            fill="x",
            padx=10,
            pady=15
        )

        tk.Label(
            card,
            text="✦  SECURITY SETTINGS",
            font=app_font(14, "bold"),
            fg="#35E8FF",
            bg=CARD
        ).pack(anchor="w", pady=(0, 20))

        self.password_entries = []

        fields = [
            ("CURRENT PASSWORD", self.old_password),
            ("NEW PASSWORD", self.new_password),
            ("CONFIRM NEW PASSWORD", self.confirm_password)
        ]

        for label, variable in fields:

            field_frame = tk.Frame(card, bg=CARD)
            field_frame.pack(fill="x", pady=9)

            tk.Label(
                field_frame,
                text=label,
                font=app_font(9, "bold"),
                fg=WHITE,
                bg=CARD
            ).pack(anchor="w", pady=(0, 7))

            entry = tb.Entry(
                field_frame,
                textvariable=variable,
                show="*",
                bootstyle="info",
                font=app_font(11)
            )

            entry.pack(
                fill="x",
                ipady=7
            )

            self.password_entries.append(entry)

        # SHOW / HIDE PASSWORD
        self.show_password_var = tk.BooleanVar(value=False)

        def toggle_password():

            show_char = (
                ""
                if self.show_password_var.get()
                else "*"
            )

            for entry in self.password_entries:
                entry.configure(show=show_char)

        tb.Checkbutton(
            card,
            text="Show passwords",
            variable=self.show_password_var,
            command=toggle_password,
            bootstyle="round-toggle"
        ).pack(anchor="w", pady=(12, 18))

        # PREMIUM UPDATE BUTTON
        glowing_button(
            card,
            "✦  UPDATE PASSWORD",
            self.update_password,
            width=230,
            color="#15803D"
        ).pack(anchor="w", pady=(5, 0))


    def update_password(self):

        if len(self.new_password.get()) < 8:
            messagebox.showwarning(
                "Password",
                "New password must contain at least 8 characters."
            )
            return

        if self.new_password.get() != self.confirm_password.get():
            messagebox.showerror(
                "Password",
                "Passwords do not match."
            )
            return

        try:
            change_admin_password(
                self.username,
                self.old_password.get(),
                self.new_password.get()
            )

            self.old_password.set("")
            self.new_password.set("")
            self.confirm_password.set("")

            messagebox.showinfo(
                "Password",
                "Password changed successfully."
            )

        except Exception as error:
            messagebox.showerror("Password", str(error))

    

    
    # SUPER ADMIN: MANAGE ADMINS

    def build_admins(self):

        self.heading(
            self.admins_tab,
            "ADMINISTRATOR ACCOUNT MANAGEMENT"
        )

        tk.Label(
            self.admins_tab,
            text="Manage administrator accounts, permissions and access.",
            fg=MUTED,
            bg=BG,
            font=app_font(10)
        ).pack(anchor="w", pady=(0, 15))

        # CREATE ADMIN CARD
        create_card = tk.Frame(
            self.admins_tab,
            bg=CARD,
            padx=20,
            pady=18,
            highlightthickness=1,
            highlightbackground=MUTED
        )
        create_card.pack(fill="x", pady=(0, 15))

        tk.Label(
            create_card,
            text="✦  CREATE NEW ADMINISTRATOR",
            font=app_font(13, "bold"),
            fg="#35E8FF",
            bg=CARD
        ).pack(anchor="w", pady=(0, 15))

        self.new_admin_username = tk.StringVar()
        self.new_admin_password = tk.StringVar()
        self.new_admin_nickname = tk.StringVar()

        tk.Label(
            create_card,
            text="Admin Username",
            fg=WHITE,
            bg=CARD,
            font=app_font(10, "bold")
        ).pack(anchor="w")

        username_entry = tb.Entry(
            create_card,
            textvariable=self.new_admin_username,
            bootstyle="secondary"
        )
        username_entry.pack(fill="x", pady=(5, 12), ipady=5)

                # ADMIN DISPLAY NAME / NICKNAME
        tk.Label(
            create_card,
            text="Admin Nickname (Public Name)",
            fg=WHITE,
            bg=CARD,
            font=app_font(10, "bold")
        ).pack(anchor="w")

        nickname_entry = tb.Entry(
            create_card,
            textvariable=self.new_admin_nickname,
            bootstyle="info"
        )
        nickname_entry.pack(fill="x", pady=(5, 12), ipady=5)

        tk.Label(
            create_card,
            text="Admin Password",
            fg=WHITE,
            bg=CARD,
            font=app_font(10, "bold")
        ).pack(anchor="w")

        password_entry = tb.Entry(
            create_card,
            textvariable=self.new_admin_password,
            show="*",
            bootstyle="secondary"
        )
        password_entry.pack(fill="x", pady=(5, 12), ipady=5)

        glowing_button(
            create_card,
            "✚ CREATE ADMIN ACCOUNT",
            self.create_new_admin,
            width=230,
            color="#168653"
        ).pack(anchor="w", pady=(5, 0))

        # ADMIN LIST CARD
        list_card = tk.Frame(
            self.admins_tab,
            bg=CARD,
            padx=18,
            pady=18,
            highlightthickness=1,
            highlightbackground=MUTED
        )
        list_card.pack(fill="both", expand=True, pady=5)

        tk.Label(
            list_card,
            text="ADMINISTRATOR DIRECTORY",
            font=app_font(13, "bold"),
            fg=WHITE,
            bg=CARD
        ).pack(anchor="w", pady=(0, 12))

                # PREMIUM ADMIN SEARCH BAR
        self.admin_search_var = tk.StringVar()

        search_frame = tk.Frame(
            list_card,
            bg="#111B2D",
            highlightthickness=1,
            highlightbackground="#35E8FF",
            highlightcolor="#35E8FF"
        )
        search_frame.pack(
            fill="x",
            pady=(0, 12),
            ipady=3
        )

        # SEARCH ICON
        search_icon_widget(
            search_frame,
            "#111B2D",
            "#35E8FF",
            26
        ).pack(
            side="left",
            padx=(14, 8)
        )

        # SEARCH INPUT
        self.admin_search_entry = tk.Entry(
            search_frame,
            textvariable=self.admin_search_var,
            bg="#111B2D",
            fg=WHITE,
            insertbackground="#35E8FF",
            relief="flat",
            bd=0,
            font=app_font(11)
        )

        self.admin_search_entry.pack(
            side="left",
            fill="both",
            expand=True,
            padx=(0, 12),
            pady=12
        )

        # LIVE SEARCH
        self.admin_search_var.trace_add(
            "write",
            lambda *_: self.refresh_admins()
        )

        # LIST CONTAINER
        list_container = tk.Frame(
            list_card,
            bg=CARD
        )
        list_container.pack(fill="both", expand=True)

        self.admin_list = tk.Listbox(
            list_container,
            bg=BG,
            fg=WHITE,
            selectbackground="#7950E8",
            selectforeground=WHITE,
            selectmode="extended",
            font=app_font(10),
            height=9,
            relief="flat",
            bd=0,
            activestyle="none",
            highlightthickness=1,
            highlightbackground=MUTED
        )

        vertical_scroll = tb.Scrollbar(
            list_container,
            orient="vertical",
            command=self.admin_list.yview,
            bootstyle="round"
        )

        horizontal_scroll = tb.Scrollbar(
            list_card,
            orient="horizontal",
            command=self.admin_list.xview,
            bootstyle="round"
        )

        self.admin_list.configure(
            yscrollcommand=vertical_scroll.set,
            xscrollcommand=horizontal_scroll.set
        )

        self.admin_list.pack(
            side="left",
            fill="both",
            expand=True
        )

        vertical_scroll.pack(
            side="right",
            fill="y"
        )

        horizontal_scroll.pack(
            fill="x",
            pady=(5, 10)
        )

        self.bind_list_controls(self.admin_list)

        # ACTION BUTTONS
        button_area = tk.Frame(
            list_card,
            bg=CARD
        )
        button_area.pack(fill="x", pady=(8, 0))

        if self.role == "super_admin":
            glowing_button(
                button_area,
                "⬆ PROMOTE",
                lambda: self.change_admin_role("super_admin"),
                width=145,
                color="#168653"
            ).pack(side="left", padx=(0, 7), pady=4)

            glowing_button(
                button_area,
                "⬇ DEMOTE",
                lambda: self.change_admin_role("admin"),
                width=145,
                color="#B7791F"
            ).pack(side="left", padx=7, pady=4)

            glowing_button(
                button_area,
                "✖ REMOVE",
                self.remove_admin,
                width=130,
                color="#B83232"
            ).pack(side="left", padx=7, pady=4)

        glowing_button(
            button_area,
            "↻ REFRESH",
            self.refresh_admins,
            width=130,
            color="#2563EB"
        ).pack(side="left", padx=7, pady=4)

        self.refresh_admins()

    def refresh_admins(self):

        self.admin_list.delete(0, "end")

        all_admins = get_admins()

        search_text = ""

        if hasattr(self, "admin_search_var"):
            search_text = self.admin_search_var.get().strip().lower()

        self.admin_records = [
            admin for admin in all_admins
            if search_text in admin["username"].lower()
        ]

        for admin in self.admin_records:

            role = (
                "SUPER ADMIN"
                if admin["role"] == "super_admin"
                else "ADMIN"
            )

            status = (
                "ACTIVE"
                if admin["is_active"]
                else "INACTIVE"
            )

            nickname = admin.get("nickname") or "Not set"

            self.admin_list.insert(
                "end",
                f'{admin["username"]}  |  '
                f'Nickname: {nickname}  |  '
                f'{role}  |  {status}'
            )

        if not self.admin_records:
            self.admin_list.insert(
                "end",
                "No administrators found."
            )

    def create_new_admin(self):

        username = self.new_admin_username.get().strip()
        password = self.new_admin_password.get()
        nickname = self.new_admin_nickname.get().strip()

        if not username or not password or not nickname:
            messagebox.showwarning(
                "Create Admin",
                "Enter username and password."
            )
            return

        if len(password) < 8:
            messagebox.showwarning(
                "Create Admin",
                "Password must contain at least 8 characters."
            )
            return

        try:

            create_admin_account(
                self.username,
                username,
                password,
                nickname
            )

            self.new_admin_username.set("")
            self.new_admin_password.set("")
            self.new_admin_nickname.set("")

            self.refresh_admins()

            messagebox.showinfo(
                "Manage Admins",
                "New Admin account created successfully."
            )

        except Exception as error:

            messagebox.showerror(
                "Manage Admins",
                str(error)
            )

    def selected_admin(self):

        selected = self.admin_list.curselection()

        if not selected:
            messagebox.showwarning(
                "Manage Admins",
                "Select an administrator first."
            )
            return None

        index = selected[0]

        if index >= len(self.admin_records):
            return None

        return self.admin_records[index]

    def selected_admins(self):

        selected = self.admin_list.curselection()

        if not selected:
            messagebox.showwarning(
                "Manage Admins",
                "Select at least one administrator."
            )
            return []

        return [
            self.admin_records[index]
            for index in selected
            if index < len(self.admin_records)
        ]

    def change_admin_role(self, new_role):

        admins = self.selected_admins()

        if not admins:
            return

        role_name = (
            "SUPER ADMIN"
            if new_role == "super_admin"
            else "ADMIN"
        )

        targets = []

        for admin in admins:
            if admin["username"] == self.username:
                messagebox.showwarning(
                    "Manage Admins",
                    "You cannot change your own role."
                )
                return
            if admin["role"] != new_role:
                targets.append(admin["username"])

        if not targets:
            messagebox.showinfo(
                "Manage Admins",
                f"Selected admin(s) already have the {role_name} role."
            )
            return

        prompt = (
            f"Change {targets[0]} role to {role_name}?"
            if len(targets) == 1
            else f"Change {len(targets)} admins role to {role_name}?"
        )

        if not messagebox.askyesno("Confirm Role Change", prompt):
            return

        try:

            for target in targets:
                set_admin_role(
                    self.username,
                    target,
                    new_role
                )

            self.refresh_admins()

            messagebox.showinfo(
                "Manage Admins",
                "Administrator role updated successfully."
            )

        except Exception as error:

            messagebox.showerror(
                "Manage Admins",
                str(error)
            )

    def remove_admin(self):

        admins = self.selected_admins()

        if not admins:
            return

        if any(admin["username"] == self.username for admin in admins):
            messagebox.showwarning(
                "Manage Admins",
                "You cannot remove your own account."
            )
            return

        targets = [admin["username"] for admin in admins]

        prompt = (
            f"Are you sure you want to remove {targets[0]}?"
            if len(targets) == 1
            else f"Are you sure you want to remove these {len(targets)} administrators?"
        )

        if not messagebox.askyesno("Confirm Removal", prompt):
            return

        try:

            for target in targets:
                delete_admin(
                    self.username,
                    target
                )

            self.refresh_admins()

            messagebox.showinfo(
                "Manage Admins",
                "Administrator account(s) removed successfully."
            )

        except Exception as error:

            messagebox.showerror(
                "Manage Admins",
                str(error)
            )

        

    

    # ANNOUNCEMENTS MANAGEMENT

    def build_announcements(self):

        self.heading(
            self.announcements_tab,
            "ANNOUNCEMENTS MANAGEMENT"
        )

        self.announcement_title = tk.StringVar()
        self.announcement_status = tk.StringVar(value="Draft")

        # TITLE
        self.field(
            self.announcements_tab,
            "Announcement title",
            self.announcement_title
        )

        # MESSAGE
        tk.Label(
            self.announcements_tab,
            text="Announcement message",
            font=app_font(10, "bold"),
            fg=WHITE,
            bg=BG
        ).pack(anchor="w", pady=(12, 6))

        message_frame = tk.Frame(
            self.announcements_tab,
            bg=CARD
        )
        message_frame.pack(fill="x", pady=5)

        message_scroll = tb.Scrollbar(
            message_frame,
            orient="vertical",
            bootstyle="info-round"
        )
        message_scroll.pack(side="right", fill="y")

        self.announcement_message = tk.Text(
            message_frame,
            height=6,
            bg=CARD,
            fg=WHITE,
            insertbackground=WHITE,
            font=app_font(10),
            wrap="word",
            relief="flat",
            bd=0,
            padx=12,
            pady=10,
            yscrollcommand=message_scroll.set
        )
        self.announcement_message.pack(
            side="left",
            fill="both",
            expand=True
        )

        message_scroll.configure(
            command=self.announcement_message.yview
        )

        # STATUS
        tk.Label(
            self.announcements_tab,
            text="Publication status",
            font=app_font(10, "bold"),
            fg=WHITE,
            bg=BG
        ).pack(anchor="w", pady=(12, 6))

        status_dropdown = rounded_dropdown(
            self.announcements_tab,
            self.announcement_status,
            ["Draft", "Published"],
            width=420
        )
        status_dropdown.pack(anchor="w")

        # BUTTONS
        buttons = tk.Frame(
            self.announcements_tab,
            bg=BG
        )
        buttons.pack(fill="x", pady=18)

        glowing_button(
            buttons,
            "SAVE ANNOUNCEMENT",
            self.save_announcement,
            width=190,
            color="#168B68"
        ).pack(side="left", padx=4)

        glowing_button(
            buttons,
            "UPDATE SELECTED",
            self.edit_announcement,
            width=170,
            color="#168FC5"
        ).pack(side="left", padx=4)

        glowing_button(
            buttons,
            "DELETE SELECTED",
            self.remove_announcement,
            width=170,
            color="#E54865"
        ).pack(side="left", padx=4)

        glowing_button(
            buttons,
            "REFRESH",
            self.refresh_announcements,
            width=120,
            color="#7950E8"
        ).pack(side="left", padx=4)

        glowing_button(
            buttons,
            "SELECT ALL",
            lambda: self.announcement_list.selection_set(0, "end"),
            width=140,
            color="#7C3AED"
        ).pack(side="left", padx=4)

        # SAVED ANNOUNCEMENTS
        tk.Label(
            self.announcements_tab,
            text="SAVED ANNOUNCEMENTS",
            font=app_font(11, "bold"),
            fg="#35E8FF",
            bg=BG
        ).pack(anchor="w", pady=(12, 6))

        list_frame = tk.Frame(
            self.announcements_tab,
            bg=CARD
        )
        list_frame.pack(
            fill="both",
            expand=True,
            pady=8
        )

        v_scroll = tb.Scrollbar(
            list_frame,
            orient="vertical",
            bootstyle="info-round"
        )
        v_scroll.pack(side="right", fill="y")

        h_scroll = tb.Scrollbar(
            list_frame,
            orient="horizontal",
            bootstyle="primary-round"
        )
        h_scroll.pack(side="bottom", fill="x")

        self.announcement_list = tk.Listbox(
            list_frame,
            bg=CARD,
            fg=WHITE,
            selectbackground="#7950E8",
            selectforeground=WHITE,
            selectmode="extended",
            font=app_font(10),
            relief="flat",
            bd=0,
            highlightthickness=0,
            activestyle="none",
            height=9,
            yscrollcommand=v_scroll.set,
            xscrollcommand=h_scroll.set
        )
        self.announcement_list.pack(
            side="left",
            fill="both",
            expand=True
        )

        v_scroll.configure(
            command=self.announcement_list.yview
        )

        h_scroll.configure(
            command=self.announcement_list.xview
        )

        self.bind_list_controls(self.announcement_list)

        # LOAD DATA
        self.refresh_announcements()

        self.announcement_list.bind(
            "<<ListboxSelect>>",
            self.load_selected_announcement
        )


    def refresh_announcements(self):

        self.announcement_list.delete(0, "end")
        self.announcement_ids = []

        for item in get_announcements():

            self.announcement_ids.append(item["id"])

            self.announcement_list.insert(
                "end",
                f'{item["title"]} | '
                f'{item["status"]} | '
                f'{item["date_created"]}'
            )

    def save_announcement(self):

        title = self.announcement_title.get().strip()
        message = self.announcement_message.get(
            "1.0",
            "end"
        ).strip()

        status = self.announcement_status.get()

        if not title or not message:
            messagebox.showwarning(
                "Announcements",
                "Enter both title and message."
            )
            return

        try:
            admin_info = get_admin(self.username)

            public_author = (
                admin_info.get("nickname")
                if admin_info and admin_info.get("nickname")
                else "Admin"
            )

            create_announcement(
                title,
                message,
                public_author,
                status
            )

            self.clear_announcement_form()
            self.refresh_announcements()

            messagebox.showinfo(
                "Announcements",
                "Announcement saved successfully."
            )

        except Exception as error:
            messagebox.showerror(
                "Announcements",
                str(error)
            )





    def edit_announcement(self):

        selected = self.announcement_list.curselection()

        if not selected:
            messagebox.showwarning(
                "Announcements",
                "Select an announcement first."
            )
            return

        announcement_id = self.announcement_ids[
            selected[0]
        ]

        item = next(
            (
                announcement
                for announcement in get_announcements()
                if announcement["id"] == announcement_id
            ),
            None
        )

        if not item:
            messagebox.showerror(
                "Announcements",
                "Announcement not found."
            )
            return

        title = self.announcement_title.get().strip()
        message = self.announcement_message.get(
            "1.0",
            "end"
        ).strip()

        status = self.announcement_status.get()

        if not title or not message:
            messagebox.showwarning(
                "Announcements",
                "Enter the new title and message."
            )
            return

        try:
            update_announcement(
                announcement_id,
                title,
                message,
                status
            )

            self.clear_announcement_form()
            self.refresh_announcements()

            messagebox.showinfo(
                "Announcements",
                "Announcement updated successfully."
            )

        except Exception as error:
            messagebox.showerror(
                "Announcements",
                str(error)
            )

    def remove_announcement(self):

        selected = self.announcement_list.curselection()

        if not selected:
            messagebox.showwarning(
                "Announcements",
                "Select at least one announcement first."
            )
            return

        announcement_ids = [
            self.announcement_ids[index]
            for index in selected
        ]

        count = len(announcement_ids)

        if not messagebox.askyesno(
            "Delete announcement",
            (
                "Are you sure you want to delete this announcement?"
                if count == 1
                else f"Are you sure you want to delete these {count} announcements?"
            )
        ):
            return

        try:
            try:
                with get_connection() as connection:
                    for announcement_id in announcement_ids:
                        delete_notifications_for_item(
                            connection,
                            "announcement",
                            announcement_id
                        )
                    connection.commit()
            except Exception:
                pass

            for announcement_id in announcement_ids:
                delete_announcement(announcement_id)

            try:
                log_admin_action(
                    self.username,
                    "DELETE ANNOUNCEMENT",
                    f"Deleted {count} announcement(s)"
                )
            except Exception:
                pass

            self.clear_announcement_form()
            self.refresh_announcements()

            messagebox.showinfo(
                "Announcements",
                f"{count} announcement(s) deleted."
            )

        except Exception as error:
            messagebox.showerror(
                "Announcements",
                str(error)
            )

    def clear_announcement_form(self):

        self.announcement_title.set("")
        self.announcement_message.delete(
            "1.0",
            "end"
        )
        self.announcement_status.set("Draft")




    def load_selected_announcement(self, event=None):

        selected = self.announcement_list.curselection()

        if not selected:
            return

        announcement_id = self.announcement_ids[selected[0]]

        item = next(
            (
                announcement
                for announcement in get_announcements()
                if announcement["id"] == announcement_id
            ),
            None
        )

        if item:
            self.announcement_title.set(item["title"])

            self.announcement_message.delete("1.0", "end")
            self.announcement_message.insert(
                "1.0",
                item["message"]
            )

            self.announcement_status.set(item["status"])





            

    # CLOUD SYNC (OFFLINE-FIRST SHARED CONTENT)

    def build_cloud_sync(self):

        self.heading(
            self.cloud_tab,
            "CLOUD SYNC (SHARED CONTENT)"
        )

        tk.Label(
            self.cloud_tab,
            text=(
                "Publish materials and published announcements to your GitHub "
                "content repository. Every installed app downloads new items "
                "when internet is available and keeps them offline afterwards. "
                "The GitHub token is stored only on this computer."
            ),
            font=app_font(10),
            fg=MUTED,
            bg=BG,
            wraplength=860,
            justify="left"
        ).pack(anchor="w", pady=(0, 12))

        cfg = cloud_sync.load_config()

        self.cloud_owner_var = tk.StringVar(value=cfg.get("owner", ""))
        self.cloud_repo_var = tk.StringVar(value=cfg.get("repo", ""))
        self.cloud_branch_var = tk.StringVar(value=cfg.get("branch", "main"))
        self.cloud_token_var = tk.StringVar(value=cloud_sync.get_token())

        self.field(self.cloud_tab, "GitHub owner / username", self.cloud_owner_var)
        self.field(self.cloud_tab, "Content repository name", self.cloud_repo_var)
        self.field(self.cloud_tab, "Branch", self.cloud_branch_var)

        tk.Label(
            self.cloud_tab,
            text="GitHub token (admin only, kept on this computer)",
            font=app_font(10, "bold"),
            fg=WHITE,
            bg=BG
        ).pack(anchor="w", pady=(12, 5))

        tb.Entry(
            self.cloud_tab,
            textvariable=self.cloud_token_var,
            show="•",
            font=app_font(10)
        ).pack(fill="x", ipady=5)

        buttons = tk.Frame(self.cloud_tab, bg=BG)
        buttons.pack(fill="x", pady=(18, 4))

        glowing_button(
            buttons,
            text="SAVE SETTINGS",
            command=self.save_cloud_settings,
            width=170,
            color="#168FC5"
        ).pack(side="left", padx=(0, 10))

        glowing_button(
            buttons,
            text="PUBLISH CONTENT",
            command=self.publish_cloud_content,
            width=190,
            color="#168B68"
        ).pack(side="left", padx=(0, 10))

        glowing_button(
            buttons,
            text="CHECK FOR NEW CONTENT",
            command=self.pull_cloud_content,
            width=215,
            color="#7950E8"
        ).pack(side="left")

        self.cloud_status_label = tk.Label(
            self.cloud_tab,
            text="Ready.",
            font=app_font(9),
            fg=MUTED,
            bg=BG,
            wraplength=860,
            justify="left"
        )
        self.cloud_status_label.pack(anchor="w", pady=(14, 0))

        last_sync = get_setting("cloud_last_sync", "") or "never"
        last_publish = get_setting("cloud_last_publish", "") or "never"
        tk.Label(
            self.cloud_tab,
            text=f"Last publish: {last_publish}   |   Last sync on this device: {last_sync}",
            font=app_font(8),
            fg=MUTED,
            bg=BG
        ).pack(anchor="w", pady=(6, 0))

    def _set_cloud_status(self, text):
        try:
            if self.cloud_status_label is not None and self.cloud_status_label.winfo_exists():
                self.cloud_status_label.config(text=text)
        except Exception:
            pass

    def _cloud_apply_settings(self):
        owner = self.cloud_owner_var.get().strip()
        repo = self.cloud_repo_var.get().strip()
        branch = self.cloud_branch_var.get().strip() or "main"
        token = self.cloud_token_var.get().strip()
        cloud_sync.save_config(owner, repo, branch, token or None)

    def save_cloud_settings(self):
        try:
            self._cloud_apply_settings()
            self._set_cloud_status("Settings saved on this computer.")
            messagebox.showinfo("Cloud Sync", "Cloud sync settings saved.")
        except Exception as error:
            messagebox.showerror("Cloud Sync", str(error))

    def publish_cloud_content(self):
        try:
            self._cloud_apply_settings()
        except Exception as error:
            messagebox.showerror("Cloud Sync", str(error))
            return

        self._set_cloud_status("Publishing to GitHub... please wait.")

        def progress(message):
            try:
                self.after(0, lambda: self._set_cloud_status(message))
            except Exception:
                pass

        def worker():
            try:
                result = cloud_sync.publish_to_cloud(progress=progress)
                lines = [
                    f"Published {result['materials']} material(s) and "
                    f"{result['announcements']} announcement(s) "
                    f"({result['uploaded']} file(s) uploaded)."
                ]
                if result.get("skipped"):
                    lines.append("Skipped: " + "; ".join(result["skipped"]))
                message = "\n".join(lines)
                try:
                    self.after(0, lambda: self._cloud_publish_done(message, True))
                except Exception:
                    pass
            except Exception as error:
                message = f"Publish failed: {error}"
                try:
                    self.after(0, lambda: self._cloud_publish_done(message, False))
                except Exception:
                    pass

        threading.Thread(target=worker, daemon=True).start()

    def _cloud_publish_done(self, message, ok):
        self._set_cloud_status(message)
        try:
            self.refresh_materials()
        except Exception:
            pass
        if ok:
            messagebox.showinfo("Cloud Sync", message)
        else:
            messagebox.showerror("Cloud Sync", message)

    def pull_cloud_content(self):
        try:
            self._cloud_apply_settings()
        except Exception as error:
            messagebox.showerror("Cloud Sync", str(error))
            return

        self._set_cloud_status("Checking GitHub for new content...")

        def progress(message):
            try:
                self.after(0, lambda: self._set_cloud_status(message))
            except Exception:
                pass

        def worker():
            try:
                result = cloud_sync.sync_from_cloud(progress=progress)
                message = (
                    "Sync finished: "
                    f"{result.get('added_materials', 0)} new material(s), "
                    f"{result.get('updated_materials', 0)} updated, "
                    f"{result.get('added_announcements', 0)} new announcement(s), "
                    f"{result.get('updated_announcements', 0)} updated."
                )
                if result.get("errors"):
                    message += "\nErrors: " + "; ".join(result["errors"][:5])
                try:
                    self.after(0, lambda: self._cloud_pull_done(message))
                except Exception:
                    pass
            except Exception as error:
                message = f"Sync failed: {error}"
                try:
                    self.after(0, lambda: self._cloud_pull_done(message))
                except Exception:
                    pass

        threading.Thread(target=worker, daemon=True).start()

    def _cloud_pull_done(self, message):
        self._set_cloud_status(message)
        try:
            self.refresh_materials()
        except Exception:
            pass
        try:
            self.refresh_announcements()
        except Exception:
            pass
        messagebox.showinfo("Cloud Sync", message)

    # LOGOUT

    def logout(self):

        if self.on_logout:
            self.destroy()
            self.on_logout()

            
