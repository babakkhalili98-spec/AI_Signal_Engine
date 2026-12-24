"""Run all analysis engines and calculate the provisional 100-point score."""
from dataclasses import asdict, is_dataclass
from datetime import datetime, timezone
import math

import config.settings as Settings

from config.settings import (
    MIN_SIGNAL_SCORE as CONFIG_MIN_SIGNAL_SCORE,
    MIN_DIRECTIONAL_CONFIRMATIONS as CONFIG_MIN_DIRECTIONAL_CONFIRMATIONS,
    MIN_CORE_CONFIRMATIONS as CONFIG_MIN_CORE_CONFIRMATIONS,
    MIN_SIGNAL_CONFLUENCE as CONFIG_MIN_SIGNAL_CONFLUENCE,
    PROVISIONAL_SCORING_WEIGHTS,
    MIN_REQUIRED_CANDLES,
)

from signal_engine.pivot_engine import PivotEngine
from signal_engine.rsi_engine import RSIEngine
from signal_engine.ichimoku_engine import IchimokuEngine
from signal_engine.candlestick_engine import CandlestickEngine
from signal_engine.fibonacci_engine import FibonacciEngine
from signal_engine.harmonic_engine import HarmonicEngine
from signal_engine.classic_pattern_engine import ClassicPatternEngine
from signal_engine.pullback_engine import PullbackEngine
from signal_engine.ao_engine import AOEngine
from signal_engine.smart_money_engine import SmartMoneyEngine
from signal_engine.noise_engine import NoiseEngine
from signal_engine.market_structure_engine import MarketStructureEngine
from signal_engine.macd_engine import MACDEngine
from signal_engine.adx_engine import ADXEngine
from signal_engine.elliott_wave_engine import ElliottWaveEngine
from signal_engine.volume_liquidity_engine import VolumeLiquidityEngine


class SignalEngine:
    """Analysis only. Scores are provisional until historical/out-of-sample tests."""

    MIN_SIGNAL_SCORE = float(CONFIG_MIN_SIGNAL_SCORE)
    MIN_DIRECTIONAL_CONFIRMATIONS = int(CONFIG_MIN_DIRECTIONAL_CONFIRMATIONS)
    MIN_CORE_CONFIRMATIONS = int(CONFIG_MIN_CORE_CONFIRMATIONS)
    MIN_CONFLUENCE = float(CONFIG_MIN_SIGNAL_CONFLUENCE)

    # Loaded from config/settings.py; weights must remain a 100-point allocation.
    COMPONENT_WEIGHTS = dict(PROVISIONAL_SCORING_WEIGHTS)

    def __init__(self):
        weights = list(self.COMPONENT_WEIGHTS.values())
        if any(not math.isfinite(float(value)) or float(value) < 0 for value in weights):
            raise ValueError("Scoring weights must be finite and non-negative")
        if not math.isclose(sum(float(value) for value in weights), 100.0, abs_tol=1e-9):
            raise ValueError("Provisional scoring weights must sum to 100")
        self.market_structure = MarketStructureEngine()
        self.pivot = PivotEngine()
        self.ichimoku = IchimokuEngine()
        self.rsi = RSIEngine()
        self.harmonic = HarmonicEngine()
        self.classic_pattern = ClassicPatternEngine()
        self.fibonacci = FibonacciEngine()
        self.elliott_wave = ElliottWaveEngine()
        self.ao = AOEngine()
        self.macd = MACDEngine()
        self.volume_liquidity = VolumeLiquidityEngine()
        self.smart_money = SmartMoneyEngine()
        self.adx = ADXEngine()
        self.pullback = PullbackEngine()
        self.candlestick = CandlestickEngine()
        self.noise = NoiseEngine()

    @staticmethod
    def _normalize_candles(data):
        if isinstance(data, dict):
            candles = data.get("candles")
            if candles is not None:
                rows = candles
            else:
                keys = ("open", "high", "low", "close", "volume")
                arrays = {key: data.get(key) for key in keys}
                if not all(isinstance(v, (list, tuple)) for v in arrays.values()):
                    return []
                length = min(len(v) for v in arrays.values())
                times = data.get("time") or data.get("timestamp") or [None] * length
                rows = [
                    {"time": times[i] if i < len(times) else None,
                     "timestamp": times[i] if i < len(times) else None,
                     **{key: arrays[key][i] for key in keys}}
                    for i in range(length)
                ]
        else:
            rows = data
        if rows is None:
            return []
        normalized = []
        for row in rows:
            if not isinstance(row, dict):
                continue
            candle = dict(row)
            candle.setdefault("time", candle.get("timestamp"))
            candle.setdefault("timestamp", candle.get("time"))
            normalized.append(candle)
        return normalized

    @staticmethod
    def _timeframe_seconds(timeframe):
        value = str(timeframe or "").strip().lower()
        if len(value) < 2 or not value[:-1].isdigit():
            return None
        unit = value[-1]
        multipliers = {"m": 60, "h": 3600, "d": 86400, "w": 604800}
        multiplier = multipliers.get(unit)
        return int(value[:-1]) * multiplier if multiplier else None

    @staticmethod
    def _parse_candle_timestamp(value):
        if value is None:
            return None
        try:
            numeric = float(value)
        except (TypeError, ValueError, OverflowError):
            numeric = None
        if numeric is not None:
            if not math.isfinite(numeric):
                return None
            if abs(numeric) >= 1e12:
                numeric /= 1000.0
            try:
                return datetime.fromtimestamp(numeric, tz=timezone.utc)
            except (OverflowError, OSError, ValueError):
                return None
        try:
            text = str(value).strip()
            if text.endswith("Z"):
                text = text[:-1] + "+00:00"
            parsed = datetime.fromisoformat(text)
            return parsed.replace(tzinfo=timezone.utc) if parsed.tzinfo is None else parsed.astimezone(timezone.utc)
        except (TypeError, ValueError):
            return None

    @classmethod
    def _exclude_forming_candle(cls, candles, timeframe):
        """Do not use the still-forming latest candle in indicator calculations."""
        if not candles:
            return [], False, "No candles supplied"
        latest = candles[-1]
        timestamp = latest.get("timestamp") or latest.get("time")
        opened_at = cls._parse_candle_timestamp(timestamp)
        interval = cls._timeframe_seconds(timeframe)
        if opened_at is None or interval is None:
            return [], False, "Missing/invalid candle timestamp or unsupported timeframe"
        now = datetime.now(timezone.utc)
        if opened_at > now.replace(microsecond=0):
            return [], False, "Latest candle timestamp is in the future"
        if (opened_at.timestamp() + interval) > now.timestamp():
            return candles[:-1], True, "Latest in-progress candle excluded from analysis"
        return candles, False, "Latest candle is closed"

    @staticmethod
    def _validate_candles(candles):
        minimum = max(150, int(MIN_REQUIRED_CANDLES))
        if len(candles) < minimum:
            return False, f"Insufficient history: {len(candles)}/{minimum} candles"

        seen_timestamps = set()
        previous_timestamp = None
        for index, candle in enumerate(candles):
            values = {}
            for key in ("open", "high", "low", "close", "volume"):
                try:
                    values[key] = float(candle[key])
                except (KeyError, TypeError, ValueError, OverflowError):
                    return False, f"Candle {index} has missing or non-numeric {key}"
                if not math.isfinite(values[key]):
                    return False, f"Candle {index} has non-finite {key}"

            if min(values[key] for key in ("open", "high", "low", "close")) <= 0:
                return False, f"Candle {index} has a non-positive price"
            if values["volume"] < 0:
                return False, f"Candle {index} has negative volume"
            if values["high"] < max(values["open"], values["close"], values["low"]):
                return False, f"Candle {index} has inconsistent high"
            if values["low"] > min(values["open"], values["close"], values["high"]):
                return False, f"Candle {index} has inconsistent low"

            timestamp = candle.get("timestamp") or candle.get("time")
            parsed_timestamp = SignalEngine._parse_candle_timestamp(timestamp)
            if parsed_timestamp is None:
                return False, f"Candle {index} has a missing or invalid timestamp"
            if parsed_timestamp in seen_timestamps:
                return False, f"Duplicate candle timestamp: {timestamp}"
            if previous_timestamp is not None and parsed_timestamp <= previous_timestamp:
                return False, f"Candle timestamps are not strictly increasing at index {index}"
            seen_timestamps.add(parsed_timestamp)
            previous_timestamp = parsed_timestamp

        return True, "OHLCV history validated"

    CATEGORY_LABELS_FA = {
        "MARKET_STRUCTURE": "ساختار بازار",
        "PIVOT": "پیوت، حمایت و مقاومت",
        "ICHIMOKU": "ایچیموکو",
        "RSI": "RSI (روند، مومنتوم و واگرایی معمولی/مخفی)",
        "HARMONIC": "الگوهای هارمونیک",
        "CLASSIC_PATTERN": "الگوهای کلاسیک",
        "FIBONACCI": "فیبوناچی",
        "ELLIOTT_WAVE": "امواج الیوت",
        "AO": "Awesome Oscillator",
        "MACD": "MACD",
        "VOLUME_LIQUIDITY": "حجم، نقدینگی و اسمارت‌مانی",
        "ADX": "قدرت روند (ADX)",
        "PULLBACK": "پولبک",
        "CANDLESTICK": "کندل‌شناسی",
    }

    @classmethod
    def render_analysis_text(cls, report):
        direction_fa = {"BUY": "خرید", "SELL": "فروش"}.get(
            str(report.get("direction", "")).upper(), "بدون جهت"
        )
        lines = [
            f"تحلیل پیش از صدور سیگنال: {direction_fa}",
            f"امتیاز فنی: {report.get('score', 0)}/100؛ حد موقت: {report.get('threshold', 70)}",
            f"همگرایی جهت‌دار: {report.get('confluence', 0)}٪؛ تأییدهای مستقل: {report.get('confirmations', 0)}",
            f"وضعیت نویز بازار: {report.get('noise_level', 'نامشخص')}",
            "",
            "دلایل موافق:",
        ]
        for item in report.get("supporting_evidence", []):
            lines.append(
                f"- {item.get('label')}: امتیاز {item.get('evidence_score')}/100، "
                f"سهم {item.get('points')}/{item.get('maximum_points')}؛ {item.get('reason')}"
            )
        if not report.get("supporting_evidence"):
            lines.append("- شواهد همسو برای صدور سیگنال وجود ندارد.")

        lines.extend(["", "شواهد مخالف:"])
        for item in report.get("opposing_evidence", []):
            lines.append(f"- {item.get('label')}: {item.get('reason')}")
        if not report.get("opposing_evidence"):
            lines.append("- مخالفت جهت‌دار مؤثری ثبت نشد.")

        lines.extend(["", "موارد بدون تأیید یا داده ناکافی:"])
        for item in report.get("unconfirmed_evidence", []):
            lines.append(f"- {item.get('label')}: {item.get('reason')}")
        if not report.get("unconfirmed_evidence"):
            lines.append("- همه دسته‌های بررسی‌شده دست‌کم یک خروجی معتبر داشتند.")

        evidence_items = (
            report.get("supporting_evidence", [])
            + report.get("opposing_evidence", [])
            + report.get("unconfirmed_evidence", [])
        )
        rsi_item = next((item for item in evidence_items if item.get("category") == "RSI"), None)
        if rsi_item:
            details = rsi_item.get("details") or {}
            trend = details.get("trend") or {}
            momentum = details.get("momentum") or {}
            divergence = details.get("divergence") or {}
            lines.extend(["", "تحلیل RSI (همه زیرمجموعه‌ها در همین دسته):"])
            if details.get("current_rsi") is not None:
                lines.append(f"- مقدار RSI(14): {details.get('current_rsi')}")
            if trend.get("direction"):
                lines.append(f"- جهت روند RSI: {trend.get('direction')}")
            if trend.get("trend_strength") is not None:
                lines.append(f"- قدرت روند RSI: {trend.get('trend_strength')}")
            if momentum.get("direction"):
                lines.append(f"- مومنتوم RSI: {momentum.get('direction')}")
            divergence_labels = {
                "regular_bullish": "مثبت معمولی",
                "regular_bearish": "منفی معمولی",
                "hidden_bullish": "مثبت مخفی",
                "hidden_bearish": "منفی مخفی",
            }
            active_divergences = [
                divergence_labels[name]
                for name in divergence_labels
                if divergence.get(name) is True
            ]
            lines.append(
                "- واگرایی RSI: " + ("، ".join(active_divergences) if active_divergences else "مورد تأییدشده‌ای ثبت نشد")
            )
            lines.append(f"- نتیجه دسته RSI: {rsi_item.get('direction', 'NONE')}؛ {rsi_item.get('reason', '')}")

        context = report.get("research_context") or {}
        for item in context.get("economic_events", []):
            event = item.get("event") or {}
            if event.get("alert_due"):
                minutes = int((event.get("seconds_to_release", 0) + 59) // 60)
                lines.append(f"هشدار اقتصادی: {event.get('name', '')}؛ حدود {minutes} دقیقه تا انتشار؛ منبع: {event.get('source')}")
                lines.append("سناریوها: بالاتر، پایین‌تر یا مطابق انتظار؛ واکنش بازار قطعی نیست.")
        for flow in context.get("whale_flows", []):
            lines.append(f"انتقال بزرگ: {flow.get('asset')}، مقدار {flow.get('amount')}، نوع {flow.get('kind')}؛ منبع: {flow.get('source')}؛ جهت معامله نامشخص.")
        flow_summary = context.get("smart_money_flow") or {}
        for asset, totals in (flow_summary.get("by_asset") or {}).items():
            lines.append(
                f"جریان ثبت‌شده {asset}: ورودی صرافی {totals.get('exchange_inflow', 0)}؛ "
                f"خروجی صرافی {totals.get('exchange_outflow', 0)}؛ این داده به‌تنهایی خرید/فروش را ثابت نمی‌کند."
            )
        for item in flow_summary.get("suspicious_observations", []):
            lines.append(
                f"مشاهده مشکوکِ برچسب‌خورده توسط منبع: {item.get('asset')}؛ "
                f"پرچم‌ها: {', '.join(item.get('flags', []))}؛ نیازمند راستی‌آزمایی."
            )
        quality = report.get("data_quality") or {}
        if quality:
            lines.append(
                f"کیفیت داده: {quality.get('candle_count', 'نامشخص')} کندل بسته از "
                f"{quality.get('source_candle_count', quality.get('candle_count', 'نامشخص'))} کندل ورودی."
            )
            if quality.get("forming_candle_excluded"):
                lines.append("کندل در حال تشکیل از تحلیل کنار گذاشته شد.")
        market_data = report.get("market_data") or {}
        if market_data.get("source"):
            lines.append(f"منبع داده بازار: {market_data.get('source')}")

        risk = report.get("risk") or {}
        if risk:
            lines.extend([
                "",
                "سطوح تحلیلی و مدیریت ریسک (بدون اجرای معامله):",
                f"- ورود مرجع: {risk.get('entry', 'نامشخص')}",
                f"- حدضرر: {risk.get('stop_loss', 'نامشخص')}",
                f"- اهداف: {risk.get('targets', 'نامشخص')}",
                f"- نسبت ریسک به بازده: {risk.get('rr', 'نامشخص')}",
            ])
            if risk.get("risk_per_trade") is not None:
                lines.append(f"- بودجه ریسک تنظیم‌شده برای هر موقعیت: {float(risk.get('risk_per_trade')) * 100:.2f}٪ سرمایه")
            if risk.get("position_eligible") is True:
                lines.append(
                    f"- تخصیص مارجین نظری: {risk.get('capital_percent', 0)}٪؛ اهرم نظری: {risk.get('leverage', 1)}x"
                )
            else:
                lines.append("- حجم نظری غیرفعال است؛ DNA هنوز برای تخصیص سرمایه اعتبارسنجی نشده.")
            lines.append("- اجرای سفارش: غیرفعال")
        lines.extend(["", "این خروجی پژوهشی است؛ هیچ سفارشی ارسال نمی‌شود و وزن‌ها هنوز بک‌تست نشده‌اند."])
        return "\n".join(lines)

    @staticmethod
    def _normalize_result(name, result):
        if result is None:
            raw = {}
        elif is_dataclass(result):
            raw = asdict(result)
        elif isinstance(result, dict):
            raw = dict(result)
        elif hasattr(result, "__dict__"):
            raw = vars(result).copy()
        else:
            raw = {}
        direction = str(raw.get("direction") or raw.get("trend") or raw.get("signal") or "NONE").strip().upper()
        if direction in {"BULLISH", "LONG"}:
            direction = "BUY"
        elif direction in {"BEARISH", "SHORT"}:
            direction = "SELL"
        elif direction not in {"BUY", "SELL"}:
            direction = "NONE"
        try:
            score = float(raw.get("score", raw.get("final_score", 0)) or 0)
            if not math.isfinite(score):
                score = 0.0
        except (TypeError, ValueError, OverflowError):
            score = 0.0
        reason = raw.get("reason") or raw.get("reasons") or raw.get("status") or "No confirmed direction"
        if isinstance(reason, (list, tuple)):
            reason = "; ".join(str(item) for item in reason)
        raw.update({"engine": name, "direction": direction,
                    "score": max(0.0, min(100.0, score)), "reason": str(reason)})
        return raw

    def analyze(self, symbol, timeframe, data):
        candles = self._normalize_candles(data)
        if not candles:
            return {"symbol": symbol, "timeframe": timeframe, "signal": "NO TRADE",
                    "direction": "NONE", "score": 0.0, "confluence": 0.0,
                    "score_breakdown": {}, "engines": [], "valid": False,
                    "reasons": ["No valid candle data supplied"],
                    "noise": {"level": "UNKNOWN", "reason": "No candle data"}}

        source_candle_count = len(candles)
        candles, forming_candle_excluded, candle_state = self._exclude_forming_candle(candles, timeframe)
        candles_valid, candle_quality_reason = self._validate_candles(candles)
        if not candles_valid:
            return {
                "symbol": symbol, "timeframe": timeframe, "signal": "NO TRADE",
                "direction": "NONE", "score": 0.0, "final_score": 0.0,
                "confluence": 0.0, "score_breakdown": {}, "engines": [],
                "valid": False, "reasons": [candle_quality_reason],
                "data_quality": {"valid": False, "reason": candle_quality_reason, "source_candle_count": source_candle_count, "candle_count": len(candles), "forming_candle_excluded": forming_candle_excluded},
                "noise": {"level": "UNKNOWN", "reason": "Rejected before indicator analysis"},
            }

        calls = (
            ("MARKET_STRUCTURE", self.market_structure, candles, "USE_MARKET_STRUCTURE"),
            ("PIVOT", self.pivot, {"candles": candles}, "USE_PIVOT"),
            ("ICHIMOKU", self.ichimoku, candles, "USE_ICHIMOKU"),
            ("RSI", self.rsi, candles, "USE_RSI"),
            ("HARMONIC", self.harmonic, candles, "USE_HARMONIC"),
            ("CLASSIC_PATTERN", self.classic_pattern, candles, "USE_CLASSIC_PATTERN"),
            ("FIBONACCI", self.fibonacci, candles, "USE_FIBONACCI"),
            ("ELLIOTT_WAVE", self.elliott_wave, candles, "USE_ELLIOTT_WAVE"),
            ("AO", self.ao, candles, "USE_AO"),
            ("MACD", self.macd, candles, "USE_MACD"),
            ("VOLUME_LIQUIDITY", self.volume_liquidity, candles, "USE_VOLUME"),
            ("SMART_MONEY", self.smart_money, candles, "USE_SMART_MONEY"),
            ("ADX", self.adx, candles, "USE_ADX"),
            ("PULLBACK", self.pullback, candles, "USE_PULLBACK"),
            ("CANDLESTICK", self.candlestick, candles, "USE_CANDLE_PATTERN"),
        )
        results = []
        for name, engine, engine_data, setting_name in calls:
            if not getattr(Settings, setting_name, True):
                results.append(self._normalize_result(name, {
                    "direction": "NONE", "score": 0, "valid": False,
                    "reason": f"Disabled by {setting_name}"}))
                continue
            try:
                raw = engine.analyze(symbol, timeframe, engine_data)
                results.append(self._normalize_result(name, raw))
            except Exception as exc:
                results.append(self._normalize_result(name, {
                    "direction": "NONE", "score": 0, "valid": False,
                    "reason": f"Engine error: {exc}"}))

        try:
            noise = self.noise.analyze(symbol, timeframe, candles)
        except Exception as exc:
            noise = {"level": "UNKNOWN", "reason": f"Noise analysis error: {exc}"}
        noise_level = str(noise.get("level", "UNKNOWN")).upper() if isinstance(noise, dict) else "UNKNOWN"

        # Merge smart-money and relative-volume into one capped category.
        by_name = {item["engine"]: item for item in results}
        volume_options = [by_name.get("VOLUME_LIQUIDITY", {}), by_name.get("SMART_MONEY", {})]
        volume_options = [x for x in volume_options if x.get("direction") in {"BUY", "SELL"} and x.get("valid", True) is not False]
        if volume_options:
            volume_pick = max(volume_options, key=lambda x: x["score"])
            by_name["VOLUME_LIQUIDITY"] = dict(volume_pick, engine="VOLUME_LIQUIDITY")
        else:
            by_name["VOLUME_LIQUIDITY"] = {"engine":"VOLUME_LIQUIDITY","direction":"NONE","score":0.0,"valid":False,"reason":"No volume/liquidity confirmation"}

        active = []
        for name, weight in self.COMPONENT_WEIGHTS.items():
            item = by_name.get(name, {})
            if item.get("direction") in {"BUY", "SELL"} and item.get("valid", True) is not False and item.get("score", 0) > 0:
                active.append((name, item, weight))

        buy_weight = sum(weight * item["score"] / 100.0 for _, item, weight in active if item["direction"] == "BUY")
        sell_weight = sum(weight * item["score"] / 100.0 for _, item, weight in active if item["direction"] == "SELL")
        if buy_weight > sell_weight:
            direction = "BUY"
            agreeing = [(n, x, w) for n, x, w in active if x["direction"] == "BUY"]
        elif sell_weight > buy_weight:
            direction = "SELL"
            agreeing = [(n, x, w) for n, x, w in active if x["direction"] == "SELL"]
        else:
            direction, agreeing = "NONE", []

        total_directional = buy_weight + sell_weight
        winning_weight = buy_weight if direction == "BUY" else sell_weight if direction == "SELL" else 0.0
        confluence = round(winning_weight / total_directional * 100.0, 2) if total_directional else 0.0

        breakdown = {name: 0.0 for name in self.COMPONENT_WEIGHTS}
        for name, item, weight in agreeing:
            breakdown[name] = round(weight * item["score"] / 100.0, 2)
        # One shared cap: do not double count smart money plus volume.
        score = round(min(100.0, sum(breakdown.values())), 2)
        enough_confirmation = len(agreeing) >= self.MIN_DIRECTIONAL_CONFIRMATIONS
        core_categories = {"MARKET_STRUCTURE", "PIVOT", "ICHIMOKU", "RSI", "AO", "MACD"}
        core_confirmations = sum(1 for name, _, _ in agreeing if name in core_categories)
        enough_core_confirmation = core_confirmations >= self.MIN_CORE_CONFIRMATIONS
        valid = (direction in {"BUY", "SELL"} and enough_confirmation
                 and enough_core_confirmation
                 and score >= self.MIN_SIGNAL_SCORE and confluence >= self.MIN_CONFLUENCE
                 and noise_level in {"LOW", "MEDIUM"})
        reasons = [f"{name}: {item['reason']}" for name, item, _ in agreeing]
        for name, item, _ in active:
            if item["direction"] != direction:
                reasons.append(f"{name} opposes: {item['reason']}")
        if not enough_confirmation:
            reasons.append(f"Insufficient confirmations ({len(agreeing)}/{self.MIN_DIRECTIONAL_CONFIRMATIONS})")
        if not enough_core_confirmation:
            reasons.append(f"Insufficient primary technical confirmation ({core_confirmations}/{self.MIN_CORE_CONFIRMATIONS})")
        if score < self.MIN_SIGNAL_SCORE:
            reasons.append(f"Provisional score below {self.MIN_SIGNAL_SCORE:g}")
        if confluence < self.MIN_CONFLUENCE:
            reasons.append(f"Directional confluence below {self.MIN_CONFLUENCE:g}%")
        if noise_level == "HIGH":
            reasons.append("High market noise: signal rejected")
        elif noise_level not in {"LOW", "MEDIUM"}:
            reasons.append("Noise status unavailable: signal rejected")

        supporting = []
        opposing = []
        unconfirmed = []
        for name, maximum in self.COMPONENT_WEIGHTS.items():
            item = by_name.get(name, {})
            entry = {
                "category": name,
                "label": self.CATEGORY_LABELS_FA.get(name, name),
                "direction": item.get("direction", "NONE"),
                "evidence_score": round(float(item.get("score", 0) or 0), 2),
                "points": breakdown.get(name, 0.0),
                "maximum_points": maximum,
                "reason": str(item.get("reason", "موتور داده یا تأیید معتبر ارائه نکرد.")),
                "details": item.get("details", {}),
            }
            if entry["direction"] == direction and direction in {"BUY", "SELL"} and item.get("valid", True) is not False:
                supporting.append(entry)
            elif entry["direction"] in {"BUY", "SELL"} and entry["direction"] != direction and item.get("valid", True) is not False:
                opposing.append(entry)
            else:
                unconfirmed.append(entry)

        report = {
            "decision": "ISSUE_SIGNAL" if valid else "REJECT_SIGNAL",
            "direction": direction if valid else "NONE",
            "score": score,
            "threshold": self.MIN_SIGNAL_SCORE,
            "confluence": confluence,
            "confirmations": len(agreeing),
            "core_confirmations": core_confirmations,
            "noise_level": noise_level,
            "supporting_evidence": supporting,
            "opposing_evidence": opposing,
            "unconfirmed_evidence": unconfirmed,
            "rejection_reasons": list(reasons) if not valid else [],
            "score_breakdown": breakdown,
            "data_quality": {"valid": True, "reason": candle_quality_reason, "candle_state": candle_state, "source_candle_count": source_candle_count, "candle_count": len(candles), "forming_candle_excluded": forming_candle_excluded},
        }
        analysis_text = self.render_analysis_text(report)

        return {
            "symbol": symbol, "timeframe": timeframe,
            "signal": direction if valid else "NO TRADE",
            "direction": direction if valid else "NONE",
            "score": score, "final_score": score,
            "score_breakdown": breakdown,
            "confidence": round(score * confluence / 100.0, 2),
            "confluence": confluence,
            "primary_confirmations": len(agreeing),
            "primary_weight": winning_weight,
            "noise": noise, "reasons": reasons, "engines": results,
            "analysis_report": report, "analysis_text": analysis_text,
            "data_quality": report["data_quality"],
            "valid": valid,
            "scoring_model": "PROVISIONAL_100_POINT_TABLE",
        }
