"""Konfiguratsiya - .env fayldan sozlamalarni o'qiydi."""
import os
from dotenv import load_dotenv

load_dotenv()

BOT_TOKEN = os.getenv("BOT_TOKEN", "").strip()

_admins_raw = os.getenv("SUPER_ADMINS", "").strip()
SUPER_ADMINS = [
    int(x) for x in _admins_raw.replace(" ", "").split(",") if x.strip().isdigit()
]

DB_PATH = os.getenv("DB_PATH", "hrbot.db").strip()


def _miniapp_url():
    """Telegram Mini App manzili (HTTPS).

    MINIAPP_URL berilmasa — Railway domeni (Settings → Networking → Generate
    Domain) avtomatik olinadi. Ikkalasi ham bo'lmasa Mini App tugmalari
    ko'rsatilmaydi, bot avvalgidek ishlayveradi."""
    url = os.getenv("MINIAPP_URL", "").strip()
    if not url:
        domain = os.getenv("RAILWAY_PUBLIC_DOMAIN", "").strip()
        url = f"https://{domain}/app/" if domain else ""
    if url and not url.endswith("/"):
        url += "/"
    return url if url.startswith("https://") else ""


MINIAPP_URL = _miniapp_url()

if not BOT_TOKEN:
    raise RuntimeError(
        "BOT_TOKEN topilmadi! .env faylni yarating (.env.example dan nusxa oling) "
        "va BOT_TOKEN qiymatini kiriting."
    )
