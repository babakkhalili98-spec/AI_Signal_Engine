"""Persian pre-release macro briefing for FX, crypto, indices, energy and metals."""
from zoneinfo import ZoneInfo
from config.settings import TIMEZONE
from core.future_markets import FOREX_PAIRS


def affected_markets(event):
    currency = str(event.get("currency") or "").upper()
    name = str(event.get("name") or "").lower()
    pairs = [pair for pair in FOREX_PAIRS if currency and currency in pair]
    if not pairs:
        pairs = ["ارتباط ارزی مستقیم در فهرست ۱۹ جفت‌ارز مشخص نشد"]
    energy = ["Brent", "WTI"] if any(
        term in name for term in ("crude", "oil", "opec", "petroleum", "inventories")
    ) else ["Brent", "WTI (اثر غیرمستقیم از دلار/تقاضای جهانی)"]
    return {
        "forex": pairs,
        "crypto": ["BTC/ETH (از کانال دلار، بازده اوراق و ریسک‌پذیری)"],
        "indices": ["S&P 500 / Nasdaq 100 / Dow"],
        "energy": energy,
        "metals": ["Gold / Silver"],
    }


def scenario_explanations(event):
    name = str(event.get("name") or "").lower()
    inflation = any(x in name for x in ("cpi", "pce", "inflation", "price index"))
    rates = any(x in name for x in ("interest rate", "rate decision", "fomc", "central bank", "monetary policy"))
    labor = any(x in name for x in ("payroll", "employment", "unemployment", "jobless", "claims", "wage"))
    growth = any(x in name for x in ("gdp", "pmi", "retail sales", "industrial production"))
    oil = any(x in name for x in ("crude", "oil", "opec", "petroleum", "inventories"))
    if oil:
        return {
            "بالاتر": "اگر خبر افزایش موجودی نفت خام باشد، معمولاً برای قیمت نفت منفی است؛ اگر خبر کاهش عرضه/OPEC باشد، اثر می‌تواند برعکس باشد.",
            "پایین‌تر": "کاهش بیش از انتظار موجودی یا محدودتر شدن عرضه معمولاً از Brent و WTI حمایت می‌کند؛ نوع شاخص تعیین‌کننده است.",
            "مطابق اجماع": "تمرکز بازار به جزئیات عرضه، فرآورده‌ها، تقاضا و بازنگری ارقام قبلی منتقل می‌شود.",
        }
    if rates:
        return {
            "بالاتر": "اگر نتیجه نسبت به انتظار بازار انقباضی‌تر/هاوکیش باشد، معمولاً ارز مربوط و بازده اوراق تقویت می‌شوند؛ طلا، نقره و شاخص‌ها ممکن است تحت فشار قرار گیرند.",
            "پایین‌تر": "اگر نتیجه داویش‌تر باشد، معمولاً ارز و بازده اوراق تضعیف و طلا و دارایی‌های ریسک‌پذیر حمایت می‌شوند.",
            "مطابق اجماع": "بیانیه، مسیر آتی نرخ بهره، رأی اعضا و لحن مقام پولی می‌تواند از خود عدد مهم‌تر باشد.",
        }
    if inflation:
        return {
            "بالاتر": "تورم بالاتر از اجماع، اگر انتظار سیاست انقباضی را تقویت کند، معمولاً بازده اوراق و ارز مربوط را تقویت و به طلا/نقره و شاخص‌ها فشار وارد می‌کند؛ BTC نیز ممکن است از کانال نقدینگی تضعیف شود.",
            "پایین‌تر": "تورم پایین‌تر از اجماع می‌تواند انتظار سیاست نرم‌تر را تقویت کند؛ معمولاً به ضرر ارز و بازده اوراق و به نفع طلا و دارایی‌های ریسک‌پذیر است.",
            "مطابق اجماع": "تورم هسته، خدمات، بازنگری ماه قبل و واکنش بازده اوراق تعیین‌کننده می‌شود.",
        }
    if labor:
        return {
            "بالاتر": "اشتغال قوی‌تر می‌تواند ارز و بازده اوراق را از مسیر نرخ بهره تقویت کند؛ اما هم‌زمان از رشد و تقاضا حمایت می‌کند. واکنش شاخص‌ها و نفت به این دو کانال بستگی دارد.",
            "پایین‌تر": "ضعف اشتغال ممکن است انتظار کاهش نرخ را بالا ببرد؛ اما اگر نگرانی رکود بسازد، شاخص‌ها، نفت و رمزارزها نیز ممکن است افت کنند.",
            "مطابق اجماع": "دستمزدها، نرخ مشارکت، ساعات کار و اصلاح ماه‌های قبل را بررسی می‌کنیم.",
        }
    if growth:
        return {
            "بالاتر": "رشد قوی‌تر معمولاً از تقاضا و دارایی‌های چرخه‌ای حمایت می‌کند، اما اگر بازده اوراق را بالا ببرد اثر آن بر شاخص‌ها و رمزارزها دوگانه می‌شود.",
            "پایین‌تر": "رشد ضعیف‌تر می‌تواند انتظار سیاست نرم‌تر را بالا ببرد، ولی نگرانی رکود برای شاخص‌ها، نفت و دارایی‌های پرریسک منفی است.",
            "مطابق اجماع": "ترکیب اجزای شاخص، تقاضا، تورم و اصلاح داده‌های قبلی اهمیت بیشتری پیدا می‌کند.",
        }
    return {
        "بالاتر": "عدد بالاتر از اجماع می‌تواند انتظارات رشد، تورم یا سیاست پولی را تغییر دهد؛ جهت هر دارایی به ماهیت شاخص و واکنش بازده اوراق بستگی دارد.",
        "پایین‌تر": "عدد پایین‌تر از اجماع می‌تواند انتظارات را در جهت مخالف جابه‌جا کند؛ اثر بر دارایی‌ها الزاماً یکسان نیست.",
        "مطابق اجماع": "جزئیات گزارش، بازنگری‌ها و موقعیت‌گیری قبلی بازار می‌توانند محرک اصلی باشند.",
    }


def format_pre_event(event, lead_minutes):
    forecast = "در منبع موجود نیست" if event.get("forecast") is None else str(event["forecast"])
    previous = "در منبع موجود نیست" if event.get("previous") is None else str(event["previous"])
    release = event["release_at"]
    try:
        from datetime import datetime
        dt = datetime.fromisoformat(release.replace("Z", "+00:00"))
        local_time = dt.astimezone(ZoneInfo(TIMEZONE)).strftime("%Y-%m-%d %H:%M %Z")
    except Exception:
        local_time = release + " (UTC)"
    markets = affected_markets(event)
    scenarios = scenario_explanations(event)
    lines = [
        f"📊 گزارش پیش از خبر اقتصادی | حدود {lead_minutes} دقیقه مانده",
        f"خبر: {event['name']} | ارز/کشور: {event.get('currency') or 'نامشخص'} | اهمیت: زیاد",
        f"زمان انتشار: {local_time}",
        f"اجماع تقویم: {forecast} | عدد قبلی: {previous}",
        "",
        "سناریوهای مشروط:",
        f"• بالاتر از اجماع: {scenarios['بالاتر']}",
        f"• پایین‌تر از اجماع: {scenarios['پایین‌تر']}",
        f"• مطابق اجماع: {scenarios['مطابق اجماع']}",
        "",
        "بازارهای در معرض اثر:",
        "• فارکس: " + ", ".join(markets["forex"]),
        "• رمزارز: " + ", ".join(markets["crypto"]),
        "• شاخص‌ها: " + ", ".join(markets["indices"]),
        "• انرژی: " + ", ".join(markets["energy"]),
        "• فلزات: " + ", ".join(markets["metals"]),
        "",
        "قیمت‌گذاری بازار: اجماع فقط معیار مقایسه است و به‌تنهایی نشان نمی‌دهد خبر چقدر پیش‌خور شده. بدون نرخ‌های آتی، بازده اوراق و اختیار معامله، میزان پیش‌خورشدن قابل تأیید نیست.",
        "سناریوها احتمالی‌اند؛ جزئیات گزارش و موقعیت‌گیری قبلی می‌توانند واکنش واقعی را تغییر دهند.",
        f"منبع تقویم: {event['source_url']} | زمان دریافت: {event['retrieved_at']}",
    ]
    return "\n".join(lines)
