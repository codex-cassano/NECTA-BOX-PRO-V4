import time
import os
import time
import random
import json
import webbrowser
import vlc
import traceback
import os
import shutil
from PIL import Image, ImageTk, ImageOps
from tkinter import filedialog, messagebox
from PIL import Image, ImageTk, ImageOps, ImageDraw
import math
import pymupdf as fitz
from PIL import Image, ImageTk
import random
import tkinter as tk
from tkinter import messagebox
import ttkbootstrap as tb

_VLC_LOG_SILENCER = None

# =====================================
# PRACTICE EXAMS GRAPHICS
# =====================================

try:
    from PIL import Image, ImageTk, ImageDraw, ImageOps
    PIL_AVAILABLE = True

except ImportError:
    PIL_AVAILABLE = False

from database import (
    get_setting,
    save_setting,
    toggle_favourite,
    get_favourites,
    get_admins,
    get_admin,
    get_announcements,
    initialize_database,
    get_content,
    get_favourites,
    get_student,
    get_student_progress_summary,
    admin_exists,
    create_admin,
    verify_admin,
    verify_student_login,
    record_student_login,
    touch_student_session,
    mark_student_offline,
    record_admin_login,
    touch_admin_session,
    mark_admin_offline,
    set_admin_profile_picture,
    set_student_profile_picture,
    get_admin_login_security,
    record_admin_failed_attempt,
    reset_admin_login_security,
    get_unread_notification_count,
    get_student_notifications,
    mark_notification_read,
    mark_all_notifications_read,
    delete_notification,
    delete_read_notifications,
    clear_student_notifications,
    get_pending_toast_notifications,
    mark_notification_toast_sent,
    get_quiz_questions,
    get_quiz_subject_summary,
    save_quiz_result,
    get_student_quiz_results,
    get_student_quiz_stats
)

import branding
from branding import (
    load_logo_pil,
    get_logo_photo,
    get_app_icon_photo,
    get_circle_avatar_photo,
    get_round_rect_photo,
    save_avatar_file,
    initials_of,
    get_logo_path
)

from admin_page import AdminPage
import cloud_sync


# =====================================
# NECTA BOX PRO V4.0
# MAIN APPLICATION
# =====================================

# ==========================================
# GLOBAL VARIABLES
# ==========================================

current_page = None
current_admin_username = None
current_student = None
dashboard_favourites_refresh = None
current_theme = "dark"

admin_failed_attempts = 0
admin_lock_until = 0

# ==========================================
# INITIALIZE DATABASE
# ==========================================

initialize_database()

app = tb.Window(themename="bootstrap-dark")
app.title("NECTA BOX PRO V4.0")
app.geometry("1200x720")
app.minsize(950, 600)


# =====================================
# APPLICATION ICON - WINDOWS
# =====================================

APP_ICON_ICO = branding.APP_ICON_ICO

try:
    branding.rebuild_app_icon()
except Exception as e:
    print("ICON BUILD ERROR:", e)

try:
    _root_icon_photo = get_app_icon_photo(256, master=app)
    if _root_icon_photo is not None:
        app.iconphoto(True, _root_icon_photo)
        app._root_icon_photo = _root_icon_photo
except Exception as e:
    print("WINDOW ICON PHOTO ERROR:", e)

try:
    # The multi-size .ico carries crisp 16-256 px frames, so it is applied
    # last to win over the single-photo fallback on Windows.
    app.iconbitmap(default=APP_ICON_ICO)
    app.iconbitmap(APP_ICON_ICO)

except Exception as e:
    print("WINDOW ICON ERROR:", e)


def _reapply_root_icon():
    """Re-apply icons once the window is fully mapped (taskbar cache)."""
    try:
        if os.path.isfile(APP_ICON_ICO):
            app.iconbitmap(default=APP_ICON_ICO)
            app.iconbitmap(APP_ICON_ICO)
    except Exception:
        pass
    try:
        photo = get_app_icon_photo(256, master=app)
        if photo is not None:
            app.iconphoto(True, photo)
            app._root_icon_photo = photo
    except Exception:
        pass


try:
    app.after(400, _reapply_root_icon)
    app.after(1600, _reapply_root_icon)
except Exception:
    pass


def set_window_icon(window):
    """Apply the NECTA BOX PRO icon to any Toplevel window."""
    try:
        photo = get_app_icon_photo(64, master=window)
        if photo is not None:
            window.iconphoto(False, photo)
            window._window_icon_photo = photo
    except Exception:
        pass

    try:
        if os.path.isfile(APP_ICON_ICO):
            window.iconbitmap(APP_ICON_ICO)
    except Exception as error:
        print("WINDOW ICON ERROR:", error)


def refresh_all_window_icons():
    """Re-apply the current app icon to the root window and all Toplevels."""
    try:
        branding.rebuild_app_icon()
    except Exception as error:
        print("ICON REFRESH ERROR:", error)

    try:
        photo = get_app_icon_photo(256, master=app)
        if photo is not None:
            app.iconphoto(True, photo)
            app._root_icon_photo = photo
    except Exception:
        pass

    try:
        app.iconbitmap(APP_ICON_ICO)
    except Exception:
        pass

    for window in app.winfo_children():
        if isinstance(window, tk.Toplevel):
            try:
                photo = get_app_icon_photo(64, master=window)
                if photo is not None:
                    window.iconphoto(False, photo)
                    window._window_icon_photo = photo
            except Exception:
                pass
            try:
                window.iconbitmap(APP_ICON_ICO)
            except Exception:
                pass


def refresh_sidebar_brand_logo():
    """Reload the logo image shown in the sidebar brand area."""
    try:
        if not brand_icon.winfo_exists():
            return
        photo = get_app_icon_photo(54, master=brand_icon)
        if photo is not None:
            brand_icon.config(image=photo, text="")
            brand_icon.image = photo
    except Exception as error:
        print("BRAND LOGO REFRESH ERROR:", error)


# =====================================
# SCROLLABLE CANVAS SUPPORT
# =====================================

PAGE_APP_BINDINGS = (
    "<MouseWheel>",
    "<Shift-MouseWheel>",
    "<TouchpadScroll>",
    "<Button-4>",
    "<Button-5>",
    "<Up>",
    "<Down>",
    "<Left>",
    "<Right>",
    "<Prior>",
    "<Next>",
    "<Home>",
    "<End>",
    "<Control-c>",
    "<Control-C>",
    "<Control-a>",
    "<Control-A>"
)

SCROLL_APP_BINDINGS = PAGE_APP_BINDINGS

active_video_key_handler = None

SCROLL_FOCUS_BLOCKERS = {
    "Entry",
    "TEntry",
    "Text",
    "TText",
    "Listbox",
    "Combobox",
    "TCombobox",
    "Spinbox",
    "TSpinbox",
    "Treeview"
}

# Tk gives Scrollbar/TScrollbar their own class bindings for wheel and
# <TouchpadScroll>; letting those run avoids scrolling twice.
SCROLLBAR_CLASSES = ("Scrollbar", "TScrollbar")

SCROLL_TARGETS = []


def _target_alive(target):
    try:
        return (
            target["container"].winfo_exists()
            and target["canvas"].winfo_exists()
        )
    except Exception:
        return False


def _widget_inside(widget, ancestor):
    while widget is not None:
        if widget is ancestor:
            return True
        try:
            widget = widget.master
        except Exception:
            break
    return False


def _widget_class(widget):
    try:
        return widget.winfo_class() if widget is not None else ""
    except Exception:
        return ""


def _scroll_canvas_y(canvas, amount):
    # amount is in "steps" of 24 px (arrow keys use +/-2 -> 48 px)
    return scroll_canvas_by_pixels(canvas, dy=amount * 24)


def _scroll_canvas_x(canvas, amount):
    return scroll_canvas_by_pixels(canvas, dx=amount * 24)


WHEEL_NOTCH_PIXELS = 72


def scroll_canvas_by_pixels(canvas, dx=0, dy=0):
    """Scroll a canvas by an exact pixel amount.

    Used for mouse wheel and precision-touchpad scrolling so both move the
    view smoothly (one wheel notch = 72 px, small touchpad deltas scale
    proportionally instead of jumping a whole line).
    """

    moved = False
    try:
        if dy:
            first, last = canvas.yview()
            span = last - first
            if 0 < span < 0.999:
                view_height = canvas.winfo_height()
                if view_height > 1:
                    new_first = first + (dy * span / view_height)
                    new_first = max(0.0, min(1.0 - span, new_first))
                    if abs(new_first - first) > 1e-9:
                        canvas.yview_moveto(new_first)
                    moved = True
        if dx:
            first, last = canvas.xview()
            span = last - first
            if 0 < span < 0.999:
                view_width = canvas.winfo_width()
                if view_width > 1:
                    new_first = first + (dx * span / view_width)
                    new_first = max(0.0, min(1.0 - span, new_first))
                    if abs(new_first - first) > 1e-9:
                        canvas.xview_moveto(new_first)
                    moved = True
    except tk.TclError:
        pass
    return moved


def _target_for_widget(widget):
    if widget is None:
        return None
    for target in reversed(SCROLL_TARGETS):
        if (
            _widget_inside(widget, target["container"])
            or _widget_inside(widget, target["canvas"])
        ):
            return target
    return None


def _active_scroll_target():
    global SCROLL_TARGETS

    SCROLL_TARGETS = [t for t in SCROLL_TARGETS if _target_alive(t)]

    if not SCROLL_TARGETS:
        return None

    pointer_widget = None
    try:
        pointer_widget = app.winfo_containing(
            app.winfo_pointerx(),
            app.winfo_pointery()
        )
    except Exception:
        pointer_widget = None

    target = _target_for_widget(pointer_widget)
    if target is not None:
        return target

    try:
        focus_widget = app.focus_get()
    except Exception:
        focus_widget = None

    if focus_widget is not None:
        target = _target_for_widget(focus_widget)
        if target is not None:
            return target

    return SCROLL_TARGETS[-1]


def _on_app_mousewheel(event):
    if _widget_class(getattr(event, "widget", None)) in SCROLLBAR_CLASSES:
        return None

    target = (
        _target_for_widget(getattr(event, "widget", None))
        or _active_scroll_target()
    )
    if target is None:
        return None

    delta = getattr(event, "delta", 0)
    if not delta:
        return None

    # Fractional accumulation keeps fine touchpad deltas smooth while a
    # full wheel notch moves the classic 3 lines (72 px).
    accum = target.get("wheel_accum", 0.0) + delta * (WHEEL_NOTCH_PIXELS / 120.0)
    pixels = int(accum)
    target["wheel_accum"] = accum - pixels
    if pixels == 0:
        return "break"

    canvas = target["canvas"]
    horizontal = bool(getattr(event, "state", 0) & 0x0001)

    if horizontal:
        if scroll_canvas_by_pixels(canvas, dx=-pixels):
            return "break"

    if scroll_canvas_by_pixels(canvas, dy=-pixels):
        return "break"

    return None


def _on_app_linux_wheel(event):
    if _widget_class(getattr(event, "widget", None)) in SCROLLBAR_CLASSES:
        return None

    target = (
        _target_for_widget(getattr(event, "widget", None))
        or _active_scroll_target()
    )
    if target is None:
        return None

    direction = -1 if getattr(event, "num", 4) == 4 else 1

    if scroll_canvas_by_pixels(target["canvas"], dy=direction * WHEEL_NOTCH_PIXELS):
        return "break"

    return None


def _precise_scroll_deltas(event):
    """Unpack Tk 8.7+/9 <TouchpadScroll> pixel deltas (TIP 684)."""

    try:
        packed = int(getattr(event, "delta", 0) or 0)
    except (TypeError, ValueError):
        return 0, 0
    dx = packed >> 16
    low = packed & 0xFFFF
    dy = low if low < 0x8000 else low - 0x10000
    return dx, dy


def _on_app_touchpad_scroll(event):
    # Tk 9 delivers laptop two-finger scrolling as <TouchpadScroll> (pixel
    # deltas packed into one int); canvases have no built-in binding for it,
    # so without this handler touchpad scrolling does nothing at all.
    if _widget_class(getattr(event, "widget", None)) in SCROLLBAR_CLASSES:
        return None

    target = (
        _target_for_widget(getattr(event, "widget", None))
        or _active_scroll_target()
    )
    if target is None:
        return None

    dx, dy = _precise_scroll_deltas(event)
    if not dx and not dy:
        return None

    canvas = target["canvas"]

    if dy and scroll_canvas_by_pixels(canvas, dy=-dy):
        return "break"

    if dx and scroll_canvas_by_pixels(canvas, dx=-dx):
        return "break"

    return None


def _on_app_key_scroll(event):
    widget = event.widget

    if _widget_class(widget) in SCROLL_FOCUS_BLOCKERS:
        return None

    target = _active_scroll_target()
    if target is None:
        return None

    canvas = target["canvas"]
    key = getattr(event, "keysym", "")

    try:
        if key == "Up":
            return "break" if _scroll_canvas_y(canvas, -2) else None
        if key == "Down":
            return "break" if _scroll_canvas_y(canvas, 2) else None
        if key == "Left":
            if not _scroll_canvas_x(canvas, -2):
                _scroll_canvas_y(canvas, -2)
            return "break"
        if key == "Right":
            if not _scroll_canvas_x(canvas, 2):
                _scroll_canvas_y(canvas, 2)
            return "break"
        if key == "Prior":
            canvas.yview_scroll(-1, "pages")
            return "break"
        if key == "Next":
            canvas.yview_scroll(1, "pages")
            return "break"
        if key == "Home":
            canvas.yview_moveto(0)
            try:
                x_first, x_last = canvas.xview()
                if (x_last - x_first) < 0.999:
                    canvas.xview_moveto(0)
            except tk.TclError:
                pass
            return "break"
        if key == "End":
            canvas.yview_moveto(1)
            return "break"
    except tk.TclError:
        return None

    return None


def bind_scrollable_canvas(container, canvas):
    """Register a canvas for global wheel, touchpad and arrow-key scrolling."""

    global SCROLL_TARGETS

    SCROLL_TARGETS = [t for t in SCROLL_TARGETS if _target_alive(t)]

    for target in SCROLL_TARGETS:
        if target["container"] is container and target["canvas"] is canvas:
            break
    else:
        SCROLL_TARGETS.append({
            "container": container,
            "canvas": canvas,
            "wheel_accum": 0.0
        })

    app.bind("<MouseWheel>", _on_app_mousewheel)
    app.bind("<Shift-MouseWheel>", _on_app_mousewheel)
    app.bind("<Button-4>", _on_app_linux_wheel)
    app.bind("<Button-5>", _on_app_linux_wheel)
    try:
        app.bind("<TouchpadScroll>", _on_app_touchpad_scroll)
    except tk.TclError:
        pass

    for sequence in (
        "<Up>", "<Down>", "<Left>", "<Right>",
        "<Prior>", "<Next>", "<Home>", "<End>"
    ):
        app.bind(sequence, _on_app_key_scroll)


def unregister_scroll_targets():
    global SCROLL_TARGETS
    SCROLL_TARGETS = []

# =====================================
# GLOBAL THEME SYSTEM
# =====================================

DARK_THEME = {
    "BG": "#101522",
    "SIDEBAR": "#171F30",
    "CARD": "#1D293D",
    "PURPLE": "#7950E8",
    "WHITE": "#FFFFFF",
    "MUTED": "#AAB4C8",
    "BORDER": "#344563"
}

LIGHT_THEME = {
    "BG": "#F1F5F9",
    "SIDEBAR": "#FFFFFF",
    "CARD": "#FFFFFF",
    "PURPLE": "#7950E8",
    "WHITE": "#172033",
    "MUTED": "#64748B",
    "BORDER": "#CBD5E1"
}

# =====================================
# SETTINGS STORAGE SYSTEM
# =====================================

SETTINGS_FILE = os.path.join(
    os.path.dirname(os.path.abspath(__file__)),
    "settings.json"
)

# VIDEO PLAYER SCROLL MEMORY
resources_canvas = None
resources_scroll_position = 0.0



def get_setting(key, default=None):

    try:
        if os.path.exists(SETTINGS_FILE):
            with open(SETTINGS_FILE, "r", encoding="utf-8") as file:
                settings = json.load(file)

            return settings.get(key, default)

    except (json.JSONDecodeError, OSError):
        pass

    return default


def save_setting(key, value):

    settings = {}

    try:
        if os.path.exists(SETTINGS_FILE):
            with open(SETTINGS_FILE, "r", encoding="utf-8") as file:
                settings = json.load(file)

            if not isinstance(settings, dict):
                settings = {}

    except (json.JSONDecodeError, OSError):
        settings = {}

    settings[key] = value

    try:
        with open(SETTINGS_FILE, "w", encoding="utf-8") as file:
            json.dump(settings, file, indent=4)

    except OSError as error:
        print("SETTINGS SAVE ERROR:", error)

current_theme = get_setting("theme", "dark")

if current_theme not in ("dark", "light"):
    current_theme = "dark"

def apply_theme_colors():

    global BG, SIDEBAR, CARD
    global PURPLE, WHITE, MUTED

    palette = (
        LIGHT_THEME
        if current_theme == "light"
        else DARK_THEME
    )

    BG = palette["BG"]
    SIDEBAR = palette["SIDEBAR"]
    CARD = palette["CARD"]
    PURPLE = palette["PURPLE"]
    WHITE = palette["WHITE"]
    MUTED = palette["MUTED"]

    return palette


apply_theme_colors()

# GLOBAL FONT SIZE
FONT_SIZE = get_setting("font_size", 12)

try:
    FONT_SIZE = int(FONT_SIZE)
except (TypeError, ValueError):
    FONT_SIZE = 12

FONT_SIZE = max(9, min(FONT_SIZE, 20))

# GLOBAL PAGE VARIABLES
current_page = "Dashboard"
current_admin_username = None


def rebuild_current_page_after_style_change():
    page_name = current_page

    try:
        if page_name == "Settings":
            show_settings()

        elif page_name == "Admin Panel":
            if current_admin_username:
                open_admin_page(current_admin_username)

        elif page_name == "Profile":
            if current_student or current_admin_username:
                show_profile()

        elif page_name == "My Results":
            if current_student or current_admin_username:
                show_my_results()

        elif page_name == "Practice Exams":
            if current_student or current_admin_username:
                show_practice_exams()

        elif page_name in ("Dashboard", "Student Dashboard"):
            if current_student or current_admin_username:
                show_dashboard()

        elif page_name in (
            "Exams / Past Papers", "Notes", "Videos", "Favourites"
        ):
            resource_types = {
                "Exams / Past Papers": "exam",
                "Notes": "note",
                "Videos": "video",
                "Favourites": "favourite"
            }
            if current_student or current_admin_username:
                show_resources(page_name, resource_types[page_name])

        elif page_name == "Notifications":
            if current_student:
                show_notifications()

        elif page_name == "Terms & Conditions":
            show_terms_conditions()

        else:
            refresh_header()
    except Exception as error:
        print("STYLE REBUILD ERROR:", error)


def change_font_size(size):

    global FONT_SIZE

    FONT_SIZE = max(9, min(int(size), 20))

    save_setting("font_size", FONT_SIZE)

    rebuild_current_page_after_style_change()

def app_font(size=10, weight="normal", family="Segoe UI"):
    adjusted_size = size + (FONT_SIZE - 12)
    adjusted_size = max(7, adjusted_size)
    return (family, adjusted_size, weight)


# =====================================
# NECTA BOX PRO - PREMIUM UI ENGINE
# =====================================

import tkinter.font as tkfont

PREMIUM_RADIUS = 22
PREMIUM_BORDER = "#344563"
PREMIUM_GLOW = "#7950E8"
PREMIUM_HIGHLIGHT = "#35E8FF"


def rounded_points(x1, y1, x2, y2, radius):
    """Create smooth rounded rectangle coordinates."""
    r = min(radius, (x2 - x1) / 2, (y2 - y1) / 2)

    return [
        x1+r, y1,
        x2-r, y1,
        x2, y1,
        x2, y1+r,
        x2, y2-r,
        x2, y2,
        x2-r, y2,
        x1+r, y2,
        x1, y2,
        x1, y2-r,
        x1, y1+r,
        x1, y1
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


def create_premium_card(parent, width=300, height=180,
                        bg=CARD, radius=22, glow=PREMIUM_GLOW):

    card = tk.Canvas(
        parent,
        width=width,
        height=height,
        bg=parent.cget("bg"),
        highlightthickness=0,
        bd=0
    )

    card.pack_propagate(False)

    card_bg = card.create_polygon(
        rounded_points(3, 3, width-3, height-3, radius),
        smooth=True,
        splinesteps=24,
        fill=bg,
        outline=PREMIUM_BORDER,
        width=1
    )

    # Soft top highlight
    highlight = card.create_line(
        30, 5, width-30, 5,
        fill=glow,
        width=2,
        capstyle="round"
    )

    # Content area
    content = tk.Frame(card, bg=bg)

    card.create_window(
        12, 12,
        anchor="nw",
        window=content,
        width=width-24,
        height=height-24
    )

    # Moving shine
    shine = card.create_line(
        -50, 12, -10, 12,
        fill=PREMIUM_HIGHLIGHT,
        width=3,
        capstyle="round"
    )

    animation_running = True
    shine_position = -60

    def animate_shine():
        nonlocal shine_position

        if not animation_running:
            return

        try:
            if not card.winfo_exists():
                return

            shine_position += 5

            if shine_position > width + 60:
                shine_position = -60

            card.coords(
                shine,
                shine_position, 12,
                shine_position + 45, 12
            )

            card.after(35, animate_shine)

        except tk.TclError:
            return

    def on_enter(event=None):
        card.itemconfig(card_bg, outline=glow, width=2)
        card.itemconfig(highlight, fill=PREMIUM_HIGHLIGHT)

    def on_leave(event=None):
        card.itemconfig(card_bg, outline=PREMIUM_BORDER, width=1)
        card.itemconfig(highlight, fill=glow)

    card.bind("<Enter>", on_enter)
    card.bind("<Leave>", on_leave)
    content.bind("<Enter>", on_enter)
    content.bind("<Leave>", on_leave)

    animate_shine()

    return card, content


def animated_stat_card(parent, title, value, accent, symbol="", height=110,
                       bg=None, value_size=24, formatter=None, delay=0,
                       click_command=None):
    """Stat card with count-up value, moving shine and hover highlight."""

    base_bg = bg or BG
    card = tk.Canvas(
        parent,
        bg=base_bg,
        height=height,
        highlightthickness=0,
        bd=0
    )

    try:
        numeric = float(value)
        animatable = True
    except (TypeError, ValueError):
        numeric = 0.0
        animatable = False

    def fmt(amount):
        if formatter is not None:
            return formatter(amount)
        return str(int(round(amount)))

    state = {
        "shown": 0.0,
        "hover": False,
        "shine_x": -60.0,
        "alive": True,
        "display": fmt(0) if animatable else str(value),
        "shine_item": None,
        "num_item": None
    }

    def redraw():
        try:
            if not card.winfo_exists():
                return
        except tk.TclError:
            return

        width = card.winfo_width()
        height_now = card.winfo_height()
        if width <= 8 or height_now <= 8:
            return

        light = current_theme == "light"
        card.delete("all")

        if state["hover"]:
            card_fill = "#EAF1FB" if light else "#263653"
            outline = accent
            outline_width = 2
        else:
            card_fill = CARD
            outline = "#D5DEEC" if light else "#293650"
            outline_width = 1

        draw_rounded_rectangle(
            card, 4, 6, width - 2, height_now - 1,
            radius=19,
            fill="#D7E0EE" if light else "#0B1020",
            outline=""
        )
        draw_rounded_rectangle(
            card, 2, 2, width - 5, height_now - 6,
            radius=19,
            fill=card_fill,
            outline=outline,
            width=outline_width
        )
        draw_rounded_rectangle(
            card, 16, 13, width - 20, 18,
            radius=3,
            fill=accent,
            outline=""
        )

        state["shine_item"] = card.create_line(
            state["shine_x"], 24,
            state["shine_x"] + 30, 52,
            fill=accent if light else "#A9F5FF",
            width=3,
            capstyle="round"
        )

        if symbol:
            card.create_text(
                width - 18, 42,
                text=symbol,
                anchor="e",
                fill=accent,
                font=("Segoe UI Symbol", 17, "bold")
            )

        card.create_text(
            16, height_now - 21,
            text=title,
            anchor="w",
            fill=accent if state["hover"] else MUTED,
            font=app_font(8, "bold")
        )

        state["num_item"] = card.create_text(
            16, height_now / 2 + 4,
            text=state["display"],
            anchor="w",
            fill=WHITE,
            font=app_font(value_size, "bold")
        )

    def show_current():
        try:
            if state["num_item"] is not None and card.winfo_exists():
                card.itemconfigure(state["num_item"], text=state["display"])
                return
        except tk.TclError:
            return
        redraw()

    def animate_value():
        if not state["alive"]:
            return
        diff = numeric - state["shown"]
        if abs(diff) <= 0.5 or not animatable:
            state["shown"] = numeric
            state["display"] = fmt(numeric)
            show_current()
            return
        step = diff * 0.22
        if abs(step) < 0.6:
            step = 0.6 if step > 0 else -0.6
        state["shown"] += step
        if (diff > 0 and state["shown"] >= numeric) or (diff < 0 and state["shown"] <= numeric):
            state["shown"] = numeric
        state["display"] = fmt(state["shown"])
        show_current()
        try:
            card.after(22, animate_value)
        except tk.TclError:
            return

    def tick_shine():
        if not state["alive"]:
            return
        try:
            if not card.winfo_exists():
                return
            width = card.winfo_width()
            if width > 8 and state["shine_item"] is not None:
                state["shine_x"] += 3.2
                if state["shine_x"] > width + 40:
                    state["shine_x"] = -60
                card.coords(
                    state["shine_item"],
                    state["shine_x"], 24,
                    state["shine_x"] + 30, 52
                )
            card.after(45, tick_shine)
        except tk.TclError:
            return

    def on_enter(event=None):
        state["hover"] = True
        redraw()

    def on_leave(event=None):
        state["hover"] = False
        redraw()

    card.bind("<Configure>", lambda event: redraw())
    card.bind("<Enter>", on_enter)
    card.bind("<Leave>", on_leave)

    if click_command is not None:
        card.configure(cursor="hand2")
        card.bind("<Button-1>", lambda event: click_command())

    def start_animation():
        try:
            if not card.winfo_exists():
                return
        except tk.TclError:
            return
        redraw()
        animate_value()

    try:
        card.after(120 + int(delay), start_animation)
    except tk.TclError:
        pass
    tick_shine()

    return card


current_page = "Dashboard"


# =====================================
# MAIN LAYOUT
# =====================================

main_frame = tk.Frame(app, bg=BG)
main_frame.pack(fill="both", expand=True)

sidebar_rail = tk.Frame(
    main_frame,
    bg=SIDEBAR,
    width=76
)

sidebar_rail.pack(side="left", fill="y")
sidebar_rail.pack_propagate(False)

# Content area first, sidebar after, so the placed sidebar overlay sits on
# top of the page without needing a restack (which forces a full repaint).
content_area = tk.Frame(main_frame, bg=BG)
content_area.pack(side="right", fill="both", expand=True)

sidebar = tk.Frame(
    main_frame,
    bg=SIDEBAR,
    width=76
)

sidebar.place(x=0, y=0, relheight=1.0, width=76)

# =====================================
# SIDEBAR ANIMATION SETTINGS
# =====================================

SIDEBAR_COLLAPSED_WIDTH = 76
SIDEBAR_EXPANDED_WIDTH = 250

sidebar_animation_job = None
sidebar_is_expanded = False
sidebar_pinned_open = False


def _set_sidebar_chrome(expanded):
    """Pack/unpack the text widgets for the target sidebar state."""

    if expanded:

        brand_frame.pack_configure(padx=16, pady=(10, 6))
        logo_label.pack(anchor="w")
        logo_subtitle.pack(anchor="w", pady=(2, 0))

        sidebar_logout_button.config(width=190)

        for widgets in sidebar_buttons.values():
            widgets[2].pack(
                side="left",
                fill="both",
                expand=True
            )

    else:

        brand_frame.pack_configure(padx=11, pady=(10, 6))
        logo_label.pack_forget()
        logo_subtitle.pack_forget()

        sidebar_logout_button.config(width=46)

        for widgets in sidebar_buttons.values():
            widgets[2].pack_forget()

    draw_sidebar_logout("#702C42")
    update_sidebar_footer_labels()


def _update_sidebar_toggle_icon():
    try:
        sidebar_toggle_button.config(
            text="«" if sidebar_is_expanded else "»"
        )
    except Exception:
        pass


def animate_sidebar(expand):

    global sidebar_animation_job, sidebar_is_expanded

    target_width = (
        SIDEBAR_EXPANDED_WIDTH
        if expand else SIDEBAR_COLLAPSED_WIDTH
    )

    if sidebar_animation_job is not None:
        try:
            app.after_cancel(sidebar_animation_job)
        except Exception:
            pass
        sidebar_animation_job = None

    try:
        current_width = int(sidebar.winfo_width())
    except Exception:
        current_width = target_width

    if current_width < 10:
        current_width = target_width

    if sidebar_is_expanded == expand and current_width == target_width:
        return

    start_width = current_width
    sidebar_is_expanded = expand

    # Repack text widgets once per toggle, then only animate the width.
    _set_sidebar_chrome(expand)
    _update_sidebar_toggle_icon()

    if start_width == target_width:
        try:
            sidebar.place_configure(x=0, width=target_width)
        except Exception:
            pass
        return

    if expand:
        try:
            sidebar.lift()
        except Exception:
            pass

    steps = 8
    frame_ms = 16

    def _step(step=1):
        global sidebar_animation_job

        sidebar_animation_job = None

        try:
            if not sidebar.winfo_exists():
                return
        except tk.TclError:
            return

        progress = step / steps
        eased = 1 - (1 - progress) ** 3
        width_now = int(round(
            start_width + (target_width - start_width) * eased
        ))

        try:
            sidebar.place_configure(x=0, width=width_now)
        except Exception:
            return

        if step < steps:
            sidebar_animation_job = app.after(
                frame_ms, lambda: _step(step + 1)
            )
        else:
            try:
                sidebar.place_configure(x=0, width=target_width)
            except Exception:
                pass
            draw_sidebar_logout("#702C42")
            update_sidebar_footer_labels()

    _step(1)

    if expand and not sidebar_pinned_open:
        _start_sidebar_watchdog()


sidebar_watchdog_job = None


def _sidebar_pointer_inside():
    try:
        x = app.winfo_pointerx()
        y = app.winfo_pointery()
        left = sidebar.winfo_rootx()
        top = sidebar.winfo_rooty()
        right = left + sidebar.winfo_width()
        bottom = top + sidebar.winfo_height()
        return left <= x <= right and top <= y <= bottom
    except Exception:
        return True


def _start_sidebar_watchdog():
    global sidebar_watchdog_job

    if sidebar_watchdog_job is not None:
        return

    def _watch():
        global sidebar_watchdog_job
        sidebar_watchdog_job = None

        try:
            if not sidebar.winfo_exists():
                return
        except tk.TclError:
            return

        if not sidebar_is_expanded or sidebar_pinned_open:
            return

        if not _sidebar_pointer_inside():
            animate_sidebar(False)
            return

        try:
            sidebar_watchdog_job = app.after(140, _watch)
        except Exception:
            sidebar_watchdog_job = None

    try:
        sidebar_watchdog_job = app.after(180, _watch)
    except Exception:
        sidebar_watchdog_job = None


def toggle_sidebar_pin(event=None):
    global sidebar_pinned_open

    sidebar_pinned_open = not sidebar_is_expanded
    animate_sidebar(not sidebar_is_expanded)



# =====================================
# SIDEBAR MOUSE CONTROL
# =====================================

def sidebar_mouse_enter(event=None):
    if sidebar_pinned_open:
        return
    if not sidebar_is_expanded:
        animate_sidebar(True)


def sidebar_mouse_leave(event=None):

    if sidebar_pinned_open:
        return

    try:
        x = app.winfo_pointerx()
        y = app.winfo_pointery()

        left = sidebar.winfo_rootx()
        top = sidebar.winfo_rooty()
        right = left + sidebar.winfo_width()
        bottom = top + sidebar.winfo_height()

        if left <= x <= right and top <= y <= bottom:
            return

    except Exception:
        pass

    animate_sidebar(False)


def bind_sidebar_hover(widget):

    widget.bind("<Enter>", sidebar_mouse_enter, add="+")
    widget.bind("<Leave>", sidebar_mouse_leave, add="+")

    for child in widget.winfo_children():
        bind_sidebar_hover(child)






# =====================================
# NECTA BOX PRO - PREMIUM SIDEBAR
# =====================================


# SIDEBAR THEME COLORS

if current_theme == "light":
    SIDEBAR_BG = "#FFFFFF"
    SIDEBAR_HOVER = "#E8EEF7"
    SIDEBAR_ACTIVE = "#EDE7FF"
    SIDEBAR_ACCENT = "#7950E8"
else:
    SIDEBAR_BG = "#111A2B"
    SIDEBAR_HOVER = "#202D46"
    SIDEBAR_ACTIVE = "#302254"
    SIDEBAR_ACCENT = "#9B5CFF"

sidebar.config(bg=SIDEBAR_BG)
sidebar_rail.config(bg=SIDEBAR_BG)

# Fixed-width interior: the outer sidebar acts as a clipping viewport so
# expanding/collapsing never relayouts the navigation children.
sidebar_inner = tk.Frame(
    sidebar,
    bg=SIDEBAR_BG,
    width=SIDEBAR_EXPANDED_WIDTH
)
sidebar_inner.place(x=0, y=0, relheight=1.0, width=SIDEBAR_EXPANDED_WIDTH)

# Collapse / expand toggle (pin the sidebar open or closed)
sidebar_toggle_button = tk.Label(
    sidebar,
    text="»",
    font=("Segoe UI", 13, "bold"),
    fg="#8FA2C2" if current_theme != "light" else "#64748B",
    bg=SIDEBAR_BG,
    cursor="hand2"
)
sidebar_toggle_button.place(relx=1.0, x=-12, y=18, anchor="ne")
sidebar_toggle_button.bind("<Button-1>", toggle_sidebar_pin)
sidebar_toggle_button.bind(
    "<Enter>",
    lambda e: sidebar_toggle_button.config(fg="#35E8FF")
)
sidebar_toggle_button.bind(
    "<Leave>",
    lambda e: sidebar_toggle_button.config(
        fg="#8FA2C2" if current_theme != "light" else "#64748B"
    )
)


# Branding
brand_frame = tk.Frame(
    sidebar_inner,
    bg=SIDEBAR_BG
)
brand_frame.pack(fill="x", padx=11, pady=(10, 6))

brand_icon = tk.Label(
    brand_frame,
    text="",
    bg=SIDEBAR_BG,
    highlightthickness=0,
    bd=0
)
brand_icon.pack(anchor="w")

_brand_logo_photo = get_app_icon_photo(54, master=brand_icon)

if _brand_logo_photo is not None:
    brand_icon.config(image=_brand_logo_photo)
    brand_icon.image = _brand_logo_photo
else:
    brand_icon.config(
        text="✦",
        font=("Segoe UI Symbol", 28, "bold"),
        fg="#35E8FF"
    )

logo_label = tk.Label(
    brand_frame,
    text="NECTA BOX PRO",
    font=("Segoe UI", 15, "bold"),
    fg=WHITE,
    bg=SIDEBAR_BG
)

logo_label.pack(anchor="w", pady=(6, 0))

logo_subtitle = tk.Label(
    brand_frame,
    text="V4.0  •  LEARNING PLATFORM",
    font=("Segoe UI", 7, "bold"),
    fg="#8FA2C2",
    bg=SIDEBAR_BG
)
logo_subtitle.pack(anchor="w", pady=(2, 0))

# Ficha maandishi wakati app inaanza
logo_label.pack_forget()
logo_subtitle.pack_forget()

tk.Frame(
    sidebar_inner,
    bg="#293650" if current_theme != "light" else "#CBD5E1",
    height=1
).pack(fill="x", padx=10, pady=(0, 6))


# Navigation configuration
NAV_ICONS = {
    "Dashboard": "⌂",
    "Profile": "◉",
    "Exams / Past Papers": "▤",
    "Notes": "▧",
    "Videos": "▶",
    "Favourites": "★",
    "Practice Exams": "✎",
    "My Results": "◈",
    "Settings": "⚙",
    "Admin Panel": "♙"
}

sidebar_buttons = {}
active_sidebar_page = None



def set_active_sidebar(label):

    global active_sidebar_page
    active_sidebar_page = label

    if current_theme == "light":
        normal_bg = "#FFFFFF"
        normal_fg = "#475569"
        normal_icon = "#64748B"
        active_bg = "#EDE7FF"
        active_fg = "#172033"
    else:
        normal_bg = SIDEBAR_BG
        normal_fg = "#AAB4C8"
        normal_icon = "#8294B5"
        active_bg = SIDEBAR_ACTIVE
        active_fg = "#FFFFFF"

    for name, widgets in sidebar_buttons.items():

        frame, icon_label, text_label, indicator, notification_badge = widgets

        if name == label:
            bg_color = active_bg
            fg_color = active_fg
            icon_color = "#35E8FF"
            indicator_color = SIDEBAR_ACCENT
        else:
            bg_color = normal_bg
            fg_color = normal_fg
            icon_color = normal_icon
            indicator_color = normal_bg

        frame.config(bg=bg_color)
        icon_label.config(bg=bg_color, fg=icon_color)
        text_label.config(
            bg=bg_color,
            fg=fg_color,
            font=(
                "Segoe UI",
                10,
                "bold" if name == label else "normal"
            )
        )
        indicator.config(bg=indicator_color)




header_bell_canvas = None
notification_panel_window = None
toast_windows = []
TOAST_POLL_MS = 4000


def draw_header_bell():
    canvas = header_bell_canvas

    if canvas is None:
        return

    try:
        if not canvas.winfo_exists():
            return
    except tk.TclError:
        return

    canvas.delete("all")

    width = int(canvas.cget("width"))
    height = int(canvas.cget("height"))

    canvas.create_polygon(
        rounded_points(3, 3, width - 3, height - 3, 15),
        smooth=True,
        splinesteps=20,
        fill=CARD,
        outline="#344563",
        width=1,
        tags="bell_bg"
    )

    canvas.create_text(
        width / 2,
        height / 2,
        text="🔔",
        fill=WHITE,
        font=("Segoe UI Emoji", 16)
    )

    count = 0

    if current_student is not None:
        try:
            count = get_unread_notification_count(
                current_student["student_id"]
            )
        except Exception:
            count = 0

    if count > 0:
        badge_text = str(count) if count < 100 else "99+"
        canvas.create_oval(
            width - 24, 2,
            width - 2, 24,
            fill="#F02D3A",
            outline="#B91C2C",
            width=1
        )
        canvas.create_text(
            width - 13, 13,
            text=badge_text,
            fill="#FFFFFF",
            font=("Segoe UI", 7, "bold")
        )


def update_notification_badge():
    draw_header_bell()

    if current_student is not None:
        try:
            if notification_panel_window is not None and notification_panel_window.winfo_exists():
                refresh_notification_panel()
        except Exception:
            pass


def _close_toast(toast):
    try:
        if toast in toast_windows:
            toast_windows.remove(toast)
    except Exception:
        pass

    try:
        if toast.winfo_exists():
            toast.destroy()
    except Exception:
        pass


def _show_in_app_toast(title, message):
    toast = tk.Toplevel(app)
    toast.overrideredirect(True)
    try:
        toast.attributes("-topmost", True)
    except tk.TclError:
        pass

    width = 372
    height = 96

    alive = 0
    for window in list(toast_windows):
        try:
            if window.winfo_exists():
                alive += 1
            else:
                toast_windows.remove(window)
        except Exception:
            try:
                toast_windows.remove(window)
            except Exception:
                pass

    screen_width = app.winfo_screenwidth()
    screen_height = app.winfo_screenheight()

    x = max(10, screen_width - width - 18)
    y = max(10, screen_height - height - 70 - alive * (height + 10))

    toast.geometry(f"{width}x{height}+{x}+{y}")
    toast.configure(bg="#0B1020")

    outer = tk.Frame(
        toast,
        bg="#1D293D",
        highlightthickness=1,
        highlightbackground="#7950E8"
    )
    outer.pack(fill="both", expand=True, padx=1, pady=1)

    logo_photo = get_app_icon_photo(46, master=toast)
    if logo_photo is not None:
        tk.Label(outer, image=logo_photo, bg="#1D293D").pack(
            side="left", padx=(12, 6), pady=10
        )
        toast._toast_logo = logo_photo
    else:
        tk.Label(
            outer,
            text="✦",
            font=("Segoe UI Symbol", 22, "bold"),
            fg="#35E8FF",
            bg="#1D293D"
        ).pack(side="left", padx=(14, 8))

    content = tk.Frame(outer, bg="#1D293D")
    content.pack(side="left", fill="both", expand=True, padx=(0, 10), pady=8)

    top_row = tk.Frame(content, bg="#1D293D")
    top_row.pack(fill="x")

    tk.Label(
        top_row,
        text="NECTA BOX PRO",
        font=("Segoe UI", 8, "bold"),
        fg="#35E8FF",
        bg="#1D293D"
    ).pack(side="left")

    close_label = tk.Label(
        top_row,
        text="✕",
        font=("Segoe UI", 9, "bold"),
        fg="#AAB4C8",
        bg="#1D293D",
        cursor="hand2"
    )
    close_label.pack(side="right")

    tk.Label(
        content,
        text=title,
        font=("Segoe UI", 10, "bold"),
        fg="#FFFFFF",
        bg="#1D293D",
        anchor="w"
    ).pack(fill="x", pady=(3, 0))

    tk.Label(
        content,
        text=message,
        font=("Segoe UI", 8),
        fg="#AAB4C8",
        bg="#1D293D",
        anchor="w",
        justify="left",
        wraplength=270
    ).pack(fill="x")

    toast_windows.append(toast)

    def dismiss(event=None):
        _close_toast(toast)

    close_label.bind("<Button-1>", dismiss)

    for widget in (outer, content, top_row):
        widget.bind("<Button-1>", dismiss)

    toast.after(9000, dismiss)


def show_toast_notification(title, message):
    try:
        from plyer import notification as desktop_notification

        desktop_notification.notify(
            title=title,
            message=message,
            app_name="NECTA BOX PRO",
            timeout=8
        )
    except Exception:
        pass

    try:
        _show_in_app_toast(title, message)
    except Exception as error:
        print("TOAST ERROR:", error)


def check_student_notifications():

    if current_student is None:
        return

    try:
        touch_student_session(current_student["student_id"])
    except Exception:
        pass

    pending_notifications = get_pending_toast_notifications(
        current_student["student_id"]
    )

    for item in pending_notifications[:5]:
        try:
            show_toast_notification(
                item["title"],
                item["message"]
            )

            mark_notification_toast_sent(
                item["id"],
                current_student["student_id"]
            )

        except Exception as error:
            print("Notification Error:", error)

    update_notification_badge()


def start_notification_checker():

    try:
        if current_student is not None:
            check_student_notifications()
        elif current_admin_username is not None:
            try:
                touch_admin_session(current_admin_username)
            except Exception:
                pass
    except Exception as error:
        print("Notification Checker Error:", error)

    try:
        app.after(TOAST_POLL_MS, start_notification_checker)
    except Exception:
        pass


# =====================================
# NOTIFICATION CENTER PANEL (TOP RIGHT)
# =====================================

def close_notification_panel():
    global notification_panel_window

    try:
        if notification_panel_window is not None and notification_panel_window.winfo_exists():
            notification_panel_window.destroy()
    except Exception:
        pass

    notification_panel_window = None


def refresh_notification_panel():
    global notification_panel_window

    panel = notification_panel_window

    if panel is None or not panel.winfo_exists():
        return

    if current_student is None:
        close_notification_panel()
        return

    student_id = current_student["student_id"]
    notifications = get_student_notifications(student_id)
    unread = sum(1 for item in notifications if not item.get("is_read"))

    count_label = getattr(panel, "count_label", None)
    try:
        if count_label is not None and count_label.winfo_exists():
            count_label.config(
                text=f"{unread} unread" if unread else "All caught up"
            )
    except Exception:
        pass

    list_frame = getattr(panel, "list_frame", None)
    if list_frame is None:
        return

    for child in list_frame.winfo_children():
        child.destroy()

    if not notifications:
        tk.Label(
            list_frame,
            text="🔔",
            font=("Segoe UI Emoji", 30),
            bg=CARD,
            fg="#35E8FF"
        ).pack(pady=(30, 6))

        tk.Label(
            list_frame,
            text="No notifications yet",
            font=app_font(11, "bold"),
            bg=CARD,
            fg=WHITE
        ).pack()

        tk.Label(
            list_frame,
            text="New materials and announcements will appear here.",
            font=app_font(8),
            bg=CARD,
            fg=MUTED,
            wraplength=300,
            justify="center"
        ).pack(pady=(4, 30))
    else:
        for item in notifications:
            is_unread = not item.get("is_read")

            row = tk.Frame(
                list_frame,
                bg="#243550" if is_unread else CARD,
                highlightthickness=1,
                highlightbackground="#3B4E70" if is_unread else "#2A3A55"
            )
            row.pack(fill="x", pady=4, padx=2)

            top = tk.Frame(row, bg=row.cget("bg"))
            top.pack(fill="x", padx=10, pady=(8, 0))

            dot = tk.Label(
                top,
                text="●" if is_unread else "○",
                font=("Segoe UI", 9, "bold"),
                fg="#35E8FF" if is_unread else "#64748B",
                bg=row.cget("bg")
            )
            dot.pack(side="left")

            tk.Label(
                top,
                text=item["title"],
                font=app_font(9, "bold"),
                fg=WHITE if is_unread else MUTED,
                bg=row.cget("bg"),
                anchor="w"
            ).pack(side="left", padx=(6, 0), fill="x", expand=True)

            action_frame = tk.Frame(top, bg=row.cget("bg"))
            action_frame.pack(side="right")

            def mark_read_action(notification_id=item["id"]):
                try:
                    mark_notification_read(notification_id, student_id)
                    update_notification_badge()
                    refresh_notification_panel()
                except Exception as error:
                    print("Notification read error:", error)

            def delete_action(notification_id=item["id"]):
                try:
                    delete_notification(notification_id, student_id)
                    update_notification_badge()
                    refresh_notification_panel()
                except Exception as error:
                    print("Notification delete error:", error)

            if is_unread:
                tk.Button(
                    action_frame,
                    text="✓",
                    command=mark_read_action,
                    bg="#1F7A4D",
                    fg="white",
                    activebackground="#2A9A61",
                    activeforeground="white",
                    relief="flat",
                    bd=0,
                    font=("Segoe UI", 8, "bold"),
                    padx=6,
                    pady=1,
                    cursor="hand2"
                ).pack(side="left", padx=2)

            tk.Button(
                action_frame,
                text="✕",
                command=delete_action,
                bg="#7A2438",
                fg="white",
                activebackground="#A63855",
                activeforeground="white",
                relief="flat",
                bd=0,
                font=("Segoe UI", 8, "bold"),
                padx=6,
                pady=1,
                cursor="hand2"
            ).pack(side="left", padx=2)

            tk.Label(
                row,
                text=item["message"],
                font=app_font(8),
                fg=MUTED,
                bg=row.cget("bg"),
                justify="left",
                wraplength=300,
                anchor="w"
            ).pack(fill="x", padx=(28, 10), pady=(2, 0))

            tk.Label(
                row,
                text=item.get("created_at", ""),
                font=("Segoe UI", 7),
                fg="#7C8EAE",
                bg=row.cget("bg"),
                anchor="w"
            ).pack(fill="x", padx=(28, 10), pady=(1, 7))


def toggle_notification_panel():
    global header_bell_canvas, notification_panel_window

    if current_student is None:
        return

    if notification_panel_window is not None:
        try:
            if notification_panel_window.winfo_exists():
                close_notification_panel()
                return
        except Exception:
            notification_panel_window = None

    panel = tk.Toplevel(app)
    panel.overrideredirect(True)
    panel.configure(bg="#0B1020")
    try:
        panel.attributes("-topmost", True)
    except tk.TclError:
        pass

    notification_panel_window = panel

    panel_width = 400
    panel_height = 490

    x = app.winfo_rootx() + app.winfo_width() - panel_width - 24
    y = app.winfo_rooty() + 72
    x = max(10, min(x, app.winfo_screenwidth() - panel_width - 10))
    panel.geometry(f"{panel_width}x{panel_height}+{x}+{y}")

    shell = tk.Frame(
        panel,
        bg=CARD,
        highlightthickness=2,
        highlightbackground="#7950E8"
    )
    shell.pack(fill="both", expand=True, padx=2, pady=2)

    header = tk.Frame(shell, bg=CARD)
    header.pack(fill="x", padx=14, pady=(12, 6))

    tk.Label(
        header,
        text="🔔  Notifications",
        font=app_font(12, "bold"),
        fg=WHITE,
        bg=CARD
    ).pack(side="left")

    close_btn = tk.Label(
        header,
        text="✕",
        font=("Segoe UI", 11, "bold"),
        fg=MUTED,
        bg=CARD,
        cursor="hand2"
    )
    close_btn.pack(side="right")
    close_btn.bind("<Button-1>", lambda event: close_notification_panel())

    panel.count_label = tk.Label(
        shell,
        text="",
        font=app_font(8),
        fg="#35E8FF",
        bg=CARD,
        anchor="w"
    )
    panel.count_label.pack(fill="x", padx=16)

    actions = tk.Frame(shell, bg=CARD)
    actions.pack(fill="x", padx=14, pady=(6, 4))

    def mark_all_action():
        try:
            mark_all_notifications_read(current_student["student_id"])
            update_notification_badge()
            refresh_notification_panel()
        except Exception as error:
            messagebox.showerror("Notifications", str(error))

    def clear_all_action():
        if not messagebox.askyesno(
            "Clear Notifications",
            "Delete all notifications?"
        ):
            return
        try:
            clear_student_notifications(current_student["student_id"])
            update_notification_badge()
            refresh_notification_panel()
        except Exception as error:
            messagebox.showerror("Notifications", str(error))

    def delete_read_action():
        try:
            delete_read_notifications(current_student["student_id"])
            update_notification_badge()
            refresh_notification_panel()
        except Exception as error:
            messagebox.showerror("Notifications", str(error))

    def open_full_page_action():
        close_notification_panel()
        show_notifications()

    for text, command, color in (
        ("✓ MARK ALL READ", mark_all_action, "#1F7A4D"),
        ("CLEAR READ", delete_read_action, "#344563"),
        ("CLEAR ALL", clear_all_action, "#7A2438"),
        ("OPEN PAGE ↗", open_full_page_action, "#7950E8"),
    ):
        tk.Button(
            actions,
            text=text,
            command=command,
            bg=color,
            fg="white",
            activebackground="#35E8FF",
            activeforeground="#0B1020",
            relief="flat",
            bd=0,
            font=app_font(7, "bold"),
            padx=8,
            pady=4,
            cursor="hand2"
        ).pack(side="left", padx=(0, 5))

    list_holder = tk.Frame(shell, bg=CARD)
    list_holder.pack(fill="both", expand=True, padx=(10, 6), pady=(4, 8))

    list_canvas = tk.Canvas(
        list_holder,
        bg=CARD,
        highlightthickness=0,
        bd=0
    )
    list_scrollbar = tb.Scrollbar(
        list_holder,
        orient="vertical",
        command=list_canvas.yview,
        bootstyle="info-round"
    )
    list_canvas.configure(yscrollcommand=list_scrollbar.set)
    list_scrollbar.pack(side="right", fill="y")
    list_canvas.pack(side="left", fill="both", expand=True)

    list_frame = tk.Frame(list_canvas, bg=CARD)
    list_window = list_canvas.create_window(
        (0, 0),
        window=list_frame,
        anchor="nw"
    )
    panel.list_frame = list_frame
    panel.list_canvas = list_canvas

    def update_panel_scroll(event=None):
        list_canvas.configure(scrollregion=list_canvas.bbox("all"))

    def resize_panel_list(event):
        list_canvas.itemconfigure(list_window, width=max(1, event.width))

    list_frame.bind("<Configure>", update_panel_scroll)
    list_canvas.bind("<Configure>", resize_panel_list)

    panel_wheel_accum = [0.0]

    def panel_wheel(event):
        if _widget_class(getattr(event, "widget", None)) in SCROLLBAR_CLASSES:
            return None
        delta = getattr(event, "delta", 0)
        if not delta:
            return "break"
        accum = panel_wheel_accum[0] + delta * (WHEEL_NOTCH_PIXELS / 120.0)
        pixels = int(accum)
        panel_wheel_accum[0] = accum - pixels
        if pixels:
            scroll_canvas_by_pixels(list_canvas, dy=-pixels)
        return "break"

    def panel_touchpad(event):
        if _widget_class(getattr(event, "widget", None)) in SCROLLBAR_CLASSES:
            return None
        dx, dy = _precise_scroll_deltas(event)
        if dy:
            scroll_canvas_by_pixels(list_canvas, dy=-dy)
        if dx:
            scroll_canvas_by_pixels(list_canvas, dx=-dx)
        return "break"

    panel.bind("<MouseWheel>", panel_wheel)
    try:
        panel.bind("<TouchpadScroll>", panel_touchpad)
    except tk.TclError:
        pass
    panel.bind("<Up>", lambda e: (scroll_canvas_by_pixels(list_canvas, dy=-48), "break")[1])
    panel.bind("<Down>", lambda e: (scroll_canvas_by_pixels(list_canvas, dy=48), "break")[1])

    panel.bind(
        "<FocusOut>",
        lambda event: app.after(120, check_panel_focus)
    )

    def check_panel_focus():
        try:
            if not panel.winfo_exists():
                return
            if app.focus_get() is None:
                return
        except Exception:
            pass

    refresh_notification_panel()


def _check_notification_panel_outside():
    pass


        


# =====================================
# NEON SLIDE PAGE TRANSITIONS
# =====================================

transition_busy = False


def page_transition(command):
    global transition_busy

    if transition_busy:
        return

    transition_busy = True

    width = content_area.winfo_width()
    height = content_area.winfo_height()

    if width < 100 or height < 100:
        try:
            command()
        finally:
            transition_busy = False
        return

    x_start = content_area.winfo_rootx() - app.winfo_rootx()
    y_start = content_area.winfo_rooty() - app.winfo_rooty()

    # Create curtain directly inside main window
    curtain = tk.Frame(app, bg="#7950E8")

    curtain.place(
        x=x_start - width,
        y=y_start,
        width=width,
        height=height
    )

    curtain.lift()

    tk.Label(
        curtain,
        text="✦ NECTA BOX PRO",
        font=("Segoe UI", 25, "bold"),
        fg="white",
        bg="#7950E8"
    ).place(relx=0.5, rely=0.46, anchor="center")

    tk.Label(
        curtain,
        text="LOADING YOUR EXPERIENCE...",
        font=("Segoe UI", 10, "bold"),
        fg="#D8D0FF",
        bg="#7950E8"
    ).place(relx=0.5, rely=0.55, anchor="center")

    position = -width
    step = max(35, width // 12)

    def slide_in():
        nonlocal position

        if not curtain.winfo_exists():
            return

        position += step

        if position >= 0:
            curtain.place_configure(x=x_start)

            try:
                command()
            except Exception:
                if curtain.winfo_exists():
                    curtain.destroy()

                global transition_busy
                transition_busy = False
                raise

            app.after(450, slide_out)
            return

        curtain.place_configure(x=x_start + position)
        app.after(12, slide_in)

    def slide_out():
        nonlocal position
        global transition_busy

        try:
            if not curtain.winfo_exists():
                transition_busy = False
                return

            position += step

            if position >= width:
                curtain.destroy()
                transition_busy = False
                return

            curtain.place_configure(x=x_start + position)
            app.after(12, slide_out)

        except tk.TclError:
            transition_busy = False

    slide_in()




class SidebarPillFrame(tk.Frame):
    """Navigation row that paints its background as a rounded pill."""

    def __init__(self, parent, bg, **kwargs):
        super().__init__(parent, bg=bg, **kwargs)
        self._base_bg = bg
        self._pill_color = bg
        self._pill_canvas = tk.Canvas(
            self, bg=bg, highlightthickness=0, bd=0
        )
        self._pill_canvas.place(x=0, y=0, relwidth=1.0, relheight=1.0)
        self.bind("<Configure>", self._redraw_pill, add="+")

    def _redraw_pill(self, event=None):
        try:
            width = self.winfo_width()
            height = self.winfo_height()
            canvas = self._pill_canvas
            canvas.configure(bg=self._base_bg)
            canvas.delete("all")
            if width < 8 or height < 8:
                return
            draw_rounded_rectangle(
                canvas, 1, 1, width - 1, height - 1,
                radius=min(14, height // 2),
                fill=self._pill_color,
                outline=""
            )
        except Exception:
            pass

    def configure(self, **kwargs):
        if "bg" in kwargs:
            color = kwargs.pop("bg")
            self._pill_color = color
            kwargs["bg"] = self._base_bg
            result = super().configure(**kwargs)
            self._redraw_pill()
            return result
        return super().configure(**kwargs)

    config = configure


def sidebar_button(label, command):

    icon_text = NAV_ICONS.get(label, "•")

    def sidebar_colors():
        if current_theme == "light":
            return SIDEBAR_BG, "#E8EEF7", "#475569", "#64748B", "#334155"
        return SIDEBAR_BG, SIDEBAR_HOVER, "#AAB4C8", "#8294B5", "#FFFFFF"

    sidebar_bg, hover_bg, normal_text, normal_icon, hover_text = sidebar_colors()

    button_frame = SidebarPillFrame(
        sidebar_inner,
        bg=sidebar_bg,
        height=38,
        cursor="hand2"
    )
    button_frame.pack(fill="x", padx=8, pady=2)
    button_frame.pack_propagate(False)

    indicator = tk.Frame(
        button_frame,
        bg=sidebar_bg,
        width=4
    )
    indicator.pack(side="left", fill="y", padx=(7, 0), pady=(8, 8))

    icon_label = tk.Label(
        button_frame,
        text=icon_text,
        font=("Segoe UI Symbol", 14, "bold"),
        fg=normal_icon,
        bg=sidebar_bg,
        width=3
    )
    icon_label.pack(side="left", fill="y", pady=(4, 4))

    text_label = tk.Label(
        button_frame,
        text=label,
        font=("Segoe UI", 9, "bold"),
        fg=normal_text,
        bg=sidebar_bg,
        anchor="w"
    )
    text_label.pack(
        side="left", fill="both", expand=True, pady=(4, 4), padx=(0, 8)
    )

    if not sidebar_is_expanded:
        text_label.pack_forget()

    notification_badge = tk.Label(
        button_frame,
        text="",
        font=("Segoe UI", 8, "bold"),
        fg="white",
        bg="#E53935",
        width=2,
        height=1
    )

    sidebar_buttons[label] = (
        button_frame,
        icon_label,
        text_label,
        indicator,
        notification_badge
    )

    def on_click(event=None):

        # Zuia mtu ambaye hajaingia kutumia Sidebar
        if current_student is None and current_admin_username is None:
            return

        # Student haruhusiwi kufungua Admin Panel
        if label == "Admin Panel" and current_admin_username is None:
            return

        set_active_sidebar(label)
        page_transition(command)

    def on_enter(event=None):
        if active_sidebar_page != label:
            bg, hover, text_color, icon_color, hover_text_color = sidebar_colors()
            button_frame.config(bg=hover)
            icon_label.config(bg=hover, fg="#35E8FF")
            text_label.config(bg=hover, fg=hover_text_color)

    def on_leave(event=None):
        if active_sidebar_page != label:
            bg, hover, text_color, icon_color, hover_text_color = sidebar_colors()
            button_frame.config(bg=bg)
            icon_label.config(bg=bg, fg=icon_color)
            text_label.config(bg=bg, fg=text_color)

    for widget in (
        button_frame,
        icon_label,
        text_label,
        indicator
    ):
        widget.bind("<Button-1>", on_click)
        widget.bind("<Enter>", on_enter)
        widget.bind("<Leave>", on_leave)

    return button_frame


def update_sidebar_access(role=None):

    global sidebar_pinned_open

    student_pages = [
        "Dashboard",
        "Profile",
        "Exams / Past Papers",
        "Notes",
        "Videos",
        "Favourites",
        "Practice Exams",
        "My Results",
        "Settings"
    ]

    # Admin sees ONLY admin panels - no student pages at all.
    admin_pages = ["Admin Panel"]

    if role == "student":
        allowed_pages = student_pages

    elif role == "admin":
        allowed_pages = admin_pages

    else:
        allowed_pages = []
        sidebar_pinned_open = False

    for widgets in sidebar_buttons.values():
        widgets[0].pack_forget()

    for name in allowed_pages:
        widgets = sidebar_buttons.get(name)
        if widgets is None:
            continue
        widgets[0].pack(
            side="top",
            fill="x",
            padx=8,
            pady=2
        )

    if role in ("student", "admin"):

        try:
            footer.pack_configure(padx=12, pady=10)
        except Exception:
            pass

        sidebar_logout_button.pack(
            fill="x",
            pady=(0, 8)
        )

        try:
            sidebar_logout_button.pack_configure(
                before=footer.winfo_children()[-2]
            )
        except Exception:
            pass

        draw_sidebar_logout("#702C42")

    else:
        sidebar_logout_button.pack_forget()


def global_sidebar_logout():
    global current_student
    global current_admin_username
    global current_page

    try:
        if current_student is not None:
            mark_student_offline(current_student["student_id"])
        if current_admin_username:
            mark_admin_offline(current_admin_username)
    except Exception:
        pass

    current_student = None
    current_admin_username = None
    current_page = None

    close_notification_panel()
    update_sidebar_access(None)

    app.unbind("<Return>")
    app.unbind("<Left>")
    app.unbind("<Right>")

    show_student_login()


# SIDEBAR FOOTER
footer = tk.Frame(
    sidebar_inner,
    bg=SIDEBAR if current_theme == "light" else SIDEBAR_BG
)
footer.pack(side="bottom", fill="x", padx=12, pady=10)

# GLOBAL LOGOUT BUTTON
sidebar_logout_button = tk.Canvas(
    footer,
    height=42,
    bg=SIDEBAR if current_theme == "light" else SIDEBAR_BG,
    highlightthickness=0,
    cursor="hand2"
)

def draw_sidebar_logout(color):
    sidebar_logout_button.delete("all")

    w = sidebar_logout_button.winfo_width()
    if w < 10:
        w = 194

    points = [
        14, 2, w-14, 2,
        w-2, 2, w-2, 14,
        w-2, 28, w-2, 40,
        w-14, 40, 14, 40,
        2, 40, 2, 28,
        2, 14, 2, 2
    ]

    sidebar_logout_button.create_polygon(
        points,
        smooth=True,
        splinesteps=30,
        fill=color,
        outline=""
    )

    sidebar_logout_button.create_text(
        w / 2,
        21,
        text="↪   LOGOUT" if sidebar_is_expanded else "↪",
        fill="white",
        font=("Segoe UI", 10, "bold") if sidebar_is_expanded else ("Segoe UI Symbol", 18, "bold")
    )

sidebar_logout_button.bind(
    "<Configure>",
    lambda e: draw_sidebar_logout("#702C42")
)

sidebar_logout_button.bind(
    "<Enter>",
    lambda e: draw_sidebar_logout("#A63855")
)

sidebar_logout_button.bind(
    "<Leave>",
    lambda e: draw_sidebar_logout("#702C42")
)

sidebar_logout_button.bind(
    "<Button-1>",
    lambda e: global_sidebar_logout()
)

sidebar_logout_button.pack(fill="x", pady=(0, 12))

# Ianze ikiwa imefichwa
sidebar_logout_button.pack_forget()

# SIDEBAR HOVER BINDING
bind_sidebar_hover(sidebar)

footer_divider = tk.Frame(
    footer,
    bg="#CBD5E1" if current_theme == "light" else "#293650",
    height=1
)
footer_divider.pack(fill="x", pady=(0, 12))

footer_title = tk.Label(
    footer,
    text="NECTA BOX PRO",
    font=("Segoe UI", 8, "bold"),
    fg="#64748B" if current_theme == "light" else "#8294B5",
    bg=SIDEBAR if current_theme == "light" else SIDEBAR_BG
)
footer_title.pack(anchor="w")

footer_subtitle = tk.Label(
    footer,
    text="VERSION 4.0  |  OFFLINE EDITION",
    font=("Segoe UI", 7),
    fg="#94A3B8" if current_theme == "light" else "#657895",
    bg=SIDEBAR if current_theme == "light" else SIDEBAR_BG
)
footer_subtitle.pack(anchor="w", pady=(3, 0))

# The footer text only fits while the sidebar is expanded.
footer_divider.pack_forget()
footer_title.pack_forget()
footer_subtitle.pack_forget()


def update_sidebar_footer_labels():
    """Show footer text only when the sidebar is wide enough for it."""

    try:
        if not sidebar_is_expanded:
            footer_divider.pack_forget()
            footer_title.pack_forget()
            footer_subtitle.pack_forget()
            return

        logout_visible = bool(sidebar_logout_button.winfo_manager())

        if not footer_title.winfo_manager():
            if logout_visible:
                footer_divider.pack(
                    fill="x", pady=(0, 12), before=sidebar_logout_button
                )
            else:
                footer_divider.pack(fill="x", pady=(0, 12))
            footer_title.pack(anchor="w")
            footer_subtitle.pack(anchor="w", pady=(3, 0))
        elif not footer_divider.winfo_manager():
            if logout_visible:
                footer_divider.pack(
                    fill="x", pady=(0, 12), before=sidebar_logout_button
                )
            else:
                footer_divider.pack(
                    fill="x", pady=(0, 12), before=footer_title
                )
    except Exception:
        pass

# =====================================
# CONTENT FUNCTIONS
# =====================================

def clear_content():
    global header_bell_canvas, current_admin_page_widget

    for sequence in SCROLL_APP_BINDINGS:
        try:
            app.unbind(sequence)
        except tk.TclError:
            pass

    unregister_scroll_targets()
    close_notification_panel()

    header_bell_canvas = None
    current_admin_page_widget = None

    try:
        video_key_handler = globals().get("active_video_key_handler")
        if callable(video_key_handler):
            video_key_handler()
    except Exception:
        pass

    for widget in content_area.winfo_children():
        widget.destroy()


def open_file(file_path):
    try:
        if os.name == "nt":
            os.startfile(file_path)
        else:
            messagebox.showinfo(
                "File",
                "Opening this file is supported on Windows."
            )
    except Exception as error:
        messagebox.showerror("Error", str(error))


class RoundedPlayerButton(tk.Canvas):
    def __init__(
        self,
        parent,
        text,
        command=None,
        bg_color="#17243A",
        hover_color="#24466F",
        fg_color="#FFFFFF",
        radius=14,
        width=54,
        height=46,
        font=("Segoe UI Symbol", 18, "bold")
    ):
        super().__init__(
            parent,
            width=width,
            height=height,
            bg=parent.cget("bg"),
            highlightthickness=0,
            bd=0,
            cursor="hand2"
        )

        self.text = text
        self.command = command
        self.bg_color = bg_color
        self.hover_color = hover_color
        self.fg_color = fg_color
        self.radius = radius
        self.btn_width = width
        self.btn_height = height
        self.font = font

        self.draw_button(self.bg_color)

        self.bind(
            "<Enter>",
            lambda event: self.draw_button(self.hover_color)
        )

        self.bind(
            "<Leave>",
            lambda event: self.draw_button(self.bg_color)
        )

        self.bind("<Button-1>", self.on_click)

    def draw_button(self, color):
        self.delete("all")

        r = self.radius
        w = self.btn_width
        h = self.btn_height

        self.create_polygon(
            rounded_points(1, 1, w - 1, h - 1, r),
            smooth=True,
            splinesteps=24,
            fill=color,
            outline="",
            width=0
        )

        self.create_text(
            w / 2,
            h / 2,
            text=self.text,
            fill=self.fg_color,
            font=self.font
        )

    def on_click(self, event):
        if self.command:
            self.command()

    def config(self, **kwargs):
        if "text" in kwargs:
            self.text = kwargs.pop("text")

        if "bg_color" in kwargs:
            self.bg_color = kwargs.pop("bg_color")

        if "hover_color" in kwargs:
            self.hover_color = kwargs.pop("hover_color")

        if "fg_color" in kwargs:
            self.fg_color = kwargs.pop("fg_color")

        super().config(**kwargs)

        self.draw_button(self.bg_color)




def mix_hex_colors(color_a, color_b, ratio):
    """Blend two #RRGGBB colors (ratio 0 -> color_a, 1 -> color_b)."""
    try:
        a = tuple(int(color_a[i:i + 2], 16) for i in (1, 3, 5))
        b = tuple(int(color_b[i:i + 2], 16) for i in (1, 3, 5))
        ratio = max(0.0, min(1.0, float(ratio)))
        return "#%02x%02x%02x" % tuple(
            int(round(a[i] + (b[i] - a[i]) * ratio)) for i in range(3)
        )
    except Exception:
        return color_a


class PillButton(tk.Canvas):
    """Small rounded button with an anti-aliased Pillow-rendered background."""

    def __init__(
        self,
        parent,
        text,
        command=None,
        width=92,
        height=34,
        radius=12,
        bg="#2A3854",
        hover_bg="#7950E8",
        fg="#FFFFFF",
        hover_fg=None,
        font=None,
        state="normal"
    ):
        self._parent_bg = parent.cget("bg")
        super().__init__(
            parent,
            width=width,
            height=height,
            bg=self._parent_bg,
            highlightthickness=0,
            bd=0,
            cursor="hand2"
        )
        self.text = text
        self.command = command
        self.btn_w = int(width)
        self.btn_h = int(height)
        self.radius = int(radius)
        self.normal_bg = bg
        self.hover_bg = hover_bg
        self.fg = fg
        self.hover_fg = hover_fg or fg
        self.font = font or app_font(9, "bold")
        self.enabled = state != "disabled"
        self._hover = False
        self._photos = {}
        self._draw()
        self.bind("<Enter>", self._on_enter)
        self.bind("<Leave>", self._on_leave)
        self.bind("<Button-1>", self._on_click)

    def _photo(self, fill):
        if fill not in self._photos:
            self._photos[fill] = get_round_rect_photo(
                self.btn_w,
                self.btn_h,
                radius=self.radius,
                fill=fill,
                master=self
            )
        return self._photos[fill]

    def _draw(self):
        self.delete("all")
        if self.enabled:
            fill = self.hover_bg if self._hover else self.normal_bg
            fg = self.hover_fg if self._hover else self.fg
        else:
            fill = mix_hex_colors(self.normal_bg, self._parent_bg, 0.55)
            fg = mix_hex_colors(self.fg, self._parent_bg, 0.6)
        photo = self._photo(fill)
        if photo is not None:
            self.create_image(self.btn_w / 2, self.btn_h / 2, image=photo)
        self.create_text(
            self.btn_w / 2,
            self.btn_h / 2,
            text=self.text,
            fill=fg,
            font=self.font
        )
        try:
            self.config(cursor="hand2" if self.enabled else "")
        except tk.TclError:
            pass

    def set_enabled(self, enabled):
        enabled = bool(enabled)
        if enabled != self.enabled:
            self.enabled = enabled
            self._hover = False
            self._draw()

    def set_text(self, text):
        if text != self.text:
            self.text = text
            self._draw()

    def _on_enter(self, event=None):
        if self.enabled and not self._hover:
            self._hover = True
            self._draw()

    def _on_leave(self, event=None):
        if self._hover:
            self._hover = False
            self._draw()

    def _on_click(self, event=None):
        if self.enabled and self.command:
            self.command()


def open_video_player(file_path, playlist=None):

    global current_page, resources_canvas, resources_scroll_position
    global active_video_key_handler
    global _VLC_LOG_SILENCER

    if not os.path.isfile(file_path):
        messagebox.showerror("Video Error", "Video file could not be found.")
        return

    # Orodha ya video zote
    if playlist is None:
        playlist = get_content("video")

    # Tambua video inayochezwa sasa
    current_index = next(
        (
            i for i, item in enumerate(playlist)
            if item.get("file_path") == file_path
        ),
        -1
    )

    # Hifadhi sehemu ambayo mtumiaji alikuwa kwenye Videos
    if resources_canvas and resources_canvas.winfo_exists():
        resources_scroll_position = resources_canvas.yview()[0]

    current_page = "Video Player"
    clear_content()

    player_page = tk.Frame(content_area, bg=BG)
    player_page.pack(fill="both", expand=True)

    # BACK BUTTON
    top_bar = tk.Frame(player_page, bg=BG)
    top_bar.pack(fill="x", padx=25, pady=15)


    # VLC ENGINE
    try:

        try:
            if _VLC_LOG_SILENCER is None:
                _VLC_LOG_SILENCER = vlc.CallbackDecorators.LogCb(
                    lambda data, level, ctx, fmt, args: None
                )
        except Exception:
            _VLC_LOG_SILENCER = False

        instance = vlc.Instance(
            "--quiet",
            "--avcodec-hw=none",
            "--avcodec-threads=1",
            "--no-video-title-show",
            "--vout=direct3d9"
        )

        try:
            if _VLC_LOG_SILENCER:
                instance.log_set(_VLC_LOG_SILENCER, None)
        except Exception:
            pass

        media_player = instance.media_player_new()

        media = instance.media_new(file_path)
        media.add_option(":avcodec-hw=none")
        media_player.set_media(media)

        # VIDEO DISPLAY AREA
        video_frame = tk.Frame(
            player_page,
            bg="black"
        )
        video_frame.pack(
            fill="both",
            expand=True,
            padx=25,
            pady=10
        )

        video_frame.update_idletasks()

    except Exception as error:
        messagebox.showerror(
            "Player Error",
            str(error)
        )

        try:
            media_player.release()
            instance.release()
        except Exception:
            pass

        show_resources(
            "Videos",
            "video",
            restore_scroll=True
        )
        return

    # VIDEO TIME
    time_frame = tk.Frame(player_page, bg=BG)
    time_frame.pack(fill="x", padx=30, pady=(12, 0))

    current_time_label = tk.Label(
        time_frame, text="00:00",
        fg=WHITE, bg=BG
    )
    current_time_label.pack(side="left")

    total_time_label = tk.Label(
        time_frame, text="00:00",
        fg=WHITE, bg=BG
    )
    total_time_label.pack(side="right")

    # PROGRESS BAR
    progress_var = tk.DoubleVar(value=0)

    progress_bar = tb.Scale(
        player_page,
        from_=0,
        to=1000,
        variable=progress_var,
        bootstyle="info",
        command=lambda value: seek_video(value)
    )
    progress_bar.pack(fill="x", padx=30, pady=8)

    is_seeking = False

    def format_time(milliseconds):
        seconds = max(0, milliseconds // 1000)
        minutes, seconds = divmod(seconds, 60)
        hours, minutes = divmod(minutes, 60)

        if hours:
            return f"{hours:02}:{minutes:02}:{seconds:02}"
        return f"{minutes:02}:{seconds:02}"

    def seek_video(value):
        if is_seeking:
            length = media_player.get_length()
            if length > 0:
                media_player.set_time(
                    int(float(value) / 1000 * length)
                )

    def start_seek(event):
        nonlocal_dummy = None
        global_dummy = None

    
    
    # FULLSCREEN SYSTEM
    is_fullscreen = False

    def toggle_fullscreen():
        nonlocal is_fullscreen

        if not is_fullscreen:
            # Ficha sidebar
            sidebar.pack_forget()

            # Panua content area
            content_area.pack_configure(
                side="left",
                fill="both",
                expand=True
            )

            app.attributes("-fullscreen", True)
            app.update_idletasks()

            # Panua video kwenye ukurasa mzima
            video_frame.pack_forget()
            video_frame.place(
                x=0,
                y=0,
                relwidth=1,
                relheight=1
            )
            video_frame.lift()

            app.bind("<Escape>", exit_fullscreen)
            app.focus_force()

            is_fullscreen = True

        else:
            exit_fullscreen()

    def exit_fullscreen(event=None):
        nonlocal is_fullscreen

        if is_fullscreen:
            video_frame.place_forget()

            app.attributes("-fullscreen", False)

            # Rudisha sidebar upande wa kushoto
            sidebar.pack(
                side="left",
                fill="y",
                before=content_area
            )

            content_area.pack_configure(
                side="right",
                fill="both",
                expand=True
            )

            # Rudisha video kwenye mpangilio wake
            video_frame.pack(
                fill="both",
                expand=True,
                padx=25,
                pady=10
            )

            app.unbind("<Escape>")
            is_fullscreen = False

        return "break"

    # ==========================================
    # PREMIUM DARK BLUE VLC PLAYER CONTROLS
    # ==========================================

    end_overlay = None

    controls = tk.Frame(player_page, bg=BG)
    controls.pack(fill="x", padx=25, pady=15)

    ICON_FONT = ("Segoe UI Symbol", 19, "bold")
    EMOJI_FONT = ("Segoe UI Emoji", 18)

    BLUE = "#2583F5"
    BLUE_HOVER = "#4599FF"
    DARK_BUTTON = "#17243A"
    DARK_HOVER = "#294568"
    RED = "#D94355"
    RED_HOVER = "#F05C6B"

    def toggle_play():
        if end_overlay is not None:
            replay_video()
            return

        if media_player.is_playing():
            media_player.pause()
            play_button.config(
                text="▶",
                bg_color=BLUE,
                hover_color=BLUE_HOVER
            )
        else:
            media_player.play()
            play_button.config(
                text="⏸",
                bg_color=BLUE,
                hover_color=BLUE_HOVER
            )

    def stop_video():
        media_player.stop()
        play_button.config(text="▶")
        show_video_end_overlay()

    def switch_to_index(next_index):
        if not playlist:
            return

        next_index = next_index % len(playlist)
        next_path = playlist[next_index].get("file_path")

        if not next_path or not os.path.isfile(next_path):
            messagebox.showerror(
                "Video Error",
                "The next video could not be found."
            )
            return

        try:
            media_player.stop()
            media_player.release()
            instance.release()
        except Exception:
            pass

        open_video_player(next_path, playlist)

    def switch_video(direction):
        if not playlist or current_index == -1:
            return

        switch_to_index(current_index + direction)

    def previous_video():
        switch_video(-1)

    def next_video():
        switch_video(1)

    def change_volume(value):
        media_player.audio_set_volume(int(float(value)))

    def change_speed(speed):
        media_player.set_rate(float(speed))

    # PLAYBACK MODES
    playback_modes = [
        ("🔂", "Repeat One"),
        ("🔀", "Shuffle"),
        ("🔁", "Repeat All"),
        ("▶", "Play Once")
    ]

    playback_mode_index = 0

    def change_playback_mode():
        nonlocal playback_mode_index

        playback_mode_index = (
            playback_mode_index + 1
        ) % len(playback_modes)

        icon, mode_name = playback_modes[playback_mode_index]

        playback_button.config(
            text=icon,
            bg_color=(
                DARK_BUTTON
                if playback_mode_index == 3
                else BLUE
            ),
            hover_color=(
                DARK_HOVER
                if playback_mode_index == 3
                else BLUE_HOVER
            )
        )

        playback_button.itemconfigure(
            "all",
            tags="all"
        )

    # PREVIOUS
    RoundedPlayerButton(
        controls,
        text="⏮",
        command=previous_video,
        width=52,
        font=ICON_FONT
    ).pack(side="left", padx=4)

    # NEXT
    RoundedPlayerButton(
        controls,
        text="⏭",
        command=next_video,
        width=52,
        font=ICON_FONT
    ).pack(side="left", padx=4)

    # PLAY / PAUSE
    play_button = RoundedPlayerButton(
        controls,
        text="⏸",
        command=toggle_play,
        bg_color=BLUE,
        hover_color=BLUE_HOVER,
        width=58,
        height=48,
        font=ICON_FONT
    )
    play_button.pack(side="left", padx=5)

    # PLAYBACK MODE
    playback_button = RoundedPlayerButton(
        controls,
        text="🔂",
        command=change_playback_mode,
        bg_color=BLUE,
        hover_color=BLUE_HOVER,
        width=58,
        height=48,
        font=EMOJI_FONT
    )
    playback_button.pack(side="left", padx=5)

    # STOP
    RoundedPlayerButton(
        controls,
        text="■",
        command=stop_video,
        bg_color=RED,
        hover_color=RED_HOVER,
        width=52,
        font=ICON_FONT
    ).pack(side="left", padx=4)

    # FULLSCREEN
    RoundedPlayerButton(
        controls,
        text="⛶",
        command=toggle_fullscreen,
        width=52,
        font=ICON_FONT
    ).pack(side="left", padx=4)

    # SPEED MENU
    speed_button = tb.Menubutton(
        controls,
        text="⏩ Speed",
        bootstyle="info",
        width=9
    )
    speed_button.pack(side="left", padx=8)

    speed_menu = tk.Menu(
        speed_button,
        tearoff=0,
        bg="#17243A",
        fg="white",
        activebackground=BLUE,
        activeforeground="white",
        font=("Segoe UI", 11),
        bd=0
    )

    speed_button.config(menu=speed_menu)

    for speed in ["0.5", "1", "1.5", "2"]:
        speed_menu.add_command(
            label=f"{speed}x",
            command=lambda s=speed: change_speed(s)
        )

    # VOLUME ICON
    tk.Label(
        controls,
        text="🔊",
        fg="white",
        font=EMOJI_FONT,
        bg=BG
    ).pack(side="right", padx=5)

    # VOLUME SLIDER
    volume_slider = tb.Scale(
        controls,
        from_=0,
        to=100,
        value=80,
        command=change_volume,
        bootstyle="info"
    )

    volume_slider.pack(
        side="right",
        fill="x",
        expand=True,
        padx=10
    )

    # ==========================================
    # BRANDED VIDEO END SCREEN
    # ==========================================

    def hide_video_end_overlay():
        nonlocal end_overlay

        if end_overlay is not None:
            try:
                end_overlay.destroy()
            except tk.TclError:
                pass
            end_overlay = None

        try:
            if not video_frame.winfo_exists():
                return

            if not video_frame.winfo_ismapped():
                video_frame.pack(
                    fill="both",
                    expand=True,
                    padx=25,
                    pady=10,
                    before=time_frame
                )
                video_frame.update_idletasks()
                media_player.set_hwnd(video_frame.winfo_id())

        except Exception as error:
            print("VIDEO END OVERLAY RESTORE ERROR:", error)

    def replay_video():
        hide_video_end_overlay()

        try:
            media_player.stop()
            media_player.set_time(0)
            media_player.play()
            play_button.config(
                text="⏸",
                bg_color=BLUE,
                hover_color=BLUE_HOVER
            )
        except Exception as error:
            print("VIDEO REPLAY ERROR:", error)

    def show_video_end_overlay():
        nonlocal end_overlay

        if not player_page.winfo_exists():
            return

        if end_overlay is not None:
            return

        if is_fullscreen:
            try:
                exit_fullscreen()
            except Exception:
                pass

        try:
            video_frame.pack_forget()
            video_frame.place_forget()
        except tk.TclError:
            pass

        end_overlay = tk.Frame(
            player_page,
            bg="#0B1020",
            highlightthickness=1,
            highlightbackground="#7950E8"
        )
        end_overlay.pack(
            fill="both",
            expand=True,
            padx=25,
            pady=10,
            before=time_frame
        )

        center = tk.Frame(end_overlay, bg="#0B1020")
        center.place(relx=0.5, rely=0.5, anchor="center")

        logo_label = None
        initial_logo = None

        try:
            initial_logo = get_logo_photo(138, True, master=end_overlay)
        except Exception:
            initial_logo = None

        if initial_logo is not None:
            logo_label = tk.Label(
                center,
                image=initial_logo,
                bg="#0B1020"
            )
            logo_label.image = initial_logo
            logo_label.pack(pady=(0, 8))

            pulse_sizes = [130, 134, 138, 142, 146, 142, 138, 134]
            pulse_state = {"step": 0}

            def animate_overlay_logo():
                try:
                    if end_overlay is None or not end_overlay.winfo_exists():
                        return
                    pulse_state["step"] = (
                        pulse_state["step"] + 1
                    ) % len(pulse_sizes)
                    photo = get_logo_photo(
                        pulse_sizes[pulse_state["step"]],
                        True,
                        master=end_overlay
                    )
                    if photo is not None:
                        logo_label.config(image=photo)
                        logo_label.image = photo
                    end_overlay.after(110, animate_overlay_logo)
                except Exception:
                    return

            end_overlay.after(110, animate_overlay_logo)

        else:
            tk.Label(
                center,
                text="✦",
                font=("Segoe UI Symbol", 46, "bold"),
                fg="#35E8FF",
                bg="#0B1020"
            ).pack(pady=(0, 10))

        tk.Label(
            center,
            text="NECTA BOX PRO",
            font=("Segoe UI", 20, "bold"),
            fg="#FFFFFF",
            bg="#0B1020"
        ).pack()

        tk.Label(
            center,
            text="VIDEO FINISHED",
            font=("Segoe UI", 11, "bold"),
            fg="#35E8FF",
            bg="#0B1020"
        ).pack(pady=(6, 4))

        tk.Label(
            center,
            text=os.path.basename(file_path),
            font=("Segoe UI", 10),
            fg="#AAB4C8",
            bg="#0B1020",
            wraplength=520,
            justify="center"
        ).pack(pady=(0, 14))

        overlay_buttons = tk.Frame(center, bg="#0B1020")
        overlay_buttons.pack()

        def make_end_button(parent, text, command, primary=True):
            return RoundedPlayerButton(
                parent,
                text=text,
                command=command,
                bg_color="#7950E8" if primary else "#2F4C7D",
                hover_color="#8B63FF" if primary else "#3D6099",
                radius=16,
                width=180,
                height=44,
                font=("Segoe UI", 10, "bold")
            )

        make_end_button(
            overlay_buttons,
            "⟳  PLAY AGAIN",
            replay_video
        ).pack(side="left", padx=6)

        if playlist and len(playlist) > 1 and current_index != -1:
            make_end_button(
                overlay_buttons,
                "⏭  NEXT VIDEO",
                lambda: switch_to_index(current_index + 1),
                primary=False
            ).pack(side="left", padx=6)

        make_end_button(
            overlay_buttons,
            "←  BACK TO VIDEOS",
            close_player,
            primary=False
        ).pack(side="left", padx=6)


    # UPDATE PROGRESS
    def update_progress():
        try:
            if not app.winfo_exists():
                return

            if not player_page.winfo_exists():
                return

            length = media_player.get_length()
            current = media_player.get_time()

            if length > 0:
                current_time_label.config(
                    text=format_time(current)
                )
                total_time_label.config(
                    text=format_time(length)
                )

                if not is_seeking:
                    progress_var.set(current / length * 1000)

            player_page.after(500, update_progress)

        except Exception:
            pass

    # SEEK BAR DRAGGING
    def seek_start(event):
        nonlocal is_seeking
        is_seeking = True

    def seek_end(event):
        nonlocal is_seeking

        length = media_player.get_length()

        if length > 0:
            media_player.set_time(
                int(progress_var.get() / 1000 * length)
            )

        is_seeking = False

    progress_bar.bind("<ButtonPress-1>", seek_start)
    progress_bar.bind("<ButtonRelease-1>", seek_end)

    # BACK TO VIDEOS
    def close_player():
        try:
            media_player.stop()
            media_player.release()
            instance.release()
        except Exception:
            pass

        show_resources(
            "Videos",
            "video",
            restore_scroll=True
        )

    glowing_button(
        top_bar,
        text="← BACK TO VIDEOS",
        command=close_player,
        width=190,
        color="#3B6FD4"
    ).pack(side="left")

    # VIDEO FILE NAME
    video_title = tk.Label(
        top_bar,
        text=os.path.basename(file_path),
        font=("Segoe UI", 12, "bold"),
        fg=WHITE,
        bg=BG,
        anchor="e"
    )
    video_title.pack(side="right", padx=10)

    # AUTOMATIC VIDEO PLAYBACK SYSTEM
    def handle_video_end():
        if not player_page.winfo_exists():
            return

        # REPEAT ONE
        if playback_mode_index == 0:
            media_player.stop()
            media_player.play()
            play_button.config(text="⏸")

        # SHUFFLE
        elif playback_mode_index == 1:
            if len(playlist) <= 1:
                media_player.stop()
                media_player.play()
                return

            available_indices = [
                i for i in range(len(playlist))
                if i != current_index
            ]

            next_index = random.choice(available_indices)
            switch_to_index(next_index)

        # REPEAT ALL
        elif playback_mode_index == 2:
            switch_to_index(current_index + 1)

        # PLAY ONCE
        elif playback_mode_index == 3:
            media_player.stop()
            play_button.config(text="▶")
            show_video_end_overlay()

    # VLC END EVENT
    def on_video_end(event):
        try:
            player_page.after(0, handle_video_end)
        except tk.TclError:
            pass

    event_manager = media_player.event_manager()

    event_manager.event_attach(
        vlc.EventType.MediaPlayerEndReached,
        on_video_end
    )

        # SAFE VLC STARTUP
    def start_video():

        try:
            # Hakikisha application bado ipo
            if not app.winfo_exists():
                return

            # Hakikisha video frame bado ipo
            if not video_frame.winfo_exists():
                return

            # Hakikisha video frame imekamilika kuundwa
            video_frame.update_idletasks()

            # Pata Windows video handle
            video_handle = video_frame.winfo_id()

            if video_handle:
                # Unganisha VLC na Tkinter
                media_player.set_hwnd(video_handle)

                # Anzisha video
                media_player.play()

                # Anza kufuatilia muda wa video
                update_progress()
            else:
                print("ERROR: Video frame handle haipatikani.")

        except tk.TclError as error:
            print("Video window error:", error)

        except Exception as error:
            print("VLC startup error:", error)

    # ==========================================
    # KEYBOARD SHORTCUTS (VLC STYLE)
    # F fullscreen | Esc exit | Space/K play | M mute
    # Left/Right or J/L seek 5s | Up/Down volume
    # N next | P previous | R replay
    # ==========================================

    def toggle_mute():
        try:
            media_player.audio_set_mute(
                not bool(media_player.audio_get_mute())
            )
        except Exception:
            pass

    def seek_relative(seconds):
        try:
            length = media_player.get_length()
            if length > 0:
                target = media_player.get_time() + int(seconds * 1000)
                target = max(0, min(length - 400, target))
                media_player.set_time(target)
        except Exception:
            pass

    def volume_relative(delta):
        try:
            current = media_player.audio_get_volume()
            if current is None or current < 0:
                current = 80
            new_volume = int(max(0, min(100, current + delta)))
            media_player.audio_set_volume(new_volume)
            try:
                volume_slider.set(new_volume)
            except Exception:
                pass
        except Exception:
            pass

    def on_player_key(event):
        try:
            widget_class = (
                event.widget.winfo_class()
                if event.widget is not None else ""
            )
        except Exception:
            widget_class = ""

        if widget_class in (
            "Entry", "TEntry", "Text", "TCombobox",
            "Spinbox", "TSpinbox"
        ):
            return None

        try:
            if event.state & 0x4:
                return None
        except Exception:
            pass

        key = (event.keysym or "").lower()

        if key == "f":
            toggle_fullscreen()
        elif key == "escape":
            if is_fullscreen:
                exit_fullscreen()
            else:
                toggle_fullscreen()
        elif key in ("space", "k"):
            toggle_play()
        elif key == "m":
            toggle_mute()
        elif key in ("left", "j"):
            seek_relative(-5)
        elif key in ("right", "l"):
            seek_relative(5)
        elif key == "up":
            volume_relative(5)
        elif key == "down":
            volume_relative(-5)
        elif key == "n":
            next_video()
        elif key == "p":
            previous_video()
        elif key == "r":
            replay_video()
        elif key == "s":
            stop_video()
        else:
            return None

        return "break"

    player_bind_id = None

    try:
        player_bind_id = app.bind(
            "<KeyPress>",
            on_player_key,
            add="+"
        )
    except Exception:
        player_bind_id = None

    def detach_player_keys():
        global active_video_key_handler
        if player_bind_id:
            try:
                app.unbind("<KeyPress>", player_bind_id)
            except Exception:
                pass
        active_video_key_handler = None

    active_video_key_handler = detach_player_keys

    # Subiri Tkinter imalize kupanga widgets
    player_page.after(200, start_video)




def draw_avatar(canvas, x, y, size, name, picture_path="", ring="#35E8FF"):
    """Draw a smooth circular avatar (photo or initials) on a canvas."""

    try:
        photo = get_circle_avatar_photo(
            picture_path,
            name,
            size,
            ring=ring,
            ring_width=2,
            master=canvas
        )
    except Exception:
        photo = None

    if photo is not None:
        try:
            canvas.create_image(x + size / 2, y + size / 2, image=photo)
            canvas._avatar_photo = photo
            return True
        except tk.TclError:
            pass

    try:
        canvas.create_oval(
            x, y, x + size, y + size,
            fill="#7950E8",
            outline=ring,
            width=2
        )
    except tk.TclError:
        return False

    canvas.create_text(
        x + size / 2,
        y + size / 2,
        text=initials_of(name),
        fill="white",
        font=("Segoe UI", max(8, int(size * 0.32)), "bold")
    )
    return False


def current_identity():
    """Return display info for the logged in student or admin."""

    if current_admin_username:
        try:
            admin = get_admin(current_admin_username) or {}
        except Exception:
            admin = {}

        name = admin.get("nickname") or current_admin_username
        role = (
            "Super Administrator"
            if admin.get("role") == "super_admin"
            else "Administrator"
        )
        return {
            "name": name,
            "role": role,
            "picture": admin.get("profile_picture") or "",
            "username": current_admin_username,
            "is_admin": True
        }

    if current_student:
        student_id = current_student["student_id"]

        try:
            info = get_student(student_id) or {}
        except Exception:
            info = {}

        name = (
            info.get("full_name")
            or current_student.get("full_name")
            or "Student"
        )
        class_name = (
            info.get("class_name")
            or current_student.get("class_name")
            or ""
        )
        picture = (
            info.get("profile_picture")
            or current_student.get("profile_picture")
            or ""
        )
        return {
            "name": name,
            "role": f"Student  •  {class_name}" if class_name else "Student",
            "picture": picture,
            "username": student_id,
            "is_admin": False
        }

    return None


def open_admin_tab(tab_title):
    if current_admin_username is None:
        return

    widget = globals().get("current_admin_page_widget")

    if widget is not None:
        try:
            if widget.winfo_exists():
                set_active_sidebar("Admin Panel")
                widget.select_tab(tab_title)
                return
        except Exception:
            pass

    open_admin_page(current_admin_username, initial_tab=tab_title)


current_header_frame = None
current_header_title = "Dashboard"


def refresh_header():
    global current_header_frame

    try:
        if current_header_frame is not None and current_header_frame.winfo_exists():
            current_header_frame.destroy()
    except Exception:
        pass

    current_header_frame = None

    try:
        if content_area.winfo_exists() and (
            current_student is not None or current_admin_username is not None
        ):
            create_header(current_header_title)
    except Exception as error:
        print("HEADER REFRESH ERROR:", error)


def create_header(title):
    global header_bell_canvas, current_header_frame, current_header_title

    current_header_title = title

    header = tk.Frame(content_area, bg=BG)
    current_header_frame = header

    siblings = [
        child for child in content_area.winfo_children()
        if child is not header
    ]

    if siblings:
        header.pack(fill="x", padx=30, pady=(16, 8), before=siblings[0])
    else:
        header.pack(fill="x", padx=30, pady=(16, 8))

    left = tk.Frame(header, bg=BG)
    left.pack(side="left", fill="y")

    accent_bar = tk.Canvas(
        left,
        width=6,
        height=46,
        bg=BG,
        highlightthickness=0,
        bd=0
    )
    accent_bar.pack(side="left", fill="y", padx=(0, 12))
    draw_rounded_rectangle(
        accent_bar, 0, 2, 6, 44,
        radius=3,
        fill="#7950E8",
        outline=""
    )
    accent_bar.create_line(
        3, 6, 3, 40,
        fill="#35E8FF",
        width=2,
        capstyle="round"
    )

    title_column = tk.Frame(left, bg=BG)
    title_column.pack(side="left", fill="y")

    tk.Label(
        title_column,
        text=title,
        font=app_font(21, "bold"),
        fg=WHITE,
        bg=BG
    ).pack(anchor="w")

    tagline = tk.Frame(title_column, bg=BG)
    tagline.pack(anchor="w", pady=(2, 0))

    tk.Label(
        tagline,
        text="●",
        font=("Segoe UI", 6),
        fg="#35E8FF",
        bg=BG
    ).pack(side="left")

    tk.Label(
        tagline,
        text="NECTA BOX PRO  •  OFFLINE LEARNING SYSTEM",
        font=app_font(7, "bold"),
        fg="#35E8FF",
        bg=BG
    ).pack(side="left", padx=(4, 0))

    right = tk.Frame(header, bg=BG)
    right.pack(side="right", fill="y")

    header_glow = tk.Canvas(
        header, height=3, bg=BG, highlightthickness=0, bd=0
    )
    header_glow.place(relx=0.0, rely=1.0, y=-1, relwidth=1.0, height=3)

    def paint_header_glow(event=None):
        try:
            glow_width = header_glow.winfo_width()
            header_glow.delete("all")
            if glow_width < 10:
                return
            start_rgb = (121, 80, 232)
            end_rgb = (53, 232, 255)
            segments = max(1, min(70, glow_width // 22))
            segment_width = glow_width / segments
            for index in range(segments):
                ratio = index / max(1, segments - 1)
                red = int(start_rgb[0] + (end_rgb[0] - start_rgb[0]) * ratio)
                green = int(start_rgb[1] + (end_rgb[1] - start_rgb[1]) * ratio)
                blue = int(start_rgb[2] + (end_rgb[2] - start_rgb[2]) * ratio)
                header_glow.create_rectangle(
                    index * segment_width, 0,
                    (index + 1) * segment_width + 1, 3,
                    fill=f"#{red:02X}{green:02X}{blue:02X}",
                    outline=""
                )
        except Exception:
            pass

    header_glow.bind("<Configure>", paint_header_glow)

    identity = current_identity()

    # USER CHIP (top right, like the reference design)
    if identity is not None:
        chip = tk.Canvas(
            right,
            width=252,
            height=48,
            bg=BG,
            highlightthickness=0,
            bd=0,
            cursor="hand2"
        )
        chip.pack(side="right", padx=(8, 0))

        def draw_user_chip(event=None):
            chip.delete("all")

            width = 252
            height = 48

            chip.create_polygon(
                rounded_points(2, 2, width - 2, height - 2, 17),
                smooth=True,
                splinesteps=24,
                fill=CARD,
                outline="#344563",
                width=1
            )

            draw_avatar(
                chip,
                10, 7, 34,
                identity["name"],
                identity["picture"]
            )

            name_text = identity["name"]
            if len(name_text) > 20:
                name_text = name_text[:19] + "…"

            chip.create_text(
                54, 17,
                anchor="w",
                text=name_text,
                fill=WHITE,
                font=app_font(9, "bold")
            )

            role_text = identity["role"]
            if len(role_text) > 26:
                role_text = role_text[:25] + "…"

            chip.create_text(
                54, 33,
                anchor="w",
                text=role_text,
                fill="#35E8FF" if identity["is_admin"] else MUTED,
                font=app_font(7, "bold") if identity["is_admin"] else app_font(7)
            )

            chip.create_text(
                width - 16, 24,
                text="▾",
                fill=MUTED,
                font=("Segoe UI", 10, "bold")
            )

        draw_user_chip()

        def open_user_menu(event=None):
            menu = tk.Menu(
                app,
                tearoff=0,
                bg=CARD,
                fg=WHITE,
                activebackground="#7950E8",
                activeforeground="white",
                bd=0,
                font=app_font(9)
            )

            if identity["is_admin"]:
                menu.add_command(
                    label="👤  Admin Profile",
                    command=lambda: open_admin_tab("Overview")
                )
                menu.add_command(
                    label="🎨  Logo & Branding",
                    command=lambda: open_admin_tab("Branding")
                )
            else:
                menu.add_command(
                    label="👤  My Profile",
                    command=show_profile
                )
                menu.add_command(
                    label="🔔  Notifications",
                    command=toggle_notification_panel
                )
                menu.add_command(
                    label="⚙  Settings",
                    command=show_settings
                )

            menu.add_separator()
            menu.add_command(
                label="↪  Logout",
                command=global_sidebar_logout
            )

            try:
                menu.tk_popup(event.x_root, event.y_root)
            finally:
                try:
                    menu.grab_release()
                except Exception:
                    pass

        chip.bind("<Button-1>", open_user_menu)

        def chip_enter(event=None):
            chip.configure(cursor="hand2")

        chip.bind("<Enter>", chip_enter)

    # NOTIFICATION BELL (top right with red badge) - only for logged in students
    if current_student is None:
        header_bell_canvas = None
        return

    bell = tk.Canvas(
        right,
        width=50,
        height=44,
        bg=BG,
        highlightthickness=0,
        bd=0,
        cursor="hand2"
    )
    bell.pack(side="right", padx=(8, 0))
    header_bell_canvas = bell

    def open_bell(event=None):
        toggle_notification_panel()
        return "break"

    bell.bind("<Button-1>", open_bell)

    def bell_enter(event=None):
        bell.itemconfigure("bell_bg", outline="#35E8FF", width=2)

    def bell_leave(event=None):
        bell.itemconfigure("bell_bg", outline="#344563", width=1)

    bell.bind("<Enter>", bell_enter)
    bell.bind("<Leave>", bell_leave)

    draw_header_bell()




def create_resource_card(parent, item):

    card = tk.Canvas(
        parent,
        height=112,
        bg=BG,
        highlightthickness=0,
        bd=0
    )
    card.pack(fill="x", pady=5, padx=3)

    inner = tk.Frame(card, bg=CARD)

    window_id = card.create_window(
        15, 10,
        anchor="nw",
        window=inner,
        width=400,
        height=90
    )

    # CARD BACKGROUND
    def draw_card(event=None):
        w = card.winfo_width()
        h = card.winfo_height()

        if w < 50:
            return

        card.delete("card_background")

        draw_rounded_rectangle(
            card, 5, 5, w-3, h-3,
            radius=17,
            fill="#080E1D",
            outline="",
            tags="card_background"
        )

        draw_rounded_rectangle(
            card, 3, 3, w-7, h-7,
            radius=17,
            fill=CARD,
            outline="#344563",
            width=1,
            tags="card_background"
        )

        draw_rounded_rectangle(
            card, 17, 10, w-22, 14,
            radius=3,
            fill="#7950E8",
            outline="",
            tags="card_background"
        )

        card.tag_lower("card_background")

        card.coords(window_id, 15, 10)

        card.itemconfigure(
            window_id,
            width=w-30,
            height=h-20
        )

    card.bind("<Configure>", draw_card)

    # TITLE
    title_label = tk.Label(
        inner,
        text=item["title"],
        font=app_font(11, "bold"),
        fg=WHITE,
        bg=CARD,
        anchor="w"
    )
    title_label.pack(anchor="w", fill="x")

    # DETAILS
    details = (
        f'{item["category"]}  |  '
        f'{item["content_type"].upper()}'
    )

    details_label = tk.Label(
        inner,
        text=details,
        font=app_font(8),
        fg=MUTED,
        bg=CARD
    )
    details_label.pack(anchor="w", pady=(3, 5))

    

    def download_file():

        source_path = item["file_path"]

        if not os.path.isfile(source_path):
            messagebox.showerror(
                "Download Error",
                "The original material file was not found."
            )
            return

        filename = os.path.basename(source_path)

        destination = filedialog.asksaveasfilename(
            title="Download Material",
            initialfile=filename
        )

        if not destination:
            return

        try:
            shutil.copy2(source_path, destination)

            messagebox.showinfo(
                "Download Complete",
                "Material downloaded successfully!"
            )

        except Exception as error:
            messagebox.showerror(
                "Download Error",
                str(error)
            )

    
    def open_material():

        path = item["file_path"]

        # Record activity for the logged-in student
        if current_student and item.get("id"):

            try:
                from database import record_material_opened

                record_material_opened(
                    current_student["student_id"],
                    item["id"]
                )

            except Exception as error:
                print("Progress tracking error:", error)

                # Open the actual material
        if item["content_type"] == "video":

            open_video_player(path, get_content("video"))

        elif path.lower().endswith(".pdf"):

            open_pdf_viewer(
                path,
                item.get("title", "PDF Viewer"),
                source_page=item.get("content_type")
            )

        else:

            open_file(path)

# BUTTONS
    buttons_frame = tk.Frame(inner, bg=CARD)
    buttons_frame.pack(fill="x", pady=(3, 0))

    open_btn = RoundedPlayerButton(
        buttons_frame,
        text="▶  OPEN",
        command=open_material,
        bg_color="#176B87",
        hover_color="#218EAD",
        radius=12,
        width=104,
        height=32,
        font=app_font(8, "bold")
    )
    open_btn.pack(side="left", padx=(0, 8))

    download_btn = RoundedPlayerButton(
        buttons_frame,
        text="⬇  DOWNLOAD",
        command=download_file,
        bg_color="#176B45",
        hover_color="#21865B",
        radius=12,
        width=130,
        height=32,
        font=app_font(8, "bold")
    )
    download_btn.pack(side="left")



    # =====================================
    # FAVOURITE BUTTON
    # =====================================

    def toggle_item_favourite():

        if not current_student:
            messagebox.showwarning(
                "Login Required",
                "Please login as a student first."
            )
            return

        content_id = item.get("id")

        if not content_id:
            messagebox.showerror(
                "Favourite Error",
                "Material ID could not be found."
            )
            return

        try:
            is_added = toggle_favourite(
                current_student["student_id"],
                content_id
            )

            if is_added:
                favourite_btn.config(
                    text="★ SAVED",
                    fg_color="#FFD700"
                )
            else:
                favourite_btn.config(
                    text="☆ FAVOURITE",
                    fg_color="white"
                )

                        # Refresh dashboard statistics and chart
            if dashboard_favourites_refresh:
                dashboard_favourites_refresh()

            # Refresh kama ukurasa wa sasa ni Favourites
            if current_page == "Favourites":
                show_resources(
                    "Favourites",
                    "favourite"
                )

        except Exception as error:
            messagebox.showerror(
                "Favourite Error",
                str(error)
            )

    # Angalia kama material tayari ipo kwenye favourites
    is_favourite = False

    if current_student and item.get("id"):
        existing_favourites = get_favourites(
            current_student["student_id"]
        )

        is_favourite = any(
            fav.get("id") == item.get("id")
            for fav in existing_favourites
        )

    favourite_btn = RoundedPlayerButton(
        buttons_frame,
        text="★ SAVED" if is_favourite else "☆ FAVOURITE",
        command=toggle_item_favourite,
        bg_color="#344563",
        hover_color="#455C7D",
        fg_color="#FFD700" if is_favourite else "white",
        radius=12,
        width=124,
        height=32,
        font=app_font(8, "bold")
    )
    favourite_btn.pack(side="left", padx=(8, 0))



    # HOVER EFFECT
    def on_enter(event=None):

        w = card.winfo_width()
        h = card.winfo_height()

        hover_fill = "#EEF2FF" if current_theme == "light" else "#263653"

        card.delete("card_background")

        draw_rounded_rectangle(
            card, 3, 3, w-7, h-7,
            radius=17,
            fill=hover_fill,
            outline="#35E8FF",
            width=2,
            tags="card_background"
        )

        card.tag_lower("card_background")

        inner.config(bg=hover_fill)
        title_label.config(bg=hover_fill)
        details_label.config(bg=hover_fill)
        buttons_frame.config(bg=hover_fill)
        for button_widget in (open_btn, download_btn, favourite_btn):
            button_widget.config(bg=hover_fill)

    def on_leave(event=None):

        draw_card()

        inner.config(bg=CARD)
        title_label.config(bg=CARD)
        details_label.config(bg=CARD)
        buttons_frame.config(bg=CARD)
        for button_widget in (open_btn, download_btn, favourite_btn):
            button_widget.config(bg=CARD)

    for widget in (
        card,
        inner,
        title_label,
        details_label,
        buttons_frame
    ):
        widget.bind("<Enter>", on_enter)
        widget.bind("<Leave>", on_leave)



# =====================================
# NECTA BOX PRO - PREMIUM DASHBOARD
# =====================================


# =====================================
# ROUNDED CARD DRAWING ENGINE
# =====================================

def draw_rounded_rectangle(canvas, x1, y1, x2, y2, radius=18,
                           fill="#1D293D", outline="#293650",
                           width=1, tags="rounded_card"):

    radius = min(radius, (x2 - x1) / 2, (y2 - y1) / 2)

    points = [
        x1 + radius, y1,
        x2 - radius, y1,
        x2, y1,
        x2, y1 + radius,
        x2, y2 - radius,
        x2, y2,
        x2 - radius, y2,
        x1 + radius, y2,
        x1, y2,
        x1, y2 - radius,
        x1, y1 + radius,
        x1, y1
    ]

    return canvas.create_polygon(
        points,
        smooth=True,
        splinesteps=24,
        fill=fill,
        outline=outline,
        width=width,
        tags=tags
    )


def rounded_panel(parent, bg=None, radius=18, border=None, pad=18):
    """Auto-sizing rounded card. Returns (canvas, inner_frame)."""
    bg = bg or CARD

    try:
        outer_bg = parent.cget("bg")
    except Exception:
        outer_bg = BG

    if border is None:
        border = "#344563" if current_theme != "light" else "#D5DEEC"

    canvas = tk.Canvas(
        parent,
        bg=outer_bg,
        highlightthickness=0,
        bd=0,
        height=40
    )

    inner = tk.Frame(canvas, bg=bg)
    window = canvas.create_window(pad, pad, anchor="nw", window=inner)

    def redraw():
        width = canvas.winfo_width()
        height = canvas.winfo_height()
        if width <= 4 or height <= 4:
            return
        canvas.delete("panel_bg")
        draw_rounded_rectangle(
            canvas,
            1, 1, width - 1, height - 1,
            radius=radius,
            fill=bg,
            outline=border,
            width=1,
            tags="panel_bg"
        )
        canvas.tag_lower("panel_bg")

    def sync_height(event=None):
        needed = inner.winfo_reqheight() + pad * 2
        if needed < 40:
            needed = 40
        if abs(needed - int(canvas.cget("height"))) > 1:
            canvas.configure(height=needed)
        redraw()

    def sync_width(event=None):
        width = canvas.winfo_width()
        canvas.coords(window, pad, pad)
        canvas.itemconfigure(window, width=max(1, width - pad * 2))
        redraw()

    inner.bind("<Configure>", sync_height)
    canvas.bind("<Configure>", sync_width)
    canvas.after_idle(sync_height)

    return canvas, inner


def show_dashboard():

    global current_page
    global dashboard_favourites_refresh

    # SECURITY CHECK: Admin au Student aliyeingia pekee
    if current_admin_username is None and current_student is None:
        show_student_login()
        return

    current_page = "Dashboard"

    update_notification_badge()

    clear_content()
    create_header("Dashboard")

    # Dashboard data
    all_content = get_content()

    exam_count = sum(
        1 for item in all_content
        if item["content_type"] == "exam"
    )

    note_count = sum(
        1 for item in all_content
        if item["content_type"] == "note"
    )

    video_count = sum(
        1 for item in all_content
        if item["content_type"] == "video"
    )

    favourite_count = (
    len(get_favourites(current_student["student_id"]))
    if current_student else 0
    )

    # Colour palette
    purple = "#9B5CFF"
    blue = "#2389FF"
    cyan = "#35E8FF"
    pink = "#FF4FC8"
    gold = "#FFD166"
    panel = CARD if current_theme == "light" else "#172238"
    card_hover = "#263653"

    
    
    # =====================================
    # SCROLLABLE MAIN DASHBOARD
    # =====================================

    dashboard_container = tk.Frame(
        content_area,
        bg=BG
    )
    dashboard_container.pack(
        fill="both",
        expand=True
    )

    # MAIN CANVAS
    dashboard_canvas = tk.Canvas(
        dashboard_container,
        bg=BG,
        highlightthickness=0,
        bd=0
    )

    dashboard_scrollbar = tb.Scrollbar(
        dashboard_container,
        orient="vertical",
        command=dashboard_canvas.yview,
        bootstyle="info-round"
    )

    dashboard_scrollbar.pack(
        side="right",
        fill="y"
    )

    dashboard_canvas.pack(
        side="left",
        fill="both",
        expand=True
    )

    dashboard_canvas.configure(
        yscrollcommand=dashboard_scrollbar.set
    )

    # DASHBOARD CONTENT FRAME
    dashboard = tk.Frame(
        dashboard_canvas,
        bg=BG
    )

    dashboard_window = dashboard_canvas.create_window(
        (25, 12),
        window=dashboard,
        anchor="nw"
    )

    # UPDATE SCROLL REGION
    def update_dashboard_scroll(event=None):

        dashboard_canvas.update_idletasks()

        bbox = dashboard_canvas.bbox("all")

        if bbox:
            dashboard_canvas.configure(
                scrollregion=(
                    0,
                    0,
                    bbox[2] + 25,
                    bbox[3] + 24
                )
            )


    # RESIZE DASHBOARD CONTENT
    def resize_dashboard(event):

        dashboard_canvas.itemconfigure(
            dashboard_window,
            width=max(1, event.width - 50)
        )

        dashboard_canvas.after_idle(
            update_dashboard_scroll
        )


    dashboard.bind(
        "<Configure>",
        update_dashboard_scroll
    )

    dashboard_canvas.bind(
        "<Configure>",
        resize_dashboard
    )


    # MOUSE WHEEL + ARROW KEY SCROLL
    bind_scrollable_canvas(
        dashboard_container,
        dashboard_canvas
    )

    # IMPORTANT:
    # Usitumie dashboard.pack() hapa.
    # Dashboard tayari imewekwa ndani ya Canvas.



    # =====================================
    # WELCOME SECTION
    # =====================================

    student_name = (
        current_student["full_name"]
        if current_student else ""
    )

    student_id = (
        current_student["student_id"]
        if current_student else ""
    )

    student_class = (
        current_student["class_name"]
        if current_student else ""
    )

    student_picture = ""

    if current_student:
        try:
            student_picture = (
                (get_student(student_id) or {}).get("profile_picture")
                or current_student.get("profile_picture")
                or ""
            )
        except Exception:
            student_picture = current_student.get("profile_picture") or ""

    welcome_frame = tk.Frame(dashboard, bg=BG)
    welcome_frame.pack(fill="x", pady=(0, 18))

    tk.Label(
        welcome_frame,
        text=(
            f"Welcome back, {student_name.split()[0]}!"
            if student_name
            else "Welcome to NECTA BOX PRO"
        ),
        font=("Segoe UI", 23, "bold"),
        fg=WHITE,
        bg=BG
    ).pack(anchor="w")

    tk.Label(
        welcome_frame,
        text="Your smart learning space. Learn, grow and achieve excellence.",
        font=("Segoe UI", 10),
        fg=MUTED,
        bg=BG
    ).pack(anchor="w", pady=(5, 0))

    # =====================================
    # STUDENT PROFILE STRIP
    # =====================================

    if current_student:

        profile_panel = tk.Frame(dashboard, bg=BG)
        profile_panel.pack(fill="x", pady=(0, 20))

        profile_canvas = tk.Canvas(
            profile_panel,
            height=104,
            bg=BG,
            highlightthickness=0,
            bd=0
        )
        profile_canvas.pack(fill="x")

        def draw_dashboard_profile(event=None):
            profile_canvas.delete("all")

            width = profile_canvas.winfo_width()
            height = profile_canvas.winfo_height()

            if width < 120 or height < 40:
                return

            profile_canvas.create_polygon(
                rounded_points(2, 2, width - 2, height - 2, 20),
                smooth=True,
                splinesteps=24,
                fill=CARD,
                outline="#344563",
                width=1
            )

            draw_avatar(
                profile_canvas,
                22, 18, 62,
                student_name or "Student",
                student_picture
            )

            profile_canvas.create_text(
                104, 30,
                anchor="w",
                text=student_name or "Student",
                fill=WHITE,
                font=app_font(14, "bold")
            )

            profile_canvas.create_text(
                104, 56,
                anchor="w",
                text=(
                    f"Student ID: {student_id}   •   "
                    f"Class: {student_class or 'Not specified'}"
                ),
                fill=MUTED,
                font=app_font(9)
            )

            profile_canvas.create_text(
                104, 78,
                anchor="w",
                text="PROFILE   •   VERIFIED STUDENT ACCOUNT",
                fill="#35E8FF",
                font=app_font(7, "bold")
            )

            button_left = width - 190
            button_right = width - 24

            if button_left > 300:
                profile_canvas.create_polygon(
                    rounded_points(
                        button_left, 32,
                        button_right, 72,
                        16
                    ),
                    smooth=True,
                    splinesteps=20,
                    fill="#7950E8",
                    outline="#A78BFA",
                    width=1,
                    tags="view_profile_btn"
                )

                profile_canvas.create_text(
                    (button_left + button_right) / 2,
                    52,
                    text="VIEW PROFILE  →",
                    fill="white",
                    font=app_font(9, "bold"),
                    tags="view_profile_btn"
                )

                profile_canvas.tag_bind(
                    "view_profile_btn",
                    "<Button-1>",
                    lambda event: show_profile()
                )

                profile_canvas.tag_bind(
                    "view_profile_btn",
                    "<Enter>",
                    lambda event: profile_canvas.configure(
                        cursor="hand2"
                    )
                )

                profile_canvas.tag_bind(
                    "view_profile_btn",
                    "<Leave>",
                    lambda event: profile_canvas.configure(
                        cursor=""
                    )
                )

        profile_canvas.bind(
            "<Configure>",
            draw_dashboard_profile
        )

    # =====================================
    # ANIMATED STATISTIC CARDS
    # =====================================

    
    # =====================================
    # PREMIUM ROUNDED STATISTIC CARDS
    # =====================================

    cards_frame = tk.Frame(dashboard, bg=BG)
    cards_frame.pack(fill="x", pady=(0, 22))

    statistics = [
        ("EXAMS", exam_count, "▣", purple),
        ("NOTES", note_count, "▤", blue),
        ("VIDEOS", video_count, "▶", cyan),
        ("FAVOURITES", favourite_count, "★", pink)
    ]

    def animate_number(label, target):
        steps = 25
        delay = 26
        current = 0

        def update():
            nonlocal current

            try:
                if not label.winfo_exists():
                    return

                current += 1
                value = int(target * current / steps)
                label.config(text=str(value))

                if current < steps:
                    label.after(delay, update)

            except tk.TclError:
                return

        update()

    favourite_stat_label = None

    for index, (title, number, symbol, accent) in enumerate(statistics):

        # Canvas gives real rounded corners
        card_canvas = tk.Canvas(
            cards_frame,
            bg=BG,
            height=190,
            highlightthickness=0,
            bd=0
        )

        card_canvas.pack(
            side="left",
            fill="both",
            expand=True,
            padx=6
        )

        card_canvas.update_idletasks()

        def draw_card(event, canvas=card_canvas, color=CARD, accent_color=accent):
            canvas.delete("card_background")

            w = event.width
            h = event.height

            # Soft shadow
            draw_rounded_rectangle(
                canvas, 4, 6, w-2, h-1,
                radius=19,
                fill="#0B1020",
                outline="",
                tags="card_background"
            )

            # Main rounded card
            draw_rounded_rectangle(
                canvas, 2, 2, w-5, h-6,
                radius=19,
                fill=color,
                outline="#293650",
                width=1,
                tags="card_background"
            )

            # Accent strip
            draw_rounded_rectangle(
                canvas, 18, 15, w-22, 20,
                radius=3,
                fill=accent_color,
                outline="",
                tags="card_background"
            )

        card_canvas.bind("<Configure>", draw_card)
        
        # Premium moving shine animation
        card_canvas.update_idletasks()

        shine_id = card_canvas.create_line(
            -40, 28, -10, 55,
            fill="#A9F5FF",
            width=3,
            capstyle="round",
            tags="shine_effect"
        )

        shine_position = -40

        def animate_card_shine(
            canvas=card_canvas,
            shine=shine_id,
            width=175
        ):
            nonlocal_shine = getattr(
                animate_card_shine, "position", -40
            )

            nonlocal_shine += 4

            if nonlocal_shine > canvas.winfo_width() + 40:
                nonlocal_shine = -40

            animate_card_shine.position = nonlocal_shine

            try:
                canvas.coords(
                    shine,
                    nonlocal_shine, 28,
                    nonlocal_shine + 30, 55
                )
                canvas.after(
                    45,
                    animate_card_shine
                )
            except tk.TclError:
                return

        animate_card_shine()


        # Icon
        icon_label = tk.Label(
            card_canvas,
            text=symbol,
            font=("Segoe UI Symbol", 28, "bold"),
            fg=accent,
            bg=CARD
        )
        icon_label.place(x=22, y=32)

        # Title
        title_label = tk.Label(
            card_canvas,
            text=title,
            font=("Segoe UI", 9, "bold"),
            fg=MUTED,
            bg=CARD
        )
        title_label.place(x=22, y=88)

        # Number
        number_label = tk.Label(
            card_canvas,
            text="0",
            font=("Segoe UI", 27, "bold"),
            fg=WHITE,
            bg=CARD
        )
        number_label.place(x=22, y=110)

        if title == "FAVOURITES":
            favourite_stat_label = number_label

        # Hover effects
        def make_hover(canvas, widgets, accent_color):
            def on_enter(event):
                canvas.delete("card_background")

                w = canvas.winfo_width()
                h = canvas.winfo_height()

                draw_rounded_rectangle(
                    canvas, 2, 2, w-5, h-6,
                    radius=19,
                    fill=card_hover,
                    outline=accent_color,
                    width=2,
                    tags="card_background"
                )

                canvas.tag_lower("card_background")

                for widget in widgets:
                    widget.config(bg=card_hover)

            def on_leave(event):
                canvas.delete("card_background")

                w = canvas.winfo_width()
                h = canvas.winfo_height()

                draw_rounded_rectangle(
                    canvas, 4, 6, w-2, h-1,
                    radius=19,
                    fill="#0B1020",
                    outline="",
                    tags="card_background"
                )

                draw_rounded_rectangle(
                    canvas, 2, 2, w-5, h-6,
                    radius=19,
                    fill=CARD,
                    outline="#293650",
                    width=1,
                    tags="card_background"
                )

                draw_rounded_rectangle(
                    canvas, 18, 15, w-22, 20,
                    radius=3,
                    fill=accent_color,
                    outline="",
                    tags="card_background"
                )

                canvas.tag_lower("card_background")

                for widget in widgets:
                    widget.config(bg=CARD)

            for widget in [canvas] + widgets:
                widget.bind("<Enter>", on_enter)
                widget.bind("<Leave>", on_leave)

        make_hover(
            card_canvas,
            [icon_label, title_label, number_label],
            accent
        )

        app.after(
            150 + index * 180,
            lambda lbl=number_label, val=number:
                animate_number(lbl, val)
        )

            # =====================================
    # ANNOUNCEMENTS PANEL
    # =====================================

    announcement_panel = tk.Frame(
    dashboard,
    bg="#121D32",
    padx=22,
    pady=20,
    highlightthickness=1,
    highlightbackground="#344563",
    highlightcolor="#35E8FF"
    )
    announcement_panel.pack(
        fill="x",
        pady=(0, 24)
    )

    announcement_header = tk.Frame(
        announcement_panel,
        bg=panel
    )
    announcement_header.pack(fill="x")

    tk.Label(
        announcement_header,
        text="📢  ANNOUNCEMENTS & UPDATES",
        font=("Segoe UI", 13, "bold"),
        fg=WHITE,
        bg=panel
    ).pack(side="left")

    tk.Label(
        announcement_header,
        text="ADMIN UPDATES",
        font=("Segoe UI", 8, "bold"),
        fg=cyan,
        bg=panel
    ).pack(side="right")

    tk.Frame(
        announcement_panel,
        bg="#34435E",
        height=1
    ).pack(fill="x", pady=12)

    admin_nicknames = {
    admin["username"]: (
        admin.get("nickname") or "Admin"
    )
    for admin in get_admins()
    }

    published_announcements = get_announcements(
        published_only=True
    )

    if not published_announcements:

        tk.Label(
            announcement_panel,
            text="No announcements available at the moment.",
            font=("Segoe UI", 10),
            fg=MUTED,
            bg=panel
        ).pack(anchor="w", pady=8)

    else:

        for announcement in published_announcements[:5]:

            item_frame = tk.Frame(
                announcement_panel,
                bg=panel
            )
            item_frame.pack(fill="x", pady=7)

            tk.Label(
                item_frame,
                text=announcement["title"],
                font=("Segoe UI", 11, "bold"),
                fg="#BFA0FF",
                bg=panel
            ).pack(anchor="w")

            tk.Label(
                item_frame,
                text=announcement["message"],
                font=("Segoe UI", 10),
                fg=WHITE,
                bg=panel,
                justify="left",
                wraplength=950
            ).pack(anchor="w", pady=(4, 3))

            display_author = admin_nicknames.get(
                announcement["author"],
                announcement["author"]
            )

            tk.Label(
                item_frame,
                text=(
                    f'By {display_author}  |  '
                    f'{announcement["date_created"]}'
                ),
                font=("Segoe UI", 8),
                fg=MUTED,
                bg=panel
            ).pack(anchor="w")

            tk.Frame(
                announcement_panel,
                bg="#293650",
                height=1
            ).pack(fill="x", pady=(8, 2))


    # =====================================
    # LOWER DASHBOARD SECTION
    # =====================================

    lower_frame = tk.Frame(dashboard, bg=BG)
    lower_frame.pack(fill="both", expand=True)

    # =====================================
    # ANALYTICS CHART PANEL
    # =====================================

    chart_panel = tk.Frame(
        lower_frame,
        bg=panel,
        padx=15,
        pady=15,
        width=360
    )

    chart_panel.pack(
        side="left",
        fill="both",
        expand=True,
        padx=(0, 10)
    )

    chart_panel.pack_propagate(False)

    tk.Label(
        chart_panel,
        text="LEARNING MATERIALS ANALYTICS",
        font=("Segoe UI", 11, "bold"),
        fg=WHITE,
        bg=panel
    ).pack(anchor="w")

    tk.Label(
        chart_panel,
        text="Overview of available learning resources",
        font=("Segoe UI", 9),
        fg=MUTED,
        bg=panel
    ).pack(anchor="w", pady=(4, 12))

    chart_canvas = tk.Canvas(
        chart_panel,
        bg=panel,
        highlightthickness=0,
        height=230
    )
    chart_canvas.pack(fill="both", expand=True)

    
    
    
    # =====================================
    # FOUR-PANEL PREMIUM CIRCULAR INFOGRAPHIC
    # =====================================

    chart_data = [
        ("Exams", exam_count, purple),
        ("Notes", note_count, blue),
        ("Videos", video_count, cyan),
        ("Favourites", favourite_count, pink)
    ]

    # INFINITE SMOOTH TIME-BASED ROTATION
    chart_rotation = [0.0]
    chart_last_tick = [None]
    CHART_SPEED_DEG_PER_SEC = 16.0

    panel_icons = ["▣", "▤", "▶", "★"]
    panel_numbers = ["01", "02", "03", "04"]
    panel_colors = ["#FF1744", "#FF9500", "#8CFF00", "#00E5FF"]
    panel_colors_dark = ["#C40024", "#C96A00", "#4FA800", "#00A6C2"]
    panel_colors_light = ["#FF6B81", "#FFC46B", "#C6FF7A", "#7AF0FF"]

    
    def draw_chart(event=None):

        chart_canvas.delete("all")

        width = chart_canvas.winfo_width()
        height = chart_canvas.winfo_height()

        if width < 150 or height < 150:
            return

        total_items = sum(
            max(0, int(item[1])) for item in chart_data
        )

        cx = width / 2
        cy = height / 2

        radius = min(width, height) * 0.44
        inner_radius = radius * 0.39
        center_radius = radius * 0.35

        # ANGLE AND COORDINATE HELPER
        def point_at(r, angle, offset=0):

            angle_rad = math.radians(angle)

            return (
                cx + r * math.cos(angle_rad) + offset,
                cy + r * math.sin(angle_rad) + offset
            )

        # CREATE SMOOTH RADIAL PANEL
        def make_panel(start_angle, end_angle, r1, r2, offset=0):

            points = []

            for step in range(41):
                angle = start_angle + (
                    (end_angle - start_angle) * step / 40
                )
                points.extend(point_at(r2, angle, offset))

            for step in range(41):
                angle = end_angle - (
                    (end_angle - start_angle) * step / 40
                )
                points.extend(point_at(r1, angle, offset))

            return points

        # FOUR ROTATING PANEL ANGLES
        panel_angles = [
            -90 + chart_rotation[0],
            0 + chart_rotation[0],
            90 + chart_rotation[0],
            180 + chart_rotation[0]
        ]

        # FOUR ROTATING FOLDED GREY CONNECTORS
        gap_angles = [angle + 45 for angle in panel_angles]

        connector_shades = [
            "#EEF1F5", "#DDE3EA", "#C7D0DA", "#AEB9C6"
        ]

        for gap_angle in gap_angles:

            # soft shadow behind each folded connector
            chart_canvas.create_polygon(
                make_panel(
                    gap_angle - 8,
                    gap_angle + 8,
                    inner_radius * 0.96,
                    radius * 0.90,
                    offset=4
                ),
                fill="#A5AEBA",
                outline=""
            )

            # folded ribbon made of 4 thin shaded facets
            for facet in range(4):
                facet_start = gap_angle - 8 + facet * 4
                facet_end = facet_start + 4.4
                chart_canvas.create_polygon(
                    make_panel(
                        facet_start,
                        facet_end,
                        inner_radius * 0.98,
                        radius * 0.875
                    ),
                    fill=connector_shades[facet],
                    outline=""
                )

            # crisp bright edge + small folded tip
            chart_canvas.create_line(
                *point_at(radius * 0.875, gap_angle - 8),
                *point_at(radius * 0.875, gap_angle + 8),
                fill="#8E99A8",
                width=1
            )

            chart_canvas.create_polygon(
                make_panel(
                    gap_angle - 8,
                    gap_angle - 2,
                    radius * 0.83,
                    radius * 0.905
                ),
                fill="#9AA5B2",
                outline="#7F8A99",
                width=1
            )

        # 1. DRAW ROTATING COLOURED PANELS
        for index, (name, value, color) in enumerate(chart_data):

            middle_angle = panel_angles[index]

            start_angle = middle_angle - 37
            end_angle = middle_angle + 37

            # soft drop shadow
            chart_canvas.create_polygon(
                make_panel(
                    start_angle,
                    end_angle,
                    inner_radius,
                    radius,
                    offset=5
                ),
                fill="#8F99A6",
                outline=""
            )

            # darker base gives the petal depth
            chart_canvas.create_polygon(
                make_panel(
                    start_angle,
                    end_angle,
                    inner_radius,
                    radius
                ),
                fill=panel_colors_dark[index],
                outline="#FFFFFF",
                width=2
            )

            # main bright facet
            chart_canvas.create_polygon(
                make_panel(
                    start_angle + 1.5,
                    end_angle - 1.5,
                    inner_radius + 2,
                    radius * 0.955
                ),
                fill=panel_colors[index],
                outline=""
            )

            # lighter glossy sweep on the leading half
            chart_canvas.create_polygon(
                make_panel(
                    start_angle + 3,
                    middle_angle - 3,
                    inner_radius + 5,
                    radius * 0.875
                ),
                fill=panel_colors_light[index],
                outline=""
            )

            # curved shine line along the outer rim
            shine_points = []
            for step in range(21):
                angle = start_angle + 8 + (
                    (end_angle - start_angle - 16) * step / 20
                )
                shine_points.extend(point_at(radius * 0.925, angle))

            chart_canvas.create_line(
                *shine_points,
                fill="#FFFFFF",
                width=2,
                smooth=True,
                capstyle="round"
            )


        # 3. DRAW PANEL TEXT ABOVE CONNECTORS
        for index, (name, value, color) in enumerate(chart_data):

            value = max(0, int(value))

            percentage = (
                value / total_items * 100
                if total_items > 0 else 0
            )

            middle_angle = panel_angles[index]

            # step number badge near the outer rim
            nx, ny = point_at(radius * 0.825, middle_angle)

            chart_canvas.create_oval(
                nx - 17,
                ny - 12,
                nx + 17,
                ny + 12,
                fill=panel_colors_dark[index],
                outline="#FFFFFF",
                width=1
            )

            chart_canvas.create_text(
                nx,
                ny,
                text=panel_numbers[index],
                fill="white",
                font=("Segoe UI", 10, "bold")
            )

            tx, ty = point_at(radius * 0.655, middle_angle)

            chart_canvas.create_text(
                tx,
                ty - 16,
                text=panel_icons[index],
                fill="white",
                font=("Segoe UI Symbol", 15, "bold")
            )

            chart_canvas.create_text(
                tx,
                ty + 5,
                text=name.upper(),
                fill="white",
                font=("Segoe UI", 8, "bold")
            )

            chart_canvas.create_text(
                tx,
                ty + 22,
                text=f"{value}  |  {percentage:.1f}%",
                fill="#FFF7E8",
                font=("Segoe UI", 7, "bold")
            )

        # 4. CENTRAL HUB SHADOW
        chart_canvas.create_oval(
            cx - center_radius - 8,
            cy - center_radius - 4,
            cx + center_radius + 8,
            cy + center_radius + 12,
            fill="#98A2AE",
            outline=""
        )

        # OUTER METALLIC RING
        chart_canvas.create_oval(
            cx - center_radius - 5,
            cy - center_radius - 5,
            cx + center_radius + 5,
            cy + center_radius + 5,
            fill="#D7DEE7",
            outline="#FFFFFF",
            width=2
        )

        # CENTRAL WHITE CIRCLE
        chart_canvas.create_oval(
            cx - center_radius,
            cy - center_radius,
            cx + center_radius,
            cy + center_radius,
            fill="#FBFDFF",
            outline="#C9D3DF",
            width=2
        )

        # thin inner accent ring
        ring_radius = center_radius - 8

        chart_canvas.create_oval(
            cx - ring_radius,
            cy - ring_radius,
            cx + ring_radius,
            cy + ring_radius,
            outline="#F3980B",
            width=1
        )

        chart_canvas.create_text(
            cx,
            cy - 24,
            text="NECTA BOX",
            fill="#263653",
            font=("Segoe UI", 8, "bold")
        )

        chart_canvas.create_text(
            cx,
            cy + 3,
            text=str(total_items),
            fill="#F3980B",
            font=("Segoe UI", 24, "bold")
        )

        chart_canvas.create_text(
            cx,
            cy + 28,
            text="TOTAL ITEMS",
            fill="#64748B",
            font=("Segoe UI", 6, "bold")
        )

        chart_canvas.create_text(
            cx,
            cy + 40,
            text="4 OPTIONS",
            fill="#94A3B8",
            font=("Segoe UI", 6, "bold")
        )


    chart_canvas.configure(height=360)

    chart_canvas.bind("<Configure>", lambda event=None: draw_chart())

    def animate_chart():

        # Stop animation if dashboard or chart canvas no longer exists
        try:
            if not dashboard.winfo_exists():
                return

            if not chart_canvas.winfo_exists():
                return

            now = time.perf_counter()

            if chart_last_tick[0] is None:
                chart_last_tick[0] = now

            elapsed = min(0.12, max(0.0, now - chart_last_tick[0]))
            chart_last_tick[0] = now

            chart_rotation[0] = (
                chart_rotation[0] + CHART_SPEED_DEG_PER_SEC * elapsed
            ) % 360

            draw_chart()

            # Continue only while chart still exists
            if dashboard.winfo_exists() and chart_canvas.winfo_exists():
                app.after(33, animate_chart)

        except tk.TclError:
            return
        except Exception:
            return

    def start_chart_animation():
        try:
            if not dashboard.winfo_exists() or not chart_canvas.winfo_exists():
                return
            chart_last_tick[0] = time.perf_counter()
            animate_chart()
        except tk.TclError:
            return

    app.after(120, start_chart_animation)



    # =====================================
    # LIVE FAVOURITES DASHBOARD REFRESH
    # =====================================

    def refresh_dashboard_favourites():

        if not dashboard.winfo_exists():
            return

        new_count = (
            len(get_favourites(current_student["student_id"]))
            if current_student else 0
        )

        # Update FAVOURITES statistic card
        if favourite_stat_label:
            favourite_stat_label.config(
                text=str(new_count)
            )

        # Update doughnut chart data
        chart_data[3] = (
            "Favourites",
            new_count,
            pink
        )

        # Redraw chart with updated count
        draw_chart()

    # Ruhusu create_resource_card kutumia refresh hii
    dashboard_favourites_refresh = refresh_dashboard_favourites

    app.after(100, draw_chart)



    # =====================================
    # RECENT MATERIALS PANEL
    # =====================================

    recent_panel = tk.Frame(
        lower_frame,
        bg=panel,
        padx=15,
        pady=15
    )

    recent_panel.pack(
        side="right",
        fill="both",
        expand=True,
        padx=(10, 0)
    )

    tk.Label(
        recent_panel,
        text="RECENTLY ADDED",
        font=("Segoe UI", 11, "bold"),
        fg=WHITE,
        bg=panel
    ).pack(anchor="w")

    tk.Label(
        recent_panel,
        text="Your latest learning materials",
        font=("Segoe UI", 9),
        fg=MUTED,
        bg=panel
    ).pack(anchor="w", pady=(4, 12))

    recent_frame = tk.Frame(
        recent_panel,
        bg=panel
    )
    recent_frame.pack(fill="both", expand=True)

    recent_items = all_content[:5]

    if not recent_items:

        tk.Label(
            recent_frame,
            text="No learning materials added yet.",
            font=("Segoe UI", 10),
            fg=MUTED,
            bg=panel
        ).pack(anchor="w", pady=15)

        tk.Label(
            recent_frame,
            text="Add your first learning resource to get started.",
            font=("Segoe UI", 9),
            fg="#7889A8",
            bg=panel
        ).pack(anchor="w")

    else:

        for item in recent_items:
            create_resource_card(recent_frame, item)


# =====================================
# STUDENT PROFILE PAGE
# =====================================

def show_profile():

    global current_page

    if current_student is None:
        if current_admin_username is not None:
            show_dashboard()
        else:
            show_student_login()
        return

    current_page = "Profile"

    clear_content()
    create_header("My Profile")

    from database import (
        verify_student_login,
        set_student_password
    )

    student_id = current_student["student_id"]

    student_info = get_student(student_id) or {}

    full_name = (
        student_info.get("full_name")
        or current_student.get("full_name", "")
        or "Student"
    )

    class_name = (
        student_info.get("class_name")
        or current_student.get("class_name", "")
        or "Not specified"
    )

    date_joined = student_info.get("date_created") or "N/A"

    is_blocked = bool(student_info.get("is_blocked", 0))

    status_text = "BLOCKED" if is_blocked else "ACTIVE"
    status_color = "#E54865" if is_blocked else "#22C55E"

    summary = get_student_progress_summary(student_id)
    favourite_count = len(get_favourites(student_id))

    total_materials = summary.get("total_materials", 0)
    completed_materials = summary.get("materials_completed", 0)

    if total_materials > 0:
        completed_materials = min(completed_materials, total_materials)

    percentage = (
        min(100, round((completed_materials / total_materials) * 100))
        if total_materials else 0
    )

    page_frame = tk.Frame(content_area, bg=BG)
    page_frame.pack(fill="both", expand=True, padx=30, pady=(0, 10))

    profile_scroll_canvas = tk.Canvas(
        page_frame,
        bg=BG,
        highlightthickness=0,
        bd=0
    )

    profile_scrollbar = tb.Scrollbar(
        page_frame,
        orient="vertical",
        command=profile_scroll_canvas.yview,
        bootstyle="info-round"
    )

    profile_scroll_canvas.configure(
        yscrollcommand=profile_scrollbar.set
    )

    profile_scrollbar.pack(side="right", fill="y", padx=(8, 0))

    profile_scroll_canvas.pack(
        side="left",
        fill="both",
        expand=True
    )

    profile_content = tk.Frame(profile_scroll_canvas, bg=BG)

    profile_window = profile_scroll_canvas.create_window(
        (0, 0),
        window=profile_content,
        anchor="nw"
    )

    def update_profile_scroll(event=None):
        profile_scroll_canvas.configure(
            scrollregion=profile_scroll_canvas.bbox("all")
        )

    def resize_profile_content(event):
        profile_scroll_canvas.itemconfigure(
            profile_window,
            width=max(1, event.width)
        )
        profile_scroll_canvas.after_idle(update_profile_scroll)

    profile_content.bind("<Configure>", update_profile_scroll)
    profile_scroll_canvas.bind("<Configure>", resize_profile_content)

    bind_scrollable_canvas(page_frame, profile_scroll_canvas)

    # =====================================
    # PROFILE CARD
    # =====================================

    profile_card, card_inner = rounded_panel(
        profile_content,
        bg=CARD,
        radius=22,
        pad=24
    )
    profile_card.pack(fill="x", pady=(6, 16))

    avatar_box = tk.Frame(card_inner, bg=CARD)
    avatar_box.pack(side="left", padx=(0, 20))

    avatar = tk.Canvas(
        avatar_box,
        width=96,
        height=96,
        bg=CARD,
        highlightthickness=0,
        bd=0
    )
    avatar.pack()

    profile_picture_state = {
        "path": (
            student_info.get("profile_picture")
            or current_student.get("profile_picture")
            or ""
        )
    }

    def draw_profile_avatar():
        avatar.delete("all")
        draw_avatar(
            avatar,
            4, 4, 88,
            full_name,
            profile_picture_state["path"]
        )

    draw_profile_avatar()

    def upload_profile_picture():
        path = filedialog.askopenfilename(
            title="Choose Profile Picture",
            filetypes=[
                ("Image files", "*.png *.jpg *.jpeg *.bmp *.gif *.webp"),
                ("All files", "*.*")
            ]
        )

        if not path:
            return

        try:
            saved_path = save_avatar_file(path, "student", student_id)
            set_student_profile_picture(student_id, saved_path)
            profile_picture_state["path"] = saved_path

            if current_student is not None:
                current_student["profile_picture"] = saved_path

            draw_profile_avatar()
            refresh_header()

            messagebox.showinfo(
                "Profile Picture",
                "Profile picture updated successfully."
            )

        except Exception as error:
            messagebox.showerror(
                "Profile Picture",
                "Could not use that image.\n" + str(error)
            )

    def remove_profile_picture():
        if not profile_picture_state["path"]:
            messagebox.showinfo(
                "Profile Picture",
                "You have no profile picture to remove."
            )
            return

        if not messagebox.askyesno(
            "Remove Picture",
            "Remove your profile picture and show initials instead?"
        ):
            return

        try:
            set_student_profile_picture(student_id, "")
            profile_picture_state["path"] = ""

            if current_student is not None:
                current_student["profile_picture"] = ""

            draw_profile_avatar()
            refresh_header()

            messagebox.showinfo(
                "Profile Picture",
                "Profile picture removed."
            )

        except Exception as error:
            messagebox.showerror("Profile Picture", str(error))

    photo_buttons = tk.Frame(avatar_box, bg=CARD)
    photo_buttons.pack(pady=(10, 0))

    RoundedPlayerButton(
        photo_buttons,
        text="📷 UPLOAD PHOTO",
        command=upload_profile_picture,
        bg_color="#7950E8",
        hover_color="#8B63FF",
        radius=14,
        width=132,
        height=36,
        font=app_font(8, "bold")
    ).pack()

    RoundedPlayerButton(
        photo_buttons,
        text="Remove photo",
        command=remove_profile_picture,
        bg_color="#2A3A55" if current_theme != "light" else "#E2E8F0",
        hover_color="#3D5273" if current_theme != "light" else "#CBD5E1",
        fg_color="#FFFFFF" if current_theme != "light" else "#334155",
        radius=12,
        width=132,
        height=30,
        font=app_font(8, "bold")
    ).pack(pady=(6, 0))

    info_frame = tk.Frame(card_inner, bg=CARD)
    info_frame.pack(side="left", fill="both", expand=True)

    tk.Label(
        info_frame,
        text=full_name,
        font=app_font(17, "bold"),
        fg=WHITE,
        bg=CARD,
        anchor="w"
    ).pack(anchor="w")

    tk.Label(
        info_frame,
        text=f"Student ID: {student_id}    •    Class: {class_name}",
        font=app_font(10),
        fg=MUTED,
        bg=CARD,
        anchor="w"
    ).pack(anchor="w", pady=(6, 0))

    tk.Label(
        info_frame,
        text=f"Member since: {date_joined}",
        font=app_font(9),
        fg=MUTED,
        bg=CARD,
        anchor="w"
    ).pack(anchor="w", pady=(4, 0))

    badge_row = tk.Frame(info_frame, bg=CARD)
    badge_row.pack(anchor="w", pady=(10, 0))

    def draw_pill(parent, text, fill_color, text_color, width=None):
        font = app_font(8, "bold")
        width = width or (len(text) * 8 + 26)
        pill = tk.Canvas(
            parent,
            width=width,
            height=26,
            bg=CARD,
            highlightthickness=0,
            bd=0
        )
        pill.create_polygon(
            rounded_points(1, 1, width - 1, 25, 12),
            smooth=True,
            splinesteps=24,
            fill=fill_color,
            outline=""
        )
        pill.create_text(
            width / 2, 13,
            text=text,
            fill=text_color,
            font=font
        )
        return pill

    draw_pill(
        badge_row,
        status_text,
        status_color,
        "#FFFFFF",
        width=96
    ).pack(side="left")

    draw_pill(
        badge_row,
        "VERIFIED STUDENT",
        "#35E8FF",
        "#0B1020",
        width=170
    ).pack(side="left", padx=(8, 0))

    # =====================================
    # PROFILE STATISTICS
    # =====================================

    stats_row = tk.Frame(profile_content, bg=BG)
    stats_row.pack(fill="x", pady=(0, 16))

    stat_items = [
        ("FAVOURITES", favourite_count, "#FF4FC8", "★"),
        ("OPENED", summary.get("materials_opened", 0), "#2389FF", "▤"),
        ("READ", summary.get("materials_read", 0), "#35E8FF", "◉"),
        ("COMPLETED", completed_materials, "#22C55E", "✔")
    ]

    for index, (label_text, value, accent, symbol) in enumerate(stat_items):

        stats_row.grid_columnconfigure(
            index,
            weight=1,
            uniform="profile_stats"
        )

        stat_canvas = animated_stat_card(
            stats_row,
            label_text,
            value,
            accent,
            symbol=symbol,
            height=112,
            delay=index * 140
        )

        stat_canvas.grid(
            row=0,
            column=index,
            sticky="nsew",
            padx=(0 if index == 0 else 10, 0)
        )

    # =====================================
    # LEARNING PROGRESS
    # =====================================

    progress_card, progress_inner = rounded_panel(
        profile_content,
        bg=CARD,
        radius=22,
        pad=22
    )
    progress_card.pack(fill="x", pady=(0, 16))

    tk.Label(
        progress_inner,
        text="LEARNING PROGRESS",
        font=app_font(11, "bold"),
        fg="#35E8FF",
        bg=CARD
    ).pack(anchor="w")

    tk.Label(
        progress_inner,
        text=(
            f"{percentage}%   •   "
            f"{completed_materials} of {total_materials} "
            "materials completed"
        ),
        font=app_font(10, "bold"),
        fg=WHITE,
        bg=CARD
    ).pack(anchor="w", pady=(6, 10))

    progress_canvas = tk.Canvas(
        progress_inner,
        height=16,
        bg=CARD,
        highlightthickness=0,
        bd=0
    )
    progress_canvas.pack(fill="x")

    def draw_progress_bar(event=None):
        width = progress_canvas.winfo_width()
        if width <= 4:
            return

        height = 16
        progress_canvas.delete("all")

        progress_canvas.create_polygon(
            rounded_points(1, 1, width - 1, height - 1, 8),
            smooth=True,
            splinesteps=24,
            fill="#293B55" if current_theme != "light" else "#DCE5F2",
            outline=""
        )

        fill_width = int((width - 2) * min(100, max(0, percentage)) / 100)

        if fill_width > 6:
            progress_canvas.create_polygon(
                rounded_points(
                    1, 1,
                    1 + fill_width, height - 1,
                    min(8, fill_width / 2)
                ),
                smooth=True,
                splinesteps=24,
                fill="#35E8FF",
                outline=""
            )

    progress_canvas.bind("<Configure>", draw_progress_bar)

    # =====================================
    # CHANGE PASSWORD
    # =====================================

    password_card, password_inner = rounded_panel(
        profile_content,
        bg=CARD,
        radius=22,
        pad=22
    )
    password_card.pack(fill="x", pady=(0, 16))

    tk.Label(
        password_inner,
        text="CHANGE PASSWORD",
        font=app_font(12, "bold"),
        fg=WHITE,
        bg=CARD
    ).pack(anchor="w")

    tk.Label(
        password_inner,
        text="Keep your account secure with a strong password.",
        font=app_font(9),
        fg=MUTED,
        bg=CARD
    ).pack(anchor="w", pady=(4, 12))

    current_password_var = tk.StringVar()
    new_password_var = tk.StringVar()
    confirm_password_var = tk.StringVar()

    for label_text, variable in (
        ("Current password", current_password_var),
        ("New password", new_password_var),
        ("Confirm new password", confirm_password_var)
    ):
        tk.Label(
            password_inner,
            text=label_text,
            font=app_font(9, "bold"),
            fg=MUTED,
            bg=CARD
        ).pack(anchor="w", pady=(8, 4))

        tb.Entry(
            password_inner,
            textvariable=variable,
            show="*",
            font=app_font(10),
            bootstyle="secondary"
        ).pack(fill="x", ipady=5)

    def save_profile_password():

        current_password = current_password_var.get()
        new_password = new_password_var.get()
        confirm_password = confirm_password_var.get()

        if not current_password or not new_password or not confirm_password:
            messagebox.showwarning(
                "Profile",
                "Please fill in all password fields."
            )
            return

        if verify_student_login(student_id, current_password) is None:
            messagebox.showerror(
                "Profile",
                "Current password is incorrect."
            )
            return

        if len(new_password) < 8:
            messagebox.showwarning(
                "Profile",
                "New password must contain at least 8 characters."
            )
            return

        if new_password != confirm_password:
            messagebox.showerror(
                "Profile",
                "New passwords do not match."
            )
            return

        try:
            set_student_password(student_id, new_password)

            current_password_var.set("")
            new_password_var.set("")
            confirm_password_var.set("")

            messagebox.showinfo(
                "Profile",
                "Password changed successfully."
            )

        except Exception as error:
            messagebox.showerror("Profile", str(error))

    glowing_button(
        password_inner,
        text="UPDATE PASSWORD",
        command=save_profile_password,
        width=210,
        color="#7950E8"
    ).pack(anchor="w", pady=(16, 0))

    # =====================================
    # BACK TO DASHBOARD
    # =====================================

    glowing_button(
        profile_content,
        text="←  BACK TO DASHBOARD",
        command=show_dashboard,
        width=230,
        color="#3B6FD4"
    ).pack(anchor="w", pady=(0, 20))


# =====================================
# EXAMS, NOTES AND VIDEOS
# WITH SEARCH + SCROLLBAR
# =====================================

def show_resources(page_title, content_type, restore_scroll=False):
    global current_page, resources_canvas, resources_scroll_position
    current_page = page_title

    clear_content()
    create_header(page_title)

    
    search_var = tk.StringVar()

    results_count_label = None

    # =====================================
    # PREMIUM NEON SEARCH BAR
    # =====================================

    if content_type in ("exam", "note", "video", "favourite"):

        search_frame = tk.Frame(
            content_area,
            bg=BG
        )

        search_frame.pack(
            fill="x",
            padx=30,
            pady=(5, 15)
        )

        search_border = tk.Frame(
            search_frame,
            bg="#7950E8",
            padx=2,
            pady=2
        )

        search_border.pack(fill="x")

        search_inner = tk.Frame(
            search_border,
            bg=CARD
        )

        results_count_label = tk.Label(
            search_frame,
            text="0 materials found",
            font=("Segoe UI", 9),
            fg="#35E8FF",
            bg=BG
        )

        results_count_label.pack(
            anchor="w",
            padx=5,
            pady=(6, 0)
        )

        search_inner.pack(fill="x")

        search_icon_widget(
            search_inner,
            CARD,
            "#35E8FF",
            26
        ).pack(side="left", padx=(15, 8))

        search_box = tk.Entry(
            search_inner,
            textvariable=search_var,
            font=app_font(11),
            bg=CARD,
            fg=WHITE,
            insertbackground="#35E8FF",
            relief="flat",
            bd=0
        )

        search_box.pack(
            side="left",
            fill="x",
            expand=True,
            ipady=13,
            padx=(5, 10)
        )

        placeholder = "Search exams, subjects, years..."

        search_box.insert(0, placeholder)
        search_box.config(fg=MUTED)

        def search_focus_in(event):
            if search_box.get() == placeholder:
                search_box.delete(0, "end")
                search_box.config(fg=WHITE)

            search_border.config(bg="#35E8FF")

        
        def search_focus_out(event):
            if not search_box.get().strip():
                search_box.delete(0, "end")
                search_box.insert(0, placeholder)
                search_box.config(fg=MUTED)

            search_border.config(bg="#7950E8")

            # Hakikisha search inaendelea kuonyesha matokeo
            content_area.focus_set()


        search_box.bind("<FocusIn>", search_focus_in)
        search_box.bind("<FocusOut>", search_focus_out)

        def search_enter(event):
            search_border.config(bg="#35E8FF")

        def search_leave(event):
            try:
                if content_area.focus_get() != search_box:
                    search_border.config(bg="#7950E8")
            except tk.TclError:
                pass

        search_border.bind("<Enter>", search_enter)
        search_border.bind("<Leave>", search_leave)
        search_inner.bind("<Enter>", search_enter)
        search_inner.bind("<Leave>", search_leave)

    else:

        search_box = tb.Entry(
            content_area,
            textvariable=search_var,
            font=app_font(11)
        )

        search_box.pack(
            fill="x",
            padx=30,
            pady=(5, 15),
            ipady=7
        )

    
    # =====================================
    # SMART SORTING
    # =====================================

    sort_var = tk.StringVar(
        value="Newest First"
    )

    sort_frame = tk.Frame(
        content_area,
        bg=BG
    )

    sort_frame.pack(
        fill="x",
        padx=30,
        pady=(0, 8)
    )

    tk.Label(
        sort_frame,
        text="SORT BY:",
        font=("Segoe UI", 9, "bold"),
        fg=MUTED,
        bg=BG
    ).pack(side="left", padx=(0, 10))

    sort_box = tb.Combobox(
        sort_frame,
        textvariable=sort_var,
        values=[
            "Newest First",
            "Oldest First",
            "A-Z"
        ],
        state="readonly",
        width=18,
        font=app_font(9)
    )

    sort_box.pack(side="left")



    # RESULTS CONTAINER
    results_frame = tk.Frame(content_area, bg=BG)
    results_frame.pack(
        fill="both",
        expand=True,
        padx=30,
        pady=5
    )

 
    # =====================================
    # RESPONSIVE SCROLL SYSTEM
    # =====================================

    canvas = tk.Canvas(
        results_frame,
        bg=BG,
        highlightthickness=0,
        bd=0
    )
    resources_canvas = canvas

    vertical_scrollbar = tb.Scrollbar(
        results_frame,
        orient="vertical",
        command=canvas.yview,
        bootstyle="info-round"
    )

    horizontal_scrollbar = tb.Scrollbar(
        results_frame,
        orient="horizontal",
        command=canvas.xview,
        bootstyle="info-round"
    )

    canvas.configure(
        yscrollcommand=vertical_scrollbar.set,
        xscrollcommand=horizontal_scrollbar.set
    )

    vertical_scrollbar.pack(side="right", fill="y")
    horizontal_scrollbar.pack(side="bottom", fill="x")

    canvas.pack(side="left", fill="both", expand=True)

    cards_frame = tk.Frame(canvas, bg=BG)

    canvas_window = canvas.create_window(
        (0, 0),
        window=cards_frame,
        anchor="nw"
    )

    def update_scroll_region(event=None):
        canvas.configure(
            scrollregion=canvas.bbox("all")
        )

    def update_canvas_width(event):
        required_width = cards_frame.winfo_reqwidth()

        canvas.itemconfigure(
            canvas_window,
            width=max(event.width, required_width)
        )

        update_scroll_region()

    cards_frame.bind(
        "<Configure>",
        update_scroll_region
    )

    canvas.bind(
        "<Configure>",
        update_canvas_width
    )

    # =====================================
    # MOUSE WHEEL + ARROW KEY SCROLLING
    # =====================================

    bind_scrollable_canvas(results_frame, canvas)





    
    def display_results(*args):

        # Ondoa cards za zamani
        for widget in cards_frame.winfo_children():
            widget.destroy()

        # Pata materials
        if content_type == "favourite":

            if not current_student:
                messagebox.showwarning(
                    "Login Required",
                    "Please login as a student first."
                )
                return

            items = get_favourites(
                current_student["student_id"]
            )

        else:
            items = get_content(content_type)

        # Search
        search_text = search_var.get().strip().lower()

        if content_type in ("exam", "note", "video", "favourite"):
            if search_text == placeholder.lower():
                search_text = ""

        filtered_items = [
            item for item in items
            if (
                search_text in str(item.get("title", "")).lower()
                or search_text in str(item.get("category", "")).lower()
                or search_text in str(item.get("description", "")).lower()
                or search_text in str(item.get("file_path", "")).lower()
            )
        ]

                # SMART SORTING
        sort_option = sort_var.get()

        if sort_option == "A-Z":
            filtered_items.sort(
                key=lambda item: str(
                    item.get("title", "")
                ).lower()
            )

        elif sort_option == "Oldest First":
            filtered_items.sort(
                key=lambda item: (
                    item.get("favourite_date")
                    or item.get("date_added")
                    or ""
                )
            )

        else:  # Newest First
            filtered_items.sort(
                key=lambda item: (
                    item.get("favourite_date")
                    or item.get("date_added")
                    or ""
                ),
                reverse=True
            )

                # UPDATE SEARCH RESULTS COUNTER
        if results_count_label is not None:
            results_count_label.config(
                text=f"{len(filtered_items)} materials found"
            )

        # Display materials
        if not filtered_items:

            if content_type == "favourite" and not items:
                empty_title = "★  NO FAVOURITES YET"
                empty_hint = (
                    "Tap  ☆ FAVOURITE  on any exam, note or video "
                    "to save it here for quick access."
                )
            elif search_text:
                empty_title = "NO MATCHING MATERIALS"
                empty_hint = "Try a different search word or clear the search box."
            else:
                empty_title = "NO MATERIALS FOUND"
                empty_hint = "Nothing has been uploaded in this section yet."

            empty_frame = tk.Frame(
                cards_frame,
                bg=BG
            )
            empty_frame.pack(fill="x", pady=30)

            tk.Label(
                empty_frame,
                text=empty_title,
                font=app_font(14, "bold"),
                fg=WHITE,
                bg=BG
            ).pack(anchor="w")

            tk.Label(
                empty_frame,
                text=empty_hint,
                font=app_font(10),
                fg=MUTED,
                bg=BG
            ).pack(anchor="w", pady=(4, 0))

        else:

            for item in filtered_items:
                create_resource_card(cards_frame, item)

        # Update scroll area
        cards_frame.update_idletasks()
        update_scroll_region()

        if restore_scroll:
            canvas.yview_moveto(resources_scroll_position)
        else:
            canvas.yview_moveto(0)


    # LIVE SEARCH - FILTER WHILE TYPING
    search_var.trace_add(
        "write",
        display_results
    )

        # APPLY SORTING WHEN OPTION CHANGES
    sort_box.bind(
        "<<ComboboxSelected>>",
        display_results
    )

        # LOAD INITIAL MATERIALS
    display_results()


# =====================================
# BUILT-IN PDF VIEWER
# =====================================

active_pdf_document = None


def open_pdf_viewer(file_path, title="PDF Viewer", source_page=None):

    global current_page, active_pdf_document

    # Close previous PDF if still open
    if active_pdf_document is not None:
        try:
            active_pdf_document.close()
        except Exception:
            pass

        active_pdf_document = None

    # Check PDF file
    if not os.path.isfile(file_path):
        messagebox.showerror(
            "PDF Error",
            "The selected PDF file could not be found."
        )
        return

    try:
        pdf_doc = fitz.open(file_path)
        active_pdf_document = pdf_doc

    except Exception as e:
        messagebox.showerror(
            "PDF Error",
            f"Unable to open PDF:\n{e}"
        )
        return

    if len(pdf_doc) == 0:
        pdf_doc.close()
        active_pdf_document = None
        messagebox.showwarning(
            "PDF Viewer",
            "This PDF contains no pages."
        )
        return

    current_page = "PDF Viewer"

    clear_content()
    create_header("PDF VIEWER")

    # MAIN VIEWER FRAME
    viewer_frame = tk.Frame(
        content_area,
        bg=BG
    )
    viewer_frame.pack(
        fill="both",
        expand=True,
        padx=20,
        pady=10
    )

    # VIEWER TOOLBAR (title row + control row)
    toolbar = tk.Frame(
        viewer_frame,
        bg=CARD
    )
    toolbar.pack(
        fill="x",
        pady=(0, 12)
    )

    toolbar_top = tk.Frame(toolbar, bg=CARD)
    toolbar_top.pack(fill="x")

    def return_from_pdf():

        if source_page == "note":
            show_resources("Notes", "note")

        elif source_page == "exam":
            show_resources("Exams / Past Papers", "exam")

        else:
            show_resources("Notes", "note")

    # ROUNDED BACK BUTTON
    back_button = PillButton(
        toolbar_top,
        (
            "← BACK TO NOTES"
            if source_page == "note"
            else "← BACK TO EXAMS / PAST PAPERS"
            if source_page == "exam"
            else "← BACK"
        ),
        command=return_from_pdf,
        width=190,
        height=42,
        radius=14,
        bg="#7950E8",
        hover_bg="#9565FF",
        fg="#FFFFFF",
        hover_fg="#FFFFFF",
        font=app_font(8, "bold")
    )
    back_button.pack(
        side="left",
        padx=(12, 5),
        pady=7
    )

    # PDF TITLE
    tk.Label(
        toolbar_top,
        text=f"📄  {os.path.basename(file_path)}",
        font=app_font(10, "bold"),
        fg=WHITE,
        bg=CARD
    ).pack(
        side="left",
        padx=8,
        pady=12
    )

    copy_feedback_label = tk.Label(
        toolbar_top,
        text="",
        font=app_font(9, "bold"),
        fg="#35E8FF",
        bg=CARD
    )
    copy_feedback_label.pack(
        side="left",
        padx=6
    )

        # =================================
    # PREMIUM SHARE BUTTON
    # =================================

    share_canvas = tk.Canvas(
        toolbar_top,
        width=48,
        height=42,
        bg=CARD,
        highlightthickness=0,
        bd=0,
        cursor="hand2"
    )

    share_canvas.pack(
        side="right",
        padx=5,
        pady=7
    )

    def draw_share_button(bg_color):

        share_canvas.delete("all")

        # Rounded background
        share_canvas.create_polygon(
            10, 0,
            38, 0,
            48, 10,
            48, 32,
            38, 42,
            10, 42,
            0, 32,
            0, 10,
            fill=bg_color,
            outline="",
            smooth=True,
            splinesteps=36
        )

        # Share icon - connecting lines
        share_canvas.create_line(
            17, 21,
            29, 13,
            fill="#35E8FF",
            width=2
        )

        share_canvas.create_line(
            17, 21,
            29, 29,
            fill="#35E8FF",
            width=2
        )

        # Three share nodes
        for x, y in [(15, 21), (32, 11), (32, 31)]:

            share_canvas.create_oval(
                x-4, y-4,
                x+4, y+4,
                fill="#A78BFA",
                outline="#FFFFFF",
                width=1
            )

    draw_share_button("#302254")

    share_canvas.bind(
        "<Enter>",
        lambda event: draw_share_button("#7950E8")
    )

    share_canvas.bind(
        "<Leave>",
        lambda event: draw_share_button("#302254")
    )

    share_canvas.bind(
        "<Button-1>",
        lambda event: open_share_menu()
    )

    # =================================
# SHARE MENU
# =================================

    def open_share_menu():

        share_menu = tk.Toplevel(app)
        share_menu.title("Share PDF")
        share_menu.geometry("340x300")
        share_menu.configure(bg=CARD)
        share_menu.resizable(False, False)
        set_window_icon(share_menu)

        share_menu.transient(app)
        share_menu.grab_set()

        # PDF PREVIEW INFORMATION
        import os

        if not os.path.isfile(file_path):
            messagebox.showerror(
                "PDF Error",
                "The selected PDF file could not be found."
            )
            share_menu.destroy()
            return

        try:
            pdf_name = os.path.basename(file_path)
            pdf_size = os.path.getsize(file_path)

        except OSError as error:
            messagebox.showerror("PDF Error", str(error))
            share_menu.destroy()
            return

        if pdf_size < 1024 * 1024:
            pdf_size_text = f"{pdf_size / 1024:.1f} KB"
        else:
            pdf_size_text = f"{pdf_size / (1024 * 1024):.2f} MB"

        tk.Label(
            share_menu,
            text="SELECTED DOCUMENT",
            font=app_font(8, "bold"),
            fg="#35E8FF",
            bg=CARD
        ).pack(pady=(2, 5))

        tk.Label(
            share_menu,
            text=pdf_name,
            font=app_font(9, "bold"),
            fg=WHITE,
            bg="#252F46",
            wraplength=290,
            justify="center",
            padx=10,
            pady=10
        ).pack(
            fill="x",
            padx=20,
            pady=(0, 12)
        )

        tk.Label(
            share_menu,
            text=f"File Size: {pdf_size_text}",
            font=app_font(8),
            fg=MUTED,
            bg=CARD
        ).pack(pady=(0, 10))

        tk.Label(
            share_menu,
            text="SHARE PDF",
            font=app_font(15, "bold"),
            fg=WHITE,
            bg=CARD
        ).pack(pady=(18, 5))

        tk.Label(
            share_menu,
            text="Choose how you want to share this document",
            font=app_font(8),
            fg=MUTED,
            bg=CARD
        ).pack(pady=(0, 15))

       

        def create_share_option(text, color, command):

            btn = tk.Button(
                share_menu,
                text=text,
                font=app_font(10, "bold"),
                bg=color,
                fg=WHITE,
                activebackground=color,
                activeforeground=WHITE,
                relief="flat",
                bd=0,
                cursor="hand2",
                command=command
            )

            btn.pack(
                fill="x",
                padx=25,
                pady=5,
                ipady=7
            )

        create_share_option(
            "🟢  WhatsApp",
            "#168C52",
            lambda: share_whatsapp()
        )

        create_share_option(
            "✉️  Email",
            "#2878C8",
            lambda: share_email()
        )

        create_share_option(
            "📋  Copy PDF File",
            "#6043A8",
            lambda: copy_pdf_path()
        )

        # =================================
    # SHARE PDF FUNCTIONS
    # =================================

    
    
    
    def share_whatsapp():

        import os
        import webbrowser

        whatsapp_menu = tk.Toplevel(app)
        whatsapp_menu.title("Choose WhatsApp")
        whatsapp_menu.geometry("320x240")
        whatsapp_menu.configure(bg=CARD)
        whatsapp_menu.resizable(False, False)
        set_window_icon(whatsapp_menu)
        whatsapp_menu.transient(app)
        whatsapp_menu.grab_set()

        tk.Label(
            whatsapp_menu,
            text="CHOOSE WHATSAPP",
            font=app_font(14, "bold"),
            fg=WHITE,
            bg=CARD
        ).pack(pady=(20, 8))

        tk.Label(
            whatsapp_menu,
            text="Select your preferred platform",
            font=app_font(9),
            fg=MUTED,
            bg=CARD
        ).pack(pady=(0, 15))

        def open_desktop():

            whatsapp_menu.destroy()

            try:
                copy_pdf_path(show_message=False)
                os.startfile("whatsapp:")

                messagebox.showinfo(
                    "WhatsApp Desktop",
                    "WhatsApp Desktop has been opened.\n\n"
                    "Choose a chat and press Ctrl + V "
                    "to attach the PDF."
                )

            except Exception as error:
                messagebox.showerror(
                    "WhatsApp Desktop Error",
                    str(error)
                )

        def open_web():

            whatsapp_menu.destroy()

            try:
                copy_pdf_path(show_message=False)

                webbrowser.open(
                    "https://web.whatsapp.com/"
                )

                messagebox.showinfo(
                    "WhatsApp Web",
                    "WhatsApp Web has been opened.\n\n"
                    "Choose a chat and try Ctrl + V "
                    "to attach the PDF."
                )

            except Exception as error:
                messagebox.showerror(
                    "WhatsApp Web Error",
                    str(error)
                )

        # WHATSAPP DESKTOP BUTTON
        tk.Button(
            whatsapp_menu,
            text="WhatsApp Desktop",
            font=app_font(10, "bold"),
            bg="#168C52",
            fg=WHITE,
            activebackground="#20A765",
            activeforeground=WHITE,
            relief="flat",
            bd=0,
            cursor="hand2",
            command=open_desktop
        ).pack(
            fill="x",
            padx=25,
            pady=6,
            ipady=8
        )

        # WHATSAPP WEB BUTTON
        tk.Button(
            whatsapp_menu,
            text="WhatsApp Web",
            font=app_font(10, "bold"),
            bg="#2878C8",
            fg=WHITE,
            activebackground="#398DE0",
            activeforeground=WHITE,
            relief="flat",
            bd=0,
            cursor="hand2",
            command=open_web
        ).pack(
            fill="x",
            padx=25,
            pady=6,
            ipady=8
        )


        def open_desktop():

            whatsapp_menu.destroy()

            try:
                copy_pdf_path(show_message=False)
                os.startfile("whatsapp:")

                messagebox.showinfo(
                    "WhatsApp Desktop",
                    "WhatsApp Desktop has been opened.\n\n"
                    "Choose a chat and press Ctrl + V "
                    "to attach the PDF."
                )

            except Exception as error:
                messagebox.showerror(
                    "WhatsApp Desktop Error",
                    str(error)
                )

        def open_web():

            whatsapp_menu.destroy()

            try:
                copy_pdf_path(show_message=False)

                webbrowser.open(
                    "https://web.whatsapp.com/"
                )

                messagebox.showinfo(
                    "WhatsApp Web",
                    "WhatsApp Web has been opened.\n\n"
                    "Choose a chat and try pressing Ctrl + V "
                    "to attach the PDF."
                )

            except Exception as error:
                messagebox.showerror(
                    "WhatsApp Web Error",
                    str(error)
                )



    
    
    def share_email():

        import os
        import tempfile
        import shutil
        import webbrowser
        from urllib.parse import quote

        email_menu = tk.Toplevel(app)
        email_menu.title("Choose Email")
        email_menu.geometry("320x250")
        email_menu.configure(bg=CARD)
        email_menu.resizable(False, False)
        set_window_icon(email_menu)
        email_menu.transient(app)
        email_menu.grab_set()

        tk.Label(
            email_menu,
            text="CHOOSE EMAIL",
            font=app_font(14, "bold"),
            fg=WHITE,
            bg=CARD
        ).pack(pady=(20, 8))

        tk.Label(
            email_menu,
            text="Select your preferred email platform",
            font=app_font(9),
            fg=MUTED,
            bg=CARD
        ).pack(pady=(0, 15))

        def prepare_pdf():
            pdf_path = os.path.abspath(file_path)

            if not os.path.isfile(pdf_path):
                messagebox.showerror(
                    "Email Error",
                    "PDF file could not be found."
                )
                return None

            try:
                temp_dir = tempfile.mkdtemp(
                    prefix="NECTA_EMAIL_"
                )

                shared_pdf = os.path.join(
                    temp_dir,
                    os.path.basename(pdf_path)
                )

                shutil.copy2(pdf_path, shared_pdf)
                return shared_pdf

            except Exception as error:
                messagebox.showerror("Email Error", str(error))
                return None

        def open_gmail():
            shared_pdf = prepare_pdf()

            if not shared_pdf:
                return

            subject = os.path.splitext(
                os.path.basename(shared_pdf)
            )[0]

            gmail_url = (
                "https://mail.google.com/mail/"
                "?view=cm&fs=1&su=" + quote(subject)
            )

            email_menu.destroy()
            webbrowser.open(gmail_url)

            messagebox.showinfo(
                "Gmail",
                "Gmail has been opened.\n\n"
                "Attach your PDF using the Attach files icon.\n\n"
                + shared_pdf
            )

        def open_outlook():
            shared_pdf = prepare_pdf()

            if not shared_pdf:
                return

            subject = os.path.splitext(
                os.path.basename(shared_pdf)
            )[0]

            outlook_url = (
                "https://outlook.office.com/mail/deeplink/compose"
                "?subject=" + quote(subject)
            )

            email_menu.destroy()
            webbrowser.open(outlook_url)

            messagebox.showinfo(
                "Outlook",
                "Outlook has been opened.\n\n"
                "Attach your PDF using the Attach files icon.\n\n"
                + shared_pdf
            )

        tk.Button(
            email_menu,
            text="Gmail",
            font=app_font(10, "bold"),
            bg="#D84A3A",
            fg=WHITE,
            activebackground="#B9382C",
            activeforeground=WHITE,
            relief="flat",
            bd=0,
            cursor="hand2",
            command=open_gmail
        ).pack(fill="x", padx=25, pady=5, ipady=7)

        tk.Button(
            email_menu,
            text="Outlook",
            font=app_font(10, "bold"),
            bg="#2878C8",
            fg=WHITE,
            activebackground="#1D5F9F",
            activeforeground=WHITE,
            relief="flat",
            bd=0,
            cursor="hand2",
            command=open_outlook
        ).pack(fill="x", padx=25, pady=5, ipady=7)




    
    
    
    
    def copy_pdf_path(show_message=True):

        import os
        import subprocess

        pdf_path = os.path.abspath(file_path)

        if not os.path.isfile(pdf_path):
            messagebox.showerror(
                "Copy Error",
                "PDF file could not be found."
            )
            return

        try:
            powershell_script = (
                "Add-Type -AssemblyName System.Windows.Forms; "
                "$files = New-Object "
                "System.Collections.Specialized.StringCollection; "
                "[void]$files.Add($env:NECTA_PDF_PATH); "
                "[System.Windows.Forms.Clipboard]::SetFileDropList($files)"
            )

            process_env = os.environ.copy()
            process_env["NECTA_PDF_PATH"] = pdf_path

            result = subprocess.run(
                [
                    "powershell.exe",
                    "-NoProfile",
                    "-STA",
                    "-Command",
                    powershell_script
                ],
                capture_output=True,
                text=True,
                timeout=15,
                env=process_env
            )

            if result.returncode != 0:
                raise RuntimeError(
                    result.stderr or "Clipboard operation failed."
                )

            if show_message:
                messagebox.showinfo(
                    "PDF Ready",
                    "The PDF file has been copied to Windows Clipboard.\n\n"
                    "Open File Explorer and press Ctrl + V."
                )

        except Exception as error:

            messagebox.showerror(
                "Copy Error",
                str(error)
            )





    # SECOND TOOLBAR ROW: PAGE NAVIGATION + ZOOM CONTROLS
    toolbar_rule = tk.Frame(
        toolbar,
        bg="#2A3854" if current_theme != "light" else "#E2E8F0",
        height=1
    )
    toolbar_rule.pack(fill="x")

    toolbar_bottom = tk.Frame(toolbar, bg=CARD)
    toolbar_bottom.pack(fill="x")

    tool_button_bg = "#2A3854" if current_theme != "light" else "#E2E8F0"
    tool_button_hover = "#7950E8"

    controls = tk.Frame(toolbar_bottom, bg=CARD)
    controls.pack(side="left", padx=(12, 0), pady=8)

    def validate_page_input(new_value):
        return new_value.isdigit() or new_value in ("", "Page")

    prev_page_button = PillButton(
        controls,
        "‹  PREV",
        command=lambda: previous_page(),
        width=84,
        height=34,
        radius=11,
        bg=tool_button_bg,
        hover_bg=tool_button_hover,
        fg=WHITE,
        hover_fg="#FFFFFF",
        font=app_font(9, "bold")
    )
    prev_page_button.pack(side="left", padx=(0, 8))

    # PAGE JUMP INPUT
    page_search_entry = tk.Entry(
        controls,
        width=5,
        font=app_font(10, "bold"),
        justify="center",
        validate="key",
        validatecommand=(
            controls.register(validate_page_input),
            "%P"
        ),
        bg="#111A2E" if current_theme != "light" else "#F1F5F9",
        fg="#35E8FF",
        insertbackground="#35E8FF",
        relief="flat",
        bd=0,
        highlightthickness=1,
        highlightbackground="#35466F" if current_theme != "light" else "#CBD5E1",
        highlightcolor="#7950E8",
        selectbackground="#7950E8",
        selectforeground="#FFFFFF"
    )
    page_search_entry.pack(
        side="left",
        padx=(0, 2),
        ipady=5
    )


    # PDF PAGE COUNTER
    page_label = tk.Label(
        controls,
        text=f"1 / {len(pdf_doc)}",
        font=app_font(10, "bold"),
        fg="#35E8FF",
        bg=CARD
    )

    page_label.pack(
        side="left",
        padx=8
    )

    next_page_button = PillButton(
        controls,
        "NEXT  ›",
        command=lambda: next_page(),
        width=84,
        height=34,
        radius=11,
        bg=tool_button_bg,
        hover_bg=tool_button_hover,
        fg=WHITE,
        hover_fg="#FFFFFF",
        font=app_font(9, "bold")
    )
    next_page_button.pack(side="left", padx=(6, 0))

    # ZOOM CONTROLS:  −  100%  +   FIT WIDTH   RESET
    zoom_bar = tk.Frame(toolbar_bottom, bg=CARD)
    zoom_bar.pack(side="right", padx=(0, 12), pady=8)

    zoom_out_button = PillButton(
        zoom_bar,
        "−",
        command=lambda: zoom_out(),
        width=38,
        height=34,
        radius=11,
        bg=tool_button_bg,
        hover_bg=tool_button_hover,
        fg=WHITE,
        hover_fg="#FFFFFF",
        font=app_font(14, "bold")
    )
    zoom_out_button.pack(side="left")

    zoom_label = tk.Label(
        zoom_bar,
        text="100%",
        font=app_font(10, "bold"),
        fg="#35E8FF",
        bg=CARD,
        width=5
    )
    zoom_label.pack(side="left", padx=4)

    zoom_in_button = PillButton(
        zoom_bar,
        "+",
        command=lambda: zoom_in(),
        width=38,
        height=34,
        radius=11,
        bg=tool_button_bg,
        hover_bg=tool_button_hover,
        fg=WHITE,
        hover_fg="#FFFFFF",
        font=app_font(14, "bold")
    )
    zoom_in_button.pack(side="left")

    fit_width_button = PillButton(
        zoom_bar,
        "FIT WIDTH",
        command=lambda: fit_width_zoom(),
        width=96,
        height=34,
        radius=11,
        bg=tool_button_bg,
        hover_bg=tool_button_hover,
        fg=WHITE,
        hover_fg="#FFFFFF",
        font=app_font(9, "bold")
    )
    fit_width_button.pack(side="left", padx=(10, 0))

    reset_zoom_button = PillButton(
        zoom_bar,
        "RESET",
        command=lambda: reset_zoom(),
        width=72,
        height=34,
        radius=11,
        bg=tool_button_bg,
        hover_bg=tool_button_hover,
        fg=WHITE,
        hover_fg="#FFFFFF",
        font=app_font(9, "bold")
    )
    reset_zoom_button.pack(side="left", padx=(6, 0))


    page_search_entry.insert(0, "Page")
    page_search_entry.config(fg=MUTED)

    def clear_page_placeholder(event):
        if page_search_entry.get() == "Page":
            page_search_entry.delete(0, tk.END)
        page_search_entry.config(fg="#35E8FF")

    def restore_page_placeholder(event):
        if not page_search_entry.get().strip():
            page_search_entry.insert(0, "Page")
            page_search_entry.config(fg=MUTED)

    page_search_entry.bind(
        "<FocusIn>",
        clear_page_placeholder
    )

    page_search_entry.bind(
        "<FocusOut>",
        restore_page_placeholder
    )

    page_search_entry.bind(
        "<Return>",
        lambda event: jump_to_page(event)
    )

    # PDF CANVAS
    pdf_frame = tk.Frame(
        viewer_frame,
        bg=BG
    )
    pdf_frame.pack(
        fill="both",
        expand=True
    )

    pdf_canvas = tk.Canvas(
        pdf_frame,
        bg="#252525",
        highlightthickness=0
    )

    pdf_scroll_y = tb.Scrollbar(
        pdf_frame,
        orient="vertical",
        command=pdf_canvas.yview,
        bootstyle="info-round"
    )

    pdf_scroll_x = tb.Scrollbar(
        pdf_frame,
        orient="horizontal",
        command=pdf_canvas.xview,
        bootstyle="info-round"
    )

    def on_pdf_scroll(*args):

        pdf_scroll_y.set(*args)

        render_visible_pages()
        update_page_counter()


    pdf_canvas.configure(
        yscrollcommand=on_pdf_scroll,
        xscrollcommand=pdf_scroll_x.set
    )

    pdf_scroll_y.pack(side="right", fill="y")
    pdf_scroll_x.pack(side="bottom", fill="x")
    pdf_canvas.pack(
        side="left",
        fill="both",
        expand=True
    )

    viewer_state = {
        "page": 0,
        "zoom": 1.0,
        "images": [],
        "page_positions": [],
        "page_sizes": [],
        "rendered_pages": {},
        "page_words": {},
        "selection_rects": [],
        "selected_text": ""
    }



    # PDF TEXT SELECTION SYSTEM

    selection_start = [None]
    selection_dragging = [False]
    copy_feedback_job = [None]

    def show_copy_feedback(message):

        try:
            if not copy_feedback_label.winfo_exists():
                return

            copy_feedback_label.config(
                text=message,
                fg="#35E8FF"
            )

            if copy_feedback_job[0] is not None:
                try:
                    app.after_cancel(copy_feedback_job[0])
                except Exception:
                    pass

            def clear_feedback():
                try:
                    if copy_feedback_label.winfo_exists():
                        copy_feedback_label.config(text="")
                except tk.TclError:
                    pass

            copy_feedback_job[0] = app.after(2200, clear_feedback)

        except tk.TclError:
            pass

    def clear_pdf_selection():

        for item_id in viewer_state["selection_rects"]:
            pdf_canvas.delete(item_id)

        viewer_state["selection_rects"].clear()
        viewer_state["selected_text"] = ""

    def start_pdf_selection(event):

        pdf_canvas.focus_set()

        clear_pdf_selection()

        selection_start[0] = (
            pdf_canvas.canvasx(event.x),
            pdf_canvas.canvasy(event.y)
        )

        selection_dragging[0] = True

    def select_pdf_text(event):

        if not selection_dragging[0]:
            return

        clear_pdf_selection()

        x1, y1 = selection_start[0]

        x2 = pdf_canvas.canvasx(event.x)
        y2 = pdf_canvas.canvasy(event.y)

        left = min(x1, x2)
        right = max(x1, x2)
        top = min(y1, y2)
        bottom = max(y1, y2)

        selected_words = []

        zoom = viewer_state["zoom"]

        for page_index, words in viewer_state["page_words"].items():

            page_position = viewer_state["page_positions"][page_index]

            for word in words:

                x0, y0, x_end, y_end, text = word[:5]

                word_left = 20 + x0 * zoom
                word_right = 20 + x_end * zoom

                word_top = page_position + y0 * zoom
                word_bottom = page_position + y_end * zoom

                center_x = (word_left + word_right) / 2
                center_y = (word_top + word_bottom) / 2

                if (
                    left <= center_x <= right
                    and top <= center_y <= bottom
                ):

                    selected_words.append((
                        page_index,
                        word[5],
                        word[6],
                        word[7],
                        text,
                        word_left,
                        word_top,
                        word_right,
                        word_bottom
                    ))

        selected_words.sort(
            key=lambda item: (
                item[0],
                item[1],
                item[2],
                item[3]
            )
        )

        for word in selected_words:

            rect_id = pdf_canvas.create_rectangle(
                word[5],
                word[6],
                word[7],
                word[8],
                fill="#3979D6",
                stipple="gray50",
                outline="",
                tags="pdf_selection"
            )

            viewer_state["selection_rects"].append(rect_id)

        viewer_state["selected_text"] = " ".join(
            word[4] for word in selected_words
        )

    def finish_pdf_selection(event):

        selection_dragging[0] = False

        if viewer_state["selected_text"].strip():
            show_copy_feedback("Ctrl+C to copy selected text")

    def copy_selected_pdf_text(event=None):

        if event is not None:
            try:
                widget_class = event.widget.winfo_class()
            except Exception:
                widget_class = ""

            if widget_class in ("Entry", "TEntry", "Text", "TText"):
                return None

        selected_text = viewer_state["selected_text"].strip()

        if not selected_text:

            if (
                event is not None
                and getattr(event, "widget", None) is pdf_canvas
            ):
                show_copy_feedback("Drag to select text first")

            return None

        try:
            app.clipboard_clear()
            app.clipboard_append(selected_text)
            app.update_idletasks()

        except tk.TclError:
            return None

        show_copy_feedback("✓ Text copied to clipboard")

        return "break"

    def copy_current_page_text():

        try:
            page_number = viewer_state["page"]
            page = pdf_doc.load_page(page_number)
            page_text = page.get_text("text").strip()

            if not page_text:
                show_copy_feedback("No text on this page")
                return

            app.clipboard_clear()
            app.clipboard_append(page_text)
            app.update_idletasks()

            show_copy_feedback(
                f"✓ Page {page_number + 1} text copied"
            )

        except Exception as error:
            messagebox.showerror("PDF Error", str(error))

    def select_all_pdf_text(event=None):

        if event is not None:
            try:
                widget_class = event.widget.winfo_class()
            except Exception:
                widget_class = ""

            if widget_class in ("Entry", "TEntry", "Text", "TText"):
                return None

        try:
            page_number = viewer_state["page"]
            page = pdf_doc.load_page(page_number)
            page_text = page.get_text("text").strip()
        except Exception:
            page_text = ""

        clear_pdf_selection()

        if not page_text:
            show_copy_feedback("No text on this page")
            return "break"

        try:
            zoom = viewer_state["zoom"]
            positions = viewer_state["page_positions"]
            page_position = (
                positions[page_number]
                if 0 <= page_number < len(positions)
                else None
            )
            words = viewer_state["page_words"].get(page_number, [])

            if page_position is not None:
                for word in words:
                    x0, y0, x_end, y_end = word[:4]

                    rect_id = pdf_canvas.create_rectangle(
                        20 + x0 * zoom,
                        page_position + y0 * zoom,
                        20 + x_end * zoom,
                        page_position + y_end * zoom,
                        fill="#3979D6",
                        stipple="gray50",
                        outline="",
                        tags="pdf_selection"
                    )

                    viewer_state["selection_rects"].append(rect_id)

                pdf_canvas.tag_raise("pdf_selection")
        except Exception:
            pass

        viewer_state["selected_text"] = page_text

        show_copy_feedback(
            f"✓ Page {page_number + 1} selected — Ctrl+C to copy"
        )

        return "break"

    def show_pdf_context_menu(event):

        menu = tk.Menu(
            app,
            tearoff=0,
            bg=CARD,
            fg=WHITE,
            activebackground="#7950E8",
            activeforeground="white",
            bd=0
        )

        if viewer_state["selected_text"].strip():
            menu.add_command(
                label="Copy selected text",
                command=copy_selected_pdf_text
            )
        else:
            menu.add_command(
                label="Drag to select text",
                state="disabled"
            )

        menu.add_command(
            label="Select all text on this page  (Ctrl+A)",
            command=select_all_pdf_text
        )

        menu.add_command(
            label="Copy current page text",
            command=copy_current_page_text
        )

        menu.add_separator()

        menu.add_command(
            label="Clear selection",
            command=clear_pdf_selection
        )

        try:
            menu.tk_popup(event.x_root, event.y_root)
        finally:
            try:
                menu.grab_release()
            except tk.TclError:
                pass

    pdf_canvas.bind(
        "<ButtonPress-1>",
        start_pdf_selection
    )

    pdf_canvas.bind(
        "<B1-Motion>",
        select_pdf_text
    )

    pdf_canvas.bind(
        "<ButtonRelease-1>",
        finish_pdf_selection
    )

    pdf_canvas.bind(
        "<Button-3>",
        show_pdf_context_menu
    )

    pdf_canvas.bind(
        "<Control-c>",
        copy_selected_pdf_text
    )

    pdf_canvas.bind(
        "<Control-C>",
        copy_selected_pdf_text
    )

    app.bind(
        "<Control-c>",
        copy_selected_pdf_text
    )

    app.bind(
        "<Control-C>",
        copy_selected_pdf_text
    )

    pdf_canvas.bind(
        "<Control-a>",
        select_all_pdf_text
    )

    pdf_canvas.bind(
        "<Control-A>",
        select_all_pdf_text
    )

    app.bind(
        "<Control-a>",
        select_all_pdf_text
    )

    app.bind(
        "<Control-A>",
        select_all_pdf_text
    )




    def update_page_counter(event=None):

        try:
            visible_top = pdf_canvas.canvasy(0)

            current_visible_page = 0

            for index, position in enumerate(
                viewer_state["page_positions"]
            ):
                if position <= visible_top + 30:
                    current_visible_page = index
                else:
                    break

            viewer_state["page"] = current_visible_page

            page_label.config(
                text=f"{current_visible_page + 1} / {len(pdf_doc)}"
            )

            try:
                prev_page_button.set_enabled(current_visible_page > 0)
                next_page_button.set_enabled(
                    current_visible_page < len(pdf_doc) - 1
                )
            except Exception:
                pass

        except (tk.TclError, IndexError):
            pass


    
    def jump_to_page(event=None):

        entered_page = page_search_entry.get().strip()

        if not entered_page or entered_page in ("Page No.", "Page"):
            return

        try:
            page_number = int(entered_page)

            total_pages = len(pdf_doc)

            if page_number < 1 or page_number > total_pages:
                messagebox.showwarning(
                    "Page Not Found",
                    f"Page {page_number} does not exist.\n"
                    f"This PDF has {total_pages} pages."
                )
                page_search_entry.delete(0, tk.END)
                return

            page_index = page_number - 1

            target_position = viewer_state["page_positions"][page_index]

            total_height = viewer_state["total_height"]

            if total_height > 0:
                canvas_height = pdf_canvas.winfo_height()

                max_scroll = max(1, total_height - canvas_height)

                scroll_fraction = max(
                    0,
                    min(1, target_position / max_scroll)
                )

                pdf_canvas.yview_moveto(scroll_fraction)

            pdf_canvas.update_idletasks()

            render_visible_pages()
            update_page_counter()

            page_search_entry.delete(0, tk.END)

        except ValueError:
            messagebox.showwarning(
                "Invalid Page",
                "Please enter a valid page number."
            )
            page_search_entry.delete(0, tk.END)




    
    def render_visible_pages():

        if not pdf_canvas.winfo_exists():
            return

        try:
            top = pdf_canvas.canvasy(0)
            canvas_height = max(800, pdf_canvas.winfo_height())
            bottom = top + canvas_height

            buffer = canvas_height

            # Remove pages that are far outside the visible area
            for index in list(viewer_state["rendered_pages"].keys()):

                position = viewer_state["page_positions"][index]
                page_height = viewer_state["page_sizes"][index][1]

                if (
                    position + page_height < top - buffer
                    or position > bottom + buffer
                ):
                    photo, image_id = viewer_state["rendered_pages"].pop(index)

                    pdf_canvas.delete(image_id)

                    viewer_state["page_words"].pop(index, None)

                    del photo

            # Render visible pages and nearby pages only
            for index, position in enumerate(
                viewer_state["page_positions"]
            ):

                page_height = viewer_state["page_sizes"][index][1]

                if (
                    position + page_height < top - buffer
                    or position > bottom + buffer
                ):
                    continue

                if index in viewer_state["rendered_pages"]:
                    continue

                page = pdf_doc.load_page(index)

                # EXTRACT SELECTABLE PDF TEXT
                words = page.get_text("words")

                viewer_state["page_words"][index] = words

                matrix = fitz.Matrix(
                    viewer_state["zoom"],
                    viewer_state["zoom"]
                )

                pix = page.get_pixmap(
                    matrix=matrix,
                    alpha=False
                )

                image = Image.frombytes(
                    "RGB",
                    [pix.width, pix.height],
                    pix.samples
                )

                photo = ImageTk.PhotoImage(image)

                image_id = pdf_canvas.create_image(
                    20,
                    position,
                    image=photo,
                    anchor="nw"
                )

                viewer_state["rendered_pages"][index] = (
                    photo,
                    image_id
                )

            if viewer_state["selection_rects"]:
                pdf_canvas.tag_raise("pdf_selection")

        except Exception as e:
            print("PDF Page Rendering Error:", e)

    
    
    
    def render_page():

        if not pdf_canvas.winfo_exists():
            return

        try:
            clear_pdf_selection()
            # Remember current reading position before zoom
            old_top = pdf_canvas.canvasy(0)

            old_page = viewer_state["page"]

            
            old_page_offset = 0
            old_page_ratio = 0

            if viewer_state["page_positions"]:

                old_page = max(
                    0,
                    min(
                        old_page,
                        len(viewer_state["page_positions"]) - 1
                    )
                )

                old_page_offset = (
                    old_top -
                    viewer_state["page_positions"][old_page]
                )

                old_page_height = viewer_state["page_sizes"][old_page][1]

                if old_page_height > 0:
                    old_page_ratio = (
                        old_page_offset / old_page_height
                    )


            pdf_canvas.delete("all")

            viewer_state["images"].clear()
            viewer_state["page_positions"].clear()

            viewer_state["page_sizes"] = []
            viewer_state["rendered_pages"] = {}
            viewer_state["page_words"].clear()

            page_gap = 20
            y_position = 20
            max_width = 0

            # Calculate page positions without rendering images
            for page_number in range(len(pdf_doc)):

                page = pdf_doc.load_page(page_number)
                rect = page.rect

                page_width = int(rect.width * viewer_state["zoom"])
                page_height = int(rect.height * viewer_state["zoom"])

                viewer_state["page_positions"].append(y_position)

                viewer_state["page_sizes"].append(
                    (page_width, page_height)
                )

                max_width = max(max_width, page_width)

                y_position += page_height + page_gap
                viewer_state["total_height"] = y_position

            pdf_canvas.configure(
                scrollregion=(
                    0,
                    0,
                    max_width + 40,
                    y_position
                )
            )

            
            # Restore previous reading position after zoom
            pdf_canvas.update_idletasks()

            if viewer_state["page_positions"]:
                new_page_height = viewer_state["page_sizes"][old_page][1]

                target_position = (
                    viewer_state["page_positions"][old_page]
                    + (old_page_ratio * new_page_height)
                )

                total_height = y_position

                if total_height > 0:
                    pdf_canvas.yview_moveto(
                        max(0, min(1, target_position / total_height))
                    )

            render_visible_pages()
            update_page_counter()
            update_zoom_label()


        except Exception as e:
            messagebox.showerror(
                "PDF Rendering Error",
                str(e)
            )


        


    
    # MOUSE WHEEL + ARROW KEY SCROLLING
    bind_scrollable_canvas(pdf_frame, pdf_canvas)




    
    def previous_page():

        if viewer_state["page"] > 0:
            viewer_state["page"] -= 1

            position = viewer_state["page_positions"][
                viewer_state["page"]
            ]

            total_height = viewer_state["total_height"]

            if total_height > 0:
                pdf_canvas.yview_moveto(
                    position / total_height
                )

            render_visible_pages()
            update_page_counter()


    def next_page():

        if viewer_state["page"] < len(pdf_doc) - 1:
            viewer_state["page"] += 1

            position = viewer_state["page_positions"][
                viewer_state["page"]
            ]

            total_height = viewer_state["total_height"]

            if total_height > 0:
                pdf_canvas.yview_moveto(
                    position / total_height
                )

            render_visible_pages()
            update_page_counter()


    # ZOOM CONTROLS

    ZOOM_MIN = 0.4
    ZOOM_MAX = 3.0
    ZOOM_STEP = 0.2

    def update_zoom_label():
        try:
            if zoom_label.winfo_exists():
                zoom_label.config(
                    text=f"{int(round(viewer_state['zoom'] * 100))}%"
                )
                zoom_out_button.set_enabled(viewer_state["zoom"] > ZOOM_MIN + 0.001)
                zoom_in_button.set_enabled(viewer_state["zoom"] < ZOOM_MAX - 0.001)
        except Exception:
            pass

    def apply_zoom(new_zoom):
        clear_pdf_selection()
        new_zoom = max(ZOOM_MIN, min(ZOOM_MAX, new_zoom))
        new_zoom = round(new_zoom, 2)
        if abs(new_zoom - viewer_state["zoom"]) < 0.001:
            return
        viewer_state["zoom"] = new_zoom
        render_page()
        update_zoom_label()

    def zoom_in():
        apply_zoom(viewer_state["zoom"] + ZOOM_STEP)

    def zoom_out():
        apply_zoom(viewer_state["zoom"] - ZOOM_STEP)

    def reset_zoom():
        apply_zoom(1.0)

    def fit_width_zoom():
        try:
            page_index = max(
                0,
                min(viewer_state["page"], len(pdf_doc) - 1)
            )
            page = pdf_doc.load_page(page_index)
            available = max(200, pdf_canvas.winfo_width() - 44)
            apply_zoom(available / page.rect.width)
        except Exception:
            pass


    
    # CLOSE DOCUMENT WHEN VIEWER IS DESTROYED

    def close_pdf_document(event):

        global active_pdf_document

        if event.widget == viewer_frame:

            try:
                selection_dragging[0] = False
                clear_pdf_selection()

                viewer_state["page_words"].clear()
                viewer_state["rendered_pages"].clear()

                pdf_doc.close()

            except Exception:
                pass

            if active_pdf_document is pdf_doc:
                active_pdf_document = None

    viewer_frame.bind(
        "<Destroy>",
        close_pdf_document
    )

    # SHOW FIRST PAGE
    render_page()


# =====================================
# ADMIN LOGIN / FIRST ADMIN CREATION
# =====================================


def show_admin():
    global current_page
    current_page = "Admin"

    clear_content()

    first_admin = not admin_exists()

    # LOGIN PAGE BACKGROUND
    page = tk.Canvas(
        content_area,
        bg=BG,
        highlightthickness=0,
        bd=0
    )
    page.pack(fill="both", expand=True)

    # Animated background particles
    particles = []
    particle_colors = ["#7950E8", "#35E8FF", "#A78BFA", "#536DFE"]

    for i in range(65):
        x = random.randint(0, 1100)
        y = random.randint(0, 700)
        radius = random.randint(2, 5)
        speed = random.choice([-1, 1]) * random.uniform(0.3, 1.0)

        particle = page.create_oval(
            x, y, x + radius, y + radius,
            fill=random.choice(particle_colors),
            outline=""
        )

        particles.append([particle, speed, radius])

            # =====================================
    # NEON LIGHT WAVES
    # =====================================
    neon_waves = []

    for i in range(3):
        wave = page.create_line(
            0, 0, 0, 0,
            fill=random.choice(["#7950E8", "#35E8FF", "#A78BFA"]),
            width=random.choice([2, 3]),
            smooth=True,
            splinesteps=20
        )
        neon_waves.append(wave)

    # =====================================
    # GLOWING CIRCLES
    # =====================================
    glowing_circles = []

    for i in range(9):
        radius = random.randint(15, 55)
        x = random.randint(0, 1100)
        y = random.randint(0, 700)

        circle = page.create_oval(
            x, y,
            x + radius * 2,
            y + radius * 2,
            outline=random.choice(["#7950E8", "#35E8FF", "#A78BFA"]),
            width=2
        )

        glowing_circles.append([
            circle, x, y, radius, random.uniform(0.02, 0.06)
        ])

    # =====================================
    # MOVING STARS
    # =====================================
    stars = []

    for i in range(45):
        x = random.randint(0, 1100)
        y = random.randint(0, 700)
        size = random.choice([1, 2, 3])

        star = page.create_oval(
            x, y,
            x + size, y + size,
            fill=random.choice(["#FFFFFF", "#35E8FF", "#C4B5FD"]),
            outline=""
        )

        stars.append([
            star, size, random.uniform(0.3, 1.2),
            random.uniform(0.02, 0.08)
        ])

    # Main rounded login card
    card_width = 470
    card_height = 500 if first_admin else 430

    card_shape = page.create_polygon(
        rounded_points(
            0, 0, card_width, card_height, 28
        ),
        smooth=True,
        splinesteps=32,
        fill=CARD,
        outline="#7950E8",
        width=2
    )

    # Soft neon top line
    top_glow = page.create_line(
        45, 3, card_width - 45, 3,
        fill="#35E8FF",
        width=3,
        capstyle="round"
    )

    form = tk.Frame(page, bg=CARD)

    form_window = page.create_window(
    0, 0,
    window=form,
    width=card_width - 50,
    height=card_height - 45
)

    # Brand icon
    tk.Label(
        form,
        text="✦",
        font=("Segoe UI Symbol", 34, "bold"),
        fg="#35E8FF",
        bg=CARD
    ).pack(pady=(12, 0))

    tk.Label(
        form,
        text="NECTA BOX PRO",
        font=("Segoe UI", 21, "bold"),
        fg=WHITE,
        bg=CARD
    ).pack(pady=(0, 3))

    tk.Label(
        form,
        text="ADMINISTRATOR ACCESS",
        font=("Segoe UI", 9, "bold"),
        fg="#35E8FF",
        bg=CARD
    ).pack(pady=(0, 20))

    heading = (
        "Create First Admin Account"
        if first_admin
        else "Welcome Back, Administrator"
    )

    tk.Label(
        form,
        text=heading,
        font=("Segoe UI", 15, "bold"),
        fg=WHITE,
        bg=CARD
    ).pack(pady=(0, 18))

    # USERNAME
    tk.Label(
        form,
        text="USERNAME",
        font=("Segoe UI", 9, "bold"),
        fg=MUTED,
        bg=CARD
    ).pack(anchor="w", padx=18)

    username_entry = tb.Entry(
        form,
        width=38,
        font=("Segoe UI", 11)
    )
    username_entry.pack(
        fill="x",
        padx=18,
        pady=(6, 14),
        ipady=7
    )

    # PASSWORD
    tk.Label(
        form,
        text="PASSWORD",
        font=("Segoe UI", 9, "bold"),
        fg=MUTED,
        bg=CARD
    ).pack(anchor="w", padx=18)

    password_entry = tb.Entry(
        form,
        width=38,
        show="*",
        font=("Segoe UI", 11)
    )
    password_entry.pack(
        fill="x",
        padx=18,
        pady=(6, 14),
        ipady=7
    )

    confirm_entry = None

    if first_admin:
        tk.Label(
            form,
            text="CONFIRM PASSWORD",
            font=("Segoe UI", 9, "bold"),
            fg=MUTED,
            bg=CARD
        ).pack(anchor="w", padx=18)

        confirm_entry = tb.Entry(
            form,
            width=38,
            show="*",
            font=("Segoe UI", 11)
        )
        confirm_entry.pack(
            fill="x",
            padx=18,
            pady=(6, 12),
            ipady=7
        )

    def submit_admin():
        global admin_failed_attempts
        global admin_lock_until

        username = username_entry.get().strip()
        password = password_entry.get()

        if not username or not password:
            messagebox.showwarning(
                "Missing Information",
                "Enter your username and password."
            )
            return

        if first_admin:
            confirm = confirm_entry.get()

            if len(password) < 8:
                messagebox.showwarning(
                    "Weak Password",
                    "Password must contain at least 8 characters."
                )
                return

            if password != confirm:
                messagebox.showerror(
                    "Password Error",
                    "Passwords do not match."
                )
                return

            try:
                create_admin(username, password)

                messagebox.showinfo(
                    "Success",
                    "Admin account created successfully."
                )

                open_admin_page(username)

            except Exception as error:
                messagebox.showerror(
                    "Admin Error",
                    str(error)
                )

        else:
            try:
                # 1. Kagua kama Admin amefungiwa
                security = get_admin_login_security()

                remaining = security["lock_until"] - time.time()

                if remaining > 0:
                    messagebox.showwarning(
                        "LOGIN LOCKED",
                        f"Admin Login is locked.\n"
                        f"Try again in {int(remaining) + 1} seconds."
                    )
                    return

                # 2. Hakiki username na password
                if verify_admin(username, password):

                    reset_admin_login_security()
                    open_admin_page(username)

                else:

                    # 3. Rekodi jaribio lisilofanikiwa
                    result = record_admin_failed_attempt()

                    if result["locked"]:
                        messagebox.showerror(
                            "ACCOUNT TEMPORARILY LOCKED",
                            "Three incorrect login attempts.\n"
                            "Admin Login is locked for 2 minutes."
                        )
                    else:
                        messagebox.showerror(
                            "LOGIN FAILED",
                            "Incorrect username or password.\n"
                            f"Attempts remaining: "
                            f"{result['remaining_attempts']}"
                        )

            except Exception as error:
                messagebox.showerror(
                    "LOGIN ERROR",
                    str(error)
                )

    # LOGIN BUTTON
    login_button = tb.Button(
        form,
        text="CREATE ADMIN ACCOUNT" if first_admin else "LOGIN SECURELY",
        command=submit_admin,
        bootstyle="primary",
        width=32
    )
    login_button.pack(pady=(8, 8), ipady=5)

    back_button = tb.Button(
        form,
        text="BACK TO LOGIN",
        command=show_student_login,
        bootstyle="secondary",
        width=32
    )
    back_button.pack(pady=(0, 8), ipady=3)

    # ENTER KEY SUPPORT
    username_entry.bind(
        "<Return>",
        lambda event: submit_admin()
    )
    password_entry.bind(
        "<Return>",
        lambda event: submit_admin()
    )

    if first_admin:
        confirm_entry.bind(
            "<Return>",
            lambda event: submit_admin()
        )

    # RESPONSIVE CARD POSITION
    def position_card(event=None):
        if not page.winfo_exists():
            return

        width = page.winfo_width()
        height = page.winfo_height()

        x = max(20, (width - card_width) / 2)
        y = max(20, (height - card_height) / 2)

        page.coords(
            card_shape,
            rounded_points(
                x, y,
                x + card_width,
                y + card_height,
                28
            )
        )

        page.coords(
            top_glow,
            x + 45, y + 3,
            x + card_width - 45, y + 3
        )

        page.coords(
    form_window,
    x + card_width / 2,
    y + card_height / 2
)

    page.bind("<Configure>", position_card)

    # CONTINUOUS LIGHT ANIMATION
    animation_state = {"phase": 0}

    def animate_login():
        try:
            if not page.winfo_exists():
                return

            width = page.winfo_width()
            height = page.winfo_height()

            animation_state["phase"] += 0.035
            phase = animation_state["phase"]

            for particle, speed, radius in particles:
                coords = page.coords(particle)

                if not coords:
                    continue

                x1, y1, x2, y2 = coords

                new_y = y1 + speed
                new_x = x1 + math.sin(phase + x1 * 0.01) * 0.25

                if new_y < -10:
                    new_y = height + 5
                elif new_y > height + 10:
                    new_y = -5

                if new_x < -10:
                    new_x = width + 5
                elif new_x > width + 10:
                    new_x = -5

                page.coords(
                    particle,
                    new_x,
                    new_y,
                    new_x + radius,
                    new_y + radius
                )

            # =====================================
            # ANIMATE NEON LIGHT WAVES
            # =====================================
            for index, wave in enumerate(neon_waves):
                points = []
                wave_y = height * (0.25 + index * 0.25)

                for step in range(0, width + 40, 20):
                    wave_x = step - 20
                    wave_point_y = (
                        wave_y
                        + math.sin(step * 0.008 + phase * 1.5 + index)
                        * 35
                    )

                    points.extend([wave_x, wave_point_y])

                page.coords(wave, *points)

            # =====================================
            # ANIMATE GLOWING CIRCLES
            # =====================================
            for circle, base_x, base_y, radius, speed in glowing_circles:
                pulse = math.sin(phase * 2 + base_x * 0.01)

                current_radius = radius + pulse * 5
                move_x = math.sin(phase + base_y * 0.01) * 12
                move_y = math.cos(phase + base_x * 0.01) * 12

                cx = base_x + move_x
                cy = base_y + move_y

                page.coords(
                    circle,
                    cx - current_radius,
                    cy - current_radius,
                    cx + current_radius,
                    cy + current_radius
                )

                page.itemconfig(
                    circle,
                    width=1.5 + abs(pulse)
                )

            # =====================================
            # ANIMATE MOVING STARS
            # =====================================
            for star, size, speed, twinkle_speed in stars:
                coords = page.coords(star)

                if not coords:
                    continue

                sx, sy, ex, ey = coords

                sx += math.sin(phase + sy * 0.02) * 0.25
                sy += speed * 0.25

                if sy > height + 5:
                    sy = -5
                    sx = random.randint(0, max(1, width))

                brightness = abs(
                    math.sin(phase * twinkle_speed * 10 + sx)
                )

                page.itemconfig(
                    star,
                    fill=random.choice(
                        ["#FFFFFF", "#35E8FF", "#C4B5FD"]
                    ) if brightness > 0.45 else "#536DFE"
                )

                page.coords(
                    star,
                    sx, sy,
                    sx + size, sy + size
                )

            # =====================================
            # CARD NEON GLOW
            # =====================================
            glow = 2 + math.sin(phase) * 0.8

            page.itemconfig(
                card_shape,
                width=glow
            )

            page.after(40, animate_login)

        except tk.TclError:
            return

    position_card()
    animate_login()

    username_entry.focus_set()


# =====================================
# OPEN EMBEDDED ADMIN PAGE
# =====================================
def admin_logout():

    global current_admin_username
    global current_student
    global current_page

    try:
        if current_admin_username:
            mark_admin_offline(current_admin_username)
        if current_student is not None:
            mark_student_offline(current_student["student_id"])
    except Exception:
        pass

    current_admin_username = None
    current_student = None
    current_page = None

    close_notification_panel()
    update_sidebar_access(None)

    app.unbind("<Return>")
    app.unbind("<Left>")
    app.unbind("<Right>")

    show_student_login()

def open_admin_page(username, initial_tab=None):

    global current_page, current_admin_username, current_admin_page_widget
    global current_student

    if current_student is not None:
        try:
            mark_student_offline(current_student["student_id"])
        except Exception:
            pass

    current_page = "Admin Panel"
    current_admin_username = username
    current_student = None

    try:
        record_admin_login(username)
    except Exception:
        pass

    update_sidebar_access("admin")
    set_active_sidebar("Admin Panel")

    clear_content()

    def admin_brand_changed():
        try:
            refresh_all_window_icons()
        except Exception:
            pass
        try:
            refresh_sidebar_brand_logo()
        except Exception:
            pass

    def admin_avatar_changed():
        try:
            refresh_sidebar_brand_logo()
        except Exception:
            pass

    try:
        page_widget = AdminPage(
            content_area,
            username=username,
            on_logout=admin_logout,
            palette=LIGHT_THEME if current_theme == "light" else DARK_THEME,
            on_brand_changed=admin_brand_changed,
            on_avatar_changed=admin_avatar_changed
        )
        current_admin_page_widget = page_widget

        try:
            touch_admin_session(username)
        except Exception:
            pass

        if initial_tab and hasattr(page_widget, "select_tab"):
            page_widget.select_tab(initial_tab)

    except Exception as error:
        print("\n========== ADMIN PANEL ERROR ==========")
        traceback.print_exc()
        print("=======================================\n")

        clear_content()
        create_header("Admin Error")

        messagebox.showerror(
            "Admin Panel Error",
            f"{error}\n\nSee the console for full details."
        )

# =====================================
# OTHER PAGES
# =====================================

def show_coming_soon(page_name):
    global current_page
    current_page = page_name

    clear_content()
    create_header(page_name)

    tk.Label(
        content_area,
        text="This section is being developed.",
        font=("Segoe UI", 15),
        fg=MUTED,
        bg=BG
    ).pack(pady=80)



# =====================================
# PREMIUM ROUNDED CARD HELPER
# =====================================

def create_rounded_card(
    parent,
    width,
    height,
    fill="#17243A",
    radius=18,
    outline="#293B5C"
):

    card = tk.Canvas(
        parent,
        width=width,
        height=height,
        bg=parent.cget("bg"),
        highlightthickness=0,
        bd=0
    )

    card.pack_propagate(False)

    points = [
        radius, 0,
        width-radius, 0,
        width, radius,
        width, height-radius,
        width-radius, height,
        radius, height,
        0, height-radius,
        0, radius
    ]

    card.create_polygon(
        points,
        smooth=True,
        splinesteps=36,
        fill=fill,
        outline=outline,
        width=1
    )

    return card

def create_rounded_card(parent, bg_color, radius=22, padding=2):
    canvas = tk.Canvas(
        parent,
        bg=parent.cget("bg"),
        highlightthickness=0,
        bd=0
    )

    canvas.pack(fill="both", expand=True)

    def draw_card(event=None):
        canvas.delete("card")

        width = canvas.winfo_width()
        height = canvas.winfo_height()

        if width <= 1 or height <= 1:
            return

        r = min(radius, width // 2, height // 2)

        points = [
            r, 0,
            width-r, 0,
            width, r,
            width, height-r,
            width-r, height,
            r, height,
            0, height-r,
            0, r
        ]

        canvas.create_polygon(
            points,
            smooth=True,
            splinesteps=36,
            fill=bg_color,
            outline=bg_color,
            tags="card"
        )

    canvas.bind("<Configure>", draw_card)

    return canvas


def show_admin_results():

    from database import get_all_students_progress

    for widget in content_area.winfo_children():
        widget.destroy()

    students = get_all_students_progress()

    header = tk.Frame(content_area, bg=BG)
    header.pack(fill="x", padx=25, pady=(20, 15))

    tk.Label(
        header,
        text="STUDENTS RESULTS",
        bg=BG,
        fg=WHITE,
        font=app_font(22, "bold")
    ).pack(anchor="w")

    tk.Label(
        header,
        text="Monitor learning progress across all students.",
        bg=BG,
        fg=MUTED,
        font=app_font(10)
    ).pack(anchor="w", pady=(4, 0))

    # =====================================
        # PREMIUM STUDENT SEARCH BAR
        # =====================================
    
    search_frame = tk.Frame(
        content_area,
        bg="#17243A",
        highlightthickness=1,
        highlightbackground="#344A70"
    )
    
    search_frame.pack(
        fill="x",
        padx=25,
        pady=(5, 12)
    )

    search_inner = tk.Frame(
        search_frame,
        bg="#17243A",
        padx=14,
        pady=9
    )
    search_inner.pack(fill="x")

    search_icon_widget(
        search_inner,
        "#17243A",
        "#35E8FF",
        26
    ).pack(side="left", padx=(3, 10))

    search_var = tk.StringVar()

    search_entry = tk.Entry(
        search_inner,
        textvariable=search_var,
        bg="#223550",
        fg="#FFFFFF",
        insertbackground="#35E8FF",
        relief="flat",
        bd=0,
        font=("Segoe UI", 11),
    )

    search_entry.pack(
        side="left",
        fill="x",
        expand=True,
        ipady=10,
        padx=(0, 10)
    )

    search_entry.insert(
        0,
        "Search Student ID, Name or Form..."
    )

    placeholder = "Search Student ID, Name or Form..."

    def clear_placeholder(event):
        if search_entry.get() == placeholder:
            search_entry.delete(0, "end")
            search_entry.config(fg="#FFFFFF")

    def restore_placeholder(event):
        if not search_entry.get().strip():
            search_entry.insert(0, placeholder)
            search_entry.config(fg="#AAB4C8")

    search_entry.config(fg="#AAB4C8")

    search_entry.bind("<FocusIn>", clear_placeholder)
    search_entry.bind("<FocusOut>", restore_placeholder)


    # =====================================
    # SMOOTH SCROLLABLE STUDENTS CONTAINER
    # =====================================

    container = tk.Frame(content_area, bg=BG)
    container.pack(
        fill="both",
        expand=True,
        padx=25,
        pady=10
    )

    canvas = tk.Canvas(
        container,
        bg=BG,
        highlightthickness=0,
        bd=0
    )

    scrollbar = tb.Scrollbar(
        container,
        orient="vertical",
        command=canvas.yview,
        bootstyle="info-round"
    )

    canvas.configure(
        yscrollcommand=scrollbar.set
    )

    scrollbar.pack(
        side="right",
        fill="y",
        padx=(8, 0)
    )

    canvas.pack(
        side="left",
        fill="both",
        expand=True
    )

    student_list = tk.Frame(
        canvas,
        bg=BG
    )

    window = canvas.create_window(
        (0, 0),
        window=student_list,
        anchor="nw"
    )

    def update_scroll_region(event=None):
        canvas.configure(
            scrollregion=canvas.bbox("all")
        )

    student_list.bind(
        "<Configure>",
        update_scroll_region
    )

    canvas.bind(
        "<Configure>",
        lambda event: canvas.itemconfigure(
            window,
            width=event.width
        )
    )

    # MOUSE WHEEL + ARROW KEY SCROLLING
    bind_scrollable_canvas(container, canvas)

    canvas.bind(
        "<Button-1>",
        lambda event: canvas.focus_set()
    )


    

    # =====================================
    # STUDENT RESULTS LIST
    # =====================================

    def display_students(filtered_students):

        for widget in student_list.winfo_children():
            widget.destroy()

        if not filtered_students:
            tk.Label(
                student_list,
                text="No students found.",
                bg=BG,
                fg=MUTED,
                font=app_font(11)
            ).pack(pady=35)

            return

        for student in filtered_students:

            card = tk.Frame(
                student_list,
                bg=CARD,
                padx=18,
                pady=14,
                highlightthickness=1,
                highlightbackground="#344A70"
            )

            card.pack(fill="x", pady=7)

            name = student["full_name"]
            class_name = student["class_name"] or "No class assigned"

            tk.Label(
                card,
                text=name,
                bg=CARD,
                fg=WHITE,
                font=app_font(12, "bold")
            ).pack(anchor="w")

            tk.Label(
                card,
                text=f'{student["student_id"]}  |  {class_name}',
                bg=CARD,
                fg=MUTED,
                font=app_font(9)
            ).pack(anchor="w", pady=(3, 8))

            stats_text = (
                f'Opened: {student["materials_opened"]}    |    '
                f'Read: {student["materials_read"]}    |    '
                f'Completed: {student["materials_completed"]}    |    '
                f'Total materials: {student["total_materials"]}'
            )

            tk.Label(
                card,
                text=stats_text,
                bg=CARD,
                fg="#35C99A",
                font=app_font(9, "bold"),
                anchor="w"
            ).pack(anchor="w")

        student_list.update_idletasks()
        canvas.configure(scrollregion=canvas.bbox("all"))

    # =====================================
    # LIVE SEARCH
    # =====================================

    def filter_students(*args):

        query = search_var.get().strip().lower()

        if query == placeholder.lower():
            query = ""

        filtered = []

        for student in students:

            student_id = str(
                student.get("student_id", "")
            ).lower()

            full_name = str(
                student.get("full_name", "")
            ).lower()

            class_name = str(
                student.get("class_name", "")
            ).lower()

            if (
                query in student_id
                or query in full_name
                or query in class_name
            ):
                filtered.append(student)

        display_students(filtered)

    search_var.trace_add("write", filter_students)

    # Initial student display
    display_students(students)





# =====================================
# STUDENT MY RESULTS / PROGRESS PAGE
# =====================================

def show_my_results():

    global current_page

    if current_admin_username and not current_student:
        show_admin_results()
        return

    if not current_student:
        show_student_login()
        return

    from database import (
        get_student_progress_summary,
        get_recent_student_materials,
        mark_material_as_read,
        mark_material_as_completed
    )

    current_page = "My Results"

    clear_content()
    create_header("My Results")

    student_id = current_student["student_id"]

    try:
        summary = get_student_progress_summary(student_id)
    except Exception:
        summary = {
            "total_materials": 0,
            "materials_completed": 0,
            "materials_opened": 0,
            "materials_read": 0
        }

    try:
        recent_materials = get_recent_student_materials(student_id, limit=30)
    except Exception:
        recent_materials = []

    try:
        quiz_results = get_student_quiz_results(student_id, limit=60)
    except Exception:
        quiz_results = []

    try:
        quiz_stats = get_student_quiz_stats(student_id)
    except Exception:
        quiz_stats = {
            "attempts": 0,
            "total_score": 0,
            "total_questions": 0,
            "average_percentage": 0,
            "best_percentage": 0
        }

    total = summary["total_materials"]
    completed = summary["materials_completed"]

    if total > 0:
        completed = min(completed, total)

    percentage = (
        min(100, round((completed / total) * 100))
        if total > 0 else 0
    )

    main = tk.Frame(content_area, bg=BG)
    main.pack(fill="both", expand=True, padx=22, pady=(10, 0))

    page_canvas = tk.Canvas(
        main,
        bg=BG,
        highlightthickness=0
    )

    scrollbar = tb.Scrollbar(
        main,
        orient="vertical",
        command=page_canvas.yview,
        bootstyle="info-round"
    )

    page_canvas.configure(yscrollcommand=scrollbar.set)
    scrollbar.pack(side="right", fill="y")
    page_canvas.pack(side="left", fill="both", expand=True)
    bind_scrollable_canvas(main, page_canvas)

    page = tk.Frame(page_canvas, bg=BG)
    window_id = page_canvas.create_window((0, 0), window=page, anchor="nw")

    def update_scroll(event=None):
        try:
            page_canvas.configure(scrollregion=page_canvas.bbox("all"))
        except tk.TclError:
            pass

    page.bind("<Configure>", update_scroll)
    page_canvas.bind(
        "<Configure>",
        lambda event: page_canvas.itemconfigure(window_id, width=event.width)
    )

    tk.Label(
        page,
        text="MY RESULTS",
        font=app_font(22, "bold"),
        fg=WHITE,
        bg=BG
    ).pack(anchor="w", padx=6, pady=(4, 2))

    tk.Label(
        page,
        text="Quiz marks, grades and learning progress - all in one place.",
        font=app_font(10),
        fg=MUTED,
        bg=BG
    ).pack(anchor="w", padx=6, pady=(0, 14))

    # =================================
    # STAT CARDS
    # =================================

    stats_frame = tk.Frame(page, bg=BG)
    stats_frame.pack(fill="x", pady=(0, 14))

    stats = [
        ("QUIZ ATTEMPTS", int(quiz_stats.get("attempts", 0) or 0), "#9B5CFF", "▣", None),
        ("BEST SCORE", float(quiz_stats.get("best_percentage", 0) or 0), "#22C55E", "★", lambda v: f"{v:.1f}%"),
        ("AVERAGE SCORE", float(quiz_stats.get("average_percentage", 0) or 0), "#35E8FF", "◉", lambda v: f"{v:.1f}%"),
        ("MATERIALS DONE", completed, "#F3980B", "▤", lambda v: f"{int(round(v))}/{total}")
    ]

    for idx, (title, value, accent, symbol, formatter) in enumerate(stats):

        card = animated_stat_card(
            stats_frame,
            title,
            value,
            accent,
            symbol=symbol,
            height=118,
            value_size=20,
            formatter=formatter,
            delay=idx * 140
        )

        card.grid(row=0, column=idx, sticky="nsew", padx=6)
        stats_frame.grid_columnconfigure(idx, weight=1, uniform="stat")

    # =================================
    # QUIZ RESULTS
    # =================================

    tk.Label(
        page,
        text="PRACTICE QUIZ RESULTS",
        font=app_font(14, "bold"),
        fg=WHITE,
        bg=BG
    ).pack(anchor="w", padx=6, pady=(6, 8))

    if not quiz_results:

        empty_card, empty_inner = rounded_panel(
            page,
            bg=CARD,
            radius=18,
            border="#334155",
            pad=16
        )
        empty_card.pack(fill="x", pady=(0, 12))

        tk.Label(
            empty_inner,
            text=(
                "No quiz results yet. Go to Practice Exams, answer a quiz "
                "and your marks will appear here automatically."
            ),
            font=app_font(10),
            fg=MUTED,
            bg=CARD,
            wraplength=820,
            justify="left"
        ).pack(anchor="w")

    else:

        for row in quiz_results:

            pct = float(row["percentage"] or 0)

            if pct >= 75:
                grade, grade_color = "A", "#22C55E"
            elif pct >= 65:
                grade, grade_color = "B", "#84CC16"
            elif pct >= 45:
                grade, grade_color = "C", "#F59E0B"
            elif pct >= 30:
                grade, grade_color = "D", "#F97316"
            else:
                grade, grade_color = "F", "#EF4444"

            row_card, row_inner = rounded_panel(
                page,
                bg=CARD,
                radius=16,
                border=grade_color,
                pad=2
            )
            row_card.pack(fill="x", pady=5)

            badge = tk.Canvas(
                row_inner,
                width=56,
                height=56,
                bg=CARD,
                highlightthickness=0,
                bd=0
            )
            badge.pack(side="left", padx=(14, 12), pady=10)

            def draw_badge(event=None, b=badge, color=grade_color, letter=grade):
                try:
                    b.delete("all")
                    draw_rounded_rectangle(
                        b, 1, 1, 55, 55,
                        radius=16,
                        fill=color,
                        outline=""
                    )
                    b.create_text(
                        28, 28,
                        text=letter,
                        fill="#FFFFFF" if letter == "F" else "#0B1020",
                        font=app_font(20, "bold")
                    )
                except tk.TclError:
                    pass

            badge.bind("<Configure>", draw_badge)

            left_side = tk.Frame(row_inner, bg=CARD)
            left_side.pack(side="left", fill="x", expand=True, padx=(4, 0), pady=10)

            tk.Label(
                left_side,
                text=f'{row["subject"]}  •  Form {row["form_level"]}',
                font=app_font(11, "bold"),
                fg=WHITE,
                bg=CARD
            ).pack(anchor="w")

            tk.Label(
                left_side,
                text=f'{row["date_taken"]}',
                font=app_font(8),
                fg=MUTED,
                bg=CARD
            ).pack(anchor="w", pady=(2, 0))

            mini_bar = tk.Canvas(
                left_side,
                width=220,
                height=8,
                bg=CARD,
                highlightthickness=0,
                bd=0
            )
            mini_bar.pack(anchor="w", pady=(7, 0))

            def draw_mini(event=None, c=mini_bar, value=pct, color=grade_color):
                try:
                    c.delete("all")
                    w = max(c.winfo_width(), 120)
                    track = "#DCE5F2" if current_theme == "light" else "#243247"
                    draw_rounded_rectangle(c, 0, 0, w, 8, radius=4, fill=track, outline="")
                    fill_w = max(8, w * min(100, max(0, value)) / 100)
                    draw_rounded_rectangle(c, 0, 0, fill_w, 8, radius=4, fill=color, outline="")
                except tk.TclError:
                    pass

            mini_bar.bind("<Configure>", draw_mini)

            right_side = tk.Frame(row_inner, bg=CARD)
            right_side.pack(side="right", padx=(16, 14), pady=10)

            tk.Label(
                right_side,
                text=f"{pct:.1f}%",
                font=app_font(17, "bold"),
                fg=grade_color,
                bg=CARD
            ).pack(side="right", padx=(10, 0))

            tk.Label(
                right_side,
                text=f'GRADE {grade}  •  {row["score"]}/{row["total"]}',
                font=app_font(9, "bold"),
                fg=WHITE,
                bg=CARD
            ).pack(side="right")

    # =================================
    # MATERIALS PROGRESS
    # =================================

    tk.Label(
        page,
        text="LEARNING MATERIALS PROGRESS",
        font=app_font(14, "bold"),
        fg=WHITE,
        bg=BG
    ).pack(anchor="w", padx=6, pady=(16, 8))

    progress_card, progress_card_inner = rounded_panel(
        page,
        bg=CARD,
        radius=18,
        border="#344A70",
        pad=16
    )
    progress_card.pack(fill="x", pady=(0, 10))

    percent_label = tk.Label(
        progress_card_inner,
        text="0%",
        font=app_font(26, "bold"),
        fg="#35E8FF",
        bg=CARD
    )
    percent_label.pack(side="left")

    tk.Label(
        progress_card_inner,
        text=(
            f"{completed} of {total} materials completed"
            f"  •  Opened {summary['materials_opened']}"
            f"  •  Read {summary['materials_read']}"
        ),
        font=app_font(10),
        fg=MUTED,
        bg=CARD
    ).pack(side="left", padx=14)

    bar_canvas = tk.Canvas(page, height=16, bg=BG, highlightthickness=0)
    bar_canvas.pack(fill="x", padx=6, pady=(0, 16))

    bar_state = {"shown": 0.0, "target": float(percentage)}

    def paint_bar():
        try:
            width = max(bar_canvas.winfo_width(), 200)
            bar_canvas.delete("all")
            track = "#E2E8F0" if current_theme == "light" else "#1E293B"
            draw_rounded_rectangle(
                bar_canvas, 0, 2, width, 14,
                radius=6,
                fill=track,
                outline=""
            )
            shown = max(0.0, min(100.0, bar_state["shown"]))
            if shown > 0:
                fill_width = max(12.0, width * shown / 100.0)
                draw_rounded_rectangle(
                    bar_canvas, 0, 2, min(width, fill_width), 14,
                    radius=6,
                    fill="#35E8FF",
                    outline=""
                )
        except tk.TclError:
            pass

    def animate_bar():
        try:
            if not bar_canvas.winfo_exists():
                return
        except tk.TclError:
            return
        diff = bar_state["target"] - bar_state["shown"]
        if abs(diff) <= 0.5:
            bar_state["shown"] = bar_state["target"]
            paint_bar()
            return
        bar_state["shown"] += diff * 0.18 + (0.4 if diff > 0 else -0.4)
        if (diff > 0 and bar_state["shown"] > bar_state["target"]) or (
            diff < 0 and bar_state["shown"] < bar_state["target"]
        ):
            bar_state["shown"] = bar_state["target"]
        paint_bar()
        try:
            bar_canvas.after(20, animate_bar)
        except tk.TclError:
            return

    bar_canvas.bind("<Configure>", lambda event: paint_bar())

    def animate_percent(current=0):
        try:
            if not percent_label.winfo_exists():
                return
            percent_label.config(text=f"{current}%")
            if current < percentage:
                step = max(1, int(percentage / 25) + 1)
                percent_label.after(
                    24,
                    lambda: animate_percent(min(percentage, current + step))
                )
        except tk.TclError:
            return

    percent_label.after(250, animate_percent)
    bar_canvas.after(350, animate_bar)

    tk.Label(
        page,
        text="RECENTLY OPENED MATERIALS",
        font=app_font(13, "bold"),
        fg=WHITE,
        bg=BG
    ).pack(anchor="w", padx=6, pady=(4, 8))

    if not recent_materials:

        tk.Label(
            page,
            text="No materials opened yet.",
            font=app_font(10),
            fg=MUTED,
            bg=BG
        ).pack(anchor="w", padx=10, pady=10)

    else:

        for item in recent_materials:

            material_card, material_inner = rounded_panel(
                page,
                bg=CARD,
                radius=16,
                border="#2D3B52",
                pad=14
            )
            material_card.pack(fill="x", pady=5)

            details = tk.Frame(material_inner, bg=CARD)
            details.pack(side="left", fill="both", expand=True)

            tk.Label(
                details,
                text=item["title"],
                bg=CARD,
                fg=WHITE,
                font=app_font(11, "bold"),
                anchor="w",
                wraplength=450,
                justify="left"
            ).pack(anchor="w")

            tk.Label(
                details,
                text=f'{item["category"]}  |  {item["content_type"].title()}',
                bg=CARD,
                fg=MUTED,
                font=app_font(9)
            ).pack(anchor="w", pady=(4, 0))

            tk.Label(
                details,
                text=f'Opened {item["opened_count"]} time(s)  |  Last opened: {item["last_opened"]}',
                bg=CARD,
                fg=MUTED,
                font=app_font(8)
            ).pack(anchor="w", pady=(3, 0))

            if item["is_completed"]:
                status_text = "COMPLETED"
                status_color = "#22C55E"
            elif item["is_read"]:
                status_text = "READ"
                status_color = "#35E8FF"
            else:
                status_text = "OPENED"
                status_color = "#9B5CFF"

            tk.Label(
                details,
                text=status_text,
                bg=CARD,
                fg=status_color,
                font=app_font(9, "bold")
            ).pack(anchor="w", pady=(5, 0))

            actions = tk.Frame(material_inner, bg=CARD)
            actions.pack(side="right", padx=(10, 0))

            glowing_button(
                actions,
                text="READ" if not item["is_read"] else "ALREADY READ",
                command=lambda cid=item["id"]: (
                    mark_material_as_read(student_id, cid),
                    show_my_results()
                ),
                width=160,
                color="#7950E8" if not item["is_read"] else "#3B4A6B"
            ).pack(pady=3)

            glowing_button(
                actions,
                text="COMPLETE" if not item["is_completed"] else "COMPLETED",
                command=lambda cid=item["id"]: (
                    mark_material_as_completed(student_id, cid),
                    show_my_results()
                ),
                width=160,
                color="#16A34A" if not item["is_completed"] else "#3B4A6B"
            ).pack(pady=3)

    tk.Frame(page, bg=BG, height=26).pack()
    page.after(100, update_scroll)

    # =====================================
# NECTA BOX PRO - SETTINGS PAGE
# =====================================

def change_theme(theme_name):

    global current_theme
    global current_admin_username
    global BG, SIDEBAR, CARD
    global PURPLE, WHITE, MUTED
    global SIDEBAR_BG, SIDEBAR_HOVER
    global SIDEBAR_ACTIVE, SIDEBAR_ACCENT

    if theme_name not in ("dark", "light"):
        return

    current_theme = theme_name
    save_setting("theme", theme_name)

    palette = LIGHT_THEME if theme_name == "light" else DARK_THEME

    BG = palette["BG"]
    SIDEBAR = palette["SIDEBAR"]
    CARD = palette["CARD"]
    PURPLE = palette["PURPLE"]
    WHITE = palette["WHITE"]
    MUTED = palette["MUTED"]

    if theme_name == "light":
        SIDEBAR_BG = "#FFFFFF"
        SIDEBAR_HOVER = "#E8EEF7"
        SIDEBAR_ACTIVE = "#EDE7FF"
        SIDEBAR_ACCENT = "#7950E8"
    else:
        SIDEBAR_BG = "#111A2B"
        SIDEBAR_HOVER = "#202D46"
        SIDEBAR_ACTIVE = "#302254"
        SIDEBAR_ACCENT = "#9B5CFF"

    app.config(bg=BG)
    main_frame.config(bg=BG)
    sidebar.config(bg=SIDEBAR_BG)
    sidebar_inner.config(bg=SIDEBAR_BG)
    sidebar_rail.config(bg=SIDEBAR_BG)
    content_area.config(bg=BG)

    try:
        app.style.theme_use("bootstrap-light" if theme_name == "light" else "bootstrap-dark")
    except Exception:
        pass

    # UPDATE SIDEBAR BRANDING
    brand_frame.config(bg=SIDEBAR_BG)

    try:
        brand_icon.config(bg=SIDEBAR_BG)
    except Exception:
        pass

    for widget in brand_frame.winfo_children():

        if not isinstance(widget, tk.Label):
            continue

        if widget is brand_icon:
            continue

        label_text = widget.cget("text")

        if label_text == "✦":
            widget.config(bg=SIDEBAR_BG, fg="#35E8FF")

        elif label_text in ("NECTA BOX PRO", "NECTA BOX"):
            widget.config(bg=SIDEBAR_BG, fg=WHITE)

        else:
            text_color = "#64748B" if theme_name == "light" else "#8FA2C2"
            widget.config(bg=SIDEBAR_BG, fg=text_color)

    # UPDATE FOOTER
    try:
        footer.config(bg=SIDEBAR)
        for widget in footer.winfo_children():
            if isinstance(widget, tk.Frame):
                widget.config(bg="#CBD5E1" if theme_name == "light" else "#293650")
            elif isinstance(widget, tk.Label):
                is_title = "NECTA BOX PRO" in str(widget.cget("text"))
                if theme_name == "light":
                    widget.config(bg=SIDEBAR, fg="#64748B" if is_title else "#94A3B8")
                else:
                    widget.config(bg=SIDEBAR_BG, fg="#8294B5" if is_title else "#657895")
        sidebar_logout_button.config(bg=SIDEBAR)
        draw_sidebar_logout("#702C42")
    except Exception:
        pass

    # UPDATE NAVIGATION BUTTONS
    for label, widgets in sidebar_buttons.items():

        frame, icon_label, text_label, indicator, notification_badge = widgets

        if label == active_sidebar_page:
            bg_color = SIDEBAR_ACTIVE
            fg_color = WHITE
            icon_color = "#35E8FF"
            indicator_color = SIDEBAR_ACCENT
        else:
            bg_color = SIDEBAR_BG
            fg_color = "#475569" if theme_name == "light" else "#AAB4C8"
            icon_color = "#64748B" if theme_name == "light" else "#8294B5"
            indicator_color = SIDEBAR_BG

        frame.config(bg=bg_color)
        icon_label.config(bg=bg_color, fg=icon_color)
        text_label.config(bg=bg_color, fg=fg_color)
        indicator.config(bg=indicator_color)

    # REBUILD CURRENT PAGE WITH FRESH COLORS
    try:
        refresh_sidebar_brand_logo()
    except Exception:
        pass

    page_name = current_page

    try:
        if page_name == "Settings":
            show_settings()

        elif page_name == "Admin Panel":
            if current_admin_username:
                open_admin_page(current_admin_username)

        elif page_name == "Profile":
            if current_student or current_admin_username:
                show_profile()

        elif page_name == "My Results":
            if current_student or current_admin_username:
                show_my_results()

        elif page_name == "Practice Exams":
            if current_student or current_admin_username:
                show_practice_exams()

        elif page_name in ("Dashboard", "Student Dashboard"):
            if current_student or current_admin_username:
                show_dashboard()

        elif page_name in (
            "Exams / Past Papers", "Notes", "Videos", "Favourites"
        ):
            resource_types = {
                "Exams / Past Papers": "exam",
                "Notes": "note",
                "Videos": "video",
                "Favourites": "favourite"
            }
            if current_student or current_admin_username:
                show_resources(page_name, resource_types[page_name])

        elif page_name == "Notifications":
            if current_student:
                show_notifications()

        elif page_name == "Terms & Conditions":
            show_terms_conditions()

        else:
            refresh_header()
    except Exception as error:
        print("THEME REBUILD ERROR:", error)




def show_settings():

    global current_page

    current_page = "Settings"

    clear_content()
    create_header("SETTINGS")

    
    # SETTINGS SCROLL CONTAINER
    settings_frame = tk.Frame(
        content_area,
        bg=BG
    )
    settings_frame.pack(
        fill="both",
        expand=True,
        padx=30,
        pady=10
    )

    settings_canvas = tk.Canvas(
        settings_frame,
        bg=BG,
        highlightthickness=0,
        bd=0
    )
    settings_canvas.pack(
        side="left",
        fill="both",
        expand=True
    )

    settings_scrollbar = tb.Scrollbar(
        settings_frame,
        orient="vertical",
        command=settings_canvas.yview,
        bootstyle="info-round"
    )
    settings_scrollbar.pack(
        side="right",
        fill="y",
        padx=(8, 0)
    )

    settings_canvas.configure(
        yscrollcommand=settings_scrollbar.set
    )

    container = tk.Frame(
        settings_canvas,
        bg=BG
    )

    container_window = settings_canvas.create_window(
        (0, 0),
        window=container,
        anchor="nw"
    )

    def update_settings_scroll(event=None):
        settings_canvas.configure(
            scrollregion=settings_canvas.bbox("all")
        )

    def resize_settings_canvas(event):
        settings_canvas.itemconfigure(
            container_window,
            width=event.width
        )
        update_settings_scroll()

    container.bind(
        "<Configure>",
        update_settings_scroll
    )

    settings_canvas.bind(
        "<Configure>",
        resize_settings_canvas
    )

    bind_scrollable_canvas(settings_frame, settings_canvas)


    font_extra = max(0, FONT_SIZE - 12) * 18

    # APPEARANCE CARD
    appearance_card, appearance_content = create_premium_card(
        container,
        width=750,
        height=250 + font_extra,
        bg=CARD,
        radius=22,
        glow=PURPLE
    )

    appearance_card.pack(fill="x", pady=(5, 20))

    tk.Label(
        appearance_content,
        text="🎨  APPEARANCE",
        font=app_font(15, "bold"),
        fg=WHITE,
        bg=CARD
    ).pack(anchor="w", pady=(12, 8))

    tk.Label(
        appearance_content,
        text="Choose how NECTA BOX PRO looks.",
        font=app_font(10),
        fg=MUTED,
        bg=CARD
    ).pack(anchor="w")

    theme_status = (
        "Dark Mode" if current_theme == "dark"
        else "Light Mode"
    )

    tk.Label(
        appearance_content,
        text=f"Current theme: {theme_status}",
        font=app_font(11, "bold"),
        fg="#35E8FF",
        bg=CARD
    ).pack(anchor="w", pady=(10, 8))

    # THEME BUTTONS
    theme_buttons = tk.Frame(
        appearance_content,
        bg=CARD
    )
    theme_buttons.pack(anchor="w", pady=5)

    dark_theme_button = glowing_button(
        theme_buttons,
        "🌙  DARK MODE",
        lambda: change_theme("dark"),
        width=190,
        color="#302254" if current_theme == "dark" else "#4C3A86"
    )
    dark_theme_button.pack(side="left", padx=(0, 12))

    light_theme_button = glowing_button(
        theme_buttons,
        "☀  LIGHT MODE",
        lambda: change_theme("light"),
        width=190,
        color="#2389FF"
    )
    light_theme_button.pack(side="left")

    # FONT SIZE CARD
    font_card, font_content = create_premium_card(
        container,
        width=750,
        height=170 + font_extra,
        bg=CARD,
        radius=22,
        glow="#35E8FF"
    )

    font_card.pack(fill="x", pady=5)

    tk.Label(
        font_content,
        text="🔤  FONT SIZE",
        font=app_font(15, "bold"),
        fg=WHITE,
        bg=CARD
    ).pack(anchor="w", pady=(12, 8))

    
    # CURRENT FONT SIZE
    font_size_label = tk.Label(
        font_content,
        text=f"Current font size: {FONT_SIZE}",
        font=app_font(11, "bold"),
        fg="#35E8FF",
        bg=CARD
    )
    font_size_label.pack(anchor="w", pady=(5, 10))

    # FONT SIZE BUTTONS
    font_controls = tk.Frame(
        font_content,
        bg=CARD
    )
    font_controls.pack(anchor="w", pady=5)

    decrease_font_button = glowing_button(
        font_controls,
        "A−  DECREASE",
        lambda: change_font_size(FONT_SIZE - 1),
        width=170,
        color="#3B4A6B"
    )
    decrease_font_button.pack(side="left", padx=(0, 10))

    increase_font_button = glowing_button(
        font_controls,
        "A+  INCREASE",
        lambda: change_font_size(FONT_SIZE + 1),
        width=170,
        color="#7950E8"
    )
    increase_font_button.pack(side="left")

    reset_font_button = glowing_button(
        font_controls,
        "RESET",
        lambda: change_font_size(12),
        width=120,
        color="#344563"
    )
    reset_font_button.pack(side="left", padx=(10, 0))

    
    # ABOUT CARD
    about_card, about_content = create_premium_card(
        container,
        width=750,
        height=195 + font_extra * 2,
        bg=CARD,
        radius=22,
        glow="#A78BFA"
    )

    about_card.pack(fill="x", pady=(20, 5))

    tk.Label(
        about_content,
        text="ℹ  ABOUT NECTA BOX PRO",
        font=app_font(15, "bold"),
        fg=WHITE,
        bg=CARD
    ).pack(anchor="w", pady=(12, 10))

    tk.Label(
        about_content,
        text="NECTA BOX PRO V4.0.0",
        font=app_font(13, "bold"),
        fg="#35E8FF",
        bg=CARD
    ).pack(anchor="w", pady=3)

    tk.Label(
        about_content,
        text="A smart learning platform for students.",
        font=app_font(10),
        fg=MUTED,
        bg=CARD
    ).pack(anchor="w", pady=3)

    tk.Label(
        about_content,
        text="Access learning materials, past papers, notes and videos.",
        font=app_font(10),
        fg=MUTED,
        bg=CARD
    ).pack(anchor="w", pady=3)

    tk.Label(
        about_content,
        text="VERSION 4.0.0  •  100% OFFLINE",
        font=app_font(9, "bold"),
        fg="#35E8FF",
        bg=CARD
    ).pack(anchor="w", pady=(8, 5))


        # FEEDBACK & REPORT A PROBLEM CARD
    feedback_card, feedback_content = create_premium_card(
        container,
        width=750,
        height=230 + font_extra * 2,
        bg=CARD,
        radius=22,
        glow="#35E8FF"
    )

    feedback_card.pack(fill="x", pady=(20, 10))

    tk.Label(
        feedback_content,
        text="💬  FEEDBACK & REPORT A PROBLEM",
        font=app_font(15, "bold"),
        fg=WHITE,
        bg=CARD
    ).pack(anchor="w", pady=(12, 8))

    tk.Label(
        feedback_content,
        text="Send suggestions and report bugs.",
        font=app_font(10),
        fg=MUTED,
        bg=CARD
    ).pack(anchor="w", pady=(0, 10))

    contact_one_button = glowing_button(
        feedback_content,
        "📸  CONTACT @codex_cassano",
        lambda: webbrowser.open(
            "https://www.instagram.com/codex_cassano/"
        ),
        width=300,
        color="#7950E8"
    )
    contact_one_button.pack(anchor="w", pady=4)

    contact_two_button = glowing_button(
        feedback_content,
        "📸  CONTACT @black_agent.156",
        lambda: webbrowser.open(
            "https://www.instagram.com/black_agent.156/"
        ),
        width=300,
        color="#7950E8"
    )
    contact_two_button.pack(anchor="w", pady=4)


    # TERMS & CONDITIONS CARD
    terms_card, terms_content = create_premium_card(
        container,
        width=750,
        height=145 + font_extra,
        bg=CARD,
        radius=22,
        glow=PURPLE
    )

    terms_card.pack(fill="x", pady=(15, 10))

    tk.Label(
        terms_content,
        text="📜  TERMS & CONDITIONS",
        font=app_font(15, "bold"),
        fg=WHITE,
        bg=CARD
    ).pack(anchor="w", pady=(12, 8))

    tk.Label(
        terms_content,
        text="Application usage rules and policies.",
        font=app_font(10),
        fg=MUTED,
        bg=CARD
    ).pack(anchor="w", pady=(0, 8))

    view_terms_button = glowing_button(
        terms_content,
        "VIEW TERMS & CONDITIONS  →",
        show_terms_conditions,
        width=280,
        color="#7950E8"
    )
    view_terms_button.pack(anchor="w", pady=(0, 10))

    tk.Frame(container, bg=BG, height=20).pack()
    settings_canvas.after(80, update_settings_scroll)





def show_terms_conditions():

    global current_page

    current_page = "Terms & Conditions"

    clear_content()
    create_header("TERMS & CONDITIONS")

    terms_frame = tk.Frame(
        content_area,
        bg=BG
    )
    terms_frame.pack(
        fill="both",
        expand=True,
        padx=30,
        pady=20
    )

    # TERMS CARD
    terms_card, terms_content = create_premium_card(
        terms_frame,
        width=750,
        height=660,
        bg=CARD,
        radius=22,
        glow=PURPLE
    )

    terms_card.pack(fill="both", expand=True)

    tk.Label(
        terms_content,
        text="📜  NECTA BOX PRO — TERMS & CONDITIONS",
        font=app_font(15, "bold"),
        fg=WHITE,
        bg=CARD
    ).pack(anchor="w", padx=15, pady=(18, 12))

    terms_text = """
1. EDUCATIONAL PURPOSE
NECTA BOX PRO is designed to support learning
and examination preparation.

2. ACCOUNT SECURITY
Users are responsible for keeping their account
information safe.

3. CONTENT USAGE
Learning materials must not be copied,
redistributed or misused without permission.

4. ACCEPTABLE USE
Users must not attempt to damage, disrupt
or misuse the application.

5. ACCURACY OF INFORMATION
We aim to provide useful learning materials,
but errors or outdated information may occur.

6. APPLICATION UPDATES
Features and content may be updated
to improve the application.
"""

    tk.Label(
        terms_content,
        text=terms_text,
        font=app_font(10),
        fg=MUTED,
        bg=CARD,
        justify="left",
        anchor="w"
    ).pack(anchor="w", padx=15, pady=10)

    # RETURN TO SETTINGS BUTTON
    return_settings_button = glowing_button(
        terms_content,
        "←  RETURN TO SETTINGS",
        show_settings,
        width=270,
        color="#7950E8"
    )
    return_settings_button.pack(anchor="w", padx=15, pady=(12, 18))



# =========================================================
# NECTA BOX PRO V4.0 - PREMIUM PRACTICE EXAMS CENTER
# NEON SUBJECT CARDS + IMAGE COVERS + SEARCH
# =========================================================

_PRACTICE_MEDIA_CACHE = {}


def show_practice_exams():

    global current_page

    current_page = "Practice Exams"

    clear_content()
    create_header("PRACTICE EXAMS")

    cover_folder = os.path.join(
        os.path.dirname(os.path.abspath(__file__)),
        "practice_covers"
    )

    # SUBJECT INFORMATION
    subjects = [
        ("Mathematics", "mathematics", "#7950E8"),
        ("English", "english", "#2389FF"),
        ("Kiswahili", "kiswahili", "#22C55E"),
        ("Physics", "physics", "#0EA5E9"),
        ("Chemistry", "chemistry", "#A855F7"),
        ("Biology", "biology", "#16A34A"),
        ("Geography", "geography", "#D97706"),
        ("History", "history_tanzania", "#DC7044"),
        ("Book Keeping", "book_keeping", "#F59E0B"),
        ("Computer Science", "computer_science", "#2563EB"),
        ("Commerce", "commerce", "#0891B2"),
        ("Business", "business", "#0D9488"),
        ("Islamic Morals", "islamic_morals", "#059669"),
        ("Civics", "civics", "#7C3AED")
    ]

    quiz_counts = {}

    try:
        for row in get_quiz_subject_summary():
            key = str(row["subject"]).strip().lower()
            quiz_counts[key] = quiz_counts.get(key, 0) + int(
                row["total_questions"] or 0
            )
    except Exception:
        quiz_counts = {}

    image_references = []

    # =========================================
    # IMAGE LOADER WITH ROUNDED CORNERS
    # =========================================

    def load_cover(path, size):

        if not os.path.exists(path):
            return None

        try:
            cache_key = ("cover", path, size, os.path.getmtime(path))
        except Exception:
            cache_key = ("cover", path, size)

        cached = _PRACTICE_MEDIA_CACHE.get(cache_key)
        if cached is not None:
            return cached

        try:

            if PIL_AVAILABLE:

                image = Image.open(path).convert("RGBA")

                image = image.resize(
                    (size, size),
                    Image.Resampling.LANCZOS
                )

                mask = Image.new("L", (size, size), 0)

                draw = ImageDraw.Draw(mask)

                draw.rounded_rectangle(
                    (0, 0, size-1, size-1),
                    radius=22,
                    fill=255
                )

                image.putalpha(mask)

                photo = ImageTk.PhotoImage(image)
                _PRACTICE_MEDIA_CACHE[cache_key] = photo
                return photo

            photo = tk.PhotoImage(file=path)
            _PRACTICE_MEDIA_CACHE[cache_key] = photo
            return photo

        except Exception as error:

            print("Cover image error:", error)

            return None

    # =========================================
    # MAIN SCROLLABLE AREA
    # =========================================

    main = tk.Frame(content_area, bg=BG)

    main.pack(
        fill="both",
        expand=True,
        padx=22,
        pady=10
    )

    canvas = tk.Canvas(
        main,
        bg=BG,
        highlightthickness=0
    )

    scrollbar = tb.Scrollbar(
        main,
        orient="vertical",
        command=canvas.yview,
        bootstyle="info-round"
    )

    canvas.configure(
        yscrollcommand=scrollbar.set
    )

    scrollbar.pack(side="right", fill="y")

    canvas.pack(
        side="left",
        fill="both",
        expand=True
    )

    bind_scrollable_canvas(main, canvas)

    page = tk.Frame(canvas, bg=BG)

    window_id = canvas.create_window(
        (0, 0),
        window=page,
        anchor="nw"
    )

    def update_scroll(event=None):

        canvas.configure(
            scrollregion=canvas.bbox("all")
        )

    def resize_page(event):

        canvas.itemconfigure(
            window_id,
            width=event.width
        )

    page.bind("<Configure>", update_scroll)
    canvas.bind("<Configure>", resize_page)

    
    


    # =========================================
    # PREMIUM IMAGE BANNER
    # =========================================

    banner_path = os.path.join(
        cover_folder,
        "banner.png"
    )

    banner = tk.Frame(
        page,
        bg=BG,
        highlightthickness=0,
        bd=0
    )

    banner.pack(
        fill="x",
        pady=(5, 22)
    )

    banner_image = None

    if PIL_AVAILABLE and os.path.exists(banner_path):
        try:
            banner_key = ("banner", banner_path, os.path.getmtime(banner_path))
            banner_image = _PRACTICE_MEDIA_CACHE.get(banner_key)

            if banner_image is None:
                original = Image.open(banner_path).convert("RGB")

                target_width = 1100
                target_height = 275

                background = ImageOps.fit(
                    original,
                    (target_width, target_height),
                    method=Image.Resampling.LANCZOS,
                    centering=(0.5, 0.5)
                ).convert("RGBA")

                # ROUND BANNER CORNERS
                mask = Image.new(
                    "L",
                    (target_width, target_height),
                    0
                )

                mask_draw = ImageDraw.Draw(mask)

                mask_draw.rounded_rectangle(
                    (0, 0, target_width - 1, target_height - 1),
                    radius=24,
                    fill=255
                )

                background.putalpha(mask)

                banner_image = ImageTk.PhotoImage(background)
                _PRACTICE_MEDIA_CACHE[banner_key] = banner_image


        except Exception as e:
            print("Banner loading error:", e)

    if banner_image:

        banner_label = tk.Label(
        banner,
            image=banner_image,
            bg=BG,
            bd=0,
            highlightthickness=0
        )

    # Hifadhi image reference ili isifutike
        banner_label.image = banner_image

        banner_label.pack(
            fill="both",
            expand=True
        )

        banner.update_idletasks()
        banner_label.configure(image=banner_image)
        banner_label.lift()
        banner.lift()

    else:
        banner_content = tk.Frame(
            banner,
            bg="#171044",
            height=145
        )

        banner_content.pack(
            fill="x",
            padx=25,
            pady=15
        )

        banner_content.pack_propagate(False)

        tk.Label(
            banner_content,
            text="✦  NECTA BOX PRO",
            font=app_font(16, "bold"),
            fg="#35E8FF",
            bg="#171044"
        ).pack(anchor="w", pady=(10, 5))

        tk.Label(
            banner_content,
            text="100% OFFLINE  •  VERSION 4.0.0",
            font=app_font(10, "bold"),
            fg="#FFFFFF",
            bg="#171044"
        ).pack(anchor="w")

        tk.Label(
            banner_content,
            text="PRACTICE EXAMS",
            font=app_font(27, "bold"),
            fg="white",
            bg="#171044"
        ).pack(anchor="w", pady=(8, 0))

        tk.Label(
            banner_content,
            text="PREPARE  •  PRACTICE  •  EXCEL",
            font=app_font(11, "bold"),
            fg="#C4B5FD",
            bg="#171044"
        ).pack(anchor="w", pady=5)
    # =========================================
    # =========================================
# PREMIUM NEON SEARCH BAR
# =========================================

    search_var = tk.StringVar()

# Main search container
    search_frame = tk.Frame(
        page,
        bg=BG
    )

    search_frame.pack(
        fill="x",
        pady=(0, 20)
    )

# Outer neon border
    search_border = tk.Frame(
        search_frame,
        bg="#7950E8",
        padx=2,
        pady=2
    )

    search_border.pack(
        fill="x",
        padx=5
    )

# Inner search background
    search_inner = tk.Frame(
        search_border,
        bg=CARD
    )

    search_inner.pack(
        fill="x"
    )

# Search icon
    search_icon = search_icon_widget(
        search_inner,
        CARD,
        "#35E8FF",
        26
    )

    search_icon.pack(
        side="left",
        padx=(15, 8)
    )

# Search input
    search_box = tk.Entry(
        search_inner,
        textvariable=search_var,
        font=app_font(11),
        bg=CARD,
        fg=WHITE,
        insertbackground="#35E8FF",
        relief="flat",
        bd=0
    )

    search_box.pack(
        side="left",
        fill="x",
        expand=True,
        ipady=13,
        padx=(5, 10)
    )

# Placeholder
    placeholder = "Search subjects..."

    search_box.insert(0, placeholder)
    search_box.config(fg=MUTED)

    def search_focus_in(event):

        if search_box.get() == placeholder:
            search_box.delete(0, "end")
            search_box.config(fg=WHITE)

        search_border.config(bg="#35E8FF")

    def search_focus_out(event):

        if not search_box.get().strip():
            search_box.delete(0, "end")
            search_box.insert(0, placeholder)
            search_box.config(fg=MUTED)

        search_border.config(bg="#7950E8")

    search_box.bind("<FocusIn>", search_focus_in)
    search_box.bind("<FocusOut>", search_focus_out)

    # Search border hover effect
    def search_enter(event):
        search_border.config(bg="#35E8FF")

    def search_leave(event):
        try:
            if page.focus_get() != search_box:
                search_border.config(bg="#7950E8")
        except tk.TclError:
            pass

    search_border.bind("<Enter>", search_enter)
    search_border.bind("<Leave>", search_leave)
    search_inner.bind("<Enter>", search_enter)
    search_inner.bind("<Leave>", search_leave)
    search_icon.bind("<Enter>", search_enter)
    search_icon.bind("<Leave>", search_leave)

    # =========================================
    # SUBJECT CARDS CONTAINER
    # =========================================

    cards_frame = tk.Frame(
        page,
        bg=BG
    )

    cards_frame.pack(
        fill="both",
        expand=True
    )

    

    # =========================================
    # DISPLAY SUBJECT CARDS
    # =========================================

    def display_subjects(*args):

        for widget in cards_frame.winfo_children():
            widget.destroy()

        image_references.clear()

        query = search_var.get().strip().lower()

        if query == placeholder.lower():
            query = ""

        filtered = [
            item for item in subjects
            if query in item[0].lower()
            or query in item[1].lower()
        ]

        if not filtered:

            tk.Label(
                cards_frame,
                text="No subjects found.",
                font=app_font(12),
                fg=MUTED,
                bg=BG
            ).pack(pady=30)

            return

        def bind_glass_hover(widget, card_ref, accent_ref):
            def on_enter(event=None):
                try:
                    card_ref.config(highlightbackground="#35E8FF")
                except Exception:
                    pass

            def on_leave(event=None):
                def verify_leave():
                    try:
                        if not card_ref.winfo_exists():
                            return
                        px, py = card_ref.winfo_pointerxy()
                        x0 = card_ref.winfo_rootx()
                        y0 = card_ref.winfo_rooty()
                        if not (
                            x0 <= px <= x0 + card_ref.winfo_width()
                            and y0 <= py <= y0 + card_ref.winfo_height()
                        ):
                            card_ref.config(highlightbackground=accent_ref)
                    except Exception:
                        pass

                try:
                    card_ref.after(60, verify_leave)
                except Exception:
                    pass

            widget.bind("<Enter>", on_enter, add="+")
            widget.bind("<Leave>", on_leave, add="+")
            for child in widget.winfo_children():
                bind_glass_hover(child, card_ref, accent_ref)

        for index, (name, filename, accent) in enumerate(filtered):

            row = index // 3
            col = index % 3

            
            # =================================
            # PREMIUM ROUNDED SUBJECT CARD
            # =================================

                        # SUBJECT CARD
            card = tk.Frame(
                cards_frame,
                bg=CARD,
                highlightthickness=2,
                highlightbackground=accent,
                width=320,
                height=155
            )

            card.grid(
                row=row,
                column=col,
                padx=4,
                pady=5,
                sticky="nsew"
            )

            card.grid_propagate(False)

            # INNER LAYOUT
            inner = tk.Frame(
                card,
                bg=CARD
            )

            inner.pack(
                fill="both",
                expand=True,
                padx=7,
                pady=7
            )

            # SUBJECT IMAGE
            image_path = os.path.join(
                cover_folder,
                filename + ".png"
            )

            subject_image = load_cover(
                image_path,
                125
            )

            if subject_image:

                image_references.append(subject_image)

                img_label = tk.Label(
                    inner,
                    image=subject_image,
                    bg=CARD,
                    bd=0
                )

            else:

                img_label = tk.Canvas(
                    inner,
                    width=125,
                    height=125,
                    bg=CARD,
                    highlightthickness=0,
                    bd=0
                )

                img_label.create_polygon(
                    rounded_points(2, 2, 123, 123, 22),
                    smooth=True,
                    splinesteps=30,
                    fill="#1E2A45" if current_theme != "light" else "#E2E8F0",
                    outline=accent,
                    width=2
                )

                img_label.create_text(
                    62, 50,
                    text="".join(
                        part[0] for part in name.split()[:2]
                    ).upper(),
                    fill="#FFFFFF" if current_theme != "light" else "#172033",
                    font=app_font(22, "bold")
                )

                img_label.create_text(
                    62, 86,
                    text="PRACTICE QUIZ",
                    fill=accent,
                    font=app_font(8, "bold")
                )

            img_label.pack(
                side="left",
                padx=(0, 12)
            )

            # SUBJECT DETAILS
            details = tk.Frame(
                inner,
                bg=CARD
            )

            details.pack(
                side="left",
                fill="both",
                expand=True
            )

            tk.Label(
                details,
                text=name,
                font=app_font(10, "bold"),
                fg=WHITE,
                bg=CARD,
                wraplength=155,
                justify="left"
            ).pack(
                anchor="w",
                pady=(12, 12)
            )

            total_quiz_questions = quiz_counts.get(
                name.strip().lower(), 0
            )

            tk.Label(
                details,
                text=(
                    f"{total_quiz_questions} QUESTIONS  •  FORM 1 - 4"
                    if total_quiz_questions > 0
                    else "FORM 1 - FORM 4  •  QUIZ"
                ),
                font=app_font(8, "bold"),
                fg="#35E8FF",
                bg=CARD
            ).pack(anchor="w", pady=(0, 10))

            tk.Button(
                details,
                text="START PRACTICE  →",
                command=lambda s=name: open_subject(s),
                bg=accent,
                fg="white",
                activebackground=PURPLE,
                activeforeground="white",
                relief="flat",
                font=app_font(8, "bold"),
                cursor="hand2",
                padx=8,
                pady=7
            ).pack(anchor="w")

            bind_glass_hover(card, card, accent)

        for col in range(3):
            cards_frame.columnconfigure(
                col,
                weight=1
            )

        update_scroll()

    # =========================================
    # SEARCH
    # =========================================

    search_var.trace_add(
        "write",
        display_subjects
    )

    display_subjects()

    search_box.focus_set()

   
# =========================================================
# END OF PREMIUM PRACTICE EXAMS CENTER
# =========================================================


    # =========================================
    # NECTA PREMIUM NEON SHINE BUTTON V2
    # =========================================

def glowing_button(parent, text, command,
                       width=210, color="#7950E8"):

        height = 48
        radius = 16

        try:
            parent_bg = parent.cget("bg")
        except Exception:
            parent_bg = BG

        button = tk.Canvas(
            parent,
            width=width,
            height=height,
            bg=parent_bg,
            highlightthickness=0,
            bd=0,
            cursor="hand2"
        )

        def lighten(hex_color, amount=0.18):
            try:
                value = hex_color.lstrip("#")
                red = int(value[0:2], 16)
                green = int(value[2:4], 16)
                blue = int(value[4:6], 16)
                red = min(255, int(red + (255 - red) * amount))
                green = min(255, int(green + (255 - green) * amount))
                blue = min(255, int(blue + (255 - blue) * amount))
                return f"#{red:02X}{green:02X}{blue:02X}"
            except Exception:
                return hex_color

        hover_color = lighten(color)

        # Smooth rounded button shape (no shine, no neon glow)
        shape = button.create_polygon(
            rounded_points(1, 1, width - 1, height - 1, radius),
            smooth=True,
            splinesteps=24,
            fill=color,
            outline=lighten(color, 0.25),
            width=1
        )

        # Button text
        label = button.create_text(
            width / 2,
            height / 2,
            text=text,
            fill="white",
            font=("Segoe UI", 10, "bold")
        )

        for item in (shape, label):
            button.tag_bind(
                item,
                "<Button-1>",
                lambda event: command()
            )

        button.bind(
            "<Enter>",
            lambda event: button.itemconfig(shape, fill=hover_color)
        )
        button.bind(
            "<Leave>",
            lambda event: button.itemconfig(shape, fill=color)
        )

        return button


    # OPEN FORM SELECTION
def open_subject(subject):

    global current_page

    current_page = "Practice Exams"

    clear_content()
    create_header(f"PRACTICE EXAMS  •  {subject.upper()}")

    form_counts = {}

    try:
        for row in get_quiz_subject_summary():
            if str(row["subject"]).strip().lower() == subject.strip().lower():
                form_counts[int(row["form_level"])] = int(
                    row["total_questions"] or 0
                )
    except Exception:
        form_counts = {}

    attempt_counts = {}

    if current_student:
        try:
            for row in get_student_quiz_results(
                current_student["student_id"],
                limit=200
            ):
                if str(row["subject"]).strip().lower() == subject.strip().lower():
                    level = int(row["form_level"])
                    attempt_counts[level] = attempt_counts.get(level, 0) + 1
        except Exception:
            attempt_counts = {}

    tk.Label(
        content_area,
        text=subject,
        font=app_font(24, "bold"),
        fg=WHITE,
        bg=BG
    ).pack(anchor="w", padx=30, pady=(25, 5))

    tk.Label(
        content_area,
        text="Choose your class level, answer the quiz questions and get instant marks.",
        font=app_font(11),
        fg=MUTED,
        bg=BG
    ).pack(anchor="w", padx=30, pady=(0, 22))

    form_container = tk.Frame(content_area, bg=BG)
    form_container.pack(fill="x", padx=30)

    form_accents = {
        1: "#7950E8",
        2: "#2389FF",
        3: "#16A34A",
        4: "#F3980B"
    }

    form_container.columnconfigure(0, weight=1)
    form_container.columnconfigure(1, weight=1)

    for i in range(1, 5):

        accent = form_accents[i]
        count = form_counts.get(i, 0)
        tries = attempt_counts.get(i, 0)

        if count > 0:
            subtitle = f"{count} questions  •  {tries} attempt(s)"
        else:
            subtitle = "No questions yet"

        card = tk.Canvas(
            form_container,
            width=380,
            height=104,
            bg=BG,
            highlightthickness=0,
            bd=0,
            cursor="hand2"
        )

        def draw_form_card(
            canvas_item=card,
            accent_color=accent,
            level=i,
            subt=subtitle,
            has_questions=count > 0,
            hover=False
        ):
            try:
                canvas_item.delete("all")

                width = max(canvas_item.winfo_width(), 380)
                height = 104

                if hover:
                    fill_color = "#232F4B" if current_theme != "light" else "#EEF2FF"
                else:
                    fill_color = CARD

                canvas_item.create_polygon(
                    rounded_points(2, 2, width - 2, height - 3, 20),
                    smooth=True,
                    splinesteps=30,
                    fill=fill_color,
                    outline=accent_color,
                    width=3 if hover else 2
                )

                canvas_item.create_text(
                    34, 35,
                    text=f"FORM {level}",
                    anchor="w",
                    fill=WHITE,
                    font=app_font(18, "bold")
                )

                canvas_item.create_text(
                    34, 68,
                    text=subt,
                    anchor="w",
                    fill="#35E8FF" if has_questions else MUTED,
                    font=app_font(9, "bold")
                )

                canvas_item.create_text(
                    width - 40, 52,
                    text="→",
                    fill=accent_color,
                    font=app_font(22, "bold")
                )
            except tk.TclError:
                pass

        card.bind(
            "<Configure>",
            lambda e, c=card, draw=draw_form_card: draw(c)
        )
        card.bind(
            "<Enter>",
            lambda e, c=card, draw=draw_form_card: draw(c, hover=True)
        )
        card.bind(
            "<Leave>",
            lambda e, c=card, draw=draw_form_card: draw(c)
        )
        card.bind(
            "<Button-1>",
            lambda e, level=i: show_form_exams(subject, level)
        )

        card.grid(
            row=(i - 1) // 2,
            column=(i - 1) % 2,
            sticky="ew",
            padx=8,
            pady=10
        )

        draw_form_card(card)

    back_btn = glowing_button(
        content_area,
        text="← BACK TO SUBJECTS",
        command=show_practice_exams,
        width=210,
        color="#7950E8"
    )

    back_btn.pack(
        anchor="w",
        padx=30,
        pady=25
    )

   # =====================================
# FORM EXAMINATION PAGE
# =====================================

def show_form_exams(subject, form):

    global current_page

    if current_student is None:
        show_student_login()
        return

    current_page = "Practice Exams"

    clear_content()
    create_header(f"QUIZ  •  {subject.upper()}  •  FORM {form}")

    questions = []

    try:
        questions = get_quiz_questions(subject, form)
    except Exception:
        questions = []

    main = tk.Frame(content_area, bg=BG)
    main.pack(fill="both", expand=True, padx=22, pady=(10, 0))

    page_canvas = tk.Canvas(
        main,
        bg=BG,
        highlightthickness=0
    )

    scrollbar = tb.Scrollbar(
        main,
        orient="vertical",
        command=page_canvas.yview,
        bootstyle="info-round"
    )

    page_canvas.configure(yscrollcommand=scrollbar.set)
    scrollbar.pack(side="right", fill="y")
    page_canvas.pack(side="left", fill="both", expand=True)

    bind_scrollable_canvas(main, page_canvas)

    page = tk.Frame(page_canvas, bg=BG)
    window_id = page_canvas.create_window(
        (0, 0),
        window=page,
        anchor="nw"
    )

    def update_scroll(event=None):
        try:
            page_canvas.configure(scrollregion=page_canvas.bbox("all"))
        except tk.TclError:
            pass

    def resize_page(event):
        try:
            page_canvas.itemconfigure(window_id, width=event.width)
        except tk.TclError:
            pass

    def scroll_top():
        try:
            page_canvas.yview_moveto(0)
            update_scroll()
        except tk.TclError:
            pass

    page.bind("<Configure>", update_scroll)
    page_canvas.bind("<Configure>", resize_page)

    def clear_page():
        for child in page.winfo_children():
            child.destroy()

    # =====================================
    # EMPTY STATE
    # =====================================

    if not questions:

        empty_card = tk.Frame(
            page,
            bg=CARD,
            highlightthickness=2,
            highlightbackground="#7950E8"
        )
        empty_card.pack(fill="x", padx=10, pady=(20, 15))

        tk.Label(
            empty_card,
            text="📝",
            font=("Segoe UI Emoji", 40),
            fg="#35E8FF",
            bg=CARD
        ).pack(pady=(30, 8))

        tk.Label(
            empty_card,
            text="NO QUIZ QUESTIONS YET",
            font=app_font(18, "bold"),
            fg=WHITE,
            bg=CARD
        ).pack()

        tk.Label(
            empty_card,
            text=(
                f"Admin has not added quiz questions for {subject} - Form {form} yet.\n"
                "Once the admin adds questions, they will appear here automatically."
            ),
            font=app_font(11),
            fg=MUTED,
            bg=CARD,
            justify="center"
        ).pack(pady=(10, 28), padx=20)

        buttons_row = tk.Frame(page, bg=BG)
        buttons_row.pack(anchor="w", padx=10, pady=(4, 24))

        glowing_button(
            buttons_row,
            text="← BACK TO FORMS",
            command=lambda: open_subject(subject),
            width=200,
            color="#168FC5"
        ).pack(side="left", padx=(0, 12))

        glowing_button(
            buttons_row,
            text="← ALL SUBJECTS",
            command=show_practice_exams,
            width=200,
            color="#7950E8"
        ).pack(side="left")

        page.after(120, update_scroll)
        return

    # =====================================
    # QUIZ SESSION STATE
    # =====================================

    student_id = current_student["student_id"]

    option_keys = ["A", "B", "C", "D"]
    option_fields = ["option_a", "option_b", "option_c", "option_d"]

    state = {
        "index": 0,
        "answers": [None] * len(questions),
        "result_saved": False,
        "score": 0,
        "started_at": time.time()
    }

    def correct_key(question):
        return str(question.get("correct_option") or "").strip().upper()[:1]

    def grade_of(percentage):
        if percentage >= 75:
            return "A", "#22C55E"
        if percentage >= 65:
            return "B", "#84CC16"
        if percentage >= 45:
            return "C", "#F59E0B"
        if percentage >= 30:
            return "D", "#F97316"
        return "F", "#EF4444"

    def option_text_of(question, key):
        for option_key, field in zip(option_keys, option_fields):
            if option_key == key:
                return str(question.get(field) or "")
        return ""

    # =====================================
    # QUESTION VIEW
    # =====================================

    def render_question():

        clear_page()

        idx = state["index"]
        question = questions[idx]
        total = len(questions)
        progress_ratio = (idx + 1) / total

        # TOP ROW
        top = tk.Frame(page, bg=BG)
        top.pack(fill="x", padx=6, pady=(4, 12))

        glowing_button(
            top,
            text="← FORMS",
            command=lambda: open_subject(subject),
            width=140,
            color="#168FC5"
        ).pack(side="left")

        tk.Label(
            top,
            text=f"QUESTION {idx + 1} OF {total}",
            font=app_font(12, "bold"),
            fg="#35E8FF",
            bg=BG
        ).pack(side="right", padx=8)

        # PROGRESS BAR
        bar = tk.Canvas(
            page,
            height=18,
            bg=BG,
            highlightthickness=0
        )
        bar.pack(fill="x", padx=6, pady=(0, 16))

        def draw_progress(event=None):
            try:
                bar.delete("all")
                width = max(bar.winfo_width(), 200)
                track = "#1E293B" if current_theme != "light" else "#E2E8F0"
                bar.create_polygon(
                    rounded_points(0, 3, width, 15, 6),
                    smooth=True,
                    fill=track,
                    outline=""
                )
                fill_width = max(20, width * progress_ratio)
                bar.create_polygon(
                    rounded_points(0, 3, fill_width, 15, 6),
                    smooth=True,
                    fill="#7950E8",
                    outline=""
                )
                bar.create_line(
                    8, 6,
                    max(12, fill_width - 8), 6,
                    fill="#C4B5FD",
                    width=2,
                    capstyle="round"
                )
            except tk.TclError:
                pass

        bar.bind("<Configure>", draw_progress)

        # QUESTION CARD
        q_card = tk.Frame(
            page,
            bg=CARD,
            highlightthickness=2,
            highlightbackground="#7950E8"
        )
        q_card.pack(fill="x", padx=6, pady=(0, 16))

        tk.Label(
            q_card,
            text=f"{subject.upper()}  •  FORM {form}  •  QUESTION {idx + 1}",
            font=app_font(9, "bold"),
            fg="#A78BFA",
            bg=CARD
        ).pack(anchor="w", padx=24, pady=(18, 6))

        tk.Label(
            q_card,
            text=str(question.get("question") or ""),
            font=app_font(13, "bold"),
            fg=WHITE,
            bg=CARD,
            wraplength=860,
            justify="left"
        ).pack(anchor="w", padx=24, pady=(0, 20))

        option_widgets = {}

        def refresh_option_styles():
            selected = state["answers"][idx]

            for key, widgets in option_widgets.items():
                frame, badge, text_label = widgets
                is_selected = (selected == key)

                try:
                    if is_selected:
                        selected_bg = (
                            "#23345C"
                            if current_theme != "light"
                            else "#EDE9FE"
                        )
                        frame.config(
                            bg=selected_bg,
                            highlightbackground="#35E8FF",
                            highlightthickness=2
                        )
                        badge.config(bg="#7950E8", fg="white")
                        text_label.config(bg=selected_bg, fg=WHITE)
                    else:
                        frame.config(
                            bg=CARD,
                            highlightbackground=(
                                "#334155"
                                if current_theme != "light"
                                else "#CBD5E1"
                            ),
                            highlightthickness=1
                        )
                        badge.config(
                            bg="#1E293B" if current_theme != "light" else "#E2E8F0",
                            fg="#C4B5FD" if current_theme != "light" else "#6D28D9"
                        )
                        text_label.config(bg=CARD, fg=WHITE)
                except tk.TclError:
                    pass

        def select_option(key):
            state["answers"][idx] = key
            refresh_option_styles()
            try:
                hint_label.config(
                    text="Answer selected ✓  You can change it before continuing.",
                    fg="#22C55E"
                )
            except Exception:
                pass

        for key, field in zip(option_keys, option_fields):

            frame = tk.Frame(
                page,
                bg=CARD,
                highlightthickness=1,
                highlightbackground="#334155",
                cursor="hand2"
            )
            frame.pack(fill="x", padx=8, pady=5)

            badge = tk.Label(
                frame,
                text=key,
                font=app_font(13, "bold"),
                width=4,
                fg="#C4B5FD",
                bg="#1E293B"
            )
            badge.pack(side="left", padx=(10, 8), pady=8)

            text_label = tk.Label(
                frame,
                text=str(question.get(field) or ""),
                font=app_font(11),
                fg=WHITE,
                bg=CARD,
                wraplength=780,
                justify="left",
                anchor="w"
            )
            text_label.pack(
                side="left",
                fill="x",
                expand=True,
                padx=(0, 12),
                pady=11
            )

            option_widgets[key] = (frame, badge, text_label)

            def on_option_enter(event, k=key):
                if state["answers"][idx] != k:
                    try:
                        option_widgets[k][0].config(
                            highlightbackground="#A78BFA",
                            highlightthickness=2
                        )
                    except tk.TclError:
                        pass

            def on_option_leave(event):
                refresh_option_styles()

            for widget in (frame, badge, text_label):
                widget.bind(
                    "<Button-1>",
                    lambda e, k=key: select_option(k)
                )
                widget.bind("<Enter>", on_option_enter)
                widget.bind("<Leave>", on_option_leave)

        refresh_option_styles()

        hint_label = tk.Label(
            page,
            text=(
                "Select one option, then continue."
                if state["answers"][idx] is None
                else "Answer selected ✓  You can change it before continuing."
            ),
            font=app_font(9, "bold"),
            fg=MUTED if state["answers"][idx] is None else "#22C55E",
            bg=BG
        )
        hint_label.pack(anchor="w", padx=10, pady=(10, 2))

        # NAVIGATION
        nav = tk.Frame(page, bg=BG)
        nav.pack(fill="x", padx=6, pady=(8, 10))

        def go_previous():
            if state["index"] > 0:
                state["index"] -= 1
                render_question()
                scroll_top()

        def go_next():
            if state["index"] < len(questions) - 1:
                state["index"] += 1
                render_question()
                scroll_top()
            else:
                submit_quiz()

        if idx > 0:
            glowing_button(
                nav,
                text="← PREVIOUS",
                command=go_previous,
                width=170,
                color="#3B4A6B"
            ).pack(side="left")

        is_last = (idx == len(questions) - 1)

        glowing_button(
            nav,
            text="SUBMIT QUIZ  ✓" if is_last else "NEXT QUESTION  →",
            command=go_next,
            width=220,
            color="#16A34A" if is_last else "#7950E8"
        ).pack(side="right")

        tk.Frame(page, bg=BG, height=24).pack()

        page.after(60, draw_progress)
        page.after(120, update_scroll)

    def submit_quiz():

        unanswered = sum(
            1 for answer in state["answers"] if answer is None
        )

        if unanswered > 0:
            if not messagebox.askyesno(
                "Submit Quiz",
                f"You have {unanswered} unanswered question(s).\n"
                "Are you sure you want to submit the quiz?"
            ):
                return

        score = 0

        for i, question in enumerate(questions):
            if state["answers"][i] == correct_key(question):
                score += 1

        state["score"] = score

        if not state["result_saved"]:
            try:
                save_quiz_result(
                    student_id,
                    subject,
                    form,
                    score,
                    len(questions)
                )
                state["result_saved"] = True
            except Exception as error:
                print("QUIZ RESULT SAVE ERROR:", error)

        render_results()

    # =====================================
    # RESULT VIEW
    # =====================================

    def render_results():

        clear_page()

        total = len(questions)
        score = state["score"]
        percentage = round(score / total * 100, 1) if total else 0
        grade, grade_color = grade_of(percentage)
        unanswered = sum(
            1 for answer in state["answers"] if answer is None
        )
        wrong = total - score - unanswered
        elapsed = int(time.time() - state["started_at"])
        minutes, seconds = divmod(max(0, elapsed), 60)

        result_card = tk.Frame(
            page,
            bg=CARD,
            highlightthickness=2,
            highlightbackground=grade_color
        )
        result_card.pack(fill="x", padx=6, pady=(10, 16))

        tk.Label(
            result_card,
            text="QUIZ COMPLETED",
            font=app_font(10, "bold"),
            fg="#35E8FF",
            bg=CARD
        ).pack(pady=(20, 2))

        tk.Label(
            result_card,
            text=str(subject).upper(),
            font=app_font(17, "bold"),
            fg=WHITE,
            bg=CARD
        ).pack()

        tk.Label(
            result_card,
            text=f"FORM {form}  •  {total} QUESTIONS  •  {minutes:02}:{seconds:02}",
            font=app_font(9, "bold"),
            fg=MUTED,
            bg=CARD
        ).pack(pady=(2, 10))

        tk.Label(
            result_card,
            text=f"{percentage:.1f}%",
            font=("Segoe UI", 42, "bold"),
            fg=grade_color,
            bg=CARD
        ).pack()

        tk.Label(
            result_card,
            text=f"SCORE:  {score} / {total}        GRADE:  {grade}",
            font=app_font(13, "bold"),
            fg=WHITE,
            bg=CARD
        ).pack(pady=(2, 6))

        chips = tk.Frame(result_card, bg=CARD)
        chips.pack(pady=(2, 6))

        for chip_text, chip_color in [
            (f"✓ CORRECT  {score}", "#22C55E"),
            (f"✕ WRONG  {wrong}", "#EF4444"),
            (f"— SKIPPED  {unanswered}", "#94A3B8")
        ]:
            tk.Label(
                chips,
                text=chip_text,
                font=app_font(9, "bold"),
                fg=chip_color,
                bg=CARD,
                highlightthickness=1,
                highlightbackground=chip_color,
                padx=12,
                pady=6
            ).pack(side="left", padx=6)

        tk.Label(
            result_card,
            text="✓ Result saved to My Results",
            font=app_font(9, "bold"),
            fg="#22C55E",
            bg=CARD
        ).pack(pady=(12, 20))

        actions = tk.Frame(page, bg=BG)
        actions.pack(fill="x", padx=6, pady=(0, 18))

        def try_again():
            state["index"] = 0
            state["answers"] = [None] * len(questions)
            state["result_saved"] = False
            state["score"] = 0
            state["started_at"] = time.time()
            render_question()
            scroll_top()

        glowing_button(
            actions,
            text="⟳  TRY AGAIN",
            command=try_again,
            width=170,
            color="#7950E8"
        ).pack(side="left", padx=(0, 10))

        glowing_button(
            actions,
            text="← BACK TO FORMS",
            command=lambda: open_subject(subject),
            width=200,
            color="#168FC5"
        ).pack(side="left", padx=(0, 10))

        glowing_button(
            actions,
            text="📊  MY RESULTS",
            command=show_my_results,
            width=180,
            color="#16A34A"
        ).pack(side="left")

        # ANSWER REVIEW
        tk.Label(
            page,
            text="ANSWER REVIEW",
            font=app_font(14, "bold"),
            fg=WHITE,
            bg=BG
        ).pack(anchor="w", padx=8, pady=(8, 8))

        for i, question in enumerate(questions):
            user_answer = state["answers"][i]
            correct = correct_key(question)
            is_correct = (user_answer == correct)

            review_card = tk.Frame(
                page,
                bg=CARD,
                highlightthickness=1,
                highlightbackground="#22C55E" if is_correct else "#EF4444"
            )
            review_card.pack(fill="x", padx=6, pady=5)

            tk.Label(
                review_card,
                text=f"QUESTION {i + 1}   {'✓ CORRECT' if is_correct else '✕ WRONG'}",
                font=app_font(9, "bold"),
                fg="#22C55E" if is_correct else "#EF4444",
                bg=CARD
            ).pack(anchor="w", padx=18, pady=(12, 3))

            tk.Label(
                review_card,
                text=str(question.get("question") or ""),
                font=app_font(11, "bold"),
                fg=WHITE,
                bg=CARD,
                wraplength=840,
                justify="left"
            ).pack(anchor="w", padx=18, pady=(0, 6))

            if user_answer is None:
                answer_line = "Your answer:  — not answered"
                answer_color = "#94A3B8"
            else:
                answer_line = (
                    f"Your answer:  {user_answer}. "
                    f"{option_text_of(question, user_answer)}"
                )
                answer_color = "#22C55E" if is_correct else "#F87171"

            tk.Label(
                review_card,
                text=answer_line,
                font=app_font(10, "bold"),
                fg=answer_color,
                bg=CARD,
                wraplength=840,
                justify="left"
            ).pack(anchor="w", padx=18, pady=2)

            tk.Label(
                review_card,
                text=(
                    f"Correct answer:  {correct}. "
                    f"{option_text_of(question, correct)}"
                ),
                font=app_font(10, "bold"),
                fg="#4ADE80",
                bg=CARD,
                wraplength=840,
                justify="left"
            ).pack(anchor="w", padx=18, pady=(2, 4))

            explanation = str(question.get("explanation") or "").strip()

            if explanation:
                tk.Label(
                    review_card,
                    text=f"💡 {explanation}",
                    font=app_font(9),
                    fg=MUTED,
                    bg=CARD,
                    wraplength=840,
                    justify="left"
                ).pack(anchor="w", padx=18, pady=(2, 12))
            else:
                tk.Frame(review_card, bg=CARD, height=8).pack()

        # PREVIOUS ATTEMPTS
        history = []

        try:
            history = [
                row for row in get_student_quiz_results(student_id, limit=200)
                if str(row["subject"]).strip().lower() == subject.strip().lower()
                and int(row["form_level"]) == int(form)
            ]
        except Exception:
            history = []

        tk.Label(
            page,
            text="YOUR ATTEMPTS — THIS QUIZ",
            font=app_font(13, "bold"),
            fg=WHITE,
            bg=BG
        ).pack(anchor="w", padx=8, pady=(22, 8))

        if not history:
            tk.Label(
                page,
                text="No attempts recorded yet.",
                font=app_font(10),
                fg=MUTED,
                bg=BG
            ).pack(anchor="w", padx=10, pady=6)
        else:
            for attempt in history[:8]:
                row_card = tk.Frame(page, bg=CARD, highlightthickness=1, highlightbackground="#334155")
                row_card.pack(fill="x", padx=6, pady=4)
                tk.Label(
                    row_card,
                    text=f'{attempt["date_taken"]}',
                    font=app_font(9, "bold"),
                    fg=MUTED,
                    bg=CARD
                ).pack(side="left", padx=16, pady=10)
                tk.Label(
                    row_card,
                    text=f'{attempt["score"]} / {attempt["total"]}   •   {attempt["percentage"]}%',
                    font=app_font(10, "bold"),
                    fg="#35E8FF",
                    bg=CARD
                ).pack(side="right", padx=16, pady=10)

        tk.Frame(page, bg=BG, height=28).pack()

        page.after(80, update_scroll)
        scroll_top()

    render_question()

def open_role_dashboard():

    if current_student is not None:
        show_dashboard()

    elif current_admin_username is not None:
        show_dashboard()


def show_notifications():
    global current_page

    if current_student is None:
        return

    current_page = "Notifications"

    student_id = current_student["student_id"]

    try:
        notifications = get_student_notifications(student_id)
    except Exception:
        notifications = []

    unread_count = sum(1 for item in notifications if not item.get("is_read"))

    clear_content()
    create_header("NOTIFICATIONS")

    try:
        set_active_sidebar(None)
    except Exception:
        pass

    outer = tk.Frame(content_area, bg=BG)
    outer.pack(fill="both", expand=True, padx=30, pady=(18, 10))

    title_row = tk.Frame(outer, bg=BG)
    title_row.pack(fill="x")

    tk.Label(
        title_row,
        text="🔔  NOTIFICATION CENTER",
        font=app_font(17, "bold"),
        fg=WHITE,
        bg=BG
    ).pack(side="left")

    summary_text = (
        f"{unread_count} unread  •  {len(notifications)} total"
        if notifications else "No notifications"
    )

    tk.Label(
        title_row,
        text=summary_text,
        font=app_font(10, "bold"),
        fg="#35E8FF",
        bg=BG
    ).pack(side="right")

    def mark_all_read_action():
        try:
            mark_all_notifications_read(student_id)
            update_notification_badge()
        except Exception as error:
            messagebox.showerror("Notifications", str(error))
            return
        show_notifications()

    def clear_read_action():
        if not messagebox.askyesno(
            "Clear Read Notifications",
            "Delete all notifications you have already read?"
        ):
            return
        try:
            delete_read_notifications(student_id)
            update_notification_badge()
        except Exception as error:
            messagebox.showerror("Notifications", str(error))
            return
        show_notifications()

    def clear_all_action():
        if not messagebox.askyesno(
            "Clear All Notifications",
            "Delete all notifications? This cannot be undone."
        ):
            return
        try:
            clear_student_notifications(student_id)
            update_notification_badge()
        except Exception as error:
            messagebox.showerror("Notifications", str(error))
            return
        show_notifications()

    actions = tk.Frame(outer, bg=BG)
    actions.pack(fill="x", pady=(12, 12))

    for text, command, color in (
        ("✓  MARK ALL READ", mark_all_read_action, "#1F7A4D"),
        ("🧹  CLEAR READ", clear_read_action, "#3B4A6B"),
        ("🗑  CLEAR ALL", clear_all_action, "#B02A44"),
    ):
        glowing_button(
            actions,
            text,
            command,
            width=205,
            color=color
        ).pack(side="left", padx=(0, 10))

    list_holder = tk.Frame(outer, bg=BG)
    list_holder.pack(fill="both", expand=True)

    page_canvas = tk.Canvas(
        list_holder,
        bg=BG,
        highlightthickness=0,
        bd=0
    )
    page_canvas.pack(side="left", fill="both", expand=True)

    scrollbar = tb.Scrollbar(
        list_holder,
        orient="vertical",
        command=page_canvas.yview,
        bootstyle="info-round"
    )
    scrollbar.pack(side="right", fill="y", padx=(8, 0))
    page_canvas.configure(yscrollcommand=scrollbar.set)

    page = tk.Frame(page_canvas, bg=BG)
    page_window = page_canvas.create_window(
        (0, 0),
        window=page,
        anchor="nw"
    )

    def update_scroll(event=None):
        page_canvas.configure(scrollregion=page_canvas.bbox("all"))

    def resize_page(event):
        page_canvas.itemconfigure(page_window, width=max(1, event.width))
        update_scroll()

    page.bind("<Configure>", update_scroll)
    page_canvas.bind("<Configure>", resize_page)
    bind_scrollable_canvas(list_holder, page_canvas)

    unread_bg = "#EAF0FF" if current_theme == "light" else "#243550"
    read_bg = CARD
    read_border = "#CBD5E1" if current_theme == "light" else "#2D3B52"

    if not notifications:
        empty_card, empty_card_inner = rounded_panel(
            page,
            bg=CARD,
            radius=18,
            border=PREMIUM_BORDER,
            pad=10
        )
        empty_card.pack(fill="x", padx=4, pady=12)

        tk.Label(
            empty_card_inner,
            text="🔔",
            font=("Segoe UI Emoji", 34),
            bg=CARD,
            fg="#35E8FF"
        ).pack(pady=(24, 6))

        tk.Label(
            empty_card_inner,
            text="NO NOTIFICATIONS YET",
            font=app_font(13, "bold"),
            fg=WHITE,
            bg=CARD
        ).pack()

        tk.Label(
            empty_card_inner,
            text="New materials and announcements from the admin will appear here.",
            font=app_font(10),
            fg=MUTED,
            bg=CARD
        ).pack(pady=(4, 24))

    for item in notifications:
        is_unread = not item.get("is_read")
        row_bg = unread_bg if is_unread else read_bg
        row, row_inner = rounded_panel(
            page,
            bg=row_bg,
            radius=16,
            border="#7950E8" if is_unread else read_border,
            pad=12
        )
        row.pack(fill="x", padx=4, pady=5)

        top = tk.Frame(row_inner, bg=row_bg)
        top.pack(fill="x", padx=2)

        tk.Label(
            top,
            text="●" if is_unread else "○",
            font=("Segoe UI", 10, "bold"),
            fg="#35E8FF" if is_unread else "#64748B",
            bg=row_bg
        ).pack(side="left")

        tk.Label(
            top,
            text=item["title"],
            font=app_font(11, "bold"),
            fg=WHITE if is_unread else MUTED,
            bg=row_bg,
            anchor="w"
        ).pack(side="left", padx=(8, 0), fill="x", expand=True)

        status_text = "NEW" if is_unread else "READ"
        status_badge = tk.Canvas(
            top,
            width=58,
            height=24,
            bg=row_bg,
            highlightthickness=0,
            bd=0
        )
        status_badge.create_polygon(
            rounded_points(1, 1, 57, 23, 11),
            smooth=True,
            splinesteps=24,
            fill="#7950E8" if is_unread else "#64748B",
            outline=""
        )
        status_badge.create_text(
            29, 12,
            text=status_text,
            fill="#FFFFFF",
            font=("Segoe UI", 8, "bold")
        )
        status_badge.pack(side="right", padx=(8, 0))

        tk.Label(
            row_inner,
            text=item["message"],
            font=app_font(10),
            fg=WHITE if is_unread else MUTED,
            bg=row_bg,
            justify="left",
            wraplength=760,
            anchor="w"
        ).pack(fill="x", padx=(22, 2), pady=(4, 0))

        bottom = tk.Frame(row_inner, bg=row_bg)
        bottom.pack(fill="x", padx=(22, 2), pady=(8, 0))

        tk.Label(
            bottom,
            text=item.get("created_at", ""),
            font=("Segoe UI", 8),
            fg="#7C8EAE" if current_theme != "light" else "#64748B",
            bg=row_bg
        ).pack(side="left")

        def delete_action(notification_id=item["id"]):
            try:
                delete_notification(notification_id, student_id)
                update_notification_badge()
            except Exception as error:
                messagebox.showerror("Notifications", str(error))
                return
            show_notifications()

        def mark_read_action(notification_id=item["id"]):
            try:
                mark_notification_read(notification_id, student_id)
                update_notification_badge()
            except Exception as error:
                messagebox.showerror("Notifications", str(error))
                return
            show_notifications()

        RoundedPlayerButton(
            bottom,
            text="✕  DELETE",
            command=delete_action,
            bg_color="#7A2438",
            hover_color="#A63855",
            radius=12,
            width=112,
            height=30,
            font=app_font(8, "bold")
        ).pack(side="right")

        if is_unread:
            RoundedPlayerButton(
                bottom,
                text="✓  MARK AS READ",
                command=mark_read_action,
                bg_color="#1F7A4D",
                hover_color="#2A9A61",
                radius=12,
                width=150,
                height=30,
                font=app_font(8, "bold")
            ).pack(side="right", padx=(0, 8))

    tk.Frame(page, bg=BG, height=24).pack()

    page.after(100, update_scroll)
    update_notification_badge()


# =====================================
# NECTA BOX PRO - NAVIGATION
# =====================================

sidebar_button("Dashboard", open_role_dashboard)

sidebar_button("Profile", show_profile)

sidebar_button(
    "Exams / Past Papers",
    lambda: show_resources("Exams / Past Papers", "exam")
)

sidebar_button(
    "Notes",
    lambda: show_resources("Notes", "note")
)

sidebar_button(
    "Videos",
    lambda: show_resources("Videos", "video")
)

sidebar_button(
    "Notifications",
    show_notifications
)

sidebar_button(
    "Favourites",
    lambda: show_resources("Favourites", "favourite")
)

sidebar_button(
    "Practice Exams",
    show_practice_exams
)

sidebar_button(
    "My Results",
    show_my_results
)

sidebar_button(
    "Settings",
    show_settings
)

sidebar_button(
    "Admin Panel",
    show_admin
)

# Set Dashboard as the initial active page
set_active_sidebar("Dashboard")
update_sidebar_access(None)


# =====================================
# START APPLICATION
# =====================================


# ==================================================
# NECTA BOX PRO V4.0 - PREMIUM ANIMATED SPLASH SCREEN
# 10 SECONDS + NEON SHINE + HONEYCOMB TRANSITION
# ==================================================

BG_SPLASH = "#080D1B"

splash = tk.Frame(app, bg=BG_SPLASH)
splash.place(relx=0, rely=0, relwidth=1, relheight=1)

canvas = tk.Canvas(
    splash,
    bg=BG_SPLASH,
    highlightthickness=0
)
canvas.pack(fill="both", expand=True)

# Colour palette
COLORS = [
    "#9B5CFF",
    "#2389FF",
    "#35E8FF",
    "#FF4FC8",
    "#FFD166"
]

# Background decorative glow circles
for x, y, radius, color in [
    (150, 160, 180, "#17113A"),
    (1050, 170, 190, "#101D42"),
    (600, 650, 220, "#1B1038"),
]:
    canvas.create_oval(
        x-radius, y-radius,
        x+radius, y+radius,
        fill=color,
        outline=""
    )

# Decorative hexagon outlines
def draw_hexagon(cx, cy, r, color):
    points = []

    for i in range(6):
        angle = math.radians(60 * i - 30)
        points.extend([
            cx + r * math.cos(angle),
            cy + r * math.sin(angle)
        ])

    return canvas.create_polygon(
        points,
        fill="",
        outline=color,
        width=2
    )


for i in range(18):
    x = random.randint(30, 1170)
    y = random.randint(30, 690)
    r = random.randint(15, 35)

    draw_hexagon(x, y, r, random.choice(COLORS))

# Real app logo (animated) with soft glow rings
for ring, color in [
    (96, "#1E2A55"),
    (84, "#3A2C7A"),
]:
    canvas.create_oval(
        600 - ring, 150 - ring,
        600 + ring, 150 + ring,
        outline=color,
        width=3
    )

splash_logo_photo = get_logo_photo(150, True, master=canvas)
splash_logo_current = [splash_logo_photo]

if splash_logo_photo is not None:
    splash_logo = canvas.create_image(
        600, 150,
        image=splash_logo_photo
    )
else:
    splash_logo = canvas.create_text(
        600, 150,
        text="✦",
        fill="#35E8FF",
        font=("Segoe UI Symbol", 70, "bold")
    )

# Main logo shadow
canvas.create_text(
    603, 258,
    text="NECTA",
    fill="#25144D",
    font=("Segoe UI", 46, "bold")
)

# Main logo
logo = canvas.create_text(
    600, 252,
    text="NECTA",
    fill="#FFFFFF",
    font=("Segoe UI", 46, "bold")
)

# Second logo line
box_logo = canvas.create_text(
    600, 318,
    text="BOX PRO",
    fill="#9B5CFF",
    font=("Segoe UI", 32, "bold")
)

# Version
canvas.create_text(
    600, 368,
    text="V4.0  |  SMART LEARNING PLATFORM",
    fill="#AAB4C8",
    font=("Segoe UI", 12, "bold")
)

# Decorative separator
canvas.create_line(
    430, 405, 770, 405,
    fill="#2389FF",
    width=2
)

# Welcome message
canvas.create_text(
    600, 445,
    text="WELCOME TO THE FUTURE OF LEARNING",
    fill="#35E8FF",
    font=("Segoe UI", 13, "bold")
)

loading_text = canvas.create_text(
    600, 495,
    text="PREPARING YOUR LEARNING EXPERIENCE...",
    fill="#FFFFFF",
    font=("Segoe UI", 10)
)

# Progress bar background
canvas.create_rectangle(
    350, 535, 850, 551,
    fill="#26334A",
    outline=""
)

progress = canvas.create_rectangle(
    350, 535, 350, 551,
    fill="#9B5CFF",
    outline=""
)

# Percentage text
percentage = canvas.create_text(
    600, 575,
    text="0%",
    fill="#FFFFFF",
    font=("Segoe UI", 12, "bold")
)

canvas.create_text(
    600, 650,
    text="LEARN  •  PRACTICE  •  EXCEL",
    fill="#7889A8",
    font=("Segoe UI", 10, "bold")
)

# Moving particles
particles = []

for i in range(65):
    x = random.randint(0, 1200)
    y = random.randint(0, 720)
    size = random.randint(2, 5)
    color = random.choice(COLORS)

    particle = canvas.create_oval(
        x, y, x+size, y+size,
        fill=color,
        outline=""
    )

    particles.append((particle, size))

# Moving shine across logo
shine = canvas.create_line(
    400, 180, 400, 330,
    fill="#35E8FF",
    width=3
)

# Animation settings
start_time = time.perf_counter()
transition_started = False
transition_cells = []
transition_index = 0


# ==========================================
# PREMIUM STUDENT DASHBOARD
# ==========================================

def show_student_dashboard():

    global current_page
    global current_student

    current_page = "Student Dashboard"

    clear_content()

    create_header("STUDENT DASHBOARD")

    if not current_student:
        show_welcome_screen()
        return

    student_name = current_student["full_name"]
    student_id = current_student["student_id"]
    student_class = current_student["class_name"]

    dashboard_frame = tk.Frame(
        content_area,
        bg=BG
    )
    dashboard_frame.pack(
        fill="both",
        expand=True
    )

    canvas = tk.Canvas(
        dashboard_frame,
        bg=BG,
        highlightthickness=0
    )
    canvas.pack(
        fill="both",
        expand=True
    )

    def rounded_rectangle(
        x1, y1, x2, y2,
        radius=20,
        **kwargs
    ):

        points = [
            x1 + radius, y1,
            x2 - radius, y1,
            x2, y1,
            x2, y1 + radius,
            x2, y2 - radius,
            x2, y2,
            x2 - radius, y2,
            x1 + radius, y2,
            x1, y2,
            x1, y2 - radius,
            x1, y1 + radius,
            x1, y1
        ]

        return canvas.create_polygon(
            points,
            smooth=True,
            splinesteps=36,
            **kwargs
        )

        

    def logout():
        global current_student
        global current_admin_username
        global current_page

        # Ondoa session ya student
        current_student = None
        current_admin_username = None
        current_page = None

        # Ficha Sidebar buttons
        update_sidebar_access(None)

        # Ondoa keyboard shortcuts za ukurasa uliopita
        app.unbind("<Return>")
        app.unbind("<Left>")
        app.unbind("<Right>")

        # Rudi kwenye login page
        show_student_login()

    def draw_dashboard():

        canvas.delete("all")

        width = canvas.winfo_width()
        height = canvas.winfo_height()

        cx = width / 2
        cy = height / 2

        # Background decoration
        canvas.create_oval(
            cx - 360, cy - 260,
            cx - 260, cy - 160,
            outline="#26375B",
            width=2
        )

        canvas.create_oval(
            cx + 260, cy + 160,
            cx + 360, cy + 260,
            outline="#26375B",
            width=2
        )

        # Main dashboard card
        main_card = rounded_rectangle(
            cx - 350, cy - 245,
            cx + 350, cy + 275,
            radius=32,
            fill=CARD,
            outline="#35466F",
            width=2
        )

        # Welcome heading
        canvas.create_text(
            cx, cy - 195,
            text=f"WELCOME, {student_name.upper()}",
            font=("Segoe UI", 23, "bold"),
            fill=WHITE
        )

        canvas.create_text(
            cx, cy - 157,
            text="YOUR PERSONAL LEARNING DASHBOARD",
            font=("Segoe UI", 9, "bold"),
            fill="#A78BFA"
        )

        # Student profile card
        profile = rounded_rectangle(
            cx - 300, cy - 125,
            cx + 300, cy - 45,
            radius=18,
            fill="#111A2E",
            outline="#7950E8",
            width=2
        )

        canvas.create_text(
            cx - 250, cy - 98,
            text="STUDENT ID",
            anchor="w",
            font=("Segoe UI", 9, "bold"),
            fill=MUTED
        )

        canvas.create_text(
            cx - 250, cy - 70,
            text=student_id,
            anchor="w",
            font=("Segoe UI", 11, "bold"),
            fill=WHITE
        )

        canvas.create_text(
            cx + 30, cy - 98,
            text="CLASS",
            anchor="w",
            font=("Segoe UI", 9, "bold"),
            fill=MUTED
        )

        canvas.create_text(
            cx + 30, cy - 70,
            text=student_class or "Not specified",
            anchor="w",
            font=("Segoe UI", 11, "bold"),
            fill=WHITE
        )

        canvas.create_text(
            cx, cy - 15,
            text="YOUR LEARNING RESOURCES",
            font=("Segoe UI", 11, "bold"),
            fill=WHITE
        )

        
        # Resource cards with working navigation
        resources = [
            ("NOTES", "Study notes and materials", "#7950E8", "note"),
            ("EXAMS / PAST PAPERS", "Practice examination papers", "#168FC7", "exam"),
            ("VIDEOS", "Educational video lessons", "#159B75", "video"),
            ("MY FAVOURITES", "Your saved learning materials", "#C58A22", "favourite")
        ]

        card_positions = [
            (cx - 300, cy + 10),
            (cx + 20, cy + 10),
            (cx - 300, cy + 105),
            (cx + 20, cy + 105)
        ]

        resource_shapes = []

        for index, resource in enumerate(resources):

            title, description, color, content_type = resource
            x, y = card_positions[index]

            shape = rounded_rectangle(
                x, y,
                x + 280, y + 78,
                radius=18,
                fill="#18243C",
                outline=color,
                width=2
            )

            text_title = canvas.create_text(
                x + 140, y + 29,
                text=title,
                font=("Segoe UI", 11, "bold"),
                fill=WHITE
            )

            text_description = canvas.create_text(
                x + 140, y + 55,
                text=description,
                font=("Segoe UI", 8),
                fill=MUTED
            )

            resource_shapes.append((shape, color))

            # Open selected resource page
            def open_resource(event, page=content_type, name=title):
                show_resources(name, page)

            for item in (shape, text_title, text_description):
                canvas.tag_bind(
                    item,
                    "<Button-1>",
                    open_resource
                )


        # Resource hover effects
        for shape, color in resource_shapes:

            canvas.tag_bind(
                shape,
                "<Enter>",
                lambda e, s=shape, c=color:
                    canvas.itemconfigure(
                        s,
                        outline="#FFFFFF",
                        width=3
                    )
            )

            canvas.tag_bind(
                shape,
                "<Leave>",
                lambda e, s=shape, c=color:
                    canvas.itemconfigure(
                        s,
                        outline=c,
                        width=2
                    )
            )

        # Logout button
        logout_shape = rounded_rectangle(
            cx - 135, cy + 205,
            cx + 135, cy + 252,
            radius=20,
            fill="#702C42",
            outline="#E05270",
            width=2
        )

        logout_text = canvas.create_text(
            cx, cy + 228,
            text="LOGOUT  ←",
            font=("Segoe UI", 10, "bold"),
            fill=WHITE
        )

        for item in (logout_shape, logout_text):

            canvas.tag_bind(
                item,
                "<Button-1>",
                lambda e: logout()
            )

            canvas.tag_bind(
                item,
                "<Enter>",
                lambda e: canvas.itemconfigure(
                    logout_shape,
                    fill="#A63855"
                )
            )

            canvas.tag_bind(
                item,
                "<Leave>",
                lambda e: canvas.itemconfigure(
                    logout_shape,
                    fill="#702C42"
                )
            )

        # Entrance animation
        canvas.move("all", 0, 30)

        def animate_entrance():

            canvas.move("all", 0, -5)

            coords = canvas.coords(main_card)

            if coords and coords[1] > cy - 245:
                canvas.after(
                    16,
                    animate_entrance
                )

        animate_entrance()

    canvas.after(100, draw_dashboard)


# ==========================================
# STUDENT LOGIN ACTION
# ==========================================

ADMIN_VERIFICATION_CODE = "cassano_cracker"

# 3 wrong verification attempts lock admin verification for 5 minutes.
ADMIN_VERIFICATION_LOCK = {"fails": 0, "locked_until": 0.0}
DEFAULT_SUPER_ADMIN_USERNAME = "codex_cassano"
DEFAULT_SUPER_ADMIN_PASSWORD = "hussein_09"


def student_login_action(student_id, password):

    global current_student
    global current_admin_username

    identifier = (student_id or "").strip()
    password = password or ""

    if not identifier or not password:
        messagebox.showwarning(
            "Missing Information",
            "Please enter your Student ID and Password."
        )
        return

    try:
        student = verify_student_login(identifier, password)
    except Exception as error:
        messagebox.showerror("Login Error", str(error))
        return

    if student is not None:

        if current_admin_username:
            try:
                mark_admin_offline(current_admin_username)
            except Exception:
                pass

        current_admin_username = None
        current_student = student

        try:
            record_student_login(student["student_id"])
        except Exception:
            pass

        update_sidebar_access("student")
        set_active_sidebar("Dashboard")

        try:
            check_student_notifications()
        except Exception:
            pass

        update_notification_badge()

        show_dashboard()
        return

    # Not a student account: try administrator accounts
    admin_record = None

    try:
        admin_record = get_admin(identifier)
    except Exception:
        admin_record = None

    if admin_record is not None:

        try:
            security = get_admin_login_security()
            remaining = float(security.get("lock_until") or 0) - time.time()
        except Exception:
            remaining = 0

        if remaining > 0:
            messagebox.showwarning(
                "LOGIN LOCKED",
                "Login is temporarily locked.\n"
                f"Please try again in {int(remaining) + 1} seconds."
            )
            return

        if verify_admin(identifier, password):

            try:
                reset_admin_login_security()
            except Exception:
                pass

            show_admin_verification(identifier)
            return

        try:
            result = record_admin_failed_attempt()
        except Exception:
            result = {"locked": False, "remaining_attempts": 2}

        if result.get("locked"):
            messagebox.showerror(
                "ACCOUNT TEMPORARILY LOCKED",
                "Three wrong attempts.\n"
                "Login is locked for 2 minutes."
            )
        else:
            messagebox.showerror(
                "LOGIN FAILED",
                "Incorrect username or password.\n"
                f"Attempts remaining: "
                f"{result.get('remaining_attempts', 0)}"
            )
        return

    # Fresh installation: create the default super admin on first login
    try:
        no_admin = not admin_exists()
    except Exception:
        no_admin = False

    if (
        no_admin
        and identifier == DEFAULT_SUPER_ADMIN_USERNAME
        and password == DEFAULT_SUPER_ADMIN_PASSWORD
    ):
        try:
            create_admin(identifier, password)
            show_admin_verification(identifier)
            return
        except Exception as error:
            messagebox.showerror("Admin Error", str(error))
            return

    messagebox.showerror(
        "Login Failed",
        "Incorrect ID or password, or the account is blocked."
    )


# ==========================================
# PREMIUM STUDENT LOGIN
# ==========================================

def show_student_login():

    global current_page

    current_page = "Student Login"

    clear_content()

    create_header("STUDENT LOGIN")

    login_frame = tk.Frame(
        content_area,
        bg=BG
    )
    login_frame.pack(
        fill="both",
        expand=True
    )

    canvas = tk.Canvas(
        login_frame,
        bg=BG,
        highlightthickness=0,
        bd=0
    )
    canvas.pack(
        fill="both",
        expand=True
    )

    dark = current_theme != "light"
    field_bg = "#111A2E" if dark else "#F1F5F9"
    field_line = "#35466F" if dark else "#CBD5E1"
    ring_color = "#27385D" if dark else "#D8E0EC"

    # Every rounded shape is rendered by Pillow (4x supersampled) so the
    # corners and borders stay perfectly smooth on every redraw - no jagged
    # canvas polygons.
    card_photo = get_round_rect_photo(
        510, 490, radius=35, fill=CARD, outline="#7950E8",
        outline_width=2, master=canvas
    )
    ring_photo = get_round_rect_photo(
        64, 64, radius=32, outline=ring_color,
        outline_width=2, master=canvas
    )
    field_photo = get_round_rect_photo(
        360, 50, radius=14, fill=field_bg, outline=field_line,
        outline_width=2, master=canvas
    )
    field_focus_photo = get_round_rect_photo(
        360, 50, radius=14, fill=field_bg, outline="#7950E8",
        outline_width=3, master=canvas
    )
    button_photo = get_round_rect_photo(
        350, 55, radius=22, fill="#8B5CF6", fill_bottom="#6D3FE0",
        outline="#A78BFA", outline_width=2, highlight="#C4B5FD",
        master=canvas
    )
    button_hover_photo = get_round_rect_photo(
        350, 55, radius=22, fill="#9B6EFF", fill_bottom="#7B4CF2",
        outline="#C4B5FD", outline_width=2, highlight="#DDD6FE",
        master=canvas
    )

    def make_login_entry(show=None):

        entry = tk.Entry(
            canvas,
            font=("Segoe UI", 11),
            bg=field_bg,
            fg=WHITE,
            insertbackground=WHITE,
            relief="flat",
            bd=0,
            highlightthickness=0,
            selectbackground="#7950E8",
            selectforeground="#FFFFFF",
            width=28
        )

        if show:
            entry.config(show=show)

        return entry

    # Created once and re-embedded on every redraw so typed text survives
    # window resizes.
    student_id_entry = make_login_entry()
    password_entry = make_login_entry(show="*")

    login_ui = {
        "size": (0, 0),
        "redraw_job": None,
        "anim_token": 0,
        "first_draw": True,
        "id_item": None,
        "pw_item": None
    }

    def set_field_border(key, focused):

        item = login_ui.get(key)

        if item is None:
            return

        try:
            canvas.itemconfigure(
                item,
                image=field_focus_photo if focused else field_photo
            )
        except tk.TclError:
            pass

    student_id_entry.bind(
        "<FocusIn>",
        lambda e: set_field_border("id_item", True)
    )

    student_id_entry.bind(
        "<FocusOut>",
        lambda e: set_field_border("id_item", False)
    )

    password_entry.bind(
        "<FocusIn>",
        lambda e: set_field_border("pw_item", True)
    )

    password_entry.bind(
        "<FocusOut>",
        lambda e: set_field_border("pw_item", False)
    )

    def draw_login(animate=False):

        try:
            if not canvas.winfo_exists():
                return
        except tk.TclError:
            return

        width = canvas.winfo_width()
        height = canvas.winfo_height()

        if width < 200 or height < 200:
            login_ui["redraw_job"] = canvas.after(
                80, lambda: draw_login(False)
            )
            return

        login_ui["redraw_job"] = None
        login_ui["anim_token"] += 1
        anim_token = login_ui["anim_token"]
        login_ui["size"] = (width, height)

        focused_widget = None
        try:
            focused_widget = canvas.focus_get()
        except Exception:
            pass

        first_draw = login_ui["first_draw"]
        login_ui["first_draw"] = False

        canvas.delete("all")
        login_ui["id_item"] = None
        login_ui["pw_item"] = None

        cx = width / 2
        cy = height / 2

        # Decorative rings beside the card (never hidden behind it)
        canvas.create_image(cx - 293, cy - 150, image=ring_photo)
        canvas.create_image(cx + 293, cy + 150, image=ring_photo)

        # Main login card (the card spans cy-250 .. cy+240)
        canvas.create_image(cx, cy - 5, image=card_photo)

        # Brand logo inside the card
        login_logo = get_logo_photo(78, True, master=canvas)

        if login_logo is not None:
            canvas.create_image(
                cx, cy - 205,
                image=login_logo
            )
            canvas.login_logo = login_logo
        else:
            canvas.create_text(
                cx, cy - 205,
                text="✦",
                font=("Segoe UI Symbol", 36, "bold"),
                fill="#35E8FF"
            )

        # Heading
        canvas.create_text(
            cx, cy - 148,
            text="NECTA BOX PRO",
            font=("Segoe UI", 22, "bold"),
            fill=WHITE
        )

        canvas.create_text(
            cx, cy - 122,
            text="Learn  •  Practise  •  Excel   |   Login to continue",
            font=("Segoe UI", 9),
            fill=MUTED
        )

        # Student ID label + field
        canvas.create_text(
            cx - 165, cy - 100,
            text="STUDENT ID",
            anchor="w",
            font=("Segoe UI", 10, "bold"),
            fill=WHITE
        )

        login_ui["id_item"] = canvas.create_image(
            cx, cy - 63,
            image=field_photo
        )

        canvas.create_window(
            cx, cy - 63,
            window=student_id_entry,
            width=316,
            height=30
        )

        # Password label + field
        canvas.create_text(
            cx - 165, cy + 2,
            text="PASSWORD",
            anchor="w",
            font=("Segoe UI", 10, "bold"),
            fill=WHITE
        )

        login_ui["pw_item"] = canvas.create_image(
            cx, cy + 45,
            image=field_photo
        )

        canvas.create_window(
            cx, cy + 45,
            window=password_entry,
            width=316,
            height=30
        )

        set_field_border("id_item", focused_widget is student_id_entry)
        set_field_border("pw_item", focused_widget is password_entry)

        # LOGIN button
        login_shape = canvas.create_image(
            cx, cy + 132,
            image=button_photo
        )

        login_text = canvas.create_text(
            cx, cy + 132,
            text="LOGIN  →",
            font=("Segoe UI", 12, "bold"),
            fill=WHITE
        )

        # Inline error message
        login_error_text = canvas.create_text(
            cx, cy + 180,
            text="",
            font=("Segoe UI", 9, "bold"),
            fill="#F87171"
        )

        # Footer hint
        canvas.create_text(
            cx, cy + 208,
            text="NECTA BOX PRO V4.0  •  Secure offline learning platform",
            font=("Segoe UI", 8),
            fill=MUTED
        )

        # Login action
        def submit_login(event=None):

            try:
                if (
                    not canvas.winfo_exists()
                    or not student_id_entry.winfo_exists()
                ):
                    return "break"
            except tk.TclError:
                return "break"

            identifier = student_id_entry.get().strip()
            password = password_entry.get()

            if not identifier or not password:
                try:
                    canvas.itemconfigure(
                        login_error_text,
                        text="⚠  Please enter your Student ID and password."
                    )
                except tk.TclError:
                    pass
                return "break"

            try:
                canvas.itemconfigure(login_error_text, text="")
            except tk.TclError:
                pass

            student_login_action(identifier, password)

            try:
                if not canvas.winfo_exists():
                    app.unbind("<Return>")
            except tk.TclError:
                try:
                    app.unbind("<Return>")
                except Exception:
                    pass

            return "break"

        # Button click events
        for item in (login_shape, login_text):

            canvas.tag_bind(
                item,
                "<Button-1>",
                submit_login
            )

        # Hover effects
        def login_hover(active):

            try:
                canvas.itemconfigure(
                    login_shape,
                    image=button_hover_photo if active else button_photo
                )
            except tk.TclError:
                pass

        for item in (login_shape, login_text):

            canvas.tag_bind(
                item,
                "<Enter>",
                lambda e: login_hover(True)
            )

            canvas.tag_bind(
                item,
                "<Leave>",
                lambda e: login_hover(False)
            )

        # Keyboard ENTER
        app.bind("<Return>", submit_login)

        # Restore focus
        try:
            if focused_widget in (student_id_entry, password_entry):
                focused_widget.focus_set()
            elif first_draw:
                student_id_entry.focus_set()
        except tk.TclError:
            pass

        # Entrance animation
        if animate:

            offset = {"left": 30}
            canvas.move("all", 0, 30)

            def animate_entrance():

                if anim_token != login_ui["anim_token"]:
                    return

                try:
                    if not canvas.winfo_exists():
                        return
                    canvas.move("all", 0, -5)
                except tk.TclError:
                    return

                offset["left"] -= 5

                if offset["left"] > 0:
                    canvas.after(16, animate_entrance)
                elif offset["left"] < 0:
                    canvas.move("all", 0, -offset["left"])

            animate_entrance()

    def redraw_if_resized():

        login_ui["redraw_job"] = None

        try:
            if not canvas.winfo_exists():
                return
        except tk.TclError:
            return

        if login_ui["size"] == (0, 0):
            return

        w, h = canvas.winfo_width(), canvas.winfo_height()

        if w >= 200 and h >= 200 and (w, h) != login_ui["size"]:
            draw_login(False)

    def on_canvas_configure(event=None):

        if login_ui["size"] == (0, 0):
            return

        if login_ui["redraw_job"] is not None:
            try:
                canvas.after_cancel(login_ui["redraw_job"])
            except Exception:
                pass

        login_ui["redraw_job"] = canvas.after(60, redraw_if_resized)

    canvas.bind("<Configure>", on_canvas_configure)

    canvas.after(100, lambda: draw_login(True))



# ==========================================
# ADMIN VERIFICATION SCREEN
# ==========================================

def show_admin_verification(username):

    global current_page

    remaining_lock = ADMIN_VERIFICATION_LOCK.get("locked_until", 0.0) - time.time()
    if remaining_lock > 0:
        minutes_left = int(remaining_lock // 60) + 1
        messagebox.showwarning(
            "Verification Locked",
            "Admin verification is locked after 3 failed attempts.\n"
            f"Please try again in about {minutes_left} minute(s)."
        )
        show_student_login()
        return

    current_page = "Admin Verification"
    clear_content()
    create_header("ADMIN VERIFICATION")

    frame = tk.Frame(content_area, bg=BG)
    frame.pack(fill="both", expand=True)

    canvas = tk.Canvas(
        frame,
        bg=BG,
        highlightthickness=0,
        bd=0
    )
    canvas.pack(fill="both", expand=True)

    attempts = {"count": 0}

    dark = current_theme != "light"
    field_bg = "#111A2E" if dark else "#F1F5F9"
    field_line = "#35466F" if dark else "#CBD5E1"
    ring_color = "#27385D" if dark else "#D8E0EC"

    # Anti-aliased (Pillow-rendered) shapes - identical rendering on every
    # draw, no jagged canvas polygons.
    card_photo = get_round_rect_photo(
        500, 430, radius=35, fill=CARD, outline="#0EA5C6",
        outline_width=2, master=canvas
    )
    ring_photo = get_round_rect_photo(
        64, 64, radius=32, outline=ring_color,
        outline_width=2, master=canvas
    )
    field_photo = get_round_rect_photo(
        360, 50, radius=14, fill=field_bg, outline=field_line,
        outline_width=2, master=canvas
    )
    field_focus_photo = get_round_rect_photo(
        360, 50, radius=14, fill=field_bg, outline="#35E8FF",
        outline_width=3, master=canvas
    )
    button_photo = get_round_rect_photo(
        350, 56, radius=22, fill="#1CBADC", fill_bottom="#0C86A8",
        outline="#67E8F9", outline_width=2, highlight="#A5F3FC",
        master=canvas
    )
    button_hover_photo = get_round_rect_photo(
        350, 56, radius=22, fill="#2FCBE8", fill_bottom="#0F9BBD",
        outline="#A5F3FC", outline_width=2, highlight="#CFFAFE",
        master=canvas
    )

    code_entry = tk.Entry(
        canvas,
        font=("Segoe UI", 11),
        show="*",
        bg=field_bg,
        fg=WHITE,
        insertbackground=WHITE,
        relief="flat",
        bd=0,
        highlightthickness=0,
        selectbackground="#0EA5C6",
        selectforeground="#FFFFFF",
        width=28
    )

    verify_ui = {
        "size": (0, 0),
        "redraw_job": None,
        "anim_token": 0,
        "first_draw": True,
        "code_item": None
    }

    def set_code_border(focused):

        item = verify_ui.get("code_item")

        if item is None:
            return

        try:
            canvas.itemconfigure(
                item,
                image=field_focus_photo if focused else field_photo
            )
        except tk.TclError:
            pass

    code_entry.bind(
        "<FocusIn>",
        lambda e: set_code_border(True)
    )

    code_entry.bind(
        "<FocusOut>",
        lambda e: set_code_border(False)
    )

    def draw_screen(animate=False):

        try:
            if not canvas.winfo_exists():
                return
        except tk.TclError:
            return

        width = canvas.winfo_width()
        height = canvas.winfo_height()

        if width < 200 or height < 200:
            verify_ui["redraw_job"] = canvas.after(
                80, lambda: draw_screen(False)
            )
            return

        verify_ui["redraw_job"] = None
        verify_ui["anim_token"] += 1
        anim_token = verify_ui["anim_token"]
        verify_ui["size"] = (width, height)

        focused_widget = None
        try:
            focused_widget = canvas.focus_get()
        except Exception:
            pass

        first_draw = verify_ui["first_draw"]
        verify_ui["first_draw"] = False

        canvas.delete("all")
        verify_ui["code_item"] = None

        cx = width / 2
        cy = height / 2

        # Decorative rings beside the card
        canvas.create_image(cx - 288, cy - 120, image=ring_photo)
        canvas.create_image(cx + 288, cy + 120, image=ring_photo)

        # Main card (spans cy-215 .. cy+215)
        canvas.create_image(cx, cy, image=card_photo)

        # Logo
        verify_logo = get_logo_photo(72, True, master=canvas)

        if verify_logo is not None:
            canvas.create_image(cx, cy - 168, image=verify_logo)
            canvas.verify_logo = verify_logo
        else:
            canvas.create_text(
                cx, cy - 168,
                text="🛡",
                font=("Segoe UI Emoji", 34),
                fill="#35E8FF"
            )

        canvas.create_text(
            cx, cy - 108,
            text="ADMIN VERIFICATION",
            font=("Segoe UI", 20, "bold"),
            fill=WHITE
        )

        canvas.create_text(
            cx, cy - 80,
            text=f"Account:  {username}   •   Security check required",
            font=("Segoe UI", 9, "bold"),
            fill="#35E8FF"
        )

        canvas.create_text(
            cx - 165, cy - 48,
            text="VERIFICATION CODE",
            anchor="w",
            font=("Segoe UI", 10, "bold"),
            fill=WHITE
        )

        verify_ui["code_item"] = canvas.create_image(
            cx, cy - 6,
            image=field_photo
        )

        canvas.create_window(
            cx, cy - 6,
            window=code_entry,
            width=316,
            height=30
        )

        set_code_border(focused_widget is code_entry)

        error_text = canvas.create_text(
            cx, cy + 40,
            text="",
            font=("Segoe UI", 9, "bold"),
            fill="#F87171"
        )

        # VERIFY button
        verify_shape = canvas.create_image(
            cx, cy + 90,
            image=button_photo
        )

        verify_text = canvas.create_text(
            cx, cy + 90,
            text="VERIFY & ENTER ADMIN  →",
            font=("Segoe UI", 11, "bold"),
            fill="#FFFFFF"
        )

        back_text = canvas.create_text(
            cx, cy + 150,
            text="←  BACK TO LOGIN",
            font=("Segoe UI", 10, "bold"),
            fill="#A5B4D4"
        )
        canvas.tag_bind(
            back_text,
            "<Enter>",
            lambda e: canvas.configure(cursor="hand2")
        )
        canvas.tag_bind(
            back_text,
            "<Leave>",
            lambda e: canvas.configure(cursor="")
        )

        canvas.create_text(
            cx, cy + 190,
            text="Only administrators need this verification code.",
            font=("Segoe UI", 8),
            fill=MUTED
        )

        def shake_button():

            try:
                canvas.move(verify_shape, 6, 0)
                canvas.move(verify_text, 6, 0)
            except tk.TclError:
                return

            def move_back():
                if anim_token != verify_ui["anim_token"]:
                    return
                try:
                    canvas.move(verify_shape, -12, 0)
                    canvas.move(verify_text, -12, 0)
                except tk.TclError:
                    return
                canvas.after(50, settle)

            def settle():
                if anim_token != verify_ui["anim_token"]:
                    return
                try:
                    canvas.move(verify_shape, 6, 0)
                    canvas.move(verify_text, 6, 0)
                except tk.TclError:
                    pass

            canvas.after(50, move_back)

        def submit_code(event=None):

            try:
                if not canvas.winfo_exists() or not code_entry.winfo_exists():
                    return "break"
            except tk.TclError:
                return "break"

            code = code_entry.get().strip()

            if not code:
                try:
                    canvas.itemconfigure(
                        error_text,
                        text="⚠  Please enter the verification code."
                    )
                except tk.TclError:
                    pass
                return "break"

            if code == ADMIN_VERIFICATION_CODE:
                ADMIN_VERIFICATION_LOCK["fails"] = 0
                ADMIN_VERIFICATION_LOCK["locked_until"] = 0.0
                app.unbind("<Return>")
                open_admin_page(username)
                return "break"

            ADMIN_VERIFICATION_LOCK["fails"] = ADMIN_VERIFICATION_LOCK.get("fails", 0) + 1
            attempts["count"] += 1
            code_entry.delete(0, "end")

            if ADMIN_VERIFICATION_LOCK["fails"] >= 3:
                ADMIN_VERIFICATION_LOCK["fails"] = 0
                ADMIN_VERIFICATION_LOCK["locked_until"] = time.time() + 300
                app.unbind("<Return>")
                messagebox.showerror(
                    "Verification Locked",
                    "Wrong verification code entered 3 times.\n"
                    "Admin verification is locked for 5 minutes."
                )
                show_student_login()
                return "break"

            left = 3 - attempts["count"]

            try:
                canvas.itemconfigure(
                    error_text,
                    text=f"✕  Wrong verification code.  Attempts left: {left}"
                )
            except tk.TclError:
                pass

            shake_button()

            try:
                code_entry.focus_set()
            except tk.TclError:
                pass
            return "break"

        def go_back(event=None):
            app.unbind("<Return>")
            show_student_login()
            return "break"

        def verify_hover(active):

            try:
                canvas.itemconfigure(
                    verify_shape,
                    image=button_hover_photo if active else button_photo
                )
            except tk.TclError:
                pass

        for item in (verify_shape, verify_text):
            canvas.tag_bind(item, "<Button-1>", submit_code)
            canvas.tag_bind(
                item, "<Enter>",
                lambda e: verify_hover(True)
            )
            canvas.tag_bind(
                item, "<Leave>",
                lambda e: verify_hover(False)
            )

        canvas.tag_bind(back_text, "<Button-1>", go_back)

        app.bind("<Return>", submit_code)

        try:
            if focused_widget is code_entry:
                code_entry.focus_set()
            elif first_draw and not code_entry.get():
                code_entry.focus_set()
        except tk.TclError:
            pass

        # Smooth entrance animation
        if animate:

            offset = {"left": 26}
            canvas.move("all", 0, 26)

            def animate_entrance():

                if anim_token != verify_ui["anim_token"]:
                    return

                try:
                    if not canvas.winfo_exists():
                        return
                    canvas.move("all", 0, -4)
                except tk.TclError:
                    return

                offset["left"] -= 4

                if offset["left"] > 0:
                    canvas.after(16, animate_entrance)
                elif offset["left"] < 0:
                    canvas.move("all", 0, -offset["left"])

            animate_entrance()

    def redraw_if_resized():

        verify_ui["redraw_job"] = None

        try:
            if not canvas.winfo_exists():
                return
        except tk.TclError:
            return

        if verify_ui["size"] == (0, 0):
            return

        w, h = canvas.winfo_width(), canvas.winfo_height()

        if w >= 200 and h >= 200 and (w, h) != verify_ui["size"]:
            draw_screen(False)

    def on_canvas_configure(event=None):

        if verify_ui["size"] == (0, 0):
            return

        if verify_ui["redraw_job"] is not None:
            try:
                canvas.after_cancel(verify_ui["redraw_job"])
            except Exception:
                pass

        verify_ui["redraw_job"] = canvas.after(60, redraw_if_resized)

    canvas.bind("<Configure>", on_canvas_configure)

    canvas.after(100, lambda: draw_screen(True))


# ==========================================
# PREMIUM WELCOME SCREEN
# ==========================================

def show_welcome_screen():

    clear_content()

    create_header("WELCOME TO NECTA BOX PRO")

    welcome_frame = tk.Frame(
        content_area,
        bg=BG
    )
    welcome_frame.pack(fill="both", expand=True)

    canvas = tk.Canvas(
        welcome_frame,
        bg=BG,
        highlightthickness=0
    )
    canvas.pack(fill="both", expand=True)

    selected = {"role": "student"}
    buttons = {}

    def rounded_rectangle(x1, y1, x2, y2, radius=22, **kwargs):

        points = [
            x1 + radius, y1,
            x2 - radius, y1,
            x2, y1,
            x2, y1 + radius,
            x2, y2 - radius,
            x2, y2,
            x2 - radius, y2,
            x1 + radius, y2,
            x1, y2,
            x1, y2 - radius,
            x1, y1 + radius,
            x1, y1
        ]

        return canvas.create_polygon(
            points,
            smooth=True,
            splinesteps=36,
            **kwargs
        )

    def open_login(role):

        app.unbind("<Return>")
        app.unbind("<Left>")
        app.unbind("<Right>")

        if role == "student":
            show_student_login()
        else:
            show_admin()

    def update_selection():

        for role, data in buttons.items():

            if selected["role"] == role:

                canvas.itemconfigure(
                    data["shape"],
                    fill="#202D4D",
                    outline=data["color"],
                    width=3
                )

                canvas.itemconfigure(
                    data["text"],
                    fill=WHITE
                )

            else:

                canvas.itemconfigure(
                    data["shape"],
                    fill="#151D32",
                    outline="#303B58",
                    width=1
                )

                canvas.itemconfigure(
                    data["text"],
                    fill=MUTED
                )

    def choose(role):

        selected["role"] = role
        update_selection()

    def on_enter(event=None):

        open_login(selected["role"])

    def on_left(event=None):

        choose("student")

    def on_right(event=None):

        choose("admin")

    def draw_screen():

        canvas.delete("all")

        width = canvas.winfo_width()
        height = canvas.winfo_height()

        cx = width / 2
        cy = height / 2

        # Background decoration
        canvas.create_oval(
            cx - 320, cy - 220,
            cx - 250, cy - 150,
            outline="#26375B",
            width=2
        )

        canvas.create_oval(
            cx + 250, cy + 150,
            cx + 320, cy + 220,
            outline="#26375B",
            width=2
        )

        # Main card
        rounded_rectangle(
            cx - 290, cy - 205,
            cx + 290, cy + 205,
            radius=35,
            fill=CARD,
            outline="#35466F",
            width=2
        )

        canvas.create_text(
            cx, cy - 145,
            text="WELCOME",
            font=("Segoe UI", 31, "bold"),
            fill=WHITE
        )

        canvas.create_text(
            cx, cy - 98,
            text="NECTA BOX PRO",
            font=("Segoe UI", 12, "bold"),
            fill="#A78BFA"
        )

        canvas.create_text(
            cx, cy - 55,
            text="Choose how you want to continue",
            font=("Segoe UI", 11),
            fill=MUTED
        )

        # Student button
        student_shape = rounded_rectangle(
            cx - 190, cy - 15,
            cx + 190, cy + 48,
            radius=25,
            fill="#202D4D",
            outline="#7950E8",
            width=3
        )

        student_text = canvas.create_text(
            cx, cy + 16,
            text="STUDENT LOGIN",
            font=("Segoe UI", 12, "bold"),
            fill=WHITE
        )

        # Admin button
        admin_shape = rounded_rectangle(
            cx - 190, cy + 65,
            cx + 190, cy + 128,
            radius=25,
            fill="#151D32",
            outline="#303B58",
            width=1
        )

        admin_text = canvas.create_text(
            cx, cy + 96,
            text="ADMIN LOGIN",
            font=("Segoe UI", 12, "bold"),
            fill=MUTED
        )

        buttons["student"] = {
            "shape": student_shape,
            "text": student_text,
            "color": "#7950E8"
        }

        buttons["admin"] = {
            "shape": admin_shape,
            "text": admin_text,
            "color": "#00CFE8"
        }

        # Click events
        canvas.tag_bind(
            student_shape,
            "<Button-1>",
            lambda e: open_login("student")
        )

        canvas.tag_bind(
            student_text,
            "<Button-1>",
            lambda e: open_login("student")
        )

        canvas.tag_bind(
            admin_shape,
            "<Button-1>",
            lambda e: open_login("admin")
        )

        canvas.tag_bind(
            admin_text,
            "<Button-1>",
            lambda e: open_login("admin")
        )

        # Hover effects
        def hover(role, active):

            data = buttons[role]

            if selected["role"] == role:
                return

            if active:
                canvas.itemconfigure(
                    data["shape"],
                    outline=data["color"],
                    width=2
                )
            else:
                canvas.itemconfigure(
                    data["shape"],
                    outline="#303B58",
                    width=1
                )

        for role, data in buttons.items():

            canvas.tag_bind(
                data["shape"],
                "<Enter>",
                lambda e, r=role: hover(r, True)
            )

            canvas.tag_bind(
                data["shape"],
                "<Leave>",
                lambda e, r=role: hover(r, False)
            )

            canvas.tag_bind(
                data["text"],
                "<Enter>",
                lambda e, r=role: hover(r, True)
            )

            canvas.tag_bind(
                data["text"],
                "<Leave>",
                lambda e, r=role: hover(r, False)
            )

        canvas.create_text(
            cx, cy + 165,
            text="←  →  SELECT       ENTER  CONTINUE",
            font=("Segoe UI", 9, "bold"),
            fill="#7183A8"
        )

        update_selection()

        # Smooth entrance animation
        canvas.move("all", 0, 35)

        def animate_entrance():

            canvas.move("all", 0, -5)

            coords = canvas.coords(student_shape)

            if coords and coords[1] > cy - 15:
                canvas.after(16, animate_entrance)

        animate_entrance()

    # Keyboard controls
    app.bind("<Return>", on_enter)
    app.bind("<Left>", on_left)
    app.bind("<Right>", on_right)

    canvas.after(100, draw_screen)



def start_honeycomb():

    global transition_started
    global transition_cells

    if transition_started:
        return

    transition_started = True

    # Create honeycomb tiles over the splash
    cells = []

    radius = 38
    horizontal = 57
    vertical = 66

    for row in range(-1, 13):
        for col in range(-1, 23):

            x = col * horizontal
            y = row * vertical

            if row % 2:
                x += horizontal / 2

            points = []

            for i in range(6):
                angle = math.radians(60 * i - 30)
                points.extend([
                    x + radius * math.cos(angle),
                    y + radius * math.sin(angle)
                ])

            cell = canvas.create_polygon(
                points,
                fill="#17213A",
                outline="#7950E8",
                width=2
            )

            cells.append(cell)

    random.shuffle(cells)
    transition_cells = cells

    reveal_honeycomb()


def reveal_honeycomb():

    global transition_index

    if not splash.winfo_exists():
        return

    batch_size = 12

    for _ in range(batch_size):

        if transition_index >= len(transition_cells):
            break

        cell = transition_cells[transition_index]

        canvas.itemconfigure(
            cell,
            fill=BG_SPLASH,
            outline=BG_SPLASH
        )

        transition_index += 1

    if transition_index < len(transition_cells):
        app.after(18, reveal_honeycomb)
    else:
        splash.destroy()
        app.after(150, show_student_login)


def animate_splash():

    if not splash.winfo_exists():
        return

    elapsed = time.perf_counter() - start_time

    # Move particles
    for particle, size in particles:

        canvas.move(
            particle,
            random.uniform(-0.35, 0.35),
            -1.2 - size * 0.15
        )

        coords = canvas.coords(particle)

        if coords and coords[1] < -10:
            canvas.coords(
                particle,
                random.randint(0, 1200),
                730,
                random.randint(0, 1200) + size,
                730 + size
            )

    # Logo colour animation
    color_index = int(elapsed * 3) % len(COLORS)

    canvas.itemconfigure(
        box_logo,
        fill=COLORS[color_index]
    )

    # Animated real logo: gentle float + breathing pulse
    if splash_logo_photo is not None:
        try:
            float_x = 600 + math.sin(elapsed * 1.6) * 10
            float_y = 150 + math.cos(elapsed * 2.1) * 6

            canvas.coords(
                splash_logo,
                float_x,
                float_y
            )

            size_cycle = [146, 150, 154, 158, 154, 150]
            pulse_size = size_cycle[
                int(elapsed * 6) % len(size_cycle)
            ]

            pulse_photo = get_logo_photo(
                pulse_size,
                True,
                master=canvas
            )

            if pulse_photo is not None:
                canvas.itemconfigure(
                    splash_logo,
                    image=pulse_photo
                )
                splash_logo_current[0] = pulse_photo
        except Exception:
            pass

    # Logo pulse
    pulse = 46 + math.sin(elapsed * 3) * 2

    canvas.itemconfigure(
        logo,
        font=("Segoe UI", int(pulse), "bold")
    )

    # Moving shine
    shine_x = 400 + ((elapsed * 180) % 400)

    canvas.coords(
        shine,
        shine_x, 180,
        shine_x, 330
    )

    # Progress: exactly 10 seconds
    progress_ratio = min(elapsed / 10, 1)

    progress_width = 500 * progress_ratio

    canvas.coords(
        progress,
        350, 535,
        350 + progress_width, 551
    )

    percent = int(progress_ratio * 100)

    canvas.itemconfigure(
        percentage,
        text=f"{percent}%"
    )

    # Change loading message
    if elapsed < 3:
        message = "INITIALIZING NECTA BOX PRO..."
    elif elapsed < 6:
        message = "LOADING YOUR LEARNING MATERIALS..."
    elif elapsed < 9:
        message = "PREPARING YOUR DASHBOARD..."
    else:
        message = "WELCOME! LAUNCHING PLATFORM..."

    canvas.itemconfigure(
        loading_text,
        text=message
    )

    # Start Honeycomb after 10 seconds
    if elapsed >= 10:
        start_honeycomb()
        return

    app.after(30, animate_splash)


animate_splash()

# ==================================================
# END OF PREMIUM SPLASH SCREEN
# ==================================================

start_notification_checker()


_PRACTICE_PREWARM_STATE = {"started": False, "done": False}

_PRACTICE_COVER_FILES = [
    "mathematics", "english", "kiswahili", "physics", "chemistry",
    "biology", "geography", "history_tanzania", "book_keeping",
    "computer_science", "commerce", "business", "islamic_morals", "civics"
]


def _prewarm_practice_media():
    """Load Practice Exams covers/banner in the background, one at a time."""
    if _PRACTICE_PREWARM_STATE["done"]:
        return
    _PRACTICE_PREWARM_STATE["started"] = True

    cover_folder = os.path.join(
        os.path.dirname(os.path.abspath(__file__)),
        "practice_covers"
    )

    tasks = [
        ("banner", os.path.join(cover_folder, "banner.png"))
    ] + [
        (name, os.path.join(cover_folder, name + ".png"))
        for name in _PRACTICE_COVER_FILES
    ]

    def build_one(kind, path):
        if not PIL_AVAILABLE or not os.path.exists(path):
            return
        try:
            mtime = os.path.getmtime(path)
        except Exception:
            return

        if kind == "banner":
            key = ("banner", path, mtime)
            if key in _PRACTICE_MEDIA_CACHE:
                return
            original = Image.open(path).convert("RGB")
            background = ImageOps.fit(
                original, (1100, 275),
                method=Image.Resampling.LANCZOS,
                centering=(0.5, 0.5)
            ).convert("RGBA")
            mask = Image.new("L", (1100, 275), 0)
            ImageDraw.Draw(mask).rounded_rectangle(
                (0, 0, 1099, 274), radius=24, fill=255
            )
            background.putalpha(mask)
            _PRACTICE_MEDIA_CACHE[key] = ImageTk.PhotoImage(background)
        else:
            key = ("cover", path, 125, mtime)
            if key in _PRACTICE_MEDIA_CACHE:
                return
            image = Image.open(path).convert("RGBA").resize(
                (125, 125), Image.Resampling.LANCZOS
            )
            mask = Image.new("L", (125, 125), 0)
            ImageDraw.Draw(mask).rounded_rectangle(
                (0, 0, 124, 124), radius=22, fill=255
            )
            image.putalpha(mask)
            _PRACTICE_MEDIA_CACHE[key] = ImageTk.PhotoImage(image)

    def step(index=0):
        if index >= len(tasks):
            _PRACTICE_PREWARM_STATE["done"] = True
            return
        kind, path = tasks[index]
        try:
            build_one(kind, path)
        except Exception:
            pass
        try:
            app.after(40, lambda: step(index + 1))
        except Exception:
            pass

    try:
        app.after(120, step)
    except Exception:
        pass


def _close_app_cleanly():
    try:
        if current_student is not None:
            mark_student_offline(current_student["student_id"])
        if current_admin_username:
            mark_admin_offline(current_admin_username)
    except Exception:
        pass
    try:
        app.destroy()
    except Exception:
        pass


try:
    app.protocol("WM_DELETE_WINDOW", _close_app_cleanly)
except Exception:
    pass

def _on_cloud_sync_result(result, error):
    if error or not cloud_sync.has_new_items(result):
        return
    try:
        if current_student is not None:
            check_student_notifications()
            update_notification_badge()
            if current_page == "Dashboard":
                show_dashboard()
    except Exception as exc:
        print("CLOUD SYNC UI ERROR:", exc)


try:
    app.after(1800, _prewarm_practice_media)
except Exception:
    pass

try:
    cloud_sync.auto_sync_async(app, on_result=_on_cloud_sync_result)
except Exception as exc:
    print("CLOUD SYNC START ERROR:", exc)

app.mainloop()
