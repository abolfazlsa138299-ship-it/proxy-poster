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
STATE_FILE = "config_sent.json"
SUB_FILE = "vip_sub.txt"
MAX_PER_POST = 3

FA_DIGITS = "۰۱۲۳۴۵۶۷۸۹"


def fa_num(n):
    return "".join(FA_DIGITS[int(d)] for d in str(n))


def load_sent():
    try:
        with open(STATE_FILE, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return []


def save_sent(sent):
    with open(STATE_FILE, "w", encoding="utf-8") as f:
        json.dump(sent[-2000:], f, ensure_ascii=False)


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


def fetch_configs():
    r = requests.get(
        f"https://t.me/s/{SOURCE}",
        timeout=30,
        headers={"User-Agent": "Mozilla/5.0"},
    )
    r.raise_for_status()
    text = html.unescape(r.text)
    raw = re.findall(r'(?:vless|vmess|trojan|ss)://[^\s"\'<>]+', text)
    out = []
    for c in raw:
        c = c.rstrip(".,")
        if c not in out:
            out.append(c)
    return out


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
    sent = load_sent()
    configs = fetch_configs()
    print(f"تعداد کل کانفیگ‌های منبع: {len(configs)}")

    new = [c for c in configs if c not in sent]
    print(f"کانفیگ جدید: {len(new)}")

    if not new:
        print("کانفیگ جدیدی نبود.")
        return

    try:
        with open(SUB_FILE, encoding="utf-8") as f:
            existing = [l for l in f.read().splitlines() if l.strip()]
        counter = len(existing) + 1
    except Exception:
        counter = 1

    renamed = []
    for c in new:
        renamed.append((counter, rename_config(c, counter)))
        counter += 1

    for i in range(0, len(renamed), MAX_PER_POST):
        chunk = renamed[i : i + MAX_PER_POST]
        send_post(build_text(chunk))
        print(f"پست با {len(chunk)} کانفیگ ارسال شد.")

    with open(SUB_FILE, "a", encoding="utf-8") as f:
        for _, cfg in renamed:
            f.write(cfg + "\n")

    sent.extend(new)
    save_sent(sent)
    print(f"مجموع {len(renamed)} کانفیگ اضافه شد.")


if __name__ == "__main__":
    main()
