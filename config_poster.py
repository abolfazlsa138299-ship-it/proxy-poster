import os
import re
import json
import html
import base64
import requests
from urllib.parse import quote

BOT_TOKEN = os.environ["BOT_TOKEN"]
VIP_CHANNEL_ID = "-1005629553208"

SOURCE = "FreakConfig"
STATE_FILE = "config_last_post.json"
SUB_FILE = "vip_sub.txt"
LAST4_FILE = "vip_last4.txt"

FA_DIGITS = "۰۱۲۳۴۵۶۷۸۹"


def fa_num(n):
    return "".join(FA_DIGITS[int(d)] for d in str(n))


def load_state():
    try:
        with open(STATE_FILE, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return None


def save_state(data):
    with open(STATE_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False)


def read_sub_lines():
    try:
        with open(SUB_FILE, encoding="utf-8") as f:
            return [l.strip() for l in f.read().splitlines() if l.strip()]
    except Exception:
        return []


def update_last4():
    lines = read_sub_lines()
    if lines:
        with open(LAST4_FILE, "w", encoding="utf-8") as f:
            f.write("\n".join(lines[-4:]))
        print(f"فایل ۴ کانفیگ برتر آماده شد ({min(len(lines), 4)} کانفیگ).")


def rename_config(link, n):
    name = f"Caspian-NPV-{fa_num(n)} ⚡️ @proxy_caspian"
    if link.startswith("vmess://"):
        try:
            b64 = link[8:]
            b64 += "=" * (-len(b64) % 4)
            data = json.loads(base64.b64decode(b64).decode())
            data["ps"] = name
            return "vmess://" + base64.b64encode(json.dumps(data).encode()).decode()
        except Exception:
            return link
    base = link.split("#")[0]
    return base + "#" + quote(name, safe="")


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
        raw = re.findall(r'(?:vless|vmess|trojan|ss)://[^\s"\'<>]+', chunk)
        links = []
        for c in raw:
            c = c.rstrip(".,")
            if c not in links:
                links.append(c)
        posts.append((mid, links))
    return posts


def build_text(items):
    lines = [
        "👑 <b>کانفیگ اختصاصی اعضای VIP کاسپین</b> 👑",
        "",
        "🔥 کانفیگ‌های پرسرعت و تست‌شده اختصاصی:",
        "💡 کافیست روی هر کادر ضربه بزنید تا کانفیگ فوراً کپی شود.",
        "",
        "🔹 کانفیگ‌های مخصوص V2BOX:",
    ]
    for num, cfg in items:
        lines.append("")
        lines.append(f"▫️ سرور {fa_num(num)}:")
        lines.append(f"<code>{html.escape(cfg)}</code>")
    lines.append("")
    lines.append("📶 مناسب برای: همراه اول، ایرانسل، رایتل و وای فای")
    lines.append("")
    lines.append("🆔 @proxy_caspian")
    return "\n".join(lines)


def send_post(text):
    r = requests.post(
        f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage",
        json={
            "chat_id": VIP_CHANNEL_ID,
            "text": text,
            "parse_mode": "HTML",
            "disable_web_page_preview": True,
        },
        timeout=30,
    )
    data = r.json()
    if not data.get("ok"):
        raise SystemExit(f"Telegram error: {data}")


def main():
    update_last4()

    posts = fetch_posts()
    with_links = [(mid, links) for mid, links in posts if links]
    print(f"پست‌های دارای کانفیگ در منبع: {len(with_links)}")

    if not with_links:
        print("هیچ پست کانفیگی پیدا نشد.")
        return

    latest_id, latest_links = with_links[-1]
    state = load_state()

    if state is None:
        counter = len(read_sub_lines()) + 1
        renamed = []
        for c in latest_links:
            renamed.append((counter, rename_config(c, counter)))
            counter += 1
        send_post(build_text(renamed))
        with open(SUB_FILE, "a", encoding="utf-8") as f:
            for _, cfg in renamed:
                f.write(cfg + "\n")
        update_last4()
        save_state({"last_post": latest_id})
        print(f"پست {latest_id} با {len(renamed)} کانفیگ ارسال شد.")
        return

    last = state.get("last_post", 0)
    if latest_id <= last:
        print("پست جدیدی در منبع نیست.")
        return

    counter = len(read_sub_lines()) + 1
    renamed = []
    for c in latest_links:
        renamed.append((counter, rename_config(c, counter)))
        counter += 1
    send_post(build_text(renamed))
    with open(SUB_FILE, "a", encoding="utf-8") as f:
        for _, cfg in renamed:
            f.write(cfg + "\n")
    update_last4()
    save_state({"last_post": latest_id})
    print(f"پست {latest_id} با {len(renamed)} کانفیگ ارسال شد.")


if __name__ == "__main__":
    main()
