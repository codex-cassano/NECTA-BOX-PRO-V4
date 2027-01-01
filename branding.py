import os
import json

from PIL import Image, ImageTk, ImageOps, ImageDraw, ImageChops, ImageFont, ImageColor, ImageFilter


BASE_DIR = os.path.dirname(os.path.abspath(__file__))
ASSETS_DIR = os.path.join(BASE_DIR, "practice_covers")
DEFAULT_LOGO_PNG = os.path.join(ASSETS_DIR, "app_logo.png")
CUSTOM_LOGO_PNG = os.path.join(ASSETS_DIR, "app_logo_custom.png")
APP_ICON_ICO = os.path.join(ASSETS_DIR, "app_icon.ico")
SETTINGS_FILE = os.path.join(BASE_DIR, "settings.json")

_LOGO_PIL_CACHE = {}
_LOGO_PHOTO_CACHE = {}
_ICON_PHOTO_CACHE = {}
_AVATAR_PIL_CACHE = {}
_AVATAR_PHOTO_CACHE = {}
_CIRCLE_AVATAR_PIL_CACHE = {}
_CIRCLE_AVATAR_PHOTO_CACHE = {}

AVATAR_COLORS = [
    "#7950E8", "#2389FF", "#0EA5E9", "#0891B2",
    "#16A34A", "#D97706", "#DC7044", "#DB2777"
]


def _read_settings():
    try:
        with open(SETTINGS_FILE, "r", encoding="utf-8") as file:
            data = json.load(file)
        if isinstance(data, dict):
            return data
    except (OSError, json.JSONDecodeError):
        pass
    return {}


def save_branding_setting(key, value):
    data = _read_settings()
    data[key] = value
    try:
        with open(SETTINGS_FILE, "w", encoding="utf-8") as file:
            json.dump(data, file, indent=4)
    except OSError as error:
        print("SETTINGS SAVE ERROR:", error)


def get_logo_path():
    override = _read_settings().get("app_logo_path")
    if override and os.path.isfile(override):
        return override
    if os.path.isfile(DEFAULT_LOGO_PNG):
        return DEFAULT_LOGO_PNG
    return APP_ICON_ICO


def _trim_white(image):
    rgb = image.convert("RGB")
    white = Image.new("RGB", rgb.size, (255, 255, 255))
    diff = ImageChops.difference(rgb, white).convert("L")
    mask = diff.point(lambda value: 255 if value > 12 else 0)
    bbox = mask.getbbox()
    if not bbox:
        return image
    padding = int(max(image.size) * 0.015)
    left = max(0, bbox[0] - padding)
    top = max(0, bbox[1] - padding)
    right = min(image.size[0], bbox[2] + padding)
    bottom = min(image.size[1], bbox[3] + padding)
    return image.crop((left, top, right, bottom))


def _remove_white_background(image):
    """Make the outer white background transparent (interior whites kept)."""

    rgba = image.convert("RGBA")
    rgb = rgba.convert("RGB")
    width, height = rgb.size
    marker = (0, 255, 0)

    for point in (
        (0, 0), (width - 1, 0),
        (0, height - 1), (width - 1, height - 1)
    ):
        try:
            ImageDraw.floodfill(rgb, point, marker, thresh=36)
        except Exception:
            pass

    diff = ImageChops.difference(
        rgb, Image.new("RGB", (width, height), marker)
    ).convert("L")
    mask = diff.point(lambda value: 0 if value < 24 else 255)

    try:
        mask = mask.filter(ImageFilter.MinFilter(3))
        mask = mask.filter(ImageFilter.GaussianBlur(0.5))
    except Exception:
        pass

    rgba.putalpha(mask)
    bbox = rgba.getbbox()
    if bbox:
        rgba = rgba.crop(bbox)
    return rgba


def _clean_logo_artwork(source):
    """Logo artwork with transparent background, cropped to content."""

    rgba = source.convert("RGBA")
    alpha = rgba.getchannel("A")
    try:
        alpha_min, _alpha_max = alpha.getextrema()
    except Exception:
        alpha_min = 255

    if alpha_min < 250:
        bbox = alpha.getbbox()
        if bbox and bbox != (0, 0, rgba.size[0], rgba.size[1]):
            rgba = rgba.crop(bbox)
        return rgba

    return _remove_white_background(rgba)


def _subject_square(artwork, ratio=0.84):
    """Square crop focused on the main subject (keeps icon readable small)."""

    width, height = artwork.size
    if width <= 0 or height <= 0:
        return artwork

    aspect = width / height
    if 0.9 <= aspect <= 1.12:
        side = min(width, height)
        left = (width - side) // 2
        top = (height - side) // 2
        return artwork.crop((left, top, left + side, top + side))

    side = max(1, int(min(width, height) * ratio))
    left = (width - side) // 2
    top = (height - side) // 2 - int(height * 0.02)
    top = max(0, min(top, height - side))
    return artwork.crop((left, top, left + side, top + side))


def _rounded_mask(size, radius):
    size = int(size)
    scale = 4
    big = size * scale
    mask = Image.new("L", (big, big), 0)
    ImageDraw.Draw(mask).rounded_rectangle(
        (0, 0, big - 1, big - 1),
        radius=max(1, int(round(radius * scale))),
        fill=255
    )
    return mask.resize((size, size), Image.Resampling.LANCZOS)


def _circle_mask(size, scale=4):
    size = int(size)
    big = size * scale
    mask = Image.new("L", (big, big), 0)
    ImageDraw.Draw(mask).ellipse((0, 0, big - 1, big - 1), fill=255)
    return mask.resize((size, size), Image.Resampling.LANCZOS)


def load_logo_pil(size=None, rounded=True):
    path = get_logo_path()
    try:
        mtime = os.path.getmtime(path)
    except OSError:
        return None

    key = (path, mtime, size, rounded)
    if key in _LOGO_PIL_CACHE:
        return _LOGO_PIL_CACHE[key]

    try:
        image = Image.open(path).convert("RGBA")

        if rounded:
            artwork = _clean_logo_artwork(image)
            side = max(artwork.size)
            pad = max(2, int(side * 0.03))
            tile_side = side + pad * 2

            tile = Image.new(
                "RGBA",
                (tile_side, tile_side),
                (0, 0, 0, 0)
            )
            tile.alpha_composite(
                artwork,
                (
                    (tile_side - artwork.size[0]) // 2,
                    (tile_side - artwork.size[1]) // 2
                )
            )
            if size:
                tile = tile.resize(
                    (int(size), int(size)),
                    Image.Resampling.LANCZOS
                )
            image = tile
        elif size:
            image = image.resize(
                (int(size), int(size)),
                Image.Resampling.LANCZOS
            )

        _LOGO_PIL_CACHE[key] = image
        return image

    except Exception as error:
        print("LOGO LOAD ERROR:", error)
        return None


def get_logo_photo(size=44, rounded=True, master=None):
    path = get_logo_path()
    try:
        mtime = os.path.getmtime(path)
    except OSError:
        mtime = 0

    key = (path, mtime, int(size), rounded, id(master) if master else 0)
    if key in _LOGO_PHOTO_CACHE:
        return _LOGO_PHOTO_CACHE[key]

    image = load_logo_pil(size, rounded)
    if image is None:
        return None

    try:
        if master is not None:
            photo = ImageTk.PhotoImage(image, master=master)
        else:
            photo = ImageTk.PhotoImage(image)
    except Exception:
        photo = ImageTk.PhotoImage(image)

    _LOGO_PHOTO_CACHE[key] = photo
    return photo


_ICON_PLATE_TOP = (46, 96, 220)
_ICON_PLATE_BOTTOM = (10, 22, 58)
_ICON_RIM = (53, 232, 255)


def load_app_icon_pil(size):
    """Square app icon (taskbar / title bar / sidebar tile).

    The logo artwork is cleaned (transparent background), focused on the
    main subject and placed on a glowing rounded plate so every detail
    stays readable even at small sizes.
    """

    path = get_logo_path()
    try:
        mtime = os.path.getmtime(path)
    except OSError:
        return None

    size = int(size)
    key = ("app_icon", path, mtime, size)
    if key in _LOGO_PIL_CACHE:
        return _LOGO_PIL_CACHE[key]

    try:
        source = Image.open(path).convert("RGBA")
        artwork = _clean_logo_artwork(source)
        square = _subject_square(artwork)

        scale = 6
        big = max(24, size * scale)
        radius = int(big * 0.23)
        box = (0, 0, big - 1, big - 1)

        tile_mask = Image.new("L", (big, big), 0)
        ImageDraw.Draw(tile_mask).rounded_rectangle(
            box,
            radius=radius,
            fill=255
        )

        plate = Image.new("RGBA", (big, big), (0, 0, 0, 255))
        plate_draw = ImageDraw.Draw(plate)
        for y in range(big):
            ratio = y / max(1, big - 1)
            plate_draw.line(
                (0, y, big, y),
                fill=(
                    int(_ICON_PLATE_TOP[0] + (_ICON_PLATE_BOTTOM[0] - _ICON_PLATE_TOP[0]) * ratio),
                    int(_ICON_PLATE_TOP[1] + (_ICON_PLATE_BOTTOM[1] - _ICON_PLATE_TOP[1]) * ratio),
                    int(_ICON_PLATE_TOP[2] + (_ICON_PLATE_BOTTOM[2] - _ICON_PLATE_TOP[2]) * ratio),
                    255
                )
            )

        tile = Image.new("RGBA", (big, big), (0, 0, 0, 0))
        tile.paste(plate, (0, 0), tile_mask)

        # Soft top glow for depth
        glow = Image.new("RGBA", (big, big), (0, 0, 0, 0))
        ImageDraw.Draw(glow).ellipse(
            (-big * 0.25, -big * 0.55, big * 1.25, big * 0.45),
            fill=(90, 170, 255, 70)
        )
        glow = glow.filter(ImageFilter.GaussianBlur(big * 0.08))
        glow.putalpha(
            ImageChops.multiply(glow.getchannel("A"), tile_mask)
        )
        tile.alpha_composite(glow)

        # Artwork centred inside the plate with breathing room
        pad_ratio = 0.10
        inner = int(big * (1 - pad_ratio * 2))
        width, height = square.size
        art_scale = min(inner / width, inner / height)
        art_w = max(1, int(round(width * art_scale)))
        art_h = max(1, int(round(height * art_scale)))
        art_image = square.resize(
            (art_w, art_h),
            Image.Resampling.LANCZOS
        )
        tile.alpha_composite(
            art_image,
            ((big - art_w) // 2, (big - art_h) // 2)
        )

        # Glowing rim
        rim = Image.new("RGBA", (big, big), (0, 0, 0, 0))
        inset = max(1, int(big * 0.012))
        ImageDraw.Draw(rim).rounded_rectangle(
            (inset, inset, big - 1 - inset, big - 1 - inset),
            radius=radius,
            outline=_ICON_RIM + (235,),
            width=max(2, int(big * 0.03))
        )
        tile.alpha_composite(rim)

        tile.putalpha(
            ImageChops.multiply(tile.getchannel("A"), tile_mask)
        )

        image = tile.resize((size, size), Image.Resampling.LANCZOS)
        _LOGO_PIL_CACHE[key] = image
        return image

    except Exception as error:
        print("APP ICON LOAD ERROR:", error)
        return None


def get_app_icon_photo(size=54, master=None):
    path = get_logo_path()
    try:
        mtime = os.path.getmtime(path)
    except OSError:
        mtime = 0

    key = (path, mtime, int(size), id(master) if master else 0)
    if key in _ICON_PHOTO_CACHE:
        return _ICON_PHOTO_CACHE[key]

    image = load_app_icon_pil(size)
    if image is None:
        return None

    try:
        if master is not None:
            photo = ImageTk.PhotoImage(image, master=master)
        else:
            photo = ImageTk.PhotoImage(image)
    except Exception:
        photo = ImageTk.PhotoImage(image)

    _ICON_PHOTO_CACHE[key] = photo
    return photo


_ROUND_PIL_CACHE = {}
_ROUND_PHOTO_CACHE = {}


def _hex_to_rgb(color):
    try:
        return ImageColor.getrgb(color)[:3]
    except Exception:
        return (0, 0, 0)


def get_round_rect_pil(width, height, radius=16, fill=None, fill_bottom=None,
                       outline=None, outline_width=2, highlight=None):
    """Anti-aliased rounded rectangle rendered at 4x and downscaled.

    Tk canvas polygons cannot anti-alias their curves; rendering the shape
    with Pillow keeps every border perfectly smooth on every redraw.
    """

    width = int(width)
    height = int(height)
    key = (
        width, height, int(radius), fill, fill_bottom,
        outline, float(outline_width), highlight
    )
    if key in _ROUND_PIL_CACHE:
        return _ROUND_PIL_CACHE[key]

    try:
        scale = 4
        big_w = max(2, width * scale)
        big_h = max(2, height * scale)
        r = max(0, min(int(radius) * scale, big_w // 2, big_h // 2))
        box = (0, 0, big_w - 1, big_h - 1)

        img = Image.new("RGBA", (big_w, big_h), (0, 0, 0, 0))
        draw = ImageDraw.Draw(img)

        if fill_bottom:
            mask = Image.new("L", (big_w, big_h), 0)
            ImageDraw.Draw(mask).rounded_rectangle(box, radius=r, fill=255)
            top = _hex_to_rgb(fill or fill_bottom)
            bottom = _hex_to_rgb(fill_bottom)
            grad = Image.new("RGBA", (big_w, big_h), top + (255,))
            grad_draw = ImageDraw.Draw(grad)
            for y in range(big_h):
                t = y / max(1, big_h - 1)
                grad_draw.line(
                    (0, y, big_w, y),
                    fill=(
                        int(round(top[0] + (bottom[0] - top[0]) * t)),
                        int(round(top[1] + (bottom[1] - top[1]) * t)),
                        int(round(top[2] + (bottom[2] - top[2]) * t)),
                        255
                    )
                )
            if highlight:
                inset_x = max(r + scale, int(big_w * 0.12))
                line_y = max(2 * scale, int(big_h * 0.11))
                grad_draw.line(
                    (inset_x, line_y, big_w - inset_x, line_y),
                    fill=highlight,
                    width=max(2, int(scale * 1.5))
                )
            img.paste(grad, (0, 0), mask)
            draw = ImageDraw.Draw(img)
        elif fill:
            draw.rounded_rectangle(box, radius=r, fill=fill)

        if outline:
            ow = max(1, int(round(float(outline_width) * scale)))
            draw.rounded_rectangle(box, radius=r, outline=outline, width=ow)

        image = img.resize((width, height), Image.Resampling.LANCZOS)
        _ROUND_PIL_CACHE[key] = image
        return image
    except Exception as error:
        print("ROUND RECT ERROR:", error)
        return None


def get_round_rect_photo(width, height, radius=16, fill=None, fill_bottom=None,
                         outline=None, outline_width=2, highlight=None,
                         master=None):
    key = (
        int(width), int(height), int(radius), fill, fill_bottom,
        outline, float(outline_width), highlight, id(master) if master else 0
    )
    if key in _ROUND_PHOTO_CACHE:
        return _ROUND_PHOTO_CACHE[key]

    image = get_round_rect_pil(
        width, height, radius, fill, fill_bottom,
        outline, outline_width, highlight
    )
    if image is None:
        return None

    try:
        if master is not None:
            photo = ImageTk.PhotoImage(image, master=master)
        else:
            photo = ImageTk.PhotoImage(image)
    except Exception:
        photo = ImageTk.PhotoImage(image)

    _ROUND_PHOTO_CACHE[key] = photo
    return photo


def rebuild_app_icon():
    try:
        sizes = [16, 24, 32, 48, 64, 128, 256]
        frames = {}
        for size in sizes:
            frame = load_app_icon_pil(size)
            if frame is not None:
                frames[size] = frame
        if 256 not in frames:
            return False
        os.makedirs(ASSETS_DIR, exist_ok=True)
        frames[256].save(
            APP_ICON_ICO,
            format="ICO",
            sizes=[(size, size) for size in sizes],
            append_images=[
                frames[size]
                for size in sizes
                if size != 256 and size in frames
            ]
        )
        return True
    except Exception as error:
        print("ICON BUILD ERROR:", error)
        return False


def set_custom_logo(source_path):
    image = Image.open(source_path).convert("RGBA")
    image.thumbnail((1024, 1024), Image.Resampling.LANCZOS)
    os.makedirs(ASSETS_DIR, exist_ok=True)
    image.save(CUSTOM_LOGO_PNG, "PNG")
    save_branding_setting("app_logo_path", CUSTOM_LOGO_PNG)
    rebuild_app_icon()
    return CUSTOM_LOGO_PNG


def reset_custom_logo():
    save_branding_setting("app_logo_path", "")
    rebuild_app_icon()
    return get_logo_path()


def get_avatar_pil(image_path, size):
    if not image_path or not os.path.isfile(image_path):
        return None
    try:
        mtime = os.path.getmtime(image_path)
    except OSError:
        return None

    size = int(size)
    key = (image_path, mtime, size)
    if key in _AVATAR_PIL_CACHE:
        return _AVATAR_PIL_CACHE[key]

    try:
        image = Image.open(image_path)
        try:
            image = ImageOps.exif_transpose(image)
        except Exception:
            pass
        image = image.convert("RGBA")
        image = ImageOps.fit(
            image,
            (size, size),
            Image.Resampling.LANCZOS
        )
        image.putalpha(_circle_mask(size))
        _AVATAR_PIL_CACHE[key] = image
        return image
    except Exception as error:
        print("AVATAR LOAD ERROR:", error)
        return None


def get_avatar_photo(image_path, size, master=None):
    if not image_path or not os.path.isfile(image_path):
        return None
    try:
        mtime = os.path.getmtime(image_path)
    except OSError:
        mtime = 0

    key = (image_path, mtime, int(size), id(master) if master else 0)
    if key in _AVATAR_PHOTO_CACHE:
        return _AVATAR_PHOTO_CACHE[key]

    image = get_avatar_pil(image_path, size)
    if image is None:
        return None

    try:
        if master is not None:
            photo = ImageTk.PhotoImage(image, master=master)
        else:
            photo = ImageTk.PhotoImage(image)
    except Exception:
        photo = ImageTk.PhotoImage(image)

    _AVATAR_PHOTO_CACHE[key] = photo
    return photo


def _avatar_color(name, fill=None):
    if fill:
        return fill
    seed = sum(ord(ch) for ch in str(name or "U"))
    return AVATAR_COLORS[seed % len(AVATAR_COLORS)]


def _avatar_font(font_size):
    for font_name in ("segoeuib.ttf", "arialbd.ttf", "arial.ttf"):
        try:
            return ImageFont.truetype(font_name, int(font_size))
        except Exception:
            continue
    try:
        return ImageFont.load_default(size=int(font_size))
    except Exception:
        return ImageFont.load_default()


def get_circle_avatar_pil(picture_path, name, size, ring="#35E8FF", fill=None, ring_width=2):
    """Smooth circular avatar: ring + photo, or ring + coloured initials.

    Rendered at 4x and downscaled so the circle edges are fully anti-aliased.
    """

    size = int(size)
    if size <= 0:
        return None

    picture = ""
    if picture_path:
        try:
            if os.path.isfile(picture_path):
                picture = picture_path
        except (OSError, TypeError):
            picture = ""

    try:
        mtime = os.path.getmtime(picture) if picture else 0
    except OSError:
        mtime = 0

    color = _avatar_color(name, fill)
    key = (picture, mtime, str(name or ""), size, ring, color, int(ring_width))
    if key in _CIRCLE_AVATAR_PIL_CACHE:
        return _CIRCLE_AVATAR_PIL_CACHE[key]

    try:
        scale = 4
        big = size * scale
        canvas = Image.new("RGBA", (big, big), (0, 0, 0, 0))
        draw = ImageDraw.Draw(canvas)

        if ring:
            draw.ellipse((0, 0, big - 1, big - 1), fill=ring)
            inset = max(1, int(round(ring_width * scale)))
        else:
            inset = 0

        inner_side = big - inset * 2
        inner_box = (inset, inset, inset + inner_side - 1, inset + inner_side - 1)

        photo_image = None
        if picture:
            try:
                photo_image = Image.open(picture)
                try:
                    photo_image = ImageOps.exif_transpose(photo_image)
                except Exception:
                    pass
                photo_image = photo_image.convert("RGBA")
                photo_image = ImageOps.fit(
                    photo_image,
                    (inner_side, inner_side),
                    Image.Resampling.LANCZOS
                )
                inner_mask = Image.new("L", (inner_side, inner_side), 0)
                ImageDraw.Draw(inner_mask).ellipse(
                    (0, 0, inner_side - 1, inner_side - 1),
                    fill=255
                )
                canvas.paste(photo_image, (inset, inset), inner_mask)
            except Exception:
                photo_image = None

        if photo_image is None:
            draw.ellipse(inner_box, fill=color)
            font = _avatar_font(inner_side * 0.4)
            draw.text(
                (big / 2, big / 2),
                initials_of(name),
                font=font,
                fill="#FFFFFF",
                anchor="mm"
            )

        image = canvas.resize((size, size), Image.Resampling.LANCZOS)
        _CIRCLE_AVATAR_PIL_CACHE[key] = image
        return image
    except Exception as error:
        print("CIRCLE AVATAR ERROR:", error)
        return None


def get_circle_avatar_photo(picture_path, name, size, ring="#35E8FF", fill=None, ring_width=2, master=None):
    size = int(size)
    picture = picture_path or ""
    try:
        mtime = os.path.getmtime(picture) if picture and os.path.isfile(picture) else 0
    except OSError:
        mtime = 0

    key = (
        picture, mtime, str(name or ""), size, ring, fill,
        int(ring_width), id(master) if master else 0
    )
    if key in _CIRCLE_AVATAR_PHOTO_CACHE:
        return _CIRCLE_AVATAR_PHOTO_CACHE[key]

    image = get_circle_avatar_pil(picture_path, name, size, ring, fill, ring_width)
    if image is None:
        return None

    try:
        if master is not None:
            photo = ImageTk.PhotoImage(image, master=master)
        else:
            photo = ImageTk.PhotoImage(image)
    except Exception:
        photo = ImageTk.PhotoImage(image)

    _CIRCLE_AVATAR_PHOTO_CACHE[key] = photo
    return photo


def picture_folder():
    base = os.environ.get("LOCALAPPDATA") or os.path.expanduser("~")
    folder = os.path.join(base, "NECTA_BOX_DATA", "profile_pictures")
    os.makedirs(folder, exist_ok=True)
    return folder


def save_avatar_file(source_path, prefix, key, size=360):
    image = Image.open(source_path)
    try:
        image = ImageOps.exif_transpose(image)
    except Exception:
        pass
    image = image.convert("RGBA")
    image = ImageOps.fit(
        image,
        (int(size), int(size)),
        Image.Resampling.LANCZOS
    )
    safe_key = "".join(
        ch for ch in str(key)
        if ch.isalnum() or ch in ("_", "-", " ")
    ).strip() or "user"
    destination = os.path.join(
        picture_folder(),
        f"{prefix}_{safe_key}.png"
    )
    image.save(destination, "PNG")
    return destination


def initials_of(name):
    parts = str(name or "").strip().split()
    if not parts:
        return "U"
    return "".join(part[0] for part in parts[:2]).upper()
