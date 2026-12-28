import os
import re
import io
import json
import html
import base64
import time
import random
import requests
from urllib.parse import urlparse, parse_qs, unquote

BOT_TOKEN = os.environ["BOT_TOKEN"]
CHANNEL_ID = os.environ["CHANNEL_ID"]

SOURCE = "Forall_Proxy"
MEME_SOURCES = ["ProxyTalkh", "mtproxy3"]
BRAND = "🚀 پروکسی کاسپین @proxy_caspian"
JOIN_URL = "https://t.me/proxy_caspian"
STATE_FILE = "sent_forall.json"
MIN_GAP_MIN = 10
MEME_SCAN = 40
MEME_SKIP_NEWEST = 2
CAPTION_LIMIT = 850

WORKER_VIDEO_API = "https://caspian-referral.abolfazl-sa1382-99.workers.dev"

BAD_SERVERS = ["my-miner"]

BANNED_SUBSTRINGS = ["proxytalkh", "پروکسی تلخ", "پروکسی‌تلخ", "mtproxy3", "پروکسی mt", "forall_proxy"]

MEDIA_SIGNATURES = [
    "message_video",
    "message_document",
    "message_roundvideo",
    "message_audio",
    "message_voice",
    "message_animation",
    "<video",
]

LINK_RE = r'(?:tg://(?:proxy|socks)|https?://t\.me/(?:proxy|socks))\?[^\s"\'<>]+'

PROXY_BLOCK = """⚡️ <b>پروکسی پرسرعت و ضد فیلتر کاسپین</b>

💡برای اتصال روی دکمه‌های زیر کلیک کنید:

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
            data.setdefault("last_meme_caption", "")
            return data
        return {"last_post": 0, "last_time": 0, "used_memes": [], "last_meme_caption": ""}
    except Exception:
        return {"last_post": 0, "last_time": 0, "used_memes": [], "last_meme_caption": ""}


def save_state(state):
    with open(STATE_FILE, "w", encoding="utf-8") as f:
        json.dump(state, f)


def normalize(link):
    link = html.unescape(link.strip()).rstrip(".,")
    low = link.lower()
    q = parse_qs(urlparse(link).query)
    try:
        server = q["server"][0].rstrip(".")
        port = q["port"][0]
    except (KeyError, IndexError):
        return None
    if "socks" in low:
        out = f"https://t.me/socks?server={server}&port={port}"
        user = q.get("user", [None])[0]
        pw = q.get("pass", [None])[0]
        if user:
            out += f"&user={user}"
        if pw:
            out += f"&pass={pw}"
        return out
    secret = q.get("secret", [None])[0]
    if not secret:
        return None
    return f"https://t.me/proxy?server={server}&port={port}&secret={add_brand(secret)}"


def extract_button_links(chunk):
    """دکمه‌های شیشه‌ای را از data-params استخراج و دیکد می‌کند"""
    out = []
    for m in re.findall(r'data-params="([^"]+)"', chunk):
        try:
            raw = html.unescape(m)
            # data-params معمولاً JSON کد شده است: {"url": "t.me/proxy?..."}
            data = json.loads(raw)
            u = data.get("url", "")
            if u:
                if u.startswith("t.me/"):
                    u = "https://" + u
                n = normalize(u)
                if n:
                    out.append(n)
        except Exception:
            continue
    return out


def server_of(link):
    try:
        return parse_qs(urlparse(link).query)["server"][0]
    except Exception:
        return "?"


def is_bad(link):
    s = server_of(link).lower()
    return any(bad in s for bad in BAD_SERVERS)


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
        links = []

        # ۱) لینک‌های داخل متن پیام
        raw = re.findall(LINK_RE, chunk)
        for item in raw:
            n = normalize(item)
            if n and n not in links:
                links.append(n)

        # ۲) دکمه‌های شیشه‌ای (data-params)
        for n in extract_button_links(chunk):
            if n not in links:
                links.append(n)

        posts.append((mid, links))
    return posts


def pick_links_from_posts(posts):
    """از جدیدترین به قدیمی‌ترین: اولین پستی که ۳ لینک سالم دارد"""
    for mid, links in reversed(posts):
        if not links:
            continue
        good = [l for l in links if not is_bad(l)]
        print(f"پست {mid}: {len(links)} لینک کل | {len(good)} لینک سالم")
        if len(good) >= 3:
            picked = good[:3]
            print("انتخاب نهایی از پست " + str(mid) + " — سرورها: " + " | ".join(server_of(l) for l in picked))
            return picked
    print("هیچ پستی ۳ لینک سالم نداشت.")
    return []


def extract_caption(html_fragment):
    h = html_fragment
    h = re.sub(r"<br\s*/?>", "\n", h)
    h = re.sub(r"<blockquote[^>]*>", "\n[[BQ]]\n", h)
    h = h.replace("</blockquote>", "\n[[/BQ]]\n")
    h = re.sub(r"<[^>]+>", "", h)
    h = html.unescape(h)
    h = h.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    h = h.replace("[[BQ]]", "<blockquote>").replace("[[/BQ]]", "</blockquote>")
    return h.strip()


def is_label_line(s):
    s = s.strip()
    if s == "پروکسی":
        return True
    if re.fullmatch(r"(.+?)(\s*[\|\*‌•]\s*\1)+", s):
        return True
    if ("|" in s or "*" in s):
        residue = s.replace("پروکسی", "")
        residue = re.sub(r"[\s\|\*‌•،,]+", "", residue)
        if residue == "":
            return True
    return False


def clean_meme_caption(cap):
    out = []
    in_quote = False
    for line in cap.splitlines():
        s = line.strip()
        if not s:
            continue
        if s == "<blockquote>":
            in_quote = True
            out.append(s)
            continue
        if s == "</blockquote>":
            in_quote = False
            out.append(s)
            continue
        s2 = re.sub(r"@\w+", "", s).strip()
        low = s2.lower()
        if any(b in low for b in BANNED_SUBSTRINGS):
            continue
        if not in_quote:
            if is_label_line(s2):
                continue
            if "t.me" in s2 or "http" in s2:
                continue
            if s2 and not re.search(r"[A-Za-z\u0600-\u06FF]", s2):
                continue
        if s2:
            out.append(s2)
    return "\n".join(out).strip()


def truncate_caption(cap, limit=CAPTION_LIMIT):
    total = 0
    out = []
    for ln in cap.split("\n"):
        txt = re.sub(r"<[^>]+>", "", ln)
        if total + len(txt) > limit:
            break
        out.append(ln)
        total += len(txt)
    result = "\n".join(out)
    if result.count("<blockquote>") > result.count("</blockquote>"):
        result += "\n</blockquote>"
    return result


def fetch_memes_from(channel):
    try:
        r = requests.get(
            f"https://t.me/s/{channel}",
            timeout=30,
            headers={"User-Agent": "Mozilla/5.0"},
        )
        r.raise_for_status()
    except Exception as e:
        print(f"خطا در دریافت {channel}: {e}")
        return []

    text = r.text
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

        has_link = bool(re.search(LINK_RE, html.unescape(chunk))) or bool(re.search(r'data-params="[^"]*proxy[^"]*"', chunk))
        if not has_link:
            continue

        if any(sig in chunk for sig in MEDIA_SIGNATURES):
            continue

        tm = re.search(
            r'<div class="tgme_widget_message_text[^"]*"[^>]*>(.*?)</div>',
            chunk,
            re.S,
        )
        cap = ""
        if tm:
            cap = extract_caption(tm.group(1))
        cap = clean_meme_caption(cap)
        cap = truncate_caption(cap)
        if not cap:
            continue

        image = None
        if "tgme_widget_message_photo" in chunk:
            img = re.search(r"background-image:url\('([^']+)'", chunk)
            if img:
                image = img.group(1)

        memes.append({"id": f"{channel}_{mid}", "image": image, "caption": cap})
    return memes


def pick_meme(state):
    used = set(state.get("used_memes", []))
    last_caption = state.get("last_meme_caption", "")

    for channel in MEME_SOURCES:
        memes = fetch_memes_from(channel)
        fresh = [m for m in memes if m["id"] not in used]
        print(f"[{channel}] میم‌های سالم: {len(memes)} | استفاده‌نشده: {len(fresh)}")

        eligible = fresh[:-MEME_SKIP_NEWEST] if len(fresh) > MEME_SKIP_NEWEST else fresh
        if not eligible:
            print(f"[{channel}] میم واجد شرایط نبود؛ منبع بعدی...")
            continue

        pool = eligible[-MEME_SCAN:]
        pool = [m for m in pool if m["caption"] != last_caption]
        if not pool:
            print("همه میم‌ها با آخرین میم یکسان بودند؛ منبع بعدی...")
            continue

        m = random.choice(pool)

        used.add(m["id"])
        state["used_memes"] = sorted(used)[-500:]
        state["last_meme_caption"] = m["caption"]
        save_state(state)
        print(f"میم انتخاب‌شده از: {channel}")
        return m

    print("هیچ منبعی میم تازه نداشت؛ پست متنی ارسال می‌شود.")
    return None


def get_pending_video():
    try:
        r = requests.get(f"{WORKER_VIDEO_API}/getvideo", timeout=20)
        data = r.json()
        if data.get("ok"):
            return data
    except Exception as e:
        print(f"خطا در دریافت کلیپ: {e}")
    return None


def pop_video():
    try:
        requests.post(f"{WORKER_VIDEO_API}/popvideo", timeout=20)
    except Exception as e:
        print(f"خطا در حذف کلیپ: {e}")


def build_keyboard(links):
    buttons = [{"text": f"Connect {i + 1}", "url": u} for i, u in enumerate(links)]
    rows = [buttons]
    rows.append([{"text": "⚡️ عضویت در کانال کاسپین ⚡️", "url": JOIN_URL}])
    return {"inline_keyboard": rows}


def post_json(method, payload, timeout=120):
    r = requests.post(
        f"https://api.telegram.org/bot{BOT_TOKEN}/{method}",
        json=payload,
        timeout=timeout,
    )
    return r.json()


def send_video(caption, links, file_id):
    data = post_json("sendVideo", {
        "chat_id": CHANNEL_ID,
        "video": file_id,
        "caption": caption,
        "parse_mode": "HTML",
        "reply_markup": build_keyboard(links),
    })
    if data.get("ok"):
        print("کلیپ مدیر ارسال شد. 🎬")
        return True
    print(f"ارسال کلیپ ناموفق: {data.get('description')}")
    return False


def send_photo_with_retries(caption, links, image_url):
    kb = build_keyboard(links)

    for attempt in (1, 2):
        data = post_json("sendPhoto", {
            "chat_id": CHANNEL_ID,
            "photo": image_url,
            "caption": caption,
            "parse_mode": "HTML",
            "reply_markup": kb,
        })
        if data.get("ok"):
            print(f"عکس با لینک ارسال شد (تلاش {attempt}).")
            return True
        print(f"تلاش {attempt} ناموفق: {data.get('description')}")
        time.sleep(3)

    try:
        dl = requests.get(image_url, timeout=60, headers={"User-Agent": "Mozilla/5.0"})
        dl.raise_for_status()
        r = requests.post(
            f"https://api.telegram.org/bot{BOT_TOKEN}/sendPhoto",
            data={
                "chat_id": CHANNEL_ID,
                "caption": caption,
                "parse_mode": "HTML",
                "reply_markup": json.dumps(kb, ensure_ascii=False),
            },
            files={"photo": ("meme.jpg", io.BytesIO(dl.content), "image/jpeg")},
            timeout=120,
        )
        data = r.json()
        if data.get("ok"):
            print("عکس دانلود و با آپلود مستقیم ارسال شد.")
            return True
        print(f"آپلود مستقیم هم ناموفق بود: {data.get('description')}")
    except Exception as e:
        print(f"خطا در دانلود/آپلود عکس: {e}")

    return False


def send(links):
    video = get_pending_video()
    if video:
        cap = video.get("caption", "").strip()
        caption = f"{cap}\n\n\n\n{PROXY_BLOCK}" if cap else PROXY_BLOCK
        if send_video(caption, links, video["file_id"]):
            pop_video()
            return
        print("کلیپ ارسال نشد؛ ادامه با میم...")

    state = load_state()
    meme = pick_meme(state)

    if meme and meme.get("caption"):
        caption = f"{meme['caption']}\n\n\n\n{PROXY_BLOCK}"
    else:
        caption = PROXY_BLOCK

    if meme and meme.get("image"):
        if send_photo_with_retries(caption, links, meme["image"]):
            return

    data = post_json("sendMessage", {
        "chat_id": CHANNEL_ID,
        "text": caption,
        "parse_mode": "HTML",
        "disable_web_page_preview": True,
        "reply_markup": build_keyboard(links),
    })
    if not data.get("ok"):
        raise SystemExit(f"Telegram error: {data}")
    print("پست متنی ارسال شد.")


def main():
    posts = fetch_proxy_posts()
    with_links = [(mid, links) for mid, links in posts if links]
    print(f"پست‌های دارای پروکسی در منبع: {len(with_links)}")

    if not with_links:
        print("هیچ پستی پروکسی نداشت.")
        return

    latest_id = with_links[-1][0]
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

    picked = pick_links_from_posts(with_links)

    state = load_state()
    state["last_post"] = latest_id
    save_state(state)

    if not picked:
        print("هیچ لینک سالمی پیدا نشد؛ چیزی ارسال نشد.")
        return

    send(picked)

    state = load_state()
    state["last_time"] = now
    save_state(state)
    print(f"پست با {len(picked)} پروکسی سالم ارسال شد.")


if __name__ == "__main__":
    main()
