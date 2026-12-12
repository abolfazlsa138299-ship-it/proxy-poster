import os
import re
import json
import html
import base64
import time
import random
import requests
from urllib.parse import urlparse, parse_qs

BOT_TOKEN = os.environ["BOT_TOKEN"]
CHANNEL_ID = os.environ["CHANNEL_ID"]

SOURCE = "PinkProxy"          # منبع پروکسی
MEME_SOURCE = "ProxyTalkh"    # منبع میم
BRAND = "🚀 پروکسی کاسپین @proxy_caspian"
JOIN_URL = "https://t.me/proxy_caspian"
STATE_FILE = "sent_pink.json"
MAX_PER_POST = 2
MIN_GAP_MIN = 10
MEME_SCAN = 40

PROXY_BLOCK = """⚡️ <b>پروکسی‌های پرسرعت و ضد فیلتر کاسپین</b>

◻️ پینگ پایین و اتصال فوری
◻️ مناسب همراه اول، ایرانسل، رایتل و وای فای
◻️ بدون افت سرعت در دانلود و تماشای ویدیو

💡 برای اتصال روی دکمه‌های زیر کلیک کنید:

🆔 @proxy_caspian"""


def add_brand(secret):
    if not secret.startswith("ee"):
        return secret
    body = secret[2:]
    pad = "=" * (-len(body) % 4)
    try:
        raw = base64.urlsafe_b64decode(body + pad)
    except Exception:
        return secret
    if len(raw) < 16:
        return secret
    branded = raw[:16] + BRAND.encode("utf-8")
    enc = base64.urlsafe_b64encode(branded).decode().rstrip("=")
    return "ee" + enc


def load_state():
    try:
        with open(STATE_FILE, encoding="utf-8") as f:
            data = json.load(f)
        if isinstance(data, dict):
            data.setdefault("used_memes", [])
            data.setdefault("last_post", 0)
            data.setdefault("last_time", 0)
            return data
        return {"last_post": 0, "last_time": 0, "used_memes": []}
    except Exception:
        return {"last_post": 0, "last_time": 0, "used_memes": []}


def save_state(state):
    with open(STATE_FILE, "w", encoding="utf-8") as f:
        json.dump(state, f)


def normalize(link):
    link = html.unescape(link.strip())
    q = parse_qs(urlparse(link).query)
    try:
        server = q["server"][0]
        port = q["port"][0]
        secret = q["secret"][0]
    except (KeyError, IndexError):
        return None
    return f"https://t.me/proxy?server={server}&port={port}&secret={add_brand(secret)}"


def fetch_proxy_posts():
    r = requests.get(
        f"https://t.me/s/{SOURCE}",
        timeout=30,
        headers={"User-Agent": "Mozilla/5.0"},
    )
    r.raise_for_status()
    text = html.unescape(r.text)
    parts = re.split(r'data-post="[^"]*/(\d+)"', text)
    posts = []
    seen = set()
    for i in range(1, len(parts) - 1, 2):
        try:
            mid = int(parts[i])
        except ValueError:
            continue
        if mid in seen:
            continue
        seen.add(mid)
        chunk = parts[i + 1]
        raw = re.findall(r'(?:tg://proxy|https?://t\.me/proxy)\?[^\s"\'<>]+', chunk)
        links = []
        for item in raw:
            n = normalize(item)
            if n and n not in links:
                links.append(n)
        posts.append((mid, links))
    return posts


def clean_meme_caption(cap):
    """فقط متن بامزه می‌ماند؛ برچسب‌های پروکسی، آیدی‌ها و لینک‌ها حذف می‌شوند"""
    lines = []
    for line in cap.splitlines():
        s = line.strip()
        if not s:
            continue
        # برچسب‌های پروکسی مثل «پروکسی * پروکسی» یا «پروکسی | پروکسی»
        if re.fullmatch(r"(پروکسی\s*[\|\*‌،,]+\s*)+پروکسی", s):
            continue
        # خطوط دارای لینک یا آیدی
        if "t.me" in s or "@" in s or "http" in s:
            continue
        lines.append(s)
    return "\n".join(lines).strip()


def fetch_memes():
    """سه نوع پست قابل قبول از کانال میم (همه باید لینک پروکسی داشته باشند):
    ۱) عکس + متن   ۲) فقط متن   — ویدیو و تبلیغات رد می‌شوند"""
    r = requests.get(
        f"https://t.me/s/{MEME_SOURCE}",
        timeout=30,
        headers={"User-Agent": "Mozilla/5.0"},
    )
    r.raise_for_status()
    text = html.unescape(r.text)
    parts = re.split(r'data-post="[^"]*/(\d+)"', text)
    memes = []
    seen = set()
    for i in range(1, len(parts) - 1, 2):
        try:
            mid = int(parts[i])
        except ValueError:
            continue
        if mid in seen:
            continue
        seen.add(mid)
        chunk = parts[i + 1]

        # شرط اصلی: حتماً لینک پروکسی داشته باشد (پست واقعی، نه تبلیغ)
        if not re.search(r'(?:tg://proxy|https?://t\.me/proxy)\?', chunk):
            continue

        # ویدیو قابل ارسال نیست
        if "tgme_widget_message_video" in chunk:
            continue

        # استخراج متن بامزه
        tm = re.search(
            r'<div class="tgme_widget_message_text[^"]*"[^>]*>(.*?)</div>',
            chunk,
            re.S,
        )
        cap = ""
        if tm:
            cap = re.sub(r"<br\s*/?>", "\n", tm.group(1))
            cap = html.unescape(re.sub(r"<[^>]+>", "", cap)).strip()
        cap = clean_meme_caption(cap)
        if not cap:
            continue  # پست بدون متن بامزه بی‌استفاده است

        # عکس (اگر بود)
        img = re.search(r"background-image:url\('([^']+)'", chunk)
        image = img.group(1) if img else None

        memes.append({"id": mid, "image": image, "caption": cap})
    return memes


def pick_meme(state):
    """یک میم تازه و استفاده‌نشده، تصادفی از میان پست‌های اخیر"""
    memes = fetch_memes()
    used = set(state.get("used_memes", []))
    fresh = [m for m in memes if m["id"] not in used]
    print(f"میم‌های سالم: {len(memes)} | استفاده‌نشده: {len(fresh)}")
    if not fresh:
        return None
    pool = fresh[-MEME_SCAN:]
    m = random.choice(pool)
    used.add(m["id"])
    state["used_memes"] = sorted(used)[-300:]
    return m


def build_keyboard(links):
    buttons = [{"text": f"Connect {i + 1}", "url": u} for i, u in enumerate(links)]
    rows = [buttons]
    rows.append([{"text": "⚡️ عضویت در کانال کاسپین ⚡️", "url": JOIN_URL}])
    return {"inline_keyboard": rows}


def send(links, meme):
    if meme and meme.get("caption"):
        cap = meme["caption"][:250]
        caption = f"{cap}\n\n{PROXY_BLOCK}"
    else:
        caption = PROXY_BLOCK

    # اگر میم عکس دارد با عکس؛ وگرنه فقط متن
    if meme and meme.get("image"):
        payload = {
            "chat_id": CHANNEL_ID,
            "photo": meme["image"],
            "caption": caption,
            "parse_mode": "HTML",
            "reply_markup": build_keyboard(links),
        }
        method = "sendPhoto"
    else:
        payload = {
            "chat_id": CHANNEL_ID,
            "text": caption,
            "parse_mode": "HTML",
            "disable_web_page_preview": True,
            "reply_markup": build_keyboard(links),
        }
        method = "sendMessage"

    r = requests.post(
        f"https://api.telegram.org/bot{BOT_TOKEN}/{method}",
        json=payload,
        timeout=60,
    )
    data = r.json()
    if not data.get("ok"):
        raise SystemExit(f"Telegram error: {data}")


def main():
    posts = fetch_proxy_posts()
    with_links = [(mid, links) for mid, links in posts if links]
    print(f"پست‌های دارای پروکسی در منبع: {len(with_links)}")

    if not with_links:
        print("هیچ پستی پروکسی نداشت.")
        return

    latest_id, latest_links = with_links[-1]
    state = load_state()
    last_post = state.get("last_post", 0)
    last_time = state.get("last_time", 0)

    now = time.time()
    gap_min = (now - last_time) / 60

    if latest_id <= last_post:
        print("پست جدیدی در منبع نیست.")
        return

    if last_time and gap_min < MIN_GAP_MIN:
        print(f"فاصله از پست قبلی کم است ({int(gap_min)} دقیقه)؛ به اجرای بعدی موکول شد.")
        return

    meme = pick_meme(state)
    send(latest_links[:MAX_PER_POST], meme)
    print(f"پست {latest_id} با {min(len(latest_links), MAX_PER_POST)} پروکسی + میم ارسال شد.")

    state["last_post"] = latest_id
    state["last_time"] = now
    save_state(state)


if __name__ == "__main__":
    main()
