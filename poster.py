import os
import re
import json
import html
import base64
import requests
from urllib.parse import urlparse, parse_qs

BOT_TOKEN = os.environ["BOT_TOKEN"]
CHANNEL_ID = os.environ["CHANNEL_ID"]

SOURCE = "PinkProxy"
BRAND = "🚀 پروکسی کاسپین @proxy_caspian"
JOIN_URL = "https://t.me/proxy_caspian"
STATE_FILE = "sent_pink.json"
FILTER_LABEL = "همراه اول"   # فقط پروکسی‌هایی که این برچسب را دارند
MAX_PER_POST = 2             # فقط دو عدد
MAX_POSTS_PER_RUN = 3

TEXT = """<a href="https://t.me/proxy_caspian">⚡️ PROXY | پروکسی کاسپین</a>
⚡️ <b>پروکسی‌های پرسرعت و ضد فیلتر کاسپین</b>

◻️ پینگ پایین و اتصال فوری
◻️ مناسب همراه اول، ایرانسل، رایتل و وای فای
◻️ بدون افت سرعت در دانلود و تماشای ویدیو

💡 برای اتصال روی دکمه‌های زیر کلیک کنید:

🆔 @proxy_caspian"""


def add_brand(secret):
    """اسم منبع را از داخل راز پروکسی پاک و برند کاسپین جایگزین می‌کند"""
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


def load_sent():
    try:
        with open(STATE_FILE, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return None  # اولین اجرا


def save_sent(ids):
    with open(STATE_FILE, "w", encoding="utf-8") as f:
        json.dump(sorted(ids)[-2000:], f)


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


def fetch_posts():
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
        # هر لینک پروکسی همراه با متنِ روی دکمه‌اش
        anchors = re.findall(
            r'<a[^>]+href="((?:tg://proxy|https?://t\.me/proxy)\?[^"]+)"[^>]*>(.*?)</a>',
            chunk,
            re.S,
        )
        items = []
        used = set()
        for href, inner in anchors:
            n = normalize(href)
            if not n or n in used:
                continue
            used.add(n)
            label = html.unescape(re.sub(r"<[^>]+>", "", inner)).strip()
            items.append((label, n))
        posts.append((mid, items))
    return posts


def pick_links(items):
    """فقط دو پروکسی اولی که برچسب «همراه اول» دارند"""
    labeled = [n for label, n in items if FILTER_LABEL in label]
    if labeled:
        return labeled[:MAX_PER_POST]
    return []


def build_keyboard(links):
    buttons = [{"text": f"Connect {i + 1}", "url": u} for i, u in enumerate(links)]
    rows = [buttons[:2]] + [buttons[i:i + 3] for i in range(2, len(buttons), 3)]
    rows = [row for row in rows if row]
    rows.append([{"text": "⚡️ عضویت در کانال کاسپین ⚡️", "url": JOIN_URL}])
    return {"inline_keyboard": rows}


def send(links):
    r = requests.post(
        f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage",
        json={
            "chat_id": CHANNEL_ID,
            "text": TEXT,
            "parse_mode": "HTML",
            "disable_web_page_preview": True,
            "reply_markup": build_keyboard(links),
        },
        timeout=30,
    )
    data = r.json()
    if not data.get("ok"):
        raise SystemExit(f"Telegram error: {data}")


def main():
    posts = fetch_posts()
    print(f"تعداد پست‌های دیده‌شده در صفحه منبع: {len(posts)}")

    sent = load_sent()

    # اولین اجرا: پست‌های فعلی خط پایه می‌شن ولی چیزی ارسال نمی‌شود
    if sent is None:
        sent = {mid for mid, _ in posts}
        save_sent(sent)
        print("خط پایه ثبت شد؛ از پست بعدی شروع می‌کنیم.")
        return

    sent = set(sent)
    new_posts = [(mid, items) for mid, items in posts if mid not in sent]
    print(f"پست‌های جدید در منبع: {len(new_posts)}")

    posted = 0
    for mid, items in new_posts:
        sent.add(mid)
        links = pick_links(items)
        if not links:
            labels = [label for label, _ in items[:5]]
            print(f"پست {mid}: پروکسی «{FILTER_LABEL}» نداشت. برچسب‌ها: {labels}")
            continue
        if posted >= MAX_POSTS_PER_RUN:
            break
        send(links)
        posted += 1
        print(f"پست {mid} با {len(links)} پروکسی ارسال شد.")

    if posted == 0:
        print("پستی برای ارسال نبود.")

    save_sent(sent)


if __name__ == "__main__":
    main()
