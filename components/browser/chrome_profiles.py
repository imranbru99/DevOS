#!/usr/bin/env python3
"""
DevOS Chrome Profile & Icon Manager

Windows-like Chrome taskbar:
  - Idle pin = Google Chrome logo
  - While profiles run = one avatar icon per open profile (never grouped)
  - When all close = restore the Google Chrome pin

Uses distinct WM classes (chrome-<profile>) and Plasma Icon Tasks launcher swap.
"""

import ctypes
import glob
import hashlib
import io
import json
import os
import re
import shutil
import sys
import tempfile
import time
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont


def _write_icon_bytes(path, body):
    """Publish complete icon files and avoid triggering reloads for identical bytes."""
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    if target.is_file() and target.read_bytes() == body:
        return
    fd, temporary = tempfile.mkstemp(prefix=".devos-icon-", dir=target.parent)
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(body)
            handle.flush()
        os.chmod(temporary, 0o644)
        os.replace(temporary, target)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def _save_icon(image, path):
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    _write_icon_bytes(path, buffer.getvalue())


def _copy_icon(source, destination):
    if os.path.abspath(source) != os.path.abspath(destination):
        _write_icon_bytes(destination, Path(source).read_bytes())


def get_chrome_profiles(config_dir=None):
    """Read all profiles from Google Chrome Local State."""
    if not config_dir:
        config_dir = os.path.expanduser("~/.config/google-chrome")
    local_state_file = os.path.join(config_dir, "Local State")
    profiles = {}
    if os.path.isfile(local_state_file):
        try:
            with open(local_state_file, "r", encoding="utf-8") as f:
                data = json.load(f)
            cache = data.get("profile", {}).get("info_cache", {})
            for key, val in cache.items():
                profiles[key] = profile_label(val if isinstance(val, dict) else {}, key)
        except Exception:
            pass
    # Never invent fake "Work" / Guest Start-menu apps. Empty Chrome config =
    # no profile list yet (user opens Chrome and creates profiles there).
    return profiles


_GAIA_PICTURE_NAMES = (
    "Google Profile Picture.png",
    "Google Profile Picture.jpg",
    "Google Profile Picture.jpeg",
    "Google Profile Picture.webp",
)


def _is_usable_profile_photo(path: str, trusted_name: bool = False) -> bool:
    """True when this file is the account photo Chrome shows for the profile.

    Chrome's unsigned-in placeholders are flat circles (often named avatar_*).
    A real Google profile picture is the file Chrome saved, including portraits
    on a plain background. Those were rejected before, so the taskbar drew a
    letter instead of the photo Windows shows.
    """
    if not path or not os.path.isfile(path):
        return False
    try:
        if os.path.getsize(path) < 120:
            return False
    except OSError:
        return False
    low = os.path.basename(path).lower()
    if not trusted_name:
        # Chrome ships generic avatar_* placeholders that look like the gray person.
        if low.startswith("avatar") or "placeholder" in low or "silhouette" in low:
            return False
        if "idr_profile_avatar" in low or "default_avatar" in low:
            return False
    try:
        raw = Image.open(path).convert("RGBA")
        # Built-in / theme avatars are small simple PNGs; account photos are larger.
        if max(raw.size) < 48:
            return False
        img = raw.resize((32, 32), Image.Resampling.NEAREST)
        pixels = list(img.getdata())
        if not pixels:
            return False

        opaque = [(r, g, b, a) for r, g, b, a in pixels if a >= 40]
        if len(opaque) < 40:
            return False

        # Quantize: Chrome default avatars use a handful of flat colors.
        buckets = {}
        grayish = 0
        colorful = 0
        for r, g, b, a in opaque:
            key = (r // 24, g // 24, b // 24)
            buckets[key] = buckets.get(key, 0) + 1
            mx, mn = max(r, g, b), min(r, g, b)
            if mx - mn <= 28 and mx >= 160:
                grayish += 1  # white/gray person shape
            if mx - mn > 28:
                colorful += 1

        unique = len(buckets)
        top = max(buckets.values()) if buckets else 0
        dominant_share = top / float(len(opaque))
        if trusted_name:
            # One flat fill is a built-in circle, not a person's photo.
            if unique <= 8 and dominant_share >= 0.55:
                return False
            return True
        gray_share = grayish / float(len(opaque))

        # Flat badge: few unique colors + one dominant fill (the colored circle).
        if unique <= 14 and dominant_share >= 0.35:
            return False
        # Colored circle + light person silhouette (green/blue bg + white body).
        if gray_share >= 0.12 and unique <= 20 and dominant_share >= 0.28:
            return False
        # Real photos need many distinct colors — not a cartoon badge.
        if unique < 18:
            return False
        if colorful < max(12, len(opaque) // 8):
            return False
        return True
    except Exception:
        return False


def _read_json(path):
    try:
        with open(path, "r", encoding="utf-8") as handle:
            data = json.load(handle)
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError, TypeError):
        return {}


def _safe_picture_name(name):
    if not isinstance(name, str):
        return ""
    base = os.path.basename(name.strip())
    if not base or base != name.strip():
        return ""
    if not base.lower().endswith((".png", ".jpg", ".jpeg", ".webp")):
        return ""
    return base


def _merged_profile_info(config_dir, profile_key, info):
    """Local State first, then the profile Preferences Chrome writes on sign-in."""
    merged = dict(info or {})
    prefs = _read_json(os.path.join(config_dir, profile_key, "Preferences"))
    prof = prefs.get("profile") if isinstance(prefs.get("profile"), dict) else {}
    for key in ("use_gaia_picture", "gaia_picture_file_name", "avatar_icon", "gaia_name", "name"):
        if merged.get(key) in (None, "") and prof.get(key) not in (None, ""):
            merged[key] = prof.get(key)
    return merged


def get_profile_avatar_path(config_dir, profile_key, info=None):
    """Return the account photo Chrome shows, or None when there is no photo."""
    if not config_dir or not profile_key or profile_key == "guest":
        return None
    folder = os.path.join(config_dir, profile_key)
    info = _merged_profile_info(config_dir, profile_key, info)
    named = _safe_picture_name(info.get("gaia_picture_file_name"))
    candidates = []
    if named:
        candidates.append(os.path.join(folder, named))
    for name in _GAIA_PICTURE_NAMES:
        candidates.append(os.path.join(folder, name))
    try:
        for entry in os.listdir(folder):
            low = entry.lower()
            if "profile picture" in low or low.startswith("gaia"):
                candidates.append(os.path.join(folder, entry))
    except OSError:
        pass

    # One folder down as well. Chrome sometimes keeps the account picture
    # beside the profile, not only in the profile root.
    try:
        for entry in os.listdir(folder):
            nested = os.path.join(folder, entry)
            if not os.path.isdir(nested):
                continue
            if entry == "Accounts":
                for sub_entry in os.listdir(nested):
                    sub = os.path.join(nested, sub_entry)
                    if not os.path.isdir(sub):
                        continue
                    for name in _GAIA_PICTURE_NAMES:
                        candidates.append(os.path.join(sub, name))
                    if named:
                        candidates.append(os.path.join(sub, named))
            for name in os.listdir(nested):
                low = name.lower()
                if "profile picture" in low or "gaia" in low:
                    candidates.append(os.path.join(nested, name))
    except OSError:
        pass

    # Chrome keeps the toolbar account photo here when it has not written
    # "Google Profile Picture.png" into the profile root.
    images_dir = os.path.join(folder, "Accounts", "Avatar Images")
    sized = []
    if os.path.isdir(images_dir):
        for root, _dirs, files in os.walk(images_dir):
            for name in files:
                path = os.path.join(root, name)
                try:
                    sized.append((os.path.getsize(path), path))
                except OSError:
                    continue
    sized.sort(reverse=True)
    for _size, path in sized:
        candidates.append(path)

    seen = set()
    for path in candidates:
        if path in seen:
            continue
        seen.add(path)
        if _accept_account_photo(path):
            return path
    # The toolbar photo is often only a Google picture URL in Preferences.
    # The taskbar cannot badge a face it never saved to disk.
    url = _account_picture_url(folder)
    if url:
        saved = _cached_account_picture(config_dir, profile_key, url)
        if saved and _accept_account_photo(saved):
            return saved
    return None


def avatar_fingerprint(path):
    """Stable id for the current photo bytes. Empty when the file is unreadable."""
    if not path or not os.path.isfile(path):
        return ""
    try:
        digest = hashlib.sha256()
        with open(path, "rb") as handle:
            while True:
                chunk = handle.read(65536)
                if not chunk:
                    break
                digest.update(chunk)
        return digest.hexdigest()[:16]
    except OSError:
        return ""


def profile_icon_fingerprint(name, avatar_path):
    """Photo hash, or the letter fallback when Chrome has no account picture."""
    photo = avatar_fingerprint(avatar_path) if avatar_path else ""
    if photo:
        return "photo:" + photo
    return "letter:" + badge_letter(name or "Chrome")


def profile_icon_file(icons_dir, icon_name, fingerprint):
    """Hashed filename so a new photo is a new path the taskbar will load."""
    short = hashlib.sha256((fingerprint or "none").encode("utf-8")).hexdigest()[:8]
    return os.path.join(icons_dir, f"{icon_name}-{short}.png"), short


def _stamp_path(png_path):
    return png_path + ".stamp"


def _png_ok(path):
    if not path or not os.path.isfile(path):
        return False
    try:
        if os.path.getsize(path) < 400:
            return False
        with Image.open(path) as image:
            image.verify()
        return True
    except Exception:
        return False


def icon_matches_photo(png_path, fingerprint):
    """True when this taskbar icon was built from the photo we have now."""
    if not fingerprint or not _png_ok(png_path):
        return False
    try:
        with open(_stamp_path(png_path), "r", encoding="utf-8") as handle:
            return handle.read().strip() == fingerprint
    except OSError:
        return False


def _account_picture_url(profile_dir: str) -> str:
    """Google account picture URL from a Chrome profile's Preferences."""
    path = os.path.join(profile_dir, "Preferences")
    if not os.path.isfile(path):
        return ""
    try:
        with open(path, encoding="utf-8", errors="replace") as handle:
            data = json.load(handle)
    except (OSError, json.JSONDecodeError):
        return ""
    accounts = data.get("account_info") or []
    if isinstance(accounts, dict):
        accounts = list(accounts.values())
    for account in accounts:
        if not isinstance(account, dict):
            continue
        url = str(account.get("picture_url") or "").strip()
        if url.startswith("https://"):
            return url
    return ""


def _cached_account_picture(config_dir: str, profile_key: str, url: str) -> str:
    """Save the toolbar picture once. Later passes reuse the file."""
    if not url.startswith("https://"):
        return ""
    try:
        from urllib.parse import urlparse
        from urllib.request import Request, urlopen
    except Exception:
        return ""
    host = (urlparse(url).hostname or "").lower()
    if not host.endswith(("googleusercontent.com", "ggpht.com", "google.com")):
        return ""
    home = os.path.dirname(os.path.dirname(os.path.abspath(config_dir)))
    cache = os.path.join(home, ".cache", "devos", "chrome-avatars")
    try:
        os.makedirs(cache, exist_ok=True)
    except OSError:
        return ""
    dest = os.path.join(cache, f"{slugify(profile_key or 'profile')}.png")
    meta = dest + ".url"
    try:
        if os.path.isfile(dest) and os.path.isfile(meta):
            with open(meta, encoding="utf-8") as handle:
                if handle.read().strip() == url and _accept_account_photo(dest):
                    return dest
    except OSError:
        pass
    try:
        req = Request(url, headers={"User-Agent": "DevOS"})
        with urlopen(req, timeout=8) as resp:
            blob = resp.read(2_000_000)
        part = dest + ".part"
        with open(part, "wb") as handle:
            handle.write(blob)
        _save_icon(Image.open(part).convert("RGBA"), dest)
        os.remove(part)
        with open(meta, "w", encoding="utf-8") as handle:
            handle.write(url)
    except Exception:
        return ""
    return dest if os.path.isfile(dest) else ""


def _accept_account_photo(path: str) -> bool:
    """True for a Google account picture file.

    Files Chrome names as the account picture are the photo. The strict color
    check is only for unnamed images, so a real picture is not rejected for
    looking simple.
    """
    if not path or not os.path.isfile(path):
        return False
    low = os.path.basename(path).lower()
    parent = os.path.basename(os.path.dirname(path)).lower()
    named = (
        "profile picture" in low
        or "gaia" in low
        or parent == "avatar images"
        or os.path.basename(os.path.dirname(os.path.dirname(path))).lower() == "avatar images"
    )
    if not named:
        return _is_usable_profile_photo(path)
    try:
        if os.path.getsize(path) < 32:
            return False
        with Image.open(path) as img:
            if max(img.size) < 24:
                return False
        return True
    except Exception:
        return False
def get_chrome_profile_details(config_dir=None):
    """Map profile directory → {name, avatar} for icon generation."""
    if not config_dir:
        config_dir = os.path.expanduser("~/.config/google-chrome")
    details = {}
    local_state_file = os.path.join(config_dir, "Local State")
    cache = {}
    if os.path.isfile(local_state_file):
        try:
            with open(local_state_file, "r", encoding="utf-8") as f:
                cache = json.load(f).get("profile", {}).get("info_cache", {}) or {}
        except Exception:
            cache = {}
    profiles = get_chrome_profiles(config_dir)
    for key, name in profiles.items():
        info = cache.get(key) or {}
        details[key] = {
            "name": name,
            "avatar": get_profile_avatar_path(config_dir, key, info),
        }
    return details


def slugify(name):
    """Convert a profile name or key to a safe filename slug."""
    s = re.sub(r"[^\w\d]+", "-", name.strip().lower()).strip("-")
    return s or "default"


_GENERIC_PROFILE_NAMES = {
    "main",
    "your chrome",
    "chrome",
    "default",
    "user",
    "person 1",
}


def _is_generic_profile_name(name):
    """True for Chrome's own placeholder names, not a name the person chose."""
    key = (name or "").strip().lower()
    if key in _GENERIC_PROFILE_NAMES:
        return True
    return bool(re.fullmatch(r"(person|profile)\s+\d+", key))


def profile_label(info, fallback=""):
    """
    Name to show on the taskbar.

    Chrome's menu prints "IMRAN • Main": IMRAN is the Google account and Main
    is the leftover profile name. A badge built from Main is the letter M,
    the same letter as Mirza. Prefer the Google account when the profile name
    is still that placeholder.
    """
    if not isinstance(info, dict):
        info = {}
    name = (info.get("name") or "").strip()
    given = (info.get("gaia_given_name") or "").strip()
    if not given:
        full = (info.get("gaia_name") or "").strip()
        given = full.split()[0] if full else ""
    if _is_generic_profile_name(name) and given:
        return given
    return name or given or (fallback or "").strip() or "Chrome"


def badge_letter(name):
    """One capital letter for the taskbar pill. Mirza → M, IMRAN → I."""
    for ch in (name or ""):
        if ch.isalnum():
            return ch.upper()
    return "C"


def get_profile_color(name):
    """Return a distinct, high-contrast background color for each profile banner."""
    PRESET_COLORS = {
        "work": (26, 115, 232),      # Google Blue
        "default": (26, 115, 232),
        "blog": (216, 27, 96),       # Berry / Magenta
        "mirza": (13, 148, 136),     # Teal
        "tony": (124, 58, 237),      # Royal Purple
        "guest": (71, 85, 105),      # Slate Gray
        "traveling": (217, 119, 6),  # Amber
        "imran": (220, 38, 38),      # Crimson Red
        "nipun": (22, 163, 74),      # Emerald Green
    }
    key = name.strip().lower()
    if key in PRESET_COLORS:
        return PRESET_COLORS[key]

    PALETTE = [
        (26, 115, 232),
        (216, 27, 96),
        (13, 148, 136),
        (124, 58, 237),
        (217, 119, 6),
        (220, 38, 38),
        (22, 163, 74),
        (8, 145, 178),
        (234, 88, 12),
    ]
    h = int(hashlib.md5(key.encode("utf-8")).hexdigest(), 16)
    return PALETTE[h % len(PALETTE)]


def get_stock_chrome_icon():
    """Find the base clean Google Chrome icon."""
    for candidate in [
        "/usr/share/icons/hicolor/128x128/apps/google-chrome.png",
        "/usr/share/icons/hicolor/48x48/apps/google-chrome.png",
        "/usr/share/pixmaps/google-chrome.png",
    ]:
        if os.path.isfile(candidate):
            return candidate
    return None


def _circle_crop(avatar, size):
    """Return a circular RGBA avatar at the given pixel size."""
    av = avatar.convert("RGBA").resize((size, size), Image.Resampling.LANCZOS)
    mask = Image.new("L", (size, size), 0)
    ImageDraw.Draw(mask).ellipse((0, 0, size - 1, size - 1), fill=255)
    out = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    out.paste(av, (0, 0), mask)
    return out


def _profile_initial(name: str) -> str:
    """First letter of the profile name for badge fallback (Guest → G)."""
    text = (name or "").strip()
    if not text:
        return "C"
    for ch in text:
        if ch.isalnum():
            return ch.upper()
    return text[0].upper()


def _draw_letter_badge(img, name: str) -> None:
    """Paint a large colored first-letter badge (never the gray person silhouette)."""
    initial = _profile_initial(name)
    short = (name or "Chrome").strip().split()[0][:8] if (name or "").strip() else "Chrome"
    bg_color = get_profile_color(name or "Chrome")
    font = None
    font_sm = None
    for font_path in [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
        "/usr/share/fonts/truetype/freefont/FreeSansBold.ttf",
        "/usr/share/fonts/opentype/noto/NotoSans-Bold.ttf",
        "/usr/share/fonts/truetype/noto/NotoSans-Bold.ttf",
    ]:
        if os.path.isfile(font_path):
            try:
                font = ImageFont.truetype(font_path, 48)
                font_sm = ImageFont.truetype(font_path, 13)
                break
            except Exception:
                pass
    # Large corner badge so the letter stays readable at 48px taskbar size.
    badge_size = 76
    ring = 5
    outer = badge_size + ring * 2
    badge = Image.new("RGBA", (outer, outer), (0, 0, 0, 0))
    bdraw = ImageDraw.Draw(badge)
    bdraw.ellipse((0, 0, outer - 1, outer - 1), fill=(255, 255, 255, 250))
    bdraw.ellipse(
        (ring, ring, ring + badge_size - 1, ring + badge_size - 1),
        fill=bg_color + (255,),
    )
    if font:
        bdraw.text(
            (outer // 2, outer // 2 - 1),
            initial,
            fill=(255, 255, 255, 255),
            font=font,
            anchor="mm",
        )
    else:
        bdraw.text(
            (outer // 2, outer // 2),
            initial,
            fill=(255, 255, 255, 255),
            anchor="mm",
        )
    img.alpha_composite(badge, (128 - outer - 1, 128 - outer - 1))
    if font_sm and short:
        strip_h = 20
        strip = Image.new("RGBA", (128, strip_h), (0, 0, 0, 0))
        sdraw = ImageDraw.Draw(strip)
        sdraw.rounded_rectangle(
            [2, 0, 126, strip_h - 1],
            radius=6,
            fill=bg_color + (235,),
        )
        sdraw.text(
            (64, strip_h // 2),
            short.upper(),
            fill=(255, 255, 255, 255),
            font=font_sm,
            anchor="mm",
        )
        img.alpha_composite(strip, (0, 2))


def _draw_photo_badge(img, avatar_path: str) -> bool:
    """Windows-style corner photo. The Chrome logo stays visible."""
    try:
        badge_size = 86
        ring = 4
        photo = _circle_crop(Image.open(avatar_path), badge_size)
        outer = badge_size + ring * 2
        badge = Image.new("RGBA", (outer, outer), (0, 0, 0, 0))
        ImageDraw.Draw(badge).ellipse((0, 0, outer - 1, outer - 1), fill=(255, 255, 255, 255))
        badge.paste(photo, (ring, ring), photo)
        img.alpha_composite(badge, (128 - outer - 1, 128 - outer - 1))
        return True
    except Exception:
        return False


def generate_badged_icon(name, output_48, output_128=None, base_icon=None, avatar_path=None):
    """
    Windows-style Chrome profile icon: stock Chrome logo + badge.

    The Chrome logo is the button. The account photo is the corner badge,
    the same arrangement Windows uses. A photo never replaces the logo.

    Badge priority:
      1) Real Google account photo (Gaia)
      2) Colored circle with the profile name's FIRST CHARACTER
         (profiles with no photo — never leave blank / gray person)
    """
    if not base_icon or not os.path.isfile(base_icon):
        base_icon = get_stock_chrome_icon()

    if base_icon and os.path.isfile(base_icon):
        img = Image.open(base_icon).convert("RGBA").resize((128, 128), Image.Resampling.LANCZOS)
    else:
        img = Image.new("RGBA", (128, 128), (0, 0, 0, 0))
        ImageDraw.Draw(img).ellipse([8, 8, 120, 120], fill=(66, 133, 244, 255))
    # Always a new context. `draw` used to exist only when the Chrome logo was
    # missing, so a normal install crashed here and the footer kept one icon.
    draw = ImageDraw.Draw(img)
    if avatar_path and _accept_account_photo(avatar_path) and _draw_photo_badge(img, avatar_path):
        os.makedirs(os.path.dirname(os.path.abspath(output_48)), exist_ok=True)
        _save_icon(img.resize((48, 48), Image.Resampling.LANCZOS), output_48)
        _write_badge_stamp(output_48, avatar_path)
        if output_128:
            os.makedirs(os.path.dirname(os.path.abspath(output_128)), exist_ok=True)
            _save_icon(img, output_128)
            _write_badge_stamp(output_128, avatar_path)
        return

    label = badge_letter(name)
    bg_color = get_profile_color(name or "Chrome")
    font = None
    for font_path in [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
        "/usr/share/fonts/truetype/freefont/FreeSansBold.ttf",
    ]:
        if os.path.isfile(font_path):
            try:
                font = ImageFont.truetype(font_path, 42)
                break
            except Exception:
                pass
    if font is None:
        try:
            font = ImageFont.load_default(size=42)
        except (TypeError, OSError):
            font = ImageFont.load_default()
    draw.rounded_rectangle(
        [4, 76, 124, 124],
        radius=12,
        fill=bg_color,
        outline=(255, 255, 255, 230),
        width=3,
    )
    if font:
        draw.text((64, 100), label, fill=(255, 255, 255), font=font, anchor="mm")
    else:
        draw.text((64, 100), label, fill=(255, 255, 255), anchor="mm")

    os.makedirs(os.path.dirname(os.path.abspath(output_48)), exist_ok=True)
    img_48 = img.resize((48, 48), Image.Resampling.LANCZOS)
    _save_icon(img_48, output_48)
    _write_badge_stamp(output_48, None)

    if output_128:
        os.makedirs(os.path.dirname(os.path.abspath(output_128)), exist_ok=True)
        _save_icon(img, output_128)
        _write_badge_stamp(output_128, None)


_ICONS_CHANGED = False


def ensure_badged_icon(name, output_48, output_128, avatar_path, fingerprint):
    """Write the taskbar icon when the photo is missing, broken, or changed.

    Returns True when a new PNG was written.
    """
    global _ICONS_CHANGED
    if icon_matches_photo(output_48, fingerprint) and (
        not output_128 or icon_matches_photo(output_128, fingerprint)
    ):
        return False
    generate_badged_icon(name, output_48, output_128, avatar_path=avatar_path)
    for path in (output_48, output_128):
        if not path:
            continue
        try:
            with open(_stamp_path(path), "w", encoding="utf-8") as handle:
                handle.write(fingerprint or "")
        except OSError:
            pass
    _ICONS_CHANGED = True
    return True


def update_google_chrome_desktop(home_dir, all_profiles):
    """Add Desktop Actions for all profiles to google-chrome.desktop."""
    desktop_file = os.path.join(home_dir, ".local/share/applications/google-chrome.desktop")
    if not os.path.isfile(desktop_file):
        desktop_file = "/usr/local/share/applications/google-chrome.desktop"
    if not os.path.isfile(desktop_file):
        return

    devos_bin = (
        os.path.join(home_dir, ".local/bin/devos-browser")
        if os.path.isfile(os.path.join(home_dir, ".local/bin/devos-browser"))
        else "/usr/local/bin/devos-browser"
    )

    action_keys = ["new-window", "new-private-window", "new-guest-window"]
    action_blocks = []

    for key, name in all_profiles:
        slug = slugify(key if key == "guest" else (name or key))
        action_id = f"profile-{slug}"
        action_keys.append(action_id)

        if key == "guest":
            exec_line = f"{devos_bin} --guest --class=chrome-guest"
            icon_line = "chrome-guest"
        else:
            exec_line = f'{devos_bin} --profile-directory="{key}" --class=chrome-{slug}'
            icon_line = f"chrome-{slug}"

        action_blocks.append(f"""
[Desktop Action {action_id}]
Name={name}
Exec={exec_line}
Icon={icon_line}
""")

    actions_str = ";".join(action_keys) + ";"
    user_desktop = os.path.join(home_dir, ".local/share/applications/google-chrome.desktop")
    default_key = next((k for k, _ in all_profiles if k != "guest"), "Default")
    default_slug = slugify(next((n for k, n in all_profiles if k == default_key), "Chrome"))

    # Idle pin keeps stock Chrome class; running profiles use chrome-<slug>.
    base_content = f"""[Desktop Entry]
Version=1.0
Name=Google Chrome
GenericName=Web Browser
Comment=Access the Internet
Exec={devos_bin} %U
StartupNotify=true
StartupWMClass=google-chrome
Terminal=false
Icon=google-chrome
Type=Application
Categories=Network;WebBrowser;
MimeType=application/pdf;application/rdf+xml;application/rss+xml;application/xhtml+xml;application/xhtml_xml;application/xml;image/gif;image/jpeg;image/png;image/webp;text/html;text/xml;x-scheme-handler/http;x-scheme-handler/https;
Actions={actions_str}

[Desktop Action new-window]
Name=New Window
Exec={devos_bin} --profile-directory="{default_key}" --class=chrome-{default_slug}

[Desktop Action new-private-window]
Name=New Incognito Window
Exec={devos_bin} --incognito --class=chrome-{default_slug}

[Desktop Action new-guest-window]
Name=New Guest Window
Exec={devos_bin} --guest --class=chrome-guest
"""
    full_content = base_content + "".join(action_blocks)
    with open(user_desktop, "w", encoding="utf-8") as f:
        f.write(full_content)


def taskbar_icon_path(path) -> str:
    """Content-addressed PNG paths prevent Qt/Plasma reusing stale badge pixels."""
    source = Path(path)
    if not source.is_file():
        return str(path)
    body = source.read_bytes()
    digest = hashlib.sha256(body).hexdigest()[:16]
    target = source.with_name(source.stem + "-" + digest + source.suffix)
    _write_icon_bytes(target, body)
    return str(target)


def _launcher_icon_line(home_dir) -> str:
    """Shared Chrome launchers always use the stock icon."""
    return "google-chrome"


def discover_windows_app_ids(home_dir=None) -> set:
    """Return all known 32-char Chrome PWA app IDs belonging to Windows App."""
    home = home_dir or os.path.expanduser("~")
    ids = set()
    env_id = (os.environ.get("DEVOS_WINDOWS_APP_ID") or "").strip().lower()
    if re.fullmatch(r"[a-z0-9]{32}", env_id):
        ids.add(env_id)
    pin = os.path.join(home, ".config/devos/windows-app-pwa")
    try:
        with open(pin, encoding="utf-8", errors="replace") as handle:
            first = handle.readline().strip().lower()
        if re.fullmatch(r"[a-p]{32}", first):
            ids.add(first)
    except OSError:
        pass
    apps = os.path.join(home, ".local/share/applications")
    try:
        entries = os.listdir(apps)
    except OSError:
        entries = []
    for name in entries:
        low_name = name.lower()
        crx_match = re.fullmatch(r"devos-winapp-crx-([a-z0-9]{32})\.desktop", low_name)
        if crx_match:
            ids.add(crx_match.group(1))
            continue
        if not (low_name.startswith("chrome-") and low_name.endswith(".desktop")):
            continue
        path = os.path.join(apps, name)
        try:
            with open(path, encoding="utf-8", errors="replace") as handle:
                text = handle.read()
        except OSError:
            continue
        low = text.lower()
        if "windows.cloud.microsoft" not in low and "name=windows app" not in low:
            continue
        m = re.search(r"--app-id=([a-z0-9]{32})", low)
        if m:
            ids.add(m.group(1))
        fm = re.fullmatch(r"chrome-([a-z0-9]{32})(?:-default|-profile_\d+)?\.desktop", low_name)
        if fm:
            ids.add(fm.group(1))
    return ids


def repair_windows_app_launcher(home_dir=None) -> str:
    """Put a working Windows App menu entry and crx_ identity aliases in place.

    The menu item was hidden or pointed at a Chrome file this watcher had
    marked NoDisplay, so the click did nothing. Also map Chrome's crx_<app_id>
    class directly to devos-web-winapp so Plasma never falls back to the Chrome
    icon when Windows App opens inside an already-running Chrome process.
    """
    home = home_dir or os.path.expanduser("~")
    apps = os.path.join(home, ".local/share/applications")
    try:
        os.makedirs(apps, exist_ok=True)
    except OSError:
        return ""
    path = os.path.join(apps, "devos-web-winapp.desktop")
    content = """[Desktop Entry]
Type=Application
Name=Windows App
GenericName=Microsoft Cloud PC
Comment=Windows 365, Azure Virtual Desktop and remote apps
Exec=/usr/local/bin/devos-windows-app
Icon=devos-web-winapp
StartupWMClass=chrome-windows.cloud.microsoft__-Default
Terminal=false
Categories=Network;Office;
Keywords=windows;cloud;pc;rdp;azure;virtual desktop;365;
X-DevOS-WebApp=true
"""
    try:
        if not os.path.isfile(path) or open(path, encoding="utf-8").read() != content:
            with open(path, "w", encoding="utf-8") as handle:
                handle.write(content)
    except OSError:
        return ""
    for app_id in sorted(discover_windows_app_ids(home)):
        alias = os.path.join(apps, f"devos-winapp-crx-{app_id}.desktop")
        alias_content = (
            "[Desktop Entry]\n"
            "Type=Application\n"
            "Name=Windows App\n"
            "GenericName=Microsoft Cloud PC\n"
            "Comment=Windows 365, Azure Virtual Desktop and remote apps\n"
            "Exec=/usr/local/bin/devos-windows-app\n"
            "Icon=devos-web-winapp\n"
            f"StartupWMClass=crx_{app_id}\n"
            "Terminal=false\n"
            "NoDisplay=true\n"
            "Categories=Network;Office;\n"
            "X-DevOS-WebApp=true\n"
            "X-DevOS-WindowsAppIdentity=true\n"
        )
        try:
            if not os.path.isfile(alias) or open(alias, encoding="utf-8").read() != alias_content:
                with open(alias, "w", encoding="utf-8") as handle:
                    handle.write(alias_content)
        except OSError:
            continue
    return path


def sync_all_profiles(home_dir=None):
    """Generate all profile icons and desktop launcher entries."""
    if not home_dir:
        home_dir = os.path.expanduser("~")

    icons_dir_48 = os.path.join(home_dir, ".local/share/icons/hicolor/48x48/apps")
    icons_dir_128 = os.path.join(home_dir, ".local/share/icons/hicolor/128x128/apps")
    apps_dir = os.path.join(home_dir, ".local/share/applications")

    os.makedirs(icons_dir_48, exist_ok=True)
    os.makedirs(icons_dir_128, exist_ok=True)
    os.makedirs(apps_dir, exist_ok=True)
    # Badge pictures belong in these folders. A theme file here hides every
    # other application icon after the next start.
    repair_user_icon_theme(home_dir)

    chrome_dir = os.path.join(home_dir, ".config/google-chrome")
    details = get_chrome_profile_details(chrome_dir)
    profiles = {k: v["name"] for k, v in details.items()}

    # Real Chrome profiles only; Guest is a right-click action, not a fake person.
    real_profiles = list(profiles.items())
    all_profiles = list(real_profiles)
    all_profiles.append(("guest", "Guest"))

    created_desktops = []

    devos_bin = (
        os.path.join(home_dir, ".local/bin/devos-browser")
        if os.path.isfile(os.path.join(home_dir, ".local/bin/devos-browser"))
        else "/usr/local/bin/devos-browser"
    )

    # Build complete desktop actions for switching to any profile or guest mode
    action_keys = ["new-window", "new-private-window", "new-guest-window"]
    action_blocks = []

    for key, name in all_profiles:
        slug = slugify(key if key == "guest" else (name or key))
        action_id = f"profile-{slug}"
        action_keys.append(action_id)

        if key == "guest":
            exec_line = f"{devos_bin} --guest --class=chrome-guest"
            icon_line = "chrome-guest"
        else:
            exec_line = f'{devos_bin} --profile-directory="{key}" --class=chrome-{slug}'
            icon_line = f"chrome-{slug}"

        action_blocks.append(f"""
[Desktop Action {action_id}]
Name={name}
Exec={exec_line}
Icon={icon_line}
""")

    actions_str = ";".join(action_keys) + ";"
    # Idle Chrome pin always uses Default (or first real profile) — never Guest.
    default_key = "Default" if "Default" in profiles else (
        real_profiles[0][0] if real_profiles else "Default"
    )
    default_name = profiles.get(default_key, "Chrome")
    default_slug = slugify(default_name) if profiles else "chrome"
    default_class = "google-chrome" if not profiles else f"chrome-{default_slug}"
    common_actions = f"""Actions={actions_str}

[Desktop Action new-window]
Name=New Window
Exec={devos_bin} --profile-directory="{default_key}" --class={default_class}

[Desktop Action new-private-window]
Name=New Incognito Window
Exec={devos_bin} --incognito --class={default_class}

[Desktop Action new-guest-window]
Name=New Guest Window
Exec={devos_bin} --guest --class=chrome-guest
""" + "".join(action_blocks)

    for key, name in all_profiles:
        slug = slugify(key if key == "guest" else (name or key))
        icon_name = f"chrome-{slug}"
        icon_file_48 = os.path.join(icons_dir_48, f"{icon_name}.png")
        icon_file_128 = os.path.join(icons_dir_128, f"{icon_name}.png")
        avatar = None if key == "guest" else (details.get(key) or {}).get("avatar")
        if not (_badge_is_current(icon_file_48, avatar) and _badge_is_current(icon_file_128, avatar)):
            generate_badged_icon(name, icon_file_48, icon_file_128, avatar_path=avatar)

        desktop_file = os.path.join(apps_dir, f"{icon_name}.desktop")
        wm_class = icon_name

        if key == "guest":
            exec_cmd = f"{devos_bin} --guest --class=chrome-guest"
        else:
            exec_cmd = f'{devos_bin} --profile-directory="{key}" --class={wm_class}'

        # NoDisplay: taskbar / WM_CLASS matching only — never Start menu clutter.
        # Profiles belong in Chrome's profile picker (and right-click on Chrome).
        content = f"""[Desktop Entry]
Version=1.0
Name=Google Chrome ({name})
GenericName=Web Browser
Comment=Chrome profile — open from Chrome profile manager (not listed in Start)
Exec={exec_cmd} %U
StartupNotify=true
StartupWMClass={wm_class}
Terminal=false
Icon={taskbar_icon_path(icon_file_128)}
Type=Application
Categories=Network;WebBrowser;
NoDisplay=true
Hidden=false
X-DevOS-ChromeProfile=true
{common_actions}"""
        try:
            same = False
            if os.path.isfile(desktop_file):
                with open(desktop_file, encoding="utf-8") as existing:
                    same = existing.read() == content
            if not same:
                with open(desktop_file, "w", encoding="utf-8") as f:
                    f.write(content)
        except OSError:
            pass
        created_desktops.append(desktop_file)

    # Hide any leftover profile launchers that older DevOS builds left visible.
    try:
        for name in os.listdir(apps_dir):
            if not (name.startswith("chrome-") and name.endswith(".desktop")):
                continue
            path = os.path.join(apps_dir, name)
            try:
                text = open(path, encoding="utf-8", errors="replace").read()
            except OSError:
                continue
            if "NoDisplay=true" in text:
                continue
            low = text.lower()
            # Windows App's own launcher. Hiding it makes the menu click do nothing.
            if (
                "windows.cloud.microsoft" in low
                or "windows.cloud.microsoft" in name.lower()
                or "name=windows app" in low
            ):
                continue
            if "X-DevOS-ChromeProfile=true" not in text and "StartupWMClass=chrome-" not in text:
                continue
            if "NoDisplay=" in text:
                text = re.sub(r"(?m)^NoDisplay=.*$", "NoDisplay=true", text)
            else:
                text = text.replace("Type=Application\n", "Type=Application\nNoDisplay=true\n", 1)
                if "NoDisplay=true" not in text:
                    text += "\nNoDisplay=true\n"
            try:
                with open(path, "w", encoding="utf-8") as fh:
                    fh.write(text)
            except OSError:
                pass
    except OSError:
        pass

    # Idle pin: Chrome logo, unless the watcher already badged this account.
    # Copying the stock logo here used to erase the profile photo on every launch.
    icon_line = _launcher_icon_line(home_dir)
    if icon_line == "google-chrome":
        stock = get_stock_chrome_icon()
        for dest in (
            os.path.join(icons_dir_48, "google-chrome.png"),
            os.path.join(icons_dir_128, "google-chrome.png"),
        ):
            try:
                if stock and os.path.isfile(stock):
                    _copy_icon(stock, dest)
                else:
                    generate_badged_icon("Chrome", dest, None, avatar_path=None)
            except OSError:
                pass
    user_desktop = os.path.join(home_dir, ".local/share/applications/google-chrome.desktop")
    base_content = f"""[Desktop Entry]
Version=1.0
Name=Google Chrome
GenericName=Web Browser
Comment=Access the Internet
Exec={devos_bin} --profile-directory="{default_key}" --class={default_class} %U
StartupNotify=true
StartupWMClass=google-chrome
Terminal=false
Icon={icon_line}
Type=Application
Categories=Network;WebBrowser;
MimeType=application/pdf;application/rdf+xml;application/rss+xml;application/xhtml+xml;application/xhtml_xml;application/xml;image/gif;image/jpeg;image/png;image/webp;text/html;text/xml;x-scheme-handler/http;x-scheme-handler/https;
{common_actions}"""
    with open(user_desktop, "w", encoding="utf-8") as f:
        f.write(base_content)

    # WM_CLASS / pin alias only — never a second Start-menu tile (symlink to
    # google-chrome.desktop made Kickoff list Chrome twice under G).
    com_chrome = os.path.join(apps_dir, "com.google.Chrome.desktop")
    try:
        if os.path.lexists(com_chrome):
            os.remove(com_chrome)
        with open(com_chrome, "w", encoding="utf-8") as fh:
            fh.write(
                "[Desktop Entry]\nType=Application\nName=Google Chrome\n"
                "NoDisplay=true\nHidden=true\nX-DevOS-Hidden=true\n"
                f"Exec={devos_bin} %U\nIcon=google-chrome\n"
                "StartupWMClass=google-chrome\nTerminal=false\n"
                "Categories=Network;WebBrowser;\n"
            )
    except OSError:
        pass

    # Ensure ~/.config/devos/chrome-policies/devos-familysafe.json exists with Guest mode enabled
    pol_dir = os.path.join(home_dir, ".config/devos/chrome-policies")
    os.makedirs(pol_dir, exist_ok=True)
    pol_file = os.path.join(pol_dir, "devos-familysafe.json")
    with open(pol_file, "w", encoding="utf-8") as f:
        json.dump(
            {
                "DnsOverHttpsMode": "off",
                "ForceGoogleSafeSearch": True,
                "ForceYouTubeRestrict": 1,
                "IncognitoModeAvailability": 1,
                "BrowserGuestModeEnabled": True,
                "BrowserAddPersonEnabled": True,
            },
            f,
            indent=2,
        )

    # Rename raw https://… Chrome apps and hide duplicates (Windows App twice, etc.).
    try:
        from browser.chrome_start_menu import clean_chrome_start_menu
        clean_chrome_start_menu(Path(apps_dir))
    except Exception:
        try:
            from chrome_start_menu import clean_chrome_start_menu
            clean_chrome_start_menu(Path(apps_dir))
        except Exception:
            pass

    return created_desktops


# --- X11 Window Management & Profile Watcher ---

WINDOW_PROFILE_CACHE = {}
_LAST_PLASMA_LAUNCHERS = None
_APPLIED_CLASS = {}


_ICON_PIXEL_CACHE = {}


def _png_cardinals(path):
    """ARGB words for _NET_WM_ICON. Decode each PNG once until the file changes."""
    st = os.stat(path)
    key = (st.st_mtime_ns, st.st_size)
    cached = _ICON_PIXEL_CACHE.get(path)
    if cached and cached[0] == key:
        return cached[1]
    img = Image.open(path).convert("RGBA")
    w, h = img.size
    raw = img.tobytes()
    pixels = [w, h]
    for i in range(0, len(raw), 4):
        r, g, b, a = raw[i], raw[i + 1], raw[i + 2], raw[i + 3]
        pixels.append((a << 24) | (r << 16) | (g << 8) | b)
    if len(_ICON_PIXEL_CACHE) > 48:
        _ICON_PIXEL_CACHE.clear()
    _ICON_PIXEL_CACHE[path] = (key, pixels)
    return pixels


def set_window_icon(wid, icon_path_48, icon_path_128=None):
    """Set _NET_WM_ICON on an X11 window using libX11.so.6.

    The display pointer and the window id are 64-bit. Without argument types,
    the call is truncated and the task button keeps Chrome's own logo.
    """
    paths = [p for p in [icon_path_48, icon_path_128] if p and os.path.isfile(p)]
    if not paths or not wid:
        return
    try:
        x11 = ctypes.CDLL("libX11.so.6")
        x11.XOpenDisplay.argtypes = [ctypes.c_char_p]
        x11.XOpenDisplay.restype = ctypes.c_void_p
        x11.XInternAtom.argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_int]
        x11.XInternAtom.restype = ctypes.c_ulong
        x11.XChangeProperty.argtypes = [
            ctypes.c_void_p,
            ctypes.c_ulong,
            ctypes.c_ulong,
            ctypes.c_ulong,
            ctypes.c_int,
            ctypes.c_int,
            ctypes.c_void_p,
            ctypes.c_int,
        ]
        x11.XChangeProperty.restype = ctypes.c_int
        x11.XFlush.argtypes = [ctypes.c_void_p]
        x11.XSync.argtypes = [ctypes.c_void_p, ctypes.c_int]
        x11.XSetErrorHandler.argtypes = [ctypes.c_void_p]
        x11.XSetErrorHandler.restype = ctypes.c_void_p
        x11.XCloseDisplay.argtypes = [ctypes.c_void_p]

        disp_name = os.environ.get("DISPLAY")
        if not disp_name:
            for sock in sorted(glob.glob("/tmp/.X11-unix/X*")):
                disp_num = sock.split("/tmp/.X11-unix/X")[-1]
                disp_name = f":{disp_num}"
                break
        display = x11.XOpenDisplay(disp_name.encode() if disp_name else None)
        if not display:
            return
        net_wm_icon = x11.XInternAtom(display, b"_NET_WM_ICON", False)
        cardinal = x11.XInternAtom(display, b"CARDINAL", False)

        pixels = []
        for p in paths:
            pixels.extend(_png_cardinals(p))
        if not pixels:
            x11.XCloseDisplay(display)
            return

        c_data = (ctypes.c_ulong * len(pixels))(*pixels)
        # A window can close after wmctrl enumerates it. Xlib's default
        # BadWindow handler terminates the process, bypassing Python except.
        error_type = ctypes.CFUNCTYPE(ctypes.c_int, ctypes.c_void_p, ctypes.c_void_p)
        error_handler = error_type(lambda _display, _error: 0)
        previous_handler = x11.XSetErrorHandler(ctypes.cast(error_handler, ctypes.c_void_p))
        try:
            x11.XChangeProperty(
                display,
                ctypes.c_ulong(int(wid)),
                net_wm_icon,
                cardinal,
                32,
                0,  # PropModeReplace
                ctypes.cast(c_data, ctypes.c_void_p),
                len(pixels),
            )
            # Drain asynchronous errors while our callback is still alive.
            x11.XSync(display, False)
        finally:
            x11.XCloseDisplay(display)
            x11.XSetErrorHandler(previous_handler)
    except Exception:
        pass


def get_x11_windows():
    """
    Query open X11 windows and return list of dicts:
    [{'id': int, 'title': str, 'wm_class': str}, ...]
    """
    try:
        import subprocess
        out = subprocess.check_output(["wmctrl", "-lx"], text=True, stderr=subprocess.DEVNULL)
    except Exception:
        return []

    windows = []
    for line in out.splitlines():
        parts = line.split(None, 4)
        if len(parts) >= 5:
            wid_str, desktop_num, wm_class, client_machine, title = parts
            try:
                wid = int(wid_str, 16)
            except ValueError:
                continue
            windows.append({
                "id": wid,
                "wm_class": wm_class,
                "title": title,
            })
    return windows


def _kde_desktop_file_name(desktop_slug: str) -> str:
    """Desktop id Plasma uses to find the file. No .desktop suffix."""
    name = (desktop_slug or "").strip()
    if name.lower().endswith(".desktop"):
        name = name[: -len(".desktop")]
    return name


_IDENTITY_ERRORS = set()


def desktop_hint_identity(desktop_slug, home_dir=None):
    """An absolute existing launcher bypasses ambiguous application-cache matches."""
    home = home_dir or os.path.expanduser("~")
    slug = desktop_slug if desktop_slug.endswith(".desktop") else desktop_slug + ".desktop"
    local = Path(home) / ".local/share/applications" / slug
    if local.is_file():
        # Both forms are accepted by KWin. Use the complete existing filename
        # so migration from the old suffix-less hint emits appIdChanged and
        # invalidates Plasma's cached generic launcher after WM_CLASS changes.
        return str(local)
    return _kde_desktop_file_name(slug)


def set_window_desktop_file(wid, desktop_slug, home_dir=None) -> bool:
    """Publish the UTF8_STRING hint KWin actually reads for each X11 window."""
    import subprocess
    if not wid or not desktop_slug:
        return False
    slug = desktop_slug if desktop_slug.endswith(".desktop") else f"{desktop_slug}.desktop"
    home = home_dir or os.path.expanduser("~")
    absolute = os.path.join(home, ".local/share/applications", slug)
    if not os.path.isfile(absolute):
        absolute = f"/usr/share/applications/{slug}"
    error_key = (int(wid), slug)
    try:
        for atom, fmt, value in (
            ("_KDE_NET_WM_DESKTOP_FILE", "8u", desktop_hint_identity(slug, home)),
            ("BAMF_DESKTOP_FILE_HINT", "8s", absolute),
        ):
            # 8s creates STRING. KWin silently ignores that type for the KDE
            # desktop hint. 8u creates the required UTF8_STRING.
            subprocess.run(["xprop", "-id", hex(int(wid)), "-f", atom, fmt, "-set", atom, value],
                           check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, timeout=3)
        _IDENTITY_ERRORS.discard(error_key)
        return True
    except (OSError, subprocess.SubprocessError) as error:
        if error_key not in _IDENTITY_ERRORS:
            print(f"Chrome task identity failed for {hex(int(wid))}: {error}", file=sys.stderr, flush=True)
            _IDENTITY_ERRORS.add(error_key)
        return False


def _install_icon_name(home_dir, icon_name: str, src_48: str, src_128: str = None) -> None:
    """Copy badged PNGs into hicolor under icon_name and refresh the icon cache lightly."""
    home = home_dir or os.path.expanduser("~")
    for size, src in ((48, src_48), (128, src_128 or src_48)):
        if not src or not os.path.isfile(src):
            continue
        dest_dir = os.path.join(home, f".local/share/icons/hicolor/{size}x{size}/apps")
        os.makedirs(dest_dir, exist_ok=True)
        dest = os.path.join(dest_dir, f"{icon_name}.png")
        try:
            if os.path.abspath(src) != os.path.abspath(dest):
                _copy_icon(src, dest)
        except OSError:
            pass
    # A copied file is enough. Rebuilding the icon cache here used to run on
    # every window switch and made the desktop feel like it was loading hard.


def ensure_window_task_desktop(home_dir, prof_name: str, slug: str, wm_class: str, icon_name: str, icon_file: str = None) -> str:
    """
    Create a NoDisplay .desktop whose StartupWMClass matches this ONE window.

    Plasma groups by AppId/WM_CLASS. Two windows that both use chrome-work still
    stack under one tile even with avatar badges — a unique class + desktop
    per window is what actually splits the taskbar.
    """
    home = home_dir or os.path.expanduser("~")
    apps = os.path.join(home, ".local/share/applications")
    os.makedirs(apps, exist_ok=True)
    desktop = f"{wm_class}.desktop"
    path = os.path.join(apps, desktop)
    devos_bin = (
        os.path.join(home, ".local/bin/devos-browser")
        if os.path.isfile(os.path.join(home, ".local/bin/devos-browser"))
        else "/usr/local/bin/devos-browser"
    )
    label = prof_name or slug or "Chrome"
    if slug == "guest" or (prof_name or "").lower() == "guest":
        exec_line = f"{devos_bin} --guest --class={wm_class}"
    else:
        # Best-effort: profile directory may be unknown here; class is what matters for the taskbar.
        exec_line = f"{devos_bin} --class={wm_class}"
    # Absolute Icon= path — Plasma theme lookup often misses new hicolor files
    # and falls back to Chrome's plain logo. The 128px file keeps the photo sharp.
    icon_abs = os.path.join(home, ".local/share/icons/hicolor/128x128/apps", f"{wm_class}.png")
    if not os.path.isfile(icon_abs):
        icon_abs = os.path.join(home, ".local/share/icons/hicolor/48x48/apps", f"{wm_class}.png")
    if not os.path.isfile(icon_abs):
        icon_abs = wm_class
    icon_abs = taskbar_icon_path(icon_abs)
    content = f"""[Desktop Entry]
Version=1.0
Name=Google Chrome ({label})
GenericName=Web Browser
Comment=DevOS per-window Chrome task (not shown in Start menu)
Exec={exec_line} %U
StartupNotify=true
StartupWMClass={wm_class}
Terminal=false
Icon={icon_abs}
Type=Application
Categories=Network;WebBrowser;
NoDisplay=true
Hidden=false
X-DevOS-ChromeWindowTask=true
X-DevOS-ChromeProfileSlug={slug}
"""
    try:
        if os.path.isfile(path):
            with open(path, encoding="utf-8") as fh:
                if fh.read() == content:
                    return desktop
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(content)
    except OSError:
        pass
    return desktop


def window_task_class(slug: str, wid: int) -> str:
    """Unique WM_CLASS so Plasma cannot group two Chrome windows into one tile."""
    base = slugify(slug) or "chrome"
    # Full X11 id. The low 16 bits collide (0x0100002a and 0x0200002a) and those
    # two windows then fall back into one footer group.
    return f"chrome-{base}-w{int(wid) & 0xFFFFFFFF:x}"


def _kwin_unique_key_map(rows, field):
    """Map a row field to a desktop file only when that value belongs to one window.

    A shared Chrome PID must not be used: both of that profile's windows would
    receive one desktop file and the footer would stack them again.
    """
    counts = {}
    for row in rows or []:
        key = str((row or {}).get(field) or "").strip()
        if not key or key == "0":
            continue
        counts[key] = counts.get(key, 0) + 1
    out = {}
    for row in rows or []:
        key = str((row or {}).get(field) or "").strip()
        desk = (row or {}).get("desktop") or ""
        if key and key != "0" and desk and counts.get(key) == 1:
            out[key] = desk
    return out


def kwin_assignment_maps(rows):
    """Split rows into window-id, unique-pid, and unique-title desktop maps."""
    by_window = {}
    for row in rows or []:
        try:
            wid = int((row or {}).get("id") or 0)
        except (TypeError, ValueError):
            wid = 0
        desk = (row or {}).get("desktop") or ""
        if wid > 0 and desk:
            by_window[str(wid)] = desk
    return by_window, _kwin_unique_key_map(rows, "pid"), _kwin_unique_key_map(rows, "title")


def unload_legacy_chrome_script() -> None:
    """Remove the obsolete script without restarting KWin or the panel."""
    import subprocess
    bus = next((name for name in ("qdbus6", "qdbus", "qdbus-qt6") if shutil.which(name)), None)
    if bus:
        try:
            subprocess.run([bus, "org.kde.KWin", "/Scripting", "org.kde.kwin.Scripting.unloadScript", "devoschrometasks"],
                           check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=4)
        except (OSError, subprocess.SubprocessError):
            pass


def read_window_desktop_hint(wid) -> str:
    """Read back the value and type, so an app replacing the hint is detected."""
    import subprocess
    try:
        value = subprocess.check_output(["xprop", "-id", hex(int(wid)), "_KDE_NET_WM_DESKTOP_FILE"],
                                        text=True, stderr=subprocess.DEVNULL, timeout=3)
        match = re.search(r'\(UTF8_STRING\)\s*=\s*"([^"]*)"', value)
        return match.group(1) if match else ""
    except (OSError, subprocess.SubprocessError):
        return ""


def apply_kwin_window_desktops(rows, home_dir=None) -> bool:
    """Compatibility entry point: publish typed hints, never mutate KWin objects."""
    home = home_dir or os.path.expanduser("~")
    success = True
    active = set()
    for row in rows or []:
        wid, desk = row.get("id"), row.get("desktop")
        if not wid or not desk:
            continue
        if not ensure_profile_window_instance(row):
            success = False
        key = f"desk:{wid}"
        active.add(key)
        identity = (home, desk)
        if (_APPLIED_CLASS.get(key) == identity
                and read_window_desktop_hint(wid) == desktop_hint_identity(desk, home)):
            continue
        if set_window_desktop_file(wid, desk, home):
            _APPLIED_CLASS[key] = identity
        else:
            success = False
    for key in list(_APPLIED_CLASS):
        if isinstance(key, str) and key.startswith("desk:") and key not in active:
            del _APPLIED_CLASS[key]
    return success


def set_window_wm_class(wid, class_name, class_inst=None) -> bool:
    """Write a valid two-string WM_CLASS with scoped X11 error handling."""
    instance = class_inst or class_name or "chrome"
    resource_class = class_name or "Google-chrome"
    body = (instance + "\0" + resource_class + "\0").encode("utf-8")
    try:
        x11 = ctypes.CDLL("libX11.so.6")
        x11.XOpenDisplay.argtypes = [ctypes.c_char_p]
        x11.XOpenDisplay.restype = ctypes.c_void_p
        x11.XInternAtom.argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_int]
        x11.XInternAtom.restype = ctypes.c_ulong
        x11.XChangeProperty.argtypes = [ctypes.c_void_p, ctypes.c_ulong, ctypes.c_ulong, ctypes.c_ulong,
                                       ctypes.c_int, ctypes.c_int, ctypes.c_void_p, ctypes.c_int]
        x11.XSync.argtypes = [ctypes.c_void_p, ctypes.c_int]
        x11.XCloseDisplay.argtypes = [ctypes.c_void_p]
        x11.XSetErrorHandler.argtypes = [ctypes.c_void_p]
        x11.XSetErrorHandler.restype = ctypes.c_void_p
        display_name = os.environ.get("DISPLAY")
        display = x11.XOpenDisplay(display_name.encode() if display_name else None)
        if not display:
            return False
        failed = []
        callback_type = ctypes.CFUNCTYPE(ctypes.c_int, ctypes.c_void_p, ctypes.c_void_p)
        def on_error(_display, _error):
            failed.append(True)
            return 0
        callback = callback_type(on_error)
        previous = x11.XSetErrorHandler(ctypes.cast(callback, ctypes.c_void_p))
        try:
            atom = x11.XInternAtom(display, b"WM_CLASS", False)
            string = x11.XInternAtom(display, b"STRING", False)
            data = ctypes.create_string_buffer(body)
            x11.XChangeProperty(display, ctypes.c_ulong(int(wid)), atom, string, 8, 0,
                                ctypes.cast(data, ctypes.c_void_p), len(body))
            x11.XSync(display, False)
            return not failed
        finally:
            x11.XCloseDisplay(display)
            x11.XSetErrorHandler(previous)
    except (OSError, ValueError, ctypes.ArgumentError):
        return False


def ensure_profile_window_instance(row):
    """Only correct an observed mismatching instance; tab changes are irrelevant."""
    instance = row.get("profile_instance") or ""
    if not instance or not instance.startswith("chrome-"):
        return True
    current = (row.get("wm_class") or "").split(".", 1)[0]
    if current.lower() == instance.lower():
        return True
    if not set_window_wm_class(row["id"], "Google-chrome", instance):
        return False
    row["wm_class"] = instance + ".Google-chrome"
    return True


def _find_icontasks_general_section(text: str):
    """Return the exact [Containments][N][Applets][M][Configuration][General] for Icon Tasks."""
    for match in re.finditer(
        r"(?m)^(\[Containments\]\[(\d+)\]\[Applets\]\[(\d+)\])\n",
        text,
    ):
        header, cont, applet = match.group(1), match.group(2), match.group(3)
        # Read only this applet's top-level keys until the next section.
        start = match.end()
        nxt = re.search(r"(?m)^\[", text[start:])
        block = text[start: start + nxt.start()] if nxt else text[start:]
        if re.search(
            r"(?m)^plugin=org\.kde\.plasma\.(icontasks|taskmanager)\s*$",
            block,
        ):
            return f"[Containments][{cont}][Applets][{applet}][Configuration][General]"
    return None


def _cmdline_is_app_window(raw: str) -> bool:
    """Chrome app / PWA command lines are not normal browser windows."""
    low = (raw or "").lower()
    if "windows.cloud.microsoft" in low or "devos/windows-app/" in low:
        return True
    if "--app-id=" in low or "--app=" in low:
        return True
    return False


def _open_chrome_profile_keys():
    """Profile directories of real Chrome browser processes.

    Wayland Chrome does not show up in wmctrl. The footer still has to badge
    those windows, and must not decide Chrome is closed.
    """
    keys = []
    seen = set()
    try:
        entries = os.listdir("/proc")
    except OSError:
        return keys
    for name in entries:
        if not name.isdigit():
            continue
        raw = _read_proc_cmdline(int(name))
        if not raw or "--type=" in raw:
            continue
        low = raw.lower()
        if "chrome" not in low and "chromium" not in low:
            continue
        if _cmdline_is_app_window(raw):
            continue
        key = _profile_key_from_cmdline(raw)
        if not key or key in seen:
            continue
        seen.add(key)
        keys.append(key)
    return keys


_WINAPP_AUTH_TITLES = (
    "sign in to your account",
    "pick an account",
    "approve sign in request",
    "stay signed in",
)


def _is_windows_app_window(window, winapp_ids=None) -> bool:
    """Microsoft Windows App / Cloud PC. Never retag it as a Chrome profile.

    Its class is chrome-windows.cloud.microsoft__-Default or crx_<app_id>.
    Rewriting that class makes KWin drop the window, and treating it as a
    normal Chrome window replaces its taskbar icon with Google Chrome.
    """
    if not isinstance(window, dict):
        return False
    wc = (window.get("wm_class") or "").lower()
    title = (window.get("title") or "").strip().lower()
    is_regular_browser_tab = title.endswith((
        " - google chrome",
        " — google chrome",
        " - chromium",
        " - microsoft edge",
    ))
    if (
        "windows.cloud.microsoft" in wc
        or "devos-windows" in wc
        or "devos-web-winapp" in wc
        or "devos-winapp" in wc
    ):
        return not is_regular_browser_tab
    for app_id in (winapp_ids or ()):
        token = f"crx_{str(app_id).lower()}"
        if token in wc:
            return not is_regular_browser_tab
    if not is_regular_browser_tab:
        if "windows app" in title or "cloud pc" in title or "windows 365" in title:
            return True
        if "setting up windows" in title:
            return True
    return False


def _is_profile_browser_window(window, winapp_ids=None) -> bool:
    """A normal Chrome window. Windows App, Chrome apps, and auth popups are excluded."""
    if not isinstance(window, dict) or _is_windows_app_window(window, winapp_ids=winapp_ids):
        return False
    wc = (window.get("wm_class") or "").lower()
    title = (window.get("title") or "").strip().lower()
    if "crx_" in wc or "setting up" in title:
        return False
    # Never hijack standalone Microsoft Cloud PC sign-in popups into Chrome profile icons.
    if not title.endswith((" - google chrome", " — google chrome", " - chromium", " - microsoft edge")):
        if any(marker in title for marker in _WINAPP_AUTH_TITLES):
            return False
    return "google-chrome" in wc or "chrome-" in wc


def _windows_app_icon_paths() -> tuple:
    """Return existing (48px, 128px) Windows App icon PNG paths if installed."""
    p48 = "/usr/share/icons/hicolor/48x48/apps/devos-web-winapp.png"
    p128 = "/usr/share/icons/hicolor/128x128/apps/devos-web-winapp.png"
    return (p48 if os.path.isfile(p48) else "", p128 if os.path.isfile(p128) else "")


def protect_windows_app_windows(home_dir, windows, winapp_ids=None) -> int:
    """Keep every open Windows App window bound to its own icon, never Chrome.

    Only updates _KDE_NET_WM_DESKTOP_FILE and _NET_WM_ICON; never rewrites
    WM_CLASS so KWin never drops or flickers the Cloud PC window.
    """
    home = home_dir or os.path.expanduser("~")
    ids = set(winapp_ids) if winapp_ids is not None else discover_windows_app_ids(home)
    winapp_wins = [w for w in (windows or []) if _is_windows_app_window(w, winapp_ids=ids)]
    if not winapp_wins:
        return 0
    repair_windows_app_launcher(home)
    expected_hint = desktop_hint_identity("devos-web-winapp.desktop", home)
    icon_48, icon_128 = _windows_app_icon_paths()
    protected = 0
    for w in winapp_wins:
        wid = w.get("id")
        if not wid:
            continue
        key = f"winapp:{wid}"
        if _APPLIED_CLASS.get(key) != expected_hint or read_window_desktop_hint(wid) != expected_hint:
            if set_window_desktop_file(wid, "devos-web-winapp.desktop", home_dir=home):
                _APPLIED_CLASS[key] = expected_hint
        if icon_48 or icon_128:
            set_window_icon(wid, icon_48 or icon_128, icon_128 or icon_48)
        protected += 1
    return protected


def _is_chrome_launcher(entry: str) -> bool:
    """True for Chrome pins; DevOS Browser and Chrome PWAs (e.g. Windows App) stay separate."""
    e = (entry or "").strip().lower()
    if (
        "windows.cloud.microsoft" in e
        or "devos-windows" in e
        or "winapp" in e
        or "windows-app" in e
    ):
        return False
    # Never treat any installed Chrome PWA (chrome-<32-char-id>-*.desktop) as a Chrome browser pin.
    if re.search(r"(?:^|[:/])chrome-[a-p]{32}(?:-default|-profile_\d+)?\.desktop$", e):
        return False
    return (
        "google-chrome.desktop" in e
        or "com.google.chrome.desktop" in e
        or re.search(r"(^|/)chrome-[a-z0-9-]+\.desktop$", e) is not None
        or "applications:chrome-" in e
    )


def _idle_pin_state_path(home_dir=None):
    home = home_dir or os.path.expanduser("~")
    return Path(home) / ".config/devos/chrome-taskbar-idle-pin"


def _remember_idle_pin(pin: str, home_dir=None) -> None:
    path = _idle_pin_state_path(home_dir)
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text((pin or "").strip() + "\n", encoding="utf-8")
    except OSError:
        pass


def _idle_chrome_launcher(existing, home_dir=None):
    """Never substitute the native browser for a Chrome pin."""
    for entry in existing or []:
        if entry.split(":")[-1] in ("google-chrome.desktop", "com.google.chrome.desktop"):
            return entry if entry.startswith("applications:") else f"applications:{entry}"
    return "applications:google-chrome.desktop"


def apply_plasma_launchers_live(launcher_csv: str, grouping: str = "1", launchers_only: bool = False) -> bool:
    """Push Icon Tasks launchers into the running bar without rebuilding it.

    writeConfig updates the task buttons in place. ``panels`` is not stored
    in a variable of the same name, because that throws before the write.
    """
    group = "0" if str(grouping).strip() == "0" else "1"
    popups = "false" if group == "0" else "true"
    safe = (launcher_csv or "").replace("\\", "\\\\").replace("'", "\\'")
    extra = ""
    if not launchers_only:
        extra = (
            '    widgets[j].writeConfig("separateLaunchers", "true");'
            f'    widgets[j].writeConfig("groupingStrategy", "{group}");'
            f'    widgets[j].writeConfig("groupPopups", "{popups}");'
            '    widgets[j].writeConfig("onlyGroupWhenFull", "false");'
            '    widgets[j].writeConfig("launchInPlace", "true");'
            '    widgets[j].writeConfig("hideActivatedLaunchers", "false");'
        )
    script = f"""var raw = [];
try {{ raw = panels(); }} catch (e0) {{ raw = []; }}
var rawParts = '{safe}'.split(",");
var parts = [];
for (var k = 0; k < rawParts.length; k++) {{
  if (rawParts[k]) parts.push(rawParts[k]);
}}
function pinKey(v) {{
  var text = "";
  try {{
    if (v && v.join) text = v.join(",");
    else text = String(v || "");
  }} catch (e) {{ text = String(v || ""); }}
  var bits = text.split(",");
  var out = [];
  for (var i = 0; i < bits.length; i++) {{
    var s = String(bits[i] || "").replace(/^\\s+|\\s+$/g, "");
    if (s) out.push(s);
  }}
  out.sort();
  return out.join(",");
}}
var want = pinKey(parts);
var n = 0;
var matched = 0;
var note = "";
for (var i = 0; i < raw.length; i++) {{
  var panel = raw[i];
  if (!panel || !panel.widgets) {{
    try {{ panel = panelById(raw[i]); }} catch (e1) {{ panel = null; }}
  }}
  if (!panel || !panel.widgets) continue;
  var widgets = [];
  try {{ widgets = panel.widgets(); }} catch (e2) {{ widgets = []; }}
  for (var j = 0; j < widgets.length; j++) {{
    var kind = "";
    try {{ kind = String(widgets[j].type || ""); }} catch (e3) {{ kind = ""; }}
    if (kind !== "org.kde.plasma.icontasks" && kind !== "org.kde.plasma.taskmanager") continue;
    var groups = [[], ["General"], ["Configuration", "General"]];
    for (var g = 0; g < groups.length; g++) {{
      try {{
        widgets[j].currentConfigGroup = groups[g];
        widgets[j].writeConfig("launchers", parts);
{extra}
        n = n + 1;
        var got = pinKey(widgets[j].readConfig("launchers"));
        note = got;
        if (got === want) matched = 1;
      }} catch (e4) {{ note = String(e4); }}
    }}
  }}
}}
(n > 0 && matched) ? "devos-launchers-ok" : ("devos-launchers-miss " + n + " " + note);
"""
    try:
        import subprocess
        for cmd in _plasma_script_commands(script):
            try:
                out = subprocess.run(cmd, capture_output=True, text=True, timeout=8)
            except (FileNotFoundError, subprocess.TimeoutExpired, OSError):
                continue
            text = ((out.stdout or "") + "\n" + (out.stderr or "")).strip()
            if out.returncode != 0:
                continue
            if any(word in text for word in ("TypeError", "ReferenceError", "SyntaxError")):
                continue
            if "devos-launchers-ok" in text:
                return True
        return False
    except Exception:
        return False


def _plasma_script_commands(script: str) -> list:
    commands = []
    for bus in ("qdbus6", "qdbus", "qdbus-qt6"):
        if shutil.which(bus):
            commands.append([bus, "org.kde.plasmashell", "/PlasmaShell", "org.kde.PlasmaShell.evaluateScript", script])
    if shutil.which("busctl"):
        commands.append(
            [
                "busctl", "--user", "call", "org.kde.plasmashell", "/PlasmaShell",
                "org.kde.PlasmaShell", "evaluateScript", "s", script,
            ]
        )
    return commands


_PUBLISHED_LAUNCHERS = None


def _reconcile_launcher_entries(existing, chrome_wins, idle_pin: str) -> list:
    """Keep user pins stable and migrate obsolete window pins to Chrome."""
    result = []
    for entry in existing or []:
        if re.search(r"(?:^|[:/])chrome-[a-z0-9-]+-w[0-9a-f]+\.desktop$", entry.lower()):
            entry = "applications:google-chrome.desktop"
        if entry not in result:
            result.append(entry)
    return result


def sync_plasma_profile_launchers(home_dir=None, active_slugs=None, window_desktops=None):
    """Preserve explicit browser pins while repairing old transient pins."""
    home = home_dir or os.path.expanduser("~")
    cfg = Path(home) / ".config/plasma-org.kde.plasma.desktop-appletsrc"
    if not cfg.is_file():
        return False
    text = cfg.read_text(encoding="utf-8", errors="replace")
    section = _find_icontasks_general_section(text)
    if not section:
        return False

    # Undo accidental writes into other applets from older matcher bugs.
    polluted_keys = (
        "launchers",
        "separateLaunchers",
        "groupingStrategy",
        "launchInPlace",
        "hideActivatedLaunchers",
        "groupPopups",
    )

    # Keep every non-Chrome pin the user already had.
    existing = []
    m = re.search(
        rf"(?ms)^{re.escape(section)}\n(.*?)(?=^\[|\Z)",
        text,
    )
    if m:
        for line in m.group(1).splitlines():
            if line.startswith("launchers="):
                existing = [x.strip() for x in line.split("=", 1)[1].split(",") if x.strip()]
                break
    idle_pin = _idle_chrome_launcher(existing, home)
    launchers = _reconcile_launcher_entries(existing, [], idle_pin)
    launcher_csv = ",".join(launchers)
    # Always Do Not Group on DevOS Icon Tasks. Plasma "By program name" merges
    # Chrome windows that share a binary even after avatar badging.
    updates = {
        "launchers": launcher_csv,
        # Keep launchers visible as their own buttons (Windows profile icons).
        "separateLaunchers": "true",
        "groupingStrategy": "0",
        "groupPopups": "false",
        "onlyGroupWhenFull": "false",
        "launchInPlace": "true",
        # Windows-like: open apps keep the same pin with an indicator under the icon
        # (never hide the pin / spawn a blank second tile for every running app).
        "hideActivatedLaunchers": "false",
    }

    parts = re.split(r"(?m)(?=^\[)", text)
    found = False
    out = []
    for part in parts:
        header = part.split("\n", 1)[0].strip()
        if header == section:
            found = True
            hdr, _, rest = part.partition("\n")
            lines = []
            seen_keys = set()
            for line in rest.splitlines(keepends=True):
                key = line.split("=", 1)[0].strip() if "=" in line and not line.startswith("[") else None
                if key in updates:
                    lines.append(f"{key}={updates[key]}\n")
                    seen_keys.add(key)
                else:
                    lines.append(line)
            for key, value in updates.items():
                if key not in seen_keys:
                    lines.append(f"{key}={value}\n")
            part = hdr + "\n" + "".join(lines)
            if not part.endswith("\n"):
                part += "\n"
        elif header.endswith("[Configuration][General]") and header != section:
            # Strip chrome launcher keys wrongly written onto spacers/etc.
            hdr, _, rest = part.partition("\n")
            cleaned = []
            for line in rest.splitlines(keepends=True):
                key = line.split("=", 1)[0].strip() if "=" in line else None
                if key in polluted_keys:
                    continue
                cleaned.append(line)
            part = hdr + "\n" + "".join(cleaned)
            if not part.endswith("\n"):
                part += "\n"
        out.append(part)
    if not found:
        out.append(section + "\n" + "\n".join(f"{k}={v}" for k, v in updates.items()) + "\n")
    new_text = "".join(out)
    if new_text == text:
        # Same pins. Rewriting appletsrc or restarting the panel hides the footer.
        return True
    cfg.write_text(new_text, encoding="utf-8")
    # Save the pin list. publish_chrome_task_launchers pushes it with writeConfig.
    return True


def _read_launcher_entries(home_dir):
    home = home_dir or os.path.expanduser("~")
    cfg = Path(home) / ".config/plasma-org.kde.plasma.desktop-appletsrc"
    if not cfg.is_file():
        return None, None, []
    text = cfg.read_text(encoding="utf-8", errors="replace")
    section = _find_icontasks_general_section(text)
    if not section:
        return text, None, []
    existing = []
    match = re.search(rf"(?ms)^{re.escape(section)}\n(.*?)(?=^\[|\Z)", text)
    if match:
        for line in match.group(1).splitlines():
            if line.startswith("launchers="):
                existing = [x.strip() for x in line.split("=", 1)[1].split(",") if x.strip()]
                break
    return text, section, existing


def _launcher_sections(text: str) -> list:
    """Groups Plasma may read for Icon Tasks pins."""
    section = _find_icontasks_general_section(text or "")
    if not section:
        return []
    found = [section]
    if section.endswith("[Configuration][General]"):
        sibling = section[: -len("[Configuration][General]")] + "[General]"
        if sibling not in found:
            found.append(sibling)
    return found


def _write_launcher_entries(home_dir, entries) -> str:
    """Replace only the Icon Tasks launcher list. Leave every other applet alone."""
    home = home_dir or os.path.expanduser("~")
    text, section, _existing = _read_launcher_entries(home)
    csv = ",".join(entries)
    if not section or text is None:
        return csv
    wanted = set(_launcher_sections(text))
    parts = re.split(r"(?m)(?=^\[)", text)
    out = []
    seen_headers = set()
    for part in parts:
        header = part.split("\n", 1)[0].strip()
        seen_headers.add(header)
        if header not in wanted:
            out.append(part)
            continue
        hdr, _, rest = part.partition("\n")
        lines = []
        seen = False
        for line in rest.splitlines(keepends=True):
            if line.startswith("launchers="):
                if not seen:
                    lines.append(f"launchers={csv}\n")
                    seen = True
            else:
                lines.append(line)
        if not seen:
            lines.append(f"launchers={csv}\n")
        part = hdr + "\n" + "".join(lines)
        if not part.endswith("\n"):
            part += "\n"
        out.append(part)
    for header in wanted:
        if header in seen_headers:
            continue
        block = header + "\n" + f"launchers={csv}\n"
        out.append(block)
    new_text = "".join(out)
    if new_text != text:
        (Path(home) / ".config/plasma-org.kde.plasma.desktop-appletsrc").write_text(new_text, encoding="utf-8")
    return csv


def _notify_launcher_list(home_dir, csv: str) -> None:
    """Tell the running taskbar the pin list changed, without rebuilding the panel."""
    import subprocess
    home = home_dir or os.path.expanduser("~")
    cfg = Path(home) / ".config/plasma-org.kde.plasma.desktop-appletsrc"
    if not cfg.is_file():
        return
    tool = shutil.which("kwriteconfig6") or shutil.which("kwriteconfig5") or ""
    if not tool:
        return
    headers = _launcher_sections(cfg.read_text(encoding="utf-8", errors="replace"))
    for index, header in enumerate(headers):
        groups = re.findall(r"\[([^\]]+)\]", header)
        cmd = [tool, "--file", str(cfg)]
        for group in groups:
            cmd.extend(["--group", group])
        if index == len(headers) - 1:
            cmd.append("--notify")
        cmd.extend(["--key", "launchers", "--type", "stringlist", csv])
        try:
            subprocess.run(cmd, check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=8)
        except (FileNotFoundError, subprocess.TimeoutExpired, OSError):
            continue


def publish_chrome_task_launchers(home_dir, chrome_wins) -> bool:
    """Make the footer match the Chrome windows that are actually open.

    Called when a window appears or disappears, not on a title change. A closed
    Chrome window loses its task button immediately. The rest of the bar stays.
    """
    global _PUBLISHED_LAUNCHERS
    home = home_dir or os.path.expanduser("~")
    _text, section, existing = _read_launcher_entries(home)
    if not section:
        return False
    idle = _idle_chrome_launcher(existing, home)
    desired = _reconcile_launcher_entries(existing, chrome_wins, idle)
    csv = ",".join(desired)
    current = ",".join(existing)
    if csv == current:
        _PUBLISHED_LAUNCHERS = csv
        return True
    # Write the file and notify. Do not run a shell script against Icon Tasks:
    # that script reloads the applet, and the menus hide for a second or two.
    _write_launcher_entries(home, desired)
    _notify_launcher_list(home, csv)
    _PUBLISHED_LAUNCHERS = csv
    return True


_LAST_PLASMA_RELOAD = 0.0


def reload_plasmashell():
    """Restart plasmashell so Icon Tasks picks up launcher changes (rate-limited)."""
    global _LAST_PLASMA_RELOAD
    now = time.time()
    force = os.environ.get("DEVOS_FORCE_PLASMA_RELOAD", "").strip() in ("1", "true", "yes")
    if not force and now - _LAST_PLASMA_RELOAD < 45:
        return False
    _LAST_PLASMA_RELOAD = now
    try:
        import subprocess
        subprocess.run(
            ["systemctl", "--user", "reset-failed", "plasma-plasmashell.service"],
            check=False,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        subprocess.Popen(
            ["systemctl", "--user", "restart", "plasma-plasmashell.service"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        return True
    except Exception:
        return False


def set_plasma_chrome_pinned_launcher(visible=True):
    """Compatibility stub — profile pins are handled by sync_plasma_profile_launchers."""
    pass


def get_profile_session_data(chrome_config_dir):
    """
    Extract tab titles and domains open in each profile from Sessions/Session_* and Sessions/Tabs_*.
    Also reads bookmarks for deterministic window title matching.
    """
    prof_data = {}
    if not os.path.isdir(chrome_config_dir):
        return prof_data

    for p in os.listdir(chrome_config_dir):
        sess_dir = os.path.join(chrome_config_dir, p, "Sessions")
        titles = set()
        domains = set()
        latest_mtime = 0

        # Read bookmarks
        for b_name in ["Bookmarks", "AccountBookmarks"]:
            b_path = os.path.join(chrome_config_dir, p, b_name)
            if os.path.isfile(b_path):
                try:
                    with open(b_path, "r", encoding="utf-8", errors="ignore") as bf:
                        b_json = json.load(bf)
                    # recursively get names
                    def _extract_bm(node):
                        if isinstance(node, dict):
                            if node.get("type") == "url":
                                name = node.get("name")
                                if name and len(name) >= 3:
                                    titles.add(name.strip().lower())
                            for v in node.values():
                                _extract_bm(v)
                        elif isinstance(node, list):
                            for item in node:
                                _extract_bm(item)
                    _extract_bm(b_json)
                except Exception:
                    pass

        # Read sessions
        if os.path.isdir(sess_dir):
            for fn in glob.glob(os.path.join(sess_dir, "*")):
                bn = os.path.basename(fn)
                if bn.startswith("Apps_"):
                    continue
                try:
                    mt = os.path.getmtime(fn)
                    if mt > latest_mtime:
                        latest_mtime = mt
                    with open(fn, "rb") as f:
                        data = f.read()

                    # Extract UTF-16LE titles
                    for m in re.finditer(b"(?:[\x20-\x7e]\x00){4,}", data):
                        s = m.group(0).decode("utf-16le", errors="ignore").strip()
                        if len(s) >= 3 and not s.startswith("http") and not s.startswith("<!--") and not s.startswith("{"):
                            titles.add(s.lower())

                    # Extract URLs and domains
                    urls = re.findall(rb"https?://([a-zA-Z0-9\.\-_]+)", data)
                    for u in urls:
                        parts = u.decode("utf-8", errors="ignore").lower().split(".")
                        if len(parts) >= 2:
                            domains.add(parts[-2])
                except Exception:
                    pass

        prof_data[p] = {
            "titles": titles,
            "domains": domains,
            "mtime": latest_mtime,
        }
    return prof_data


def get_profile_tab_domains(chrome_config_dir):
    """Extract significant domains open in each profile (legacy helper)."""
    data = get_profile_session_data(chrome_config_dir)
    return {k: v["domains"] for k, v in data.items()}


def get_open_browser_profile_keys(chrome_dir, profiles):
    """
    Profile directories Chrome currently has open as browser windows
    (Local State last_active_profiles). Empty when Chrome is closed or
    the file cannot be read — callers must then fall back.
    """
    local_state = os.path.join(chrome_dir, "Local State")
    if not os.path.isfile(local_state):
        return []
    try:
        with open(local_state, "r", encoding="utf-8") as f:
            ls = json.load(f)
        last_active = ls.get("profile", {}).get("last_active_profiles") or []
    except Exception:
        return []
    out = []
    seen = set()
    for key in last_active:
        if key in profiles and key not in seen:
            out.append(key)
            seen.add(key)
    return out


def get_last_used_profile_key(chrome_dir):
    """Directory of the profile Chrome is showing in the focused window."""
    local_state = os.path.join(chrome_dir, "Local State")
    if not os.path.isfile(local_state):
        return ""
    try:
        with open(local_state, "r", encoding="utf-8") as handle:
            return str((json.load(handle).get("profile") or {}).get("last_used") or "")
    except Exception:
        return ""


_GENERIC_WINDOW_TITLES = {
    "",
    "new tab",
    "new incognito tab",
    "new private tab",
    "google",
    "google chrome",
    "chrome",
    "about:blank",
    "settings",
    "history",
    "downloads",
    "extensions",
}


def window_title_key(title):
    """Tab title without the browser suffix Chrome appends."""
    text = (title or "").strip()
    text = re.sub(r"\s+-\s+Google Chrome$", "", text, flags=re.IGNORECASE)
    text = re.sub(r"\s+-\s+Chromium$", "", text, flags=re.IGNORECASE)
    return text.strip().lower()


def title_is_generic(title):
    """True for titles every profile shows, such as New Tab."""
    key = window_title_key(title)
    if key in _GENERIC_WINDOW_TITLES:
        return True
    return key.startswith("new tab")


def _window_is_guest(window):
    title = (window or {}).get("title") or ""
    wm_class = ((window or {}).get("wm_class") or "").lower()
    if "chrome-guest" in wm_class:
        return True
    return bool(re.search(
        r"(\(Guest\)| - Guest( - |$)|browsing as a Guest|You.?re browsing as a Guest)",
        title,
        re.IGNORECASE,
    ))


def _effective_open_keys(windows, open_keys, profiles, prof_session_data):
    """Profiles that have a window open.

    last_active_profiles is the list Chrome writes. When that list is missing
    and more than one window is open, a profile whose session file was written
    in the last few minutes is open too.
    """
    keys = [key for key in (open_keys or []) if key in (profiles or {})]
    if len(windows or []) < 2 or len(keys) >= 2:
        return keys
    now = time.time()
    for key, data in (prof_session_data or {}).items():
        if key in keys or key not in profiles:
            continue
        mtime = (data or {}).get("mtime") or 0
        if mtime and now - mtime <= 180:
            keys.append(key)
    return keys


def unique_profile_for_title(title, profiles, prof_session_data, open_keys=None):
    """Profile whose open tabs contain this title, when only one profile does."""
    key = window_title_key(title)
    if title_is_generic(title) or len(key) < 4:
        return None
    keys = [k for k in (open_keys or list((profiles or {}).keys())) if k in (profiles or {})]
    hits = []
    for profile_key in keys:
        data = (prof_session_data or {}).get(profile_key) or {}
        matched = False
        for tab in data.get("titles") or ():
            if tab == key or (len(tab) >= 5 and (tab in key or key in tab)):
                matched = True
                break
        if not matched:
            for domain in data.get("domains") or ():
                if len(domain) >= 4 and domain in key:
                    matched = True
                    break
        if matched:
            name = profiles.get(profile_key)
            if name and name not in hits:
                hits.append(name)
    if len(hits) == 1:
        return hits[0]
    return None


def _root_active_window():
    """X id of the window the user is looking at, or 0."""
    try:
        import subprocess
        out = subprocess.check_output(
            ["xprop", "-root", "_NET_ACTIVE_WINDOW"],
            text=True,
            stderr=subprocess.DEVNULL,
        )
    except Exception:
        return 0
    match = re.search(r"0x[0-9a-fA-F]+", out or "")
    if not match:
        return 0
    try:
        return int(match.group(0), 16)
    except ValueError:
        return 0


def assign_chrome_window_profiles(chrome_wins, profiles, open_keys, prof_session_data, last_used_key="", active_wid=0):
    """
    Map each Chrome window id to the profile name whose photo it should wear.

    Chrome keeps every profile in one process, and a New Tab title is in every
    profile, so the process flag and the tab title both paint the first photo
    on every icon. The focused window is the profile Chrome saved as last_used
    (the account shown at the top of that window). Each other window takes an
    open profile that does not already have an icon.
    """
    profiles = profiles or {}
    names = {}
    for window in chrome_wins or []:
        if _window_is_guest(window):
            names[window["id"]] = "Guest"
    rest = [window for window in (chrome_wins or []) if window["id"] not in names]
    open_keys = _effective_open_keys(rest, open_keys, profiles, prof_session_data)
    open_names = []
    for key in open_keys:
        name = profiles.get(key)
        if name and name not in open_names:
            open_names.append(name)

    if len(open_names) == 1:
        for window in rest:
            names[window["id"]] = open_names[0]
        return names

    last_used_name = profile_name_for_key(last_used_key, profiles) if last_used_key else None
    for window in rest:
        if window["id"] in names:
            continue
        unique = unique_profile_for_title(
            window.get("title"), profiles, prof_session_data, open_keys or None,
        )
        if unique:
            names[window["id"]] = unique

    if active_wid and last_used_name and active_wid not in names:
        for window in rest:
            if window["id"] == active_wid:
                names[window["id"]] = last_used_name
                break

    used = set(names.values())
    unused = [name for name in open_names if name not in used]
    left = [window for window in rest if window["id"] not in names]
    if left and len(unused) == 1:
        names[left[0]["id"]] = unused[0]
        extra = last_used_name or (open_names[0] if open_names else None)
        for window in left[1:]:
            if extra:
                names[window["id"]] = extra
    elif left and len(left) == len(unused):
        for window, name in zip(left, unused):
            names[window["id"]] = name
    return names


def get_ranked_active_profiles(chrome_dir, profiles):
    """
    Return profile keys ordered by recent active browser usage,
    ignoring background PWAs that touch Default.
    """
    ranked = []
    seen = set()

    for p in get_open_browser_profile_keys(chrome_dir, profiles):
        ranked.append(p)
        seen.add(p)

    # Sort remaining profiles by session modification times
    sess_times = []
    for p in profiles:
        if p in seen:
            continue
        sdir = os.path.join(chrome_dir, p, "Sessions")
        mtime = 0
        if os.path.isdir(sdir):
            for fn in glob.glob(os.path.join(sdir, "*")):
                if not os.path.basename(fn).startswith("Apps_"):
                    mt = os.path.getmtime(fn)
                    if mt > mtime:
                        mtime = mt
        sess_times.append((mtime, p))

    sess_times.sort(reverse=True)
    for _, p in sess_times:
        ranked.append(p)
        seen.add(p)

    return ranked


def _window_pid(wid) -> int:
    try:
        import subprocess
        out = subprocess.check_output(
            ["xprop", "-id", hex(int(wid)), "_NET_WM_PID"],
            text=True, stderr=subprocess.DEVNULL,
        )
        return int(out.rsplit(None, 1)[-1])
    except Exception:
        return 0


def _read_proc_cmdline(pid: int) -> str:
    try:
        with open(f"/proc/{pid}/cmdline", "rb") as handle:
            return handle.read().replace(b"\0", b" ").decode("utf-8", "ignore")
    except OSError:
        return ""


def _profile_key_from_cmdline(raw: str):
    """Return the Chrome --profile-directory value, or None."""
    match = re.search(
        r'--profile-directory(?:=|\s+)("[^"]+"|\'[^\']+\'|\S+)',
        raw or "",
    )
    if not match:
        return None
    value = match.group(1).strip().strip('"').strip("'")
    if not value or value.lower() == "guest":
        return None
    return value


def _cmdline_profile_key(pid: int):
    """Profile directory of this Chrome window, walking up to the browser process."""
    if not pid:
        return None
    seen = set()
    cur = int(pid)
    for _ in range(8):
        if not cur or cur in seen or cur <= 1:
            break
        seen.add(cur)
        key = _profile_key_from_cmdline(_read_proc_cmdline(cur))
        if key:
            return key
        try:
            with open(f"/proc/{cur}/status", encoding="utf-8", errors="ignore") as handle:
                for line in handle:
                    if line.startswith("PPid:"):
                        cur = int(line.split()[1])
                        break
                else:
                    break
        except (OSError, ValueError):
            break
    return None


def profile_name_for_key(profile_key, profiles):
    """Map a --profile-directory value onto the display name."""
    if not profile_key or not profiles:
        return None
    if profile_key in profiles:
        return profiles[profile_key]
    wanted = profile_key.strip().lower()
    for key, name in profiles.items():
        if (key or "").strip().lower() == wanted:
            return name
    return None


def _cmdline_looks_guest(raw: str) -> bool:
    text = f" {(raw or '').lower()} "
    return (
        " --guest " in text
        or text.strip().endswith("--guest")
        or "guest profile" in text
        or "/guest profile" in text
        or "profile-directory=guest" in text
    )


def _walk_proc_cmdlines(pid: int, depth: int = 6):
    """Yield cmdline strings walking from pid up toward the session leader."""
    if not pid:
        return
    seen = set()
    cur = int(pid)
    for _ in range(max(1, depth)):
        if not cur or cur in seen:
            break
        seen.add(cur)
        yield _read_proc_cmdline(cur)
        try:
            with open(f"/proc/{cur}/status", encoding="utf-8", errors="ignore") as handle:
                for line in handle:
                    if line.startswith("PPid:"):
                        cur = int(line.split()[1])
                        break
                else:
                    break
        except (OSError, ValueError):
            break


def _cmdline_is_guest(pid: int) -> bool:
    """True when this Chrome process (or a close parent) is a Guest session."""
    for raw in _walk_proc_cmdlines(pid):
        if _cmdline_looks_guest(raw):
            return True
    return False


def _cmdline_profile_directory(pid: int) -> str:
    """Return Chrome --profile-directory= value from this window's process tree."""
    for raw in _walk_proc_cmdlines(pid):
        if not raw or "chrome" not in raw.lower():
            continue
        m = re.search(r"--profile-directory=([^\s]+)", raw)
        if m:
            key = m.group(1).strip().strip('"').strip("'")
            if key:
                return key
        # Quoted form used by some launchers: --profile-directory="Profile 1"
        m = re.search(r'--profile-directory="([^"]+)"', raw)
        if m:
            return m.group(1).strip()
    return ""


def _any_guest_chrome_pid() -> bool:
    """True if any running Chrome process is a Guest session."""
    try:
        for name in os.listdir("/proc"):
            if not name.isdigit():
                continue
            raw = _read_proc_cmdline(int(name))
            if "chrome" in raw.lower() and _cmdline_looks_guest(raw):
                return True
    except OSError:
        return False
    return False


def _wm_class_profile(wm_class, profiles):
    """Return profile name when WM_CLASS is already chrome-<slug> / chrome-guest."""
    wc = (wm_class or "").lower()
    if "chrome-guest" in wc:
        return "Guest"
    for _key, p_name in profiles.items():
        slug = slugify(p_name)
        if slug and f"chrome-{slug}" in wc:
            return p_name
    return None


def detect_window_profile(w, profiles, home_dir=None, assigned_profiles=None, prof_session_data=None, shared_pids=None, allow_fallback=True, trust_class=True):
    """
    Determine profile name from window attributes and session activity:
    - Real Guest (--guest cmdline / chrome-guest class) before any avatar profile
    - WM_CLASS chrome-<slug> only when that profile is currently open in Chrome
      (avoids sticky wrong badges after a shared-process mis-tag)
    - Title markers, session/bookmark match among open profiles, then fallback
    """
    wid = w.get("id") if isinstance(w, dict) else None
    title = w.get("title", "") if isinstance(w, dict) else str(w)
    wm_class = (w.get("wm_class", "") if isinstance(w, dict) else "").lower()
    pid = _window_pid(wid) if wid else 0
    is_guest_proc = bool(wid and _cmdline_is_guest(pid))
    proc_profile_key = _cmdline_profile_directory(pid) if wid and pid else ""

    if not home_dir:
        home_dir = os.path.expanduser("~")
    chrome_dir = os.path.join(home_dir, ".config/google-chrome")
    open_keys = get_open_browser_profile_keys(chrome_dir, profiles)
    open_names = {profiles[k] for k in open_keys if k in profiles}

    # Guest only when the process/class really is Guest — never sticky forever.
    if is_guest_proc or "chrome-guest" in wm_class:
        if wid:
            WINDOW_PROFILE_CACHE[wid] = "Guest"
        return "Guest"
    # Title markers: "(Guest)", " - Guest", and Chrome's idle Guest page
    # "You're browsing as a Guest" (new-tab Guest window).
    if re.search(
        r"(\(Guest\)| - Guest( - |$)|browsing as a Guest|You.?re browsing as a Guest)",
        title or "",
        re.IGNORECASE,
    ):
        if wid:
            WINDOW_PROFILE_CACHE[wid] = "Guest"
        return "Guest"

    # One Chrome process serves every profile. Its --profile-directory is only
    # the profile that started the browser, so using it for every window paints
    # the first account photo on every taskbar icon. A private PID can still
    # correct a sticky class. A shared PID cannot.
    shared = bool(pid and shared_pids and pid in shared_pids)
    if pid and not shared:
        keyed = profile_name_for_key(_cmdline_profile_key(pid), profiles)
        if keyed:
            if wid:
                WINDOW_PROFILE_CACHE[wid] = keyed
            return keyed

    # Trust chrome-<slug> only if that profile is among Chrome's open browser
    # profiles. On a shared process the class may already be the first profile
    # stamped onto every window, so session matching has to run instead.
    class_prof = _wm_class_profile(wm_class, profiles)
    if class_prof and class_prof != "Guest" and not shared:
        if not open_names or class_prof in open_names:
            if wid:
                WINDOW_PROFILE_CACHE[wid] = class_prof
            return class_prof
        if wid and WINDOW_PROFILE_CACHE.get(wid) == class_prof:
            del WINDOW_PROFILE_CACHE[wid]

    if wid and WINDOW_PROFILE_CACHE.get(wid) == "Guest":
        del WINDOW_PROFILE_CACHE[wid]
    if wid and open_names and WINDOW_PROFILE_CACHE.get(wid) not in open_names:
        # Cached name is for a profile Chrome no longer has open.
        if WINDOW_PROFILE_CACHE.get(wid):
            del WINDOW_PROFILE_CACHE[wid]

    # Check for [ProfileName]
    m = re.search(r"\[([^\]]+)\]", title)
    if m:
        prof = m.group(1).strip()
        if wid:
            WINDOW_PROFILE_CACHE[wid] = prof
        return prof

    # Check profile names explicitly mentioned in title (e.g. "Work - Google Chrome")
    for p_key, p_name in profiles.items():
        if p_name and p_name.lower() != "work":
            if f"({p_name})" in title or f" - {p_name}" in title:
                if wid:
                    WINDOW_PROFILE_CACHE[wid] = p_name
                return p_name

    if prof_session_data is None:
        prof_session_data = get_profile_session_data(chrome_dir)

    # Clean title for comparison. "New Tab" is open in every profile, so it
    # must not award the first profile to every window.
    title_clean = "" if title_is_generic(title) else window_title_key(title)

    # Prefer open browser profiles when scoring session/title matches.
    score_keys = open_keys or list(profiles.keys())
    sorted_profs = sorted(
        ((k, prof_session_data[k]) for k in score_keys if k in prof_session_data),
        key=lambda item: item[1].get("mtime", 0),
        reverse=True,
    )

    best_prof = None
    best_score = 0

    for p_key, sdata in sorted_profs:
        if p_key not in profiles:
            continue
        p_name = profiles[p_key]
        score = 0

        if title_clean:
            for t in sdata.get("titles", []):
                if t == title_clean:
                    score += 150
                elif len(t) >= 5 and (t in title_clean or title_clean in t):
                    score += 100

            for d in sdata.get("domains", []):
                if len(d) >= 4 and d in title_clean:
                    score += 40

        if score > 0:
            mtime = sdata.get("mtime", 0)
            recency = max(0, 30 - int((time.time() - mtime) / 3600))
            score += recency
            if open_keys and p_key in open_keys:
                score += 50

            if assigned_profiles and p_name in assigned_profiles:
                score -= 30

            if score > best_score:
                best_score = score
                best_prof = p_name

    if best_prof and best_score >= 40:
        if wid:
            WINDOW_PROFILE_CACHE[wid] = best_prof
        return best_prof

    # Session missed. A shared process may already carry a per-window class
    # from the last good match. Ignore that class when every window still
    # wears the same profile and more than one profile is open — that is the
    # first photo painted onto every icon.
    if shared and trust_class and class_prof and class_prof != "Guest":
        if not open_names or class_prof in open_names:
            if wid:
                WINDOW_PROFILE_CACHE[wid] = class_prof
            return class_prof

    if wid and wid in WINDOW_PROFILE_CACHE and not shared:
        cached = WINDOW_PROFILE_CACHE[wid]
        if not open_names or cached in open_names:
            return cached

    if not allow_fallback:
        return None

    # Unassigned fallback: open browser profiles first (never invent Guest → Work)
    ranked_keys = open_keys or get_ranked_active_profiles(chrome_dir, profiles)
    if assigned_profiles:
        for k in ranked_keys:
            name = profiles.get(k, k)
            if name not in assigned_profiles:
                if wid:
                    WINDOW_PROFILE_CACHE[wid] = name
                return name

    if ranked_keys:
        p_name = profiles.get(ranked_keys[0], "Work")
        if wid:
            WINDOW_PROFILE_CACHE[wid] = p_name
        return p_name

    default_name = profiles.get("Default", "Work")
    if wid:
        WINDOW_PROFILE_CACHE[wid] = default_name
    return default_name


def _avatar_stamp(avatar_path) -> str:
    """Identity of the picture baked into a taskbar icon."""
    if avatar_path and os.path.isfile(avatar_path) and _accept_account_photo(avatar_path):
        st = os.stat(avatar_path)
        return f"photo|{os.path.abspath(avatar_path)}|{st.st_mtime_ns}|{st.st_size}"
    return "letter"


def _write_badge_stamp(png_path, avatar_path) -> None:
    if not png_path:
        return
    try:
        with open(png_path + ".src", "w", encoding="utf-8") as handle:
            handle.write(_avatar_stamp(avatar_path))
    except OSError:
        pass


def _badge_is_current(png_path, avatar_path):
    """True when this PNG was already drawn from this exact profile photo."""
    if not png_path or not os.path.isfile(png_path):
        return False
    try:
        with open(png_path + ".src", encoding="utf-8") as handle:
            saved = handle.read()
    except OSError:
        return False
    return saved == _avatar_stamp(avatar_path)


def _reassert_window_icons(home_dir, chrome_wins):
    """Put the profile photo back on the window. Does not touch the footer."""
    icons_48 = os.path.join(home_dir, ".local/share/icons/hicolor/48x48/apps")
    icons_128 = os.path.join(home_dir, ".local/share/icons/hicolor/128x128/apps")
    for w in chrome_wins:
        name = ""
        for part in (w.get("wm_class") or "").replace(".", " ").split():
            if part.lower().startswith("chrome-"):
                name = part
                break
        if not name:
            continue
        set_window_icon(
            w["id"],
            os.path.join(icons_48, name + ".png"),
            os.path.join(icons_128, name + ".png"),
        )


def apply_window_profiles(home_dir=None, panel=True):
    """
    Windows-like Chrome taskbar: one avatar icon per open profile, never grouped.

    Sets per-profile WM_CLASS + desktop file, badges the window icon, hides the
    idle Google Chrome pin while any browser window is open, and restores it when
    every window is closed.
    """
    global _LAST_PLASMA_LAUNCHERS
    if not home_dir:
        home_dir = os.path.expanduser("~")

    chrome_dir = os.path.join(home_dir, ".config/google-chrome")
    details = get_chrome_profile_details(chrome_dir)
    profiles = {k: v["name"] for k, v in details.items()}
    name_to_key = {v["name"]: k for k, v in details.items()}
    windows = get_x11_windows()

    chrome_wins = []
    active_wids = set()
    winapp_ids = discover_windows_app_ids(home_dir)
    protect_windows_app_windows(home_dir, windows, winapp_ids=winapp_ids)
    for w in windows:
        wc = w["wm_class"].lower()
        title = w["title"]
        active_wids.add(w["id"])

        if _is_windows_app_window(w, winapp_ids=winapp_ids) or "crx_" in wc or "setting up" in title.lower():
            continue

        is_chrome = (
            "google-chrome" in wc
            or "chrome-" in wc
            or "google-chrome.devos-real" in wc
        )
        title_l = title.lower().strip()
        if is_chrome and (
            "google chrome" in title_l
            or wc.startswith("chrome-")
            or "gmail" in title_l
            or " - " in title
            or title_l in ("new tab", "new incognito tab", "about:blank")
            or title_l.startswith("new tab")
            or "browsing as a guest" in title_l
        ):
            chrome_wins.append(w)

    stale = [wid for wid in WINDOW_PROFILE_CACHE if wid not in active_wids]
    for wid in stale:
        del WINDOW_PROFILE_CACHE[wid]

    if not chrome_wins:
        apply_kwin_window_desktops([], home_dir)
        # Restore the idle pin in place. Restarting the panel hides the footer.
        sync_plasma_profile_launchers(home_dir, [])
        _LAST_PLASMA_LAUNCHERS = ()
        return 0

    icons_dir_48 = os.path.join(home_dir, ".local/share/icons/hicolor/48x48/apps")
    icons_dir_128 = os.path.join(home_dir, ".local/share/icons/hicolor/128x128/apps")
    os.makedirs(icons_dir_48, exist_ok=True)
    os.makedirs(icons_dir_128, exist_ok=True)

    assigned_profiles = set()
    processed = 0
    active_slugs = []
    window_classes = []
    kwin_rows = []
    prof_session_data = None

    # Profile icons and pin files. Skips work when the photo on disk is already current.
    sync_all_profiles(home_dir)

    pid_counts = {}
    for w in chrome_wins:
        pid = _window_pid(w["id"])
        if pid:
            pid_counts[pid] = pid_counts.get(pid, 0) + 1
    shared_pids = {pid for pid, count in pid_counts.items() if count > 1}
    open_keys = get_open_browser_profile_keys(chrome_dir, profiles)
    open_names = [profiles[key] for key in open_keys if key in profiles]
    class_names = {_wm_class_profile(w.get("wm_class"), profiles) for w in chrome_wins}
    class_names.discard(None)
    # Every window of one Chrome process was labeled with the profile that
    # launched it. When those labels are all the same and another profile is
    # open, do not keep that first photo.
    trust_class = not (bool(shared_pids) and len(class_names) <= 1 and len(open_names) > 1)

    if any(not _cmdline_profile_directory(_window_pid(w["id"])) for w in chrome_wins):
        prof_session_data = get_profile_session_data(chrome_dir)

    named = assign_chrome_window_profiles(
        chrome_wins,
        profiles,
        open_keys,
        prof_session_data,
        get_last_used_profile_key(chrome_dir),
        _root_active_window(),
    )
    for w in chrome_wins:
        if named.get(w["id"]):
            continue
        prof_name = detect_window_profile(
            w, profiles, home_dir, None, prof_session_data,
            shared_pids=shared_pids, allow_fallback=True, trust_class=trust_class,
        )
        named[w["id"]] = prof_name or "Chrome"

    for w in chrome_wins:
        # Two windows of one profile keep that profile. Only a window we could
        # not match is given a still-unused open profile, so it does not wear
        # the first account's photo.
        prof_name = named.get(w["id"]) or "Chrome"
        slug = slugify(prof_name)
        if slug not in active_slugs:
            active_slugs.append(slug)
        is_guest = (prof_name or "").lower() == "guest" or slug == "guest"
        prof_key = None if is_guest else name_to_key.get(prof_name)
        avatar = None if is_guest else ((details.get(prof_key) or {}).get("avatar") if prof_key else None)

        icon_name = f"chrome-{slug}"
        prof_icon_48 = os.path.join(icons_dir_48, f"{icon_name}.png")
        prof_icon_128 = os.path.join(icons_dir_128, f"{icon_name}.png")
        if not (_badge_is_current(prof_icon_48, avatar) and _badge_is_current(prof_icon_128, avatar)):
            generate_badged_icon(prof_name, prof_icon_48, prof_icon_128, avatar_path=avatar)

        # Unique class+desktop+icon per WINDOW so tiles never share one graphic.
        class_name = window_task_class(slug, w["id"])
        win_icon_48 = os.path.join(icons_dir_48, f"{class_name}.png")
        win_icon_128 = os.path.join(icons_dir_128, f"{class_name}.png")
        try:
            if not _badge_is_current(win_icon_48, avatar):
                _copy_icon(prof_icon_48, win_icon_48)
            if not _badge_is_current(win_icon_128, avatar):
                _copy_icon(prof_icon_128, win_icon_128)
        except OSError:
            win_icon_48, win_icon_128 = prof_icon_48, prof_icon_128
        _install_icon_name(home_dir, class_name, win_icon_48, win_icon_128)
        _install_icon_name(home_dir, icon_name, prof_icon_48, prof_icon_128)
        set_window_icon(w["id"], win_icon_48, win_icon_128)

        # .desktop Icon= uses absolute path to the badge file installed above.
        desktop_name = ensure_window_task_desktop(
            home_dir, prof_name, slug, class_name, class_name, icon_file=prof_icon_48
        )
        # Rewriting WM_CLASS on a window that already has it makes KWin drop
        # the task and the footer flashes. Set it once per profile.
        already = (w.get("wm_class") or "").lower()
        if class_name.lower() not in already and _APPLIED_CLASS.get(w["id"]) != class_name:
            set_window_wm_class(w["id"], class_name, class_name)
            set_window_desktop_file(w["id"], desktop_name, home_dir=home_dir)
            _APPLIED_CLASS[w["id"]] = class_name
        elif _APPLIED_CLASS.get(w["id"]) != class_name:
            set_window_desktop_file(w["id"], desktop_name, home_dir=home_dir)
            _APPLIED_CLASS[w["id"]] = class_name
        window_classes.append(class_name)
        kwin_rows.append({
            "id": w["id"],
            "pid": _window_pid(w["id"]),
            "title": w.get("title") or "",
            "desktop": desktop_name,
        })
        processed += 1

    # The running footer is left alone. Unloading the KWin script or rewriting
    # the taskbar pins removes the bar for a second or two, then it comes back.
    # Photos are applied with the window icon above. A manual `apply` may still
    # record the pin list for the next sign-in.
    if panel:
        apply_kwin_window_desktops(kwin_rows, home_dir)
        sync_plasma_profile_launchers(
            home_dir,
            active_slugs,
            window_desktops=[f"{c}.desktop" for c in window_classes],
        )
        _LAST_PLASMA_LAUNCHERS = tuple(sorted(window_classes))

    return processed


def _chrome_switch_identity(chrome_wins):
    """Window ids only.

    Profile-directory text from /proc flickers empty and then filled. Treating
    that flicker as a change rewrote WM_CLASS, KWin dropped the task, and the
    footer went empty for a second or two.
    """
    return tuple(w["id"] for w in chrome_wins)


_DESKTOP_ICON_BACKUP = {}
_PHOTO_PUSHED = None


def _swap_desktop_icon(path: str, new_icon: str) -> bool:
    """Point one launcher file at a profile photo. Remember the original Icon=."""
    if not path or not os.path.isfile(path):
        return False
    try:
        with open(path, encoding="utf-8") as handle:
            text = handle.read()
    except OSError:
        return False
    if path not in _DESKTOP_ICON_BACKUP:
        found = re.search(r"(?m)^Icon=.*$", text)
        line = found.group(0) if found else "Icon=google-chrome"
        # A previous run stored a bare face here. Closing Chrome must bring
        # the Chrome logo back, not that face.
        if "-face.png" in line or "-win.png" in line or "/hicolor/" in line:
            base = os.path.basename(path)
            line = "Icon=devos-browser" if base.startswith("devos-browser") else "Icon=google-chrome"
        _DESKTOP_ICON_BACKUP[path] = line
    new_line = f"Icon={new_icon}"
    if re.search(r"(?m)^" + re.escape(new_line) + r"\s*$", text):
        return False
    if re.search(r"(?m)^Icon=.*$", text):
        text = re.sub(r"(?m)^Icon=.*$", new_line, text, count=1)
    else:
        if text and not text.endswith("\n"):
            text += "\n"
        text += new_line + "\n"
    try:
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(text)
    except OSError:
        return False
    return True


def _restore_desktop_icons() -> None:
    """Put the browser logo back on launcher files after Chrome closes."""
    global _PHOTO_PUSHED
    for path, line in list(_DESKTOP_ICON_BACKUP.items()):
        try:
            with open(path, encoding="utf-8") as handle:
                text = handle.read()
            text = re.sub(r"(?m)^Icon=.*$", line, text, count=1)
            with open(path, "w", encoding="utf-8") as handle:
                handle.write(text)
        except OSError:
            pass
        _DESKTOP_ICON_BACKUP.pop(path, None)
    _PHOTO_PUSHED = None


def window_icon_profile_names(home_dir, chrome_wins, profiles):
    """Resolve the batch before painting; shared process flags identify no window."""
    chrome_dir = os.path.join(home_dir, ".config/google-chrome")
    session = get_profile_session_data(chrome_dir)
    open_keys = get_open_browser_profile_keys(chrome_dir, profiles)
    names = assign_chrome_window_profiles(
        chrome_wins, profiles, open_keys, session,
        get_last_used_profile_key(chrome_dir), _root_active_window(),
    )
    pids = [_window_pid(w["id"]) for w in chrome_wins if w.get("id")]
    shared = {pid for pid in pids if pid and pids.count(pid) > 1}
    for window in chrome_wins:
        wid = window.get("id")
        if wid is None:
            continue
        if wid not in names:
            names[wid] = detect_window_profile(
                window, profiles, home_dir, prof_session_data=session,
                shared_pids=shared, allow_fallback=False, trust_class=False,
            ) or "Chrome"
        WINDOW_PROFILE_CACHE[wid] = names[wid]
    return names


def refresh_open_profile_icons(home_dir, chrome_wins) -> None:
    """Windows task button: Chrome logo with this account's photo on the corner.

    The logo stays. The photo is only the badge, and it is the photo of the
    profile this window opened. The panel is not reloaded.
    """
    global _PHOTO_PUSHED
    if not home_dir:
        home_dir = os.path.expanduser("~")
    if not chrome_wins:
        # No X11 window does not mean Chrome is closed. Wayland windows are
        # invisible to wmctrl; wiping the badge then puts the plain logo back.
        proc_keys = _open_chrome_profile_keys()
        if proc_keys:
            chrome_wins = [
                {
                    "id": None,
                    "wm_class": "google-chrome.Google-chrome",
                    "title": "",
                    "forced_key": key,
                }
                for key in proc_keys
            ]
        else:
            if _DESKTOP_ICON_BACKUP:
                _restore_desktop_icons()
            _restore_theme_chrome_icon(home_dir)
            return
    chrome_dir = os.path.join(home_dir, ".config/google-chrome")
    details = get_chrome_profile_details(chrome_dir)
    profiles = {k: v["name"] for k, v in details.items()}
    name_to_key = {v["name"]: k for k, v in details.items()}
    names = window_icon_profile_names(home_dir, chrome_wins, profiles)
    icons_48 = os.path.join(home_dir, ".local/share/icons/hicolor/48x48/apps")
    icons_128 = os.path.join(home_dir, ".local/share/icons/hicolor/128x128/apps")
    os.makedirs(icons_48, exist_ok=True)
    os.makedirs(icons_128, exist_ok=True)
    open_badges = []
    kwin_rows = []
    for w in chrome_wins:
        wid = w.get("id")
        forced = (w.get("forced_key") or "").strip()
        prof_key = forced if not wid else ""
        if prof_key and prof_key in details and prof_key.lower() != "guest":
            prof_name = details[prof_key]["name"]
            avatar = (details.get(prof_key) or {}).get("avatar")
        else:
            prof_name = names.get(wid, "Chrome")
            slug_guess = slugify(prof_name or "")
            is_guest = (prof_name or "").lower() == "guest" or slug_guess == "guest"
            prof_key = None if is_guest else name_to_key.get(prof_name)
            avatar = None if is_guest else ((details.get(prof_key) or {}).get("avatar") if prof_key else None)
        slug = slugify(prof_name or "")
        is_guest = (prof_name or "").lower() == "guest" or slug == "guest"
        if is_guest:
            avatar = None
        icon_base = f"chrome-{slug}-win" if avatar else f"chrome-{slug}"
        icon_48 = os.path.join(icons_48, f"{icon_base}.png")
        icon_128 = os.path.join(icons_128, f"{icon_base}.png")
        if not (_badge_is_current(icon_48, avatar) and _badge_is_current(icon_128, avatar)):
            generate_badged_icon(prof_name, icon_48, icon_128, avatar_path=avatar)
        if not wid:
            shown = icon_128 if os.path.isfile(icon_128) else icon_48
            open_badges.append({
                "key": prof_key or slug or "",
                "icon": shown if os.path.isfile(shown) else "",
                "avatar": avatar or shown,
            })
            continue
        # One file per window. A shared Chrome launcher was painting the first
        # account's photo onto every other browser button.
        class_name = window_task_class(slug or "chrome", int(wid))
        win_icon = os.path.join(icons_48, f"{class_name}.png")
        win_icon_128 = os.path.join(icons_128, f"{class_name}.png")
        try:
            if os.path.isfile(icon_48) and os.path.abspath(icon_48) != os.path.abspath(win_icon):
                _copy_icon(icon_48, win_icon)
            if os.path.isfile(icon_128) and os.path.abspath(icon_128) != os.path.abspath(win_icon_128):
                _copy_icon(icon_128, win_icon_128)
        except OSError:
            win_icon = icon_48
            win_icon_128 = icon_128
        ensure_window_task_desktop(home_dir, prof_name, slug, class_name, class_name)
        w["task_class"] = class_name
        w["task_desktop"] = f"{class_name}.desktop"
        # A user pin created from a running task must launch that profile
        # next time, rather than retaining a desktop tied to a dead window id.
        profile_desk = f"chrome-{slug}.desktop"
        profile_path = os.path.join(home_dir, ".local/share/applications", profile_desk)
        desk = profile_desk if os.path.isfile(profile_path) else w["task_desktop"]
        kwin_rows.append({"id": wid, "pid": _window_pid(wid), "title": w.get("title", ""), "desktop": desk,
                          "wm_class": w.get("wm_class", ""),
                          "profile_instance": "chrome-" + slug if prof_key or is_guest else ""})
        set_window_icon(wid, win_icon, win_icon_128)
        shown = win_icon_128 if os.path.isfile(win_icon_128) else win_icon
        open_badges.append({
            "key": prof_key or slug or "",
            "icon": shown if os.path.isfile(shown) else "",
            "avatar": avatar if avatar and _accept_account_photo(avatar) else "",
        })
    # The profile instance must agree with the launcher: Plasma versions which
    # prioritize StartupWMClass otherwise select the generic Chrome icon.
    apply_kwin_window_desktops(kwin_rows, home_dir)
    # Account badges belong to windows, never the shared launcher.
    _apply_shared_launcher_icon(home_dir, open_badges)


def _shared_launcher_icon(rows):
    """Picture for the default Chrome button.

    The pinned Chrome icon and the DevOS Browser shortcut use this file.
    It is the Chrome logo with the account photo. A second open account
    keeps its own button and does not wipe the photo off this one.
    The default account wins when it is open. Otherwise the first open
    account is used. No open account leaves the plain logo.
    """
    chosen = None
    for row in rows or []:
        icon = (row or {}).get("icon") or ""
        if not icon:
            continue
        key = ((row or {}).get("key") or "").strip()
        if (row or {}).get("front") or key == "Default":
            return icon
        if chosen is None:
            chosen = icon
    return chosen


def _user_desktop_dirs(home_dir: str):
    """Folders that hold the on-screen desktop shortcuts."""
    found = []
    config = os.path.join(home_dir, ".config", "user-dirs.dirs")
    try:
        with open(config, encoding="utf-8") as handle:
            for line in handle:
                line = line.strip()
                if not line.startswith("XDG_DESKTOP_DIR="):
                    continue
                value = line.split("=", 1)[1].strip().strip('"')
                value = value.replace("$HOME", home_dir).replace("${HOME}", home_dir)
                found.append(os.path.expanduser(value))
    except OSError:
        pass
    found.append(os.path.join(home_dir, "Desktop"))
    out = []
    for path in found:
        if path and path not in out and os.path.isdir(path):
            out.append(path)
    return out


def _icon_is_default_chrome(icon: str) -> bool:
    """True for a Chrome icon eligible for an account badge."""
    current = (icon or "").strip()
    if current in ("google-chrome", "com.google.chrome"):
        return True
    base = os.path.basename(current)
    if base in ("google-chrome.png", "com.google.chrome.png"):
        return True
    return base.startswith("chrome-") and base.endswith(".png")


def _point_shared_launchers(home_dir: str, target: str) -> bool:
    """Point the default Chrome button and the desktop shortcut at the photo."""
    if not target or not os.path.isfile(target):
        return False
    target = os.path.abspath(target)
    _text, _section, existing = _read_launcher_entries(home_dir)
    apps = os.path.join(home_dir, ".local/share/applications")
    os.makedirs(apps, exist_ok=True)
    names = ["google-chrome.desktop", "com.google.chrome.desktop"]
    for entry in existing or []:
        if not _is_chrome_launcher(entry):
            continue
        base = entry.split(":")[-1]
        if base == "devos-browser.desktop":
            continue
        if "-w" in base.lower():
            continue
        if base not in names:
            names.append(base)
    changed = False
    for base in names:
        path = os.path.join(apps, base)
        if not os.path.isfile(path):
            system = os.path.join("/usr/share/applications", base)
            if not os.path.isfile(system):
                continue
            try:
                shutil.copyfile(system, path)
            except OSError:
                continue
        if _swap_desktop_icon(path, target):
            changed = True
    for folder in _user_desktop_dirs(home_dir):
        try:
            entries = os.listdir(folder)
        except OSError:
            continue
        for name in entries:
            if not name.endswith(".desktop"):
                continue
            path = os.path.join(folder, name)
            try:
                with open(path, encoding="utf-8") as handle:
                    text = handle.read()
            except OSError:
                continue
            found = re.search(r"(?m)^Icon=(.*)$", text)
            if name in ("browser.desktop", "devos-browser.desktop") or "devos-web-browser" in text:
                continue
            if not found or not _icon_is_default_chrome(found.group(1)):
                continue
            if _swap_desktop_icon(path, target):
                changed = True
    return changed


def _hicolor_index_is_devos(text: str) -> bool:
    """True when this theme file is the one that replaced the system icons."""
    if "DevOS profile badges" in (text or ""):
        return True
    body = text or ""
    return (
        "Name=Hicolor" in body
        and "Directories=48x48/apps,128x128/apps,256x256/apps" in body
        and "Inherits=" not in body
    )


def _user_hicolor_has_chrome_badges(root: str) -> bool:
    if os.path.isfile(os.path.join(root, ".devos-chrome-badge")):
        return True
    for folder in ("48x48", "128x128", "256x256"):
        apps_dir = os.path.join(root, folder, "apps")
        try:
            names = os.listdir(apps_dir)
        except OSError:
            continue
        for name in names:
            if name in ("google-chrome.png", "devos-browser.png"):
                return True
            if name.startswith("chrome-") and name.endswith(".png"):
                return True
    return False


def repair_user_icon_theme(home_dir=None) -> bool:
    """Remove the private Hicolor theme that blanks application icons.

    The Chrome account photo is a PNG in the home icon folder. Writing a
    theme file named Hicolor in that same folder replaces
    /usr/share/icons/hicolor. The pictures already on screen stay until the
    PC is shut off. The next start reads the private theme, which only
    lists the badge folders, so the other application icons are missing.
    The badge PNGs stay.
    """
    home = home_dir or os.path.expanduser("~")
    root = os.path.join(home, ".local/share/icons/hicolor")
    index = os.path.join(root, "index.theme")
    removed = False
    index_left = os.path.isfile(index)
    try:
        if index_left:
            with open(index, encoding="utf-8", errors="replace") as handle:
                text = handle.read()
            if _hicolor_index_is_devos(text):
                os.remove(index)
                removed = True
                index_left = False
    except OSError:
        pass
    cache = os.path.join(root, "icon-theme.cache")
    # A cache in the home Hicolor folder hides the system icon list. Keep a
    # cache only when a theme file we did not write is still there and this
    # folder has no Chrome badges.
    owns = removed or _user_hicolor_has_chrome_badges(root)
    try:
        if os.path.isfile(cache) and (owns or not index_left):
            os.remove(cache)
            removed = True
    except OSError:
        pass
    if not removed:
        return False
    kcache = os.path.join(home, ".cache", "icon-cache.kcache")
    try:
        if os.path.isfile(kcache):
            os.remove(kcache)
    except OSError:
        pass
    _nudge_icon_theme()
    return True


def _nudge_icon_theme() -> None:
    """Ask the running desktop to read icons again. Does not restart the panel."""
    import subprocess
    for cmd in (
        ["busctl", "--user", "emit", "/KIconLoader", "org.kde.KIconLoader", "iconChanged", "i", "0"],
        ["dbus-send", "--session", "--type=signal", "/KIconLoader", "org.kde.KIconLoader.iconChanged", "int32:0"],
    ):
        try:
            subprocess.run(
                cmd,
                check=False,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=3,
            )
        except (FileNotFoundError, subprocess.TimeoutExpired, OSError):
            continue


def _install_theme_chrome_icon(home_dir: str, badge_path: str) -> None:
    """Put the badged Chrome logo where Plasma looks up the name google-chrome.

    The running task button uses that theme icon. An absolute Icon= path is
    not enough on its own, which is why the footer stayed the plain logo.
    The PNG is enough. A Hicolor theme file in this folder replaces the
    system icons, so it is never written.
    """
    repair_user_icon_theme(home_dir)
    if not badge_path or not os.path.isfile(badge_path):
        return
    badge_path = os.path.abspath(badge_path)
    root = os.path.join(home_dir, ".local/share/icons/hicolor")
    marker = os.path.join(root, ".devos-chrome-badge")
    samples = [
        os.path.join(root, "48x48", "apps", "google-chrome.png"),
    ]
    try:
        if os.path.isfile(marker) and all(os.path.isfile(path) for path in samples):
            with open(marker, encoding="utf-8") as handle:
                same = handle.read().strip() == badge_path
            fresh = min(os.path.getmtime(path) for path in samples) >= os.path.getmtime(badge_path)
            if same and fresh:
                return
    except OSError:
        pass
    try:
        img = Image.open(badge_path).convert("RGBA")
    except Exception:
        return
    for size, folder in ((48, "48x48"), (128, "128x128"), (256, "256x256")):
        dest_dir = os.path.join(root, folder, "apps")
        try:
            os.makedirs(dest_dir, exist_ok=True)
        except OSError:
            return
        for icon_name in ("google-chrome.png",):
            dest = os.path.join(dest_dir, icon_name)
            bak = dest + ".devos-bak"
            if os.path.isfile(dest) and not os.path.isfile(bak) and not os.path.isfile(marker):
                try:
                    shutil.copyfile(dest, bak)
                except OSError:
                    pass
            try:
                _save_icon(img.resize((size, size), Image.Resampling.LANCZOS), dest)
            except OSError:
                return
    try:
        with open(marker, "w", encoding="utf-8") as handle:
            handle.write(badge_path)
    except OSError:
        pass
    # Drop a cache left by an older update. Rebuilding it would hide the
    # system icons again. The new PNG is found by name without that cache.
    repair_user_icon_theme(home_dir)
    _nudge_icon_theme()


def _restore_theme_chrome_icon(home_dir: str) -> None:
    """Remove the account badge from the shared Chrome icon name."""
    root = os.path.join(home_dir, ".local/share/icons/hicolor")
    marker = os.path.join(root, ".devos-chrome-badge")
    if not os.path.isfile(marker):
        return
    for folder in ("48x48", "128x128", "256x256"):
        for icon_name in ("google-chrome.png", "devos-browser.png"):
            dest = os.path.join(root, folder, "apps", icon_name)
            bak = dest + ".devos-bak"
            try:
                if os.path.isfile(bak):
                    os.replace(bak, dest)
                elif os.path.isfile(dest):
                    os.remove(dest)
            except OSError:
                continue
    try:
        os.remove(marker)
    except OSError:
        pass
    if not repair_user_icon_theme(home_dir):
        _nudge_icon_theme()


def _apply_shared_launcher_icon(home_dir, rows) -> None:
    """Repair old global overrides; photos belong only to individual windows."""
    global _PHOTO_PUSHED
    restore_devos_browser_identity(home_dir)
    if _release_shared_chrome_icons(home_dir):
        _refresh_service_cache()
        _nudge_icon_theme()
    if _DESKTOP_ICON_BACKUP:
        _restore_desktop_icons()
    _restore_theme_chrome_icon(home_dir)
    _PHOTO_PUSHED = None


def restore_devos_browser_identity(home_dir):
    """Remove Chrome-generated overrides from the native browser's identity."""
    root = Path(home_dir) / ".local/share/icons/hicolor"
    changed = False
    for size in ("48x48", "128x128", "256x256"):
        path = root / size / "apps/devos-browser.png"
        backup = Path(str(path) + ".devos-bak")
        if backup.is_file():
            os.replace(backup, path)
            changed = True
        elif path.is_file() and (root / ".devos-chrome-badge").is_file():
            path.unlink()
            changed = True
    paths = [Path(home_dir) / ".local/share/applications/devos-browser.desktop"]
    for folder in _user_desktop_dirs(home_dir):
        paths.extend(Path(folder).glob("*.desktop"))
    for path in paths:
        if not path.is_file():
            continue
        text = path.read_text(encoding="utf-8")
        if path.name not in ("browser.desktop", "devos-browser.desktop") and "devos-web-browser" not in text:
            continue
        restored = re.sub(r"(?m)^Icon=.*$", "Icon=devos-browser", text, count=1)
        _DESKTOP_ICON_BACKUP.pop(str(path), None)
        if restored != text:
            path.write_text(restored, encoding="utf-8")
            changed = True
    if changed:
        _refresh_service_cache()
        _nudge_icon_theme()


def _release_shared_chrome_icons(home_dir: str) -> bool:
    """Stop the plain Chrome launcher from showing one account's photo.

    Each open window has its own button. The shared launcher is only the
    Chrome logo, and it is not the picture for every profile.
    """
    apps = os.path.join(home_dir, ".local/share/applications")
    changed = False
    targets = [(os.path.join(apps, name), icon) for name, icon in (
        ("google-chrome.desktop", "google-chrome"),
        ("com.google.chrome.desktop", "google-chrome"),
        ("devos-browser.desktop", "devos-browser"),
    )]
    for folder in _user_desktop_dirs(home_dir):
        for path in Path(folder).glob("*.desktop"):
            try:
                text = path.read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue
            command = re.search(r"(?m)^Exec=(.*)$", text)
            if command and "google-chrome" in command.group(1) and "--profile-directory" not in command.group(1):
                targets.append((str(path), "google-chrome"))
    for path, icon in targets:
        if not os.path.isfile(path):
            continue
        try:
            with open(path, encoding="utf-8") as handle:
                text = handle.read()
        except OSError:
            continue
        found = re.search(r"(?m)^Icon=(.*)$", text)
        if not found:
            continue
        current = found.group(1).strip()
        if current == icon:
            continue
        if not (current.endswith(".png") or "/hicolor/" in current or "-win.png" in current or "-face.png" in current):
            continue
        text = re.sub(r"(?m)^Icon=.*$", f"Icon={icon}", text, count=1)
        try:
            with open(path, "w", encoding="utf-8") as handle:
                handle.write(text)
            changed = True
        except OSError:
            continue

    return changed


def bind_each_chrome_window_once(home_dir, chrome_wins) -> None:
    """Point each window at its own button, once.

    Repeating the class change drops the task and the footer flashes, so a
    window is tagged only the first time it is seen.
    """
    if not home_dir:
        home_dir = os.path.expanduser("~")
    for w in chrome_wins or []:
        wid = w.get("id")
        class_name = w.get("task_class") or ""
        desk = w.get("task_desktop") or ""
        if not wid or not class_name:
            continue
        already = (w.get("wm_class") or "").lower()
        if class_name.lower() not in already and _APPLIED_CLASS.get(wid) != class_name:
            set_window_wm_class(wid, class_name, class_name)
            _APPLIED_CLASS[wid] = class_name
        if desk and _APPLIED_CLASS.get(f"desk:{wid}") != desk:
            set_window_desktop_file(wid, desk, home_dir=home_dir)
            _APPLIED_CLASS[f"desk:{wid}"] = desk


def _refresh_service_cache() -> None:
    """Make Plasma read the new Icon= path. Does not restart the desktop."""
    import subprocess
    tool = shutil.which("kbuildsycoca6") or shutil.which("kbuildsycoca5")
    if not tool:
        return
    try:
        subprocess.run(
            [tool, "--noincremental"],
            check=False,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=20,
        )
    except (FileNotFoundError, subprocess.TimeoutExpired, OSError):
        pass


def paint_chrome_icons(home_dir, chrome_wins):
    """Put the profile photo on each window. Do not retag it or touch the panel."""
    if not home_dir:
        home_dir = os.path.expanduser("~")
    chrome_dir = os.path.join(home_dir, ".config/google-chrome")
    details = get_chrome_profile_details(chrome_dir)
    profiles = {k: v["name"] for k, v in details.items()}
    name_to_key = {v["name"]: k for k, v in details.items()}
    names = window_icon_profile_names(home_dir, chrome_wins, profiles)
    icons_48 = os.path.join(home_dir, ".local/share/icons/hicolor/48x48/apps")
    icons_128 = os.path.join(home_dir, ".local/share/icons/hicolor/128x128/apps")
    os.makedirs(icons_48, exist_ok=True)
    os.makedirs(icons_128, exist_ok=True)
    for w in chrome_wins:
        wid = w["id"]
        prof_name = names.get(wid, "Chrome")
        is_guest = prof_name.lower() == "guest"
        prof_key = None if is_guest else name_to_key.get(prof_name)
        avatar = None if is_guest else ((details.get(prof_key) or {}).get("avatar") if prof_key else None)
        slug = slugify(prof_name or "")
        if (prof_name or "").lower() == "guest" or slug == "guest":
            avatar = None
        icon_base = f"chrome-{slug}-win" if avatar else f"chrome-{slug}"
        icon_48 = os.path.join(icons_48, f"{icon_base}.png")
        icon_128 = os.path.join(icons_128, f"{icon_base}.png")
        if not (_badge_is_current(icon_48, avatar) and _badge_is_current(icon_128, avatar)):
            generate_badged_icon(prof_name, icon_48, icon_128, avatar_path=avatar)
        set_window_icon(wid, icon_48, icon_128)


def keep_footer_visible(home_dir=None) -> bool:
    """Keep the bottom panel on screen. Dodge-windows hides it under a maximized app."""
    home = home_dir or os.path.expanduser("~")
    cfg = Path(home) / ".config" / "plasma-org.kde.plasma.desktop-appletsrc"
    if not cfg.is_file():
        return False
    text = cfg.read_text(encoding="utf-8", errors="replace")
    parts = re.split(r"(?m)(?=^\[)", text)
    changed = False
    out = []
    for part in parts:
        header = part.split("\n", 1)[0].strip()
        own = part.split("\n[", 1)[0]
        if re.fullmatch(r"\[Containments\]\[\d+\]", header) and "plugin=org.kde.panel" in own:
            if re.search(r"(?m)^hiding=(?!0\s*$)", own):
                part = re.sub(r"(?m)^hiding=.*$", "hiding=0", part, count=1)
                changed = True
            elif not re.search(r"(?m)^hiding=", own):
                part = part if part.endswith("\n") else part + "\n"
                part += "hiding=0\n"
                changed = True
        out.append(part)
    if not changed:
        # Already always-visible. Asking plasmashell to set it again repaints
        # the bar and the footer disappears for a second or two.
        return False
    cfg.write_text("".join(out), encoding="utf-8")
    # The file is corrected for the next sign-in. Do not push it into the
    # running shell: that call removes the footer, then draws it again.
    return changed


def watch_chrome_windows(home_dir=None, poll_interval=None):
    """Monitor Chrome windows and refresh taskbar profile icons.

    Default poll is 5s (was 1s) — still snappy when switching profiles, far
    cheaper at idle. Override with DEVOS_CHROME_POLL_S.
    """
    if not home_dir:
        home_dir = os.path.expanduser("~")
    if poll_interval is None:
        try:
            poll_interval = float(os.environ.get("DEVOS_CHROME_POLL_S", "5"))
        except ValueError:
            poll_interval = 5.0
    poll_interval = max(2.0, float(poll_interval))

    # Initial sync + immediate apply so existing windows ungroup without waiting
    # for the first poll cycle. Pin the footer so a maximized window cannot cover it.
    try:
        unload_legacy_chrome_script()
        keep_footer_visible(home_dir)
        repair_windows_app_launcher(home_dir)
        repair_user_icon_theme(home_dir)
        _apply_shared_launcher_icon(home_dir, [])
    except Exception:
        pass
    last_ident = None
    last_icon = 0.0
    last_windows = last_profiles = None
    next_refresh = 0.0
    winapp_ids = set()
    while True:
        try:
            wins = get_x11_windows()
            now = time.monotonic()
            windows = sorted((w["id"], w["wm_class"]) for w in wins)
            if windows != last_windows or now >= next_refresh:
                winapp_ids = discover_windows_app_ids(home_dir)
            chrome_wins = [w for w in wins if _is_profile_browser_window(w, winapp_ids=winapp_ids)]
            ident = _chrome_switch_identity(chrome_wins)
            # Wayland windows may have no X11 id. Ignore tab title changes.
            proc_keys = () if chrome_wins else tuple(sorted(_open_chrome_profile_keys()))
            profiles = (ident, proc_keys)
            sleep_for = poll_interval if chrome_wins else max(poll_interval, 15.0)
            if windows == last_windows and profiles == last_profiles and now < next_refresh:
                time.sleep(sleep_for)
                continue
            last_windows = windows
            if now >= next_refresh:
                next_refresh = now + 60.0
            try:
                protect_windows_app_windows(home_dir, wins, winapp_ids=winapp_ids)
            except Exception:
                pass

            # The profile photo goes on the button as soon as the window is
            # open. Waiting here left Chrome's own logo on the footer.
            try:
                # Correct only known profile instances; never recreate taskbar widgets.
                refresh_open_profile_icons(home_dir, chrome_wins)
                last_profiles = profiles
            except Exception:
                last_profiles = None

            # Repair legacy transient pins when windows change. Explicit user
            # pins remain stable; the watcher never synthesizes running pins.
            # Wayland Chrome has no X11 window. Publishing "closed" would
            # remove the button while the browser is still open.
            if chrome_wins or not proc_keys:
                if ident != last_ident:
                    try:
                        if publish_chrome_task_launchers(home_dir, chrome_wins):
                            last_ident = ident
                    except Exception:
                        pass

            # Photos only. Never retag the window and never reload the panel:
            # both of those remove the footer for a second or two.
            if chrome_wins and now - last_icon >= 15:
                paint_chrome_icons(home_dir, chrome_wins)
                last_icon = now
        except Exception:
            sleep_for = poll_interval

        time.sleep(sleep_for)


def class_for_profile_key(profile_key: str, home_dir=None) -> str:
    """Return chrome-<slug> for a profile directory key (Default, Profile 1, …)."""
    key = (profile_key or "").strip() or "Default"
    if key.lower() == "guest":
        return "chrome-guest"
    home = home_dir or os.path.expanduser("~")
    chrome_dir = os.path.join(home, ".config/google-chrome")
    profiles = get_chrome_profiles(chrome_dir)
    name = profiles.get(key) or key
    return f"chrome-{slugify(name)}"


def kwin_identity_snapshot(window_ids):
    """Read compositor identities through a one-shot, read-only KWin script."""
    import subprocess
    bus_tool = next((name for name in ("qdbus6", "qdbus", "qdbus-qt6") if shutil.which(name)), None)
    if not bus_tool or not window_ids:
        return {"available": False, "reason": "No KWin tool or X11 windows"}
    plugin = "devos-profile-readback-" + str(os.getpid())
    reporter = None
    try:
        import dbus
        import dbus.service
        from dbus.mainloop.glib import DBusGMainLoop
        from gi.repository import GLib
        bus = dbus.SessionBus(mainloop=DBusGMainLoop())
        received = []
        class Reporter(dbus.service.Object):
            @dbus.service.method("org.devos.ProfileReadback", in_signature="s", out_signature="")
            def Report(self, body):
                received.append(json.loads(str(body)))
        reporter = Reporter(bus, "/ProfileReadback")
        script = "var rows=[]; var ids=" + json.dumps([int(wid) for wid in window_ids]) + ";"
        script += "ids.forEach(function(id){var w=workspace.getClient(id); if(w) rows.push({id:id, desktop:String(w.desktopFileName), resourceName:String(w.resourceName), resourceClass:String(w.resourceClass)});});"
        script += "callDBus(" + json.dumps(bus.get_unique_name()) + ', "/ProfileReadback", "org.devos.ProfileReadback", "Report", JSON.stringify(rows));'
        with tempfile.TemporaryDirectory(prefix="devos-profile-readback-") as folder:
            path = Path(folder) / "readback.js"
            path.write_text(script, encoding="utf-8")
            sid = subprocess.check_output([bus_tool, "org.kde.KWin", "/Scripting", "org.kde.kwin.Scripting.loadScript", str(path), plugin],
                                          text=True, stderr=subprocess.DEVNULL, timeout=3).strip()
            if not sid.isdigit():
                raise RuntimeError("KWin rejected readback script")
            subprocess.run([bus_tool, "org.kde.KWin", "/Scripting/Script" + sid, "org.kde.kwin.Script.run"],
                           check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=3)
            context = GLib.MainContext.default()
            deadline = time.monotonic() + 3
            while not received and time.monotonic() < deadline:
                while context.pending():
                    context.iteration(False)
                time.sleep(.02)
            if not received:
                raise RuntimeError("No KWin readback received")
            return {"available": True, "windows": received[0]}
    except Exception as error:
        return {"available": False, "reason": str(error)}
    finally:
        if reporter is not None:
            reporter.remove_from_connection()
        try:
            subprocess.run([bus_tool, "org.kde.KWin", "/Scripting", "org.kde.kwin.Scripting.unloadScript", plugin],
                           check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=3)
        except (OSError, subprocess.SubprocessError):
            pass


def profile_diagnostics(home_dir=None):
    """Read-only report: no page titles, URLs, cookies or account tokens."""
    import subprocess
    home = home_dir or os.path.expanduser("~")
    windows = [w for w in get_x11_windows() if _is_profile_browser_window(w)]
    details = get_chrome_profile_details(os.path.join(home, ".config/google-chrome"))
    names = window_icon_profile_names(home, windows, {key: value["name"] for key, value in details.items()})
    result = {
        "script": str(Path(__file__).resolve()),
        "sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "session": os.environ.get("XDG_SESSION_TYPE", ""),
        "display": os.environ.get("DISPLAY", ""),
        "tools": {name: shutil.which(name) for name in ("wmctrl", "xprop", "qdbus6")},
        "profiles": [{"name": value["name"], "photo_exists": bool(value.get("avatar") and os.path.isfile(value["avatar"]))}
                     for value in details.values()],
        "windows": [],
    }
    result["kwin"] = kwin_identity_snapshot([window["id"] for window in windows])
    for window in windows:
        name = names.get(window["id"], "Chrome")
        slug = "chrome-" + slugify(name)
        desktop = Path(home) / ".local/share/applications" / (slug + ".desktop")
        text = desktop.read_text(encoding="utf-8", errors="replace") if desktop.is_file() else ""
        icon = re.search(r"(?m)^Icon=(.*)$", text)
        result["windows"].append({"id": hex(window["id"]), "class": window.get("wm_class"),
                                  "matched_profile": name, "expected_desktop": slug, "expected_hint": desktop_hint_identity(slug, home),
                                  "actual_utf8_hint": read_window_desktop_hint(window["id"]),
                                  "desktop_exists": desktop.is_file(), "icon": icon.group(1) if icon else "",
                                  "icon_exists": bool(icon and Path(icon.group(1)).is_file()),
                                  "icon_sha256": hashlib.sha256(Path(icon.group(1)).read_bytes()).hexdigest() if icon and Path(icon.group(1)).is_file() else ""})
    try:
        checked = subprocess.run(["systemctl", "--user", "is-active", "devos-browser-profiles.service"],
                                 text=True, capture_output=True, timeout=5)
        result["watcher"] = checked.stdout.strip()
    except (OSError, subprocess.SubprocessError) as error:
        result["watcher"] = str(error)
    return result


if __name__ == "__main__":
    action = sys.argv[1] if len(sys.argv) > 1 else "sync"
    if action == "sync":
        created = sync_all_profiles()
        _refresh_service_cache()
        print(f"Synced {len(created)} Chrome profile launchers and badged icons.")
    elif action == "apply":
        n = apply_window_profiles()
        print(f"Applied profile badging to {n} Chrome windows.")
    elif action == "watch":
        print("Starting DevOS Chrome Profile Watcher...")
        watch_chrome_windows()
    elif action == "diagnose":
        print(json.dumps(profile_diagnostics(), indent=2, ensure_ascii=False))
    elif action == "class-for":
        key = sys.argv[2] if len(sys.argv) > 2 else "Default"
        print(class_for_profile_key(key))
    else:
        print(f"Unknown action: {action}. Use sync, apply, watch, diagnose, or class-for.")
