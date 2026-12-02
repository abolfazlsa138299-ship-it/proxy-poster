import os
import re
import json
import html
import requests
from urllib.parse import urlparse, parse_qs

BOT_TOKEN = os.environ["BOT_TOKEN"]
CHANNEL_ID = os.environ["CHANNEL_ID"]

SOURCE = "iRoProxy"
JOIN_URL = "https://t.me/proxy_caspian"
STATE_FILE = "sent.json"
MAX_PER_POST = 17

TEXT = """<a href="https://t.me/proxy_caspian">⚡️ PROXY | پروکسی کاسپین</a>
⚡️ <b>پروکسی‌های پرسرعت و ضد فیلتر کاسپین</b>

◻️ پینگ پایین و اتصال فوری
◻️ مناسب همراه اول، ایرانسل، رایتل و وای فای
◻️ بدون افت سرعت در دانلود و تماشای ویدیو

💡 برای اتصال روی دکمه‌های زیر کلیک کنید:

🆔 @proxy_caspian"""

def load_sent():
    try:
        with open(STATE_FILE, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return []

def save_sent(sent):
    with open(STATE_FILE, "w", encoding="utf-8") as f:
        json.dump(sent[-1000:], f, ensure_ascii=False, indent=0)

def normalize(link):
    link = html.unescape(link.strip())
    q = parse_qs(urlparse(link).query)
    try:
        server = q["server"][0]
        port = q["port"][0]
        secret = q["secret"][0]
    except (KeyError, IndexError):
        return None
    return f"https://t.me/proxy?server={server}&port={port}&secret={secret}"

def fetch_links():
    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}
    urls = [f"https://t.me/s/{SOURCE}", f"https://telegram.me/s/{SOURCE}"]
    for url in urls:
        try:
            r = requests.get(url, headers=headers, timeout=30)
            print(f"Fetch {url} -> {r.status_code} len={len(r.text)}")
            if r.status_code != 200:
                continue
            text = html.unescape(r.text)
            raw = re.findall(r'(?:tg://proxy|https?://t\.me/proxy)\?[^\s"\'<>]+', text)
            print(f"raw matches in {url}: {len(raw)}")
            if raw:
                for s in raw[:3]:
                    print(f"sample: {s[:150]}")
                links = []
                for item in raw:
                    n = normalize(item)
                    if n and n not in links:
                        links.append(n)
                print(f"normalized: {len(links)}")
                if links:
                    return links
            else:
                # کمک برای دیباگ
                low = text.lower()
                if "proxy" in low:
                    idx = low.find("proxy")
                    print("snippet:", text[max(0, idx-200):idx+500][:800])
                else:
                    print("word 'proxy' not found in page")
        except Exception as e:
            print(f"Error {url}: {e}")
    return []

def build_keyboard(links):
    buttons = [{"text": f"Connect {i+1}", "url": u} for i, u in enumerate(links)]
    rows = [buttons[:2]] + [buttons[i:i+3] for i in range(2, len(buttons), 3)]
    rows = [r for r in rows if r]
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
        }, timeout=30)
    data = r.json()
    if not data.get("ok"):
        raise SystemExit(f"Telegram error: {data}")

def main():
    sent = load_sent()
    links = fetch_links()
    print(f"تعداد کل لینک‌های پیدا شده در کانال منبع: {len(links)}")
    print(f"تعداد لینک‌هایی که قبلا فرستادیم: {len(sent)}")
    new = [l for l in links if l not in sent]
    print(f"تعداد لینک‌های جدید برای ارسال: {len(new)}")
    if not new:
        print("پروکسی جدیدی نبود.")
        return
    to_post = new[-MAX_PER_POST:]
    send(to_post)
    print(f"{len(to_post)} پروکسی فرستاده شد.")
    sent.extend(new)
    save_sent(sent)

if __name__ == "__main__":
    main()
