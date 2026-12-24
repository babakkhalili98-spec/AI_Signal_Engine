# AI Signal Engine

پروژه در شاخهٔ `development` توسعه داده می‌شود؛ شاخهٔ `main` مرجع پایدار است و تغییر داده نمی‌شود.

## وضعیت عملیاتی

- **حالت فعلی: تحلیل بازار و تولید سیگنال؛ بدون اجرای معامله.**
- تولید سیگنال در صورت اجرای برنامه فعال است؛ ارسال سفارش واقعی و آزمایشی غیرفعال است.
- `SIGNAL_GENERATION_ENABLED = True`
- `TRADE_EXECUTION_ENABLED = False`
- `LIVE_TRADING_ENABLED = False`
- هیچ اتصال صرافی در مسیر اصلی برای ارسال سفارش استفاده نمی‌شود.
- جدول `trades` صرفاً برای توسعهٔ احتمالی آینده نگه داشته شده و ژورنال معاملات آینده نیز فعلاً غیرفعال است.

## منابع داده

1. **Tabdeal (تبدیل): منبع اصلی فعلی دریافت دادهٔ بازار.**
2. **Binance و Bybit: منابع عمومی فقط‌خواندنی و مسیرهای آمادهٔ جایگزین**؛ در صورت در دسترس نبودن داده از منبع اصلی، MarketData می‌تواند از آن‌ها استفاده کند.
4. رتبه‌بندی دارایی‌ها از دادهٔ ارزش بازار CoinGecko گرفته می‌شود؛ CoinGecko فقط منبع رتبه‌بندی/اطلاعات بازار است، نه منبع کندل یا اجرای سفارش.

فهرست هدف، حداکثر ۱۰۰ رمزارز برتر بر اساس **Market Capitalization** است که در حداقل یکی از بازارهای پشتیبانی‌شدهٔ USDT قابل دریافت باشند. استیبل‌کوین‌ها و توکن‌های اهرمی حذف می‌شوند. اگر منبع رتبه‌بندی ارزش بازار در دسترس نباشد، سیستم بی‌صدا رتبه‌بندی را با حجم معاملات جایگزین نمی‌کند و به فهرست پشتیبان تنظیمات برمی‌گردد.

## تایم‌فریم‌ها

تایم‌فریم‌های سیگنال: 30m، 1h، 2h، 4h، 6h، 8h، 12h و 1d. تایم‌فریم 15m در فهرست سیگنال نهایی نیست.

## موتور تحلیل و امتیازدهی

موتور اصلی در `signal_engine/signal_engine.py` قرار دارد. فایل قدیمی `core/signal_engine.py` فقط مسیر سازگاری برای واردکردن موتور اصلی است و دیگر منطق امتیازدهی جداگانه ندارد. مسیر فعال برنامه `main.py` → `core.scanner.Scanner` → `signal_engine.SignalEngine` → `score.ScoreEngine` → `risk.RiskManagementEngine` است. مسیرهای قدیمی اسکن، سیگنال، امتیازدهی و مدیریت ریسک نیز به همین موتورهای اصلی ارجاع داده شده‌اند و خط امتیازدهی مستقل ندارند.

امتیازدهی فعلی یک جدول موقت ۱۰۰ امتیازی با حداقل آستانهٔ ۷۰ است. پیش از تحلیل، حداقل ۱۵۰ کندل بسته‌شدهٔ OHLCV معتبر و بدون timestamp تکراری لازم است؛ کندل در حال تشکیل از محاسبه کنار گذاشته می‌شود؛ سپس دست‌کم دو تأیید هم‌جهت، حداقل یک تأیید از دسته‌های اصلی، همگرایی ۶۰٪ و نویز پایین/متوسط بررسی می‌شوند. وزن‌ها در `config/settings.py` متمرکز شده‌اند و جزئیات در `score_engine.txt` آمده است. RSI یک دستهٔ مستقل است و تمام زیرمجموعه‌های آن، از جمله واگرایی معمولی و مخفی، داخل همان RSI محاسبه می‌شوند.

**این وزن‌ها و آستانه هنوز اعتبار آماری ندارند.** تا انجام بک‌تست تاریخی، آزمون Walk-forward و ارزیابی Out-of-sample باید قابل تغییر بمانند. با این حال، نبود بک‌تست مانع اجرای موتور تحلیل و ثبت سیگنال پژوهشی نیست؛ فقط مانع ادعای اعتبار یا سودآوری آن است.

## ژورنال سیگنال

صدور سیگنال بدون گزارش تحلیلی کامل ممنوع است. ارسال به تلگرام و بله نیز بدون گزارش معتبر و سطوح ریسک رد می‌شود و متن تحلیل در کنار سیگنال نمایش داده می‌شود. گزارش باید شواهد موافق، شواهد مخالف، موارد بدون تأیید، سهم امتیاز هر دسته، مقدار RSI و واگرایی‌های معمولی/مخفی داخل همان RSI، وضعیت نویز و کنترل کیفیت داده را ثبت کند. هر سیگنال پذیرفته‌شده با شناسهٔ یکتا در جدول `signal_journal` و جدول اصلی `signals` ذخیره می‌شود. رکورد ژورنال شامل نماد، تایم‌فریم، جهت، امتیاز، زمان UTC، تاریخ و ساعت محلی، روز هفته، منبع داده، قیمت ورود تحلیلی، حدضرر، اهداف، نسبت ریسک به بازده و خروجی کامل موتورهای تحلیل به‌همراه متن فارسی تحلیل پیش از صدور است.

وضعیت نتیجه در ابتدا `PENDING` است. ابزار ثبت نتیجه برای ثبت برخورد به هدف، حدضرر، انقضا یا لغو آماده شده؛ این پیگیری صرفاً نتیجهٔ سیگنال را ثبت می‌کند و پوزیشن یا معاملهٔ واقعی ایجاد نمی‌کند.

گزارش‌های دوره‌ای ژورنال علاوه بر تعداد سیگنال‌ها، کیفیت و گزینش‌گری را بررسی می‌کنند: برد/باخت/سر‌به‌سر، سیگنال‌های دارای امتیاز کافی، سیگنال‌های امتیازبالای موفق، نقاط قوت و ضعف تکرارشونده و عملکرد بر اساس بازار، نماد، جهت و تایم‌فریم. برای سرمایهٔ مبنای ۱۰۰۰ دلار، سود ناخالص و سود مرکب ناخالص جداگانه گزارش می‌شوند. کمیسیون، اسپرد، لغزش، فاندینگ و تبدیل ارز در این دو خروجی کسر نمی‌شوند و گزارش صریحاً اعلام می‌کند که هزینه‌ها محاسبه نشده‌اند. سود مرکب یک سناریوی فرضی با مقیاس‌دادن متناسب ریسک ثبت‌شده با موجودی جاری است؛ این خروجی صورت‌حساب یا تضمین بازده نیست. اگر اندازه موقعیت و ریسک واقعی سیگنال ثبت نشده باشد، سود دلاری اعلام نمی‌شود.

ژورنال معاملات واقعی نیز به‌صورت جدول و توابع مستقل `trade_journal` آماده شده، اما `TRADE_JOURNAL_ENABLED = False` است. این بخش فقط ثبت معاملات دستی/خارجی را پس از فعال‌سازی ثبت می‌کند و خودش سفارش نمی‌فرستد. ژورنال سیگنال‌ها مستقل و فعال باقی می‌ماند.

## نقش موتور مدیریت ریسک

موتور مدیریت ریسک برای اجرای معامله نیست. وظیفهٔ فعلی آن:
- تعیین ورود تحلیلی و حدضرر بر اساس ساختار اخیر قیمت؛
- محاسبهٔ فاصلهٔ ورود تا حدضرر؛
- محاسبهٔ اهداف و نسبت Risk/Reward؛
- کنترل هندسهٔ درست حدضرر و اهداف نسبت به جهت سیگنال؛
- محاسبهٔ اندازهٔ نظری موقعیت فقط در صورت احراز شرایط اعتبارسنجی DNA.

هیچ بودجهٔ ریسک ثابت ۲٪ از کل سرمایه برای هر سیگنال اعمال نمی‌شود. زیان نظری از فاصلهٔ ورود تا حدضرر ساختاری واقعی و اندازهٔ موقعیت ثبت‌شده به دست می‌آید؛ سقف تخصیص مارجین نظری ۵٪ و سقف اهرم ۸ است. این محاسبات فقط پس از اعتبارسنجی DNA اجازهٔ محاسبهٔ حجم نظری می‌دهند. تا وقتی DNA اعتبارسنجی نشده باشد، درصد تخصیص و حجم نظری صفر می‌ماند و سیگنال در وضعیت پژوهشی ثبت می‌شود. حتی در صورت معتبرشدن DNA نیز اجرای سفارش در این نسخه مسدود است.

## نصب و بررسی

نیازمندی‌ها: Windows 10 یا جدیدتر، 64-bit، Python 3.11 و اتصال اینترنت.

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python -m pip install -r requirements-dev.txt
python -m pytest -q
```

ابزار تشخیصی ویندوز:

```powershell
.\tools\Run_Diagnostics.bat
```

## محدودیت اعتبار

موفقیت آزمون‌های کدنویسی یا دادهٔ ساختگی به معنی صحت سیگنال یا سودآوری نیست. قبل از هر تصمیم عملی باید بک‌تست با کارمزد، اسپرد و لغزش قیمت، آزمون Walk-forward، ارزیابی خارج از نمونه و ثبت نتایج زندهٔ بدون معامله انجام شود.

## آمادگی اجرای چندسکویی

هستهٔ تحلیل از رابط کاربری جدا نگه داشته می‌شود. تنظیم مسیر داده، پایگاه‌داده، کش و گزارش‌ها در `core/platform_config.py` انجام می‌شود و با متغیرهای محیطی برای اجرای محلی، ویندوز یا فضای ابری قابل تنظیم است. برنامهٔ دسکتاپ، وب یا موبایل آینده باید همین سرویس‌های هسته را مصرف کند و منطق تحلیل را کپی نکند. اجرای ابری به فضای ذخیره‌سازی پایدار نیاز دارد؛ GitHub Actions جایگزین پردازشگر دائمی بازار نیست.

## الگوهای نموداری و الیوت

ماژول `core/chart_patterns.py` الگوهای پایه را از کندل‌های OHLC و پیوت‌های تأییدشده استخراج می‌کند و مختصات لازم برای ترسیم روی چارت را می‌دهد. شمارش‌های الیوت صرفاً سناریوهای مقدماتی‌اند؛ شمارش یکتا یا قطعیت پیش‌بینی ادعا نمی‌شود. خروجی این ماژول به‌تنهایی سیگنال معاملاتی نیست.

## تخصیص حجم بین اهداف

TP1 تا TP3 حداکثر اهداف مجازند. سهم اهداف بر اساس اولویت نسبی TP1 > TP2 > TP3 تعیین می‌شود و وزن‌های آن قابل تنظیم‌اند؛ درصدهای نهایی فقط هنگام محاسبه و ثبت ژورنال نرمال می‌شوند. تخصیص صریح باید کامل، نزولی و در مجموع برابر ۱۰۰٪ باشد.

## AI assistance roadmap (provider-independent)

AI is an optional analyst assistant, not the authority of the signal engine. Deterministic market-data validation, indicators, structure, score, risk geometry and lifecycle journal must work without a model API key. `core/ai_assistance.py` defines a provider-neutral request/result contract. A provider adapter may later be local or hosted, but must be read-only and return evidence, source references, uncertainty and confidence. The service forces human review and marks publication authorization and execution as false.

Planned AI tasks:
1. Explain each signal in Persian from the exact frozen analysis snapshot; separate measured facts, calculated indicators and interpretation.
2. Challenge a candidate by finding contradictory timeframes, nearby invalidation levels, weak liquidity, stale inputs, missing confirmations and counter-scenarios.
3. Explain chart-pattern and Elliott candidates, compare alternative counts and list invalidation levels; never assert a unique Elliott count.
4. Summarize public news and macro events with source/time, affected asset classes and above/below/inline scenarios; never invent consensus or claim market pricing without evidence.
5. Summarize journal performance by asset, direction, timeframe, source, score band, indicator and parameter cohort; identify recurring failure modes.
6. Flag suspicious data (gaps, duplicates, outliers, stale candles and inconsistent providers) before any AI narrative is trusted.
7. Assist parameter research only after reproducible historical tests exist; it must not tune on the final holdout set or silently change live weights.

No AI result can independently create a signal, change SL/TP, publish to Telegram/Bale, close a position or place an order. AI commentary is stored beside the immutable original signal snapshot, not over it. Every generated claim must link to source data or be labelled as interpretation. Without a configured provider, deterministic analysis continues and AI is reported unavailable.

## Product architecture: one engine, multiple clients

The Python analysis engine is the single source of truth. A versioned backend API will expose authentication, read-only market snapshots, signal lists/details, journal events, preferences, reports and health status. Client applications must not duplicate scoring or risk rules:
- Web client: responsive dashboard, charts, filters, signal details and journal.
- Windows client: desktop shell around the same API contracts; local mode can use the same Python core and local database.
- Android and iOS: mobile clients consuming the same authenticated backend API; push notifications are delivery only, not a second analysis engine.
- Cloud: containerized worker/API, persistent database, cache, scheduler, encrypted secrets, backups, monitoring and restart policy. GitHub Actions is CI, not a permanent market-data worker.

Recommended order: stable data contracts and journal migrations; service/API boundary and authentication; web dashboard; cloud deployment and persistent storage; Windows packaging; Android/iOS clients; notification adapters. Keep provider adapters, bot applications and client UIs separate from the analysis core. Select a cloud vendor and mobile framework only after resource, cost and deployment constraints are assessed.

## گزارش‌های دوره‌ای پروژه و داده‌های ریزساختار بازار

شش خروجی مستقل تعریف شده‌اند: گزارش هفتگی برآیند کار، گزارش دوهفته‌ای،
ماهانه، سه‌ماهه، شش‌ماهه و سالانه. گزارش کوتاه‌تر جایگزین گزارش بلندتر
نمی‌شود و هرکدام دامنه و شناسهٔ دورهٔ مستقل دارند. تعریف دوره‌ها در
`core/reporting_plan.py` است. این مرحله زمان‌بندی و قالب را مشخص می‌کند؛
ارسال خودکار هنوز به Scheduler پایدار و اتصال کانال انتشار نیاز دارد.

چک‌لیست داده‌های بازار شامل Order Book، Open Interest، Funding Rate،
Volume Profile، On-chain Data، Market Activity و نیز Scan Timestamp /
Scan Frequency است. پوشش هر شاخص به نوع بازار و منبع داده وابسته است؛
مقدار ناموجود یا قدیمی باید صریحاً unavailable/stale گزارش شود و نباید
به‌صورت صفر یا دادهٔ تخمینی نمایش داده شود.


### پیگیری واقعی سیگنال‌ها در چهار افق

هر سیگنالِ تأییدشده پس از انتشار، مستقل از گزارش‌های تقویمی پروژه، در چهار موعد
از زمان انتشار خودش بررسی می‌شود: ۷، ۳۰، ۹۰ و ۳۶۵ روز. در هر موعد فقط برخوردهای
TP/SL ثبت‌شده تا همان زمان محاسبه می‌شوند؛ سیگنال باز با آخرین قیمت مشاهده‌شده
پیش از موعد ارزش‌گذاری می‌شود و قیمت‌های بعدی به گذشته نسبت داده نمی‌شوند.
گزارش، اهداف لمس‌شده، حدضرر، R تحقق‌یافته و R شناور را جدا می‌کند.

سرمایهٔ مبنای ۱۰۰۰ دلار برای بازسازی فرضی نتیجهٔ همین سیگنال‌های واقعیِ منتشرشده
به‌کار می‌رود؛ نه برای تولید سیگنال یا معاملهٔ فرضی مستقل. گزارش سرمایه دو خروجی
سود ناخالص و سود مرکب ناخالص دارد؛ کمیسیون و سایر هزینه‌ها محاسبه یا کسر نمی‌شوند
و این موضوع زیر گزارش صریحاً درج می‌شود. سود مرکب یک سناریوی متناسب‌سازی فرضی است،
نه بازده واقعی حساب.

منابع عمومی بدون کلید/ورود برای داده‌های ریزساختار بازار در
`core/reporting_plan.py` فهرست شده‌اند؛ پوشش هر منبع محدود به بازار و محل
معاملهٔ خودش است.
