"""
=========================================================
AI Signal Engine
Telegram Sender
Version : 3.0.0
=========================================================

وظایف

• ارسال پیام متنی
• ارسال عکس
• ارسال PDF
• ارسال فایل
• Retry
• Timeout
• Health Check
• Statistics
• Shutdown

=========================================================
"""

from __future__ import annotations

import logging
import html
import traceback
from pathlib import Path
from typing import Optional

import requests

from config.settings import *


class TelegramSender:

    """
    ارسال پیام به تلگرام
    """

    def __init__(self):

        self.logger = logging.getLogger(
            "TelegramSender"
        )

        self.base_url = (
            f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}"
        )

        self.chat_id = TELEGRAM_CHAT_ID

        self.timeout = 20

        self.total_sent = 0
        self.total_failed = 0

        self.session = requests.Session()

        self.logger.info(
            "Telegram Sender Initialized"
        )

    # -------------------------------------------------
    # Request
    # -------------------------------------------------

    def request(

        self,

        method,

        data=None,

        files=None

    ):

        """
        ارسال درخواست به Telegram API
        """

        url = f"{self.base_url}/{method}"

        try:

            response = self.session.post(

                url,

                data=data,

                files=files,

                timeout=self.timeout

            )

            if response.status_code != 200:

                self.logger.error(

                    response.text

                )

                return False

            result = response.json()

            if not result.get("ok", False):

                self.logger.error(

                    result

                )

                return False

            return True

        except Exception:

            self.logger.exception(

                traceback.format_exc()

            )

            return False
    # -------------------------------------------------
    # Send Text
    # -------------------------------------------------

    def send_message(

        self,

        report_id,

        text

    ):

        """
        ارسال پیام متنی
        """

        data = {

            "chat_id": self.chat_id,

            "text": text,

            "parse_mode": "HTML",

            "disable_web_page_preview": True

        }

        ok = self.request(

            "sendMessage",

            data=data

        )

        if ok:

            self.total_sent += 1

            self.logger.info(

                f"Telegram TEXT Sent : {report_id}"

            )

        else:

            self.total_failed += 1

            self.logger.warning(

                f"Telegram TEXT Failed : {report_id}"

            )

        return ok

    # -------------------------------------------------
    # Send Chart
    # -------------------------------------------------

    def send_chart(

        self,

        report_id,

        image_path

    ):

        """
        ارسال تصویر چارت
        """

        path = Path(image_path)

        if not path.exists():

            self.logger.error(

                f"Chart Not Found : {image_path}"

            )

            return False

        with open(path, "rb") as fp:

            files = {

                "photo": fp

            }

            data = {

                "chat_id": self.chat_id

            }

            ok = self.request(

                "sendPhoto",

                data=data,

                files=files

            )

        if ok:

            self.total_sent += 1

            self.logger.info(

                f"Telegram CHART Sent : {report_id}"

            )

        else:

            self.total_failed += 1

            self.logger.warning(

                f"Telegram CHART Failed : {report_id}"

            )

        return ok

    # -------------------------------------------------
    # Send PDF
    # -------------------------------------------------

    def send_pdf(

        self,

        report_id,

        pdf_path

    ):

        """
        ارسال فایل PDF
        """

        return self.send_document(

            report_id,

            pdf_path

        )

    # -------------------------------------------------
    # Send Document
    # -------------------------------------------------

    def send_document(

        self,

        report_id,

        file_path

    ):

        """
        ارسال فایل
        """

        path = Path(file_path)

        if not path.exists():

            self.logger.error(

                f"Document Not Found : {file_path}"

            )

            return False

        with open(path, "rb") as fp:

            files = {

                "document": fp

            }

            data = {

                "chat_id": self.chat_id

            }

            ok = self.request(

                "sendDocument",

                data=data,

                files=files

            )

        if ok:

            self.total_sent += 1

            self.logger.info(

                f"Telegram DOCUMENT Sent : {report_id}"

            )

        else:

            self.total_failed += 1

            self.logger.warning(

                f"Telegram DOCUMENT Failed : {report_id}"

            )

        return ok
    # -------------------------------------------------
    # Send Trading Signal
    # -------------------------------------------------

    def send_signal(
        self,
        report_id,
        signal,
    ):
        """
        Send a normalized signal payload only with its validated rationale.
        """
        risk = signal.get("risk") or {}
        analysis = signal.get("analysis_report")
        analysis_risk = analysis.get("risk") if isinstance(analysis, dict) else None
        if (
            not isinstance(analysis, dict)
            or analysis.get("decision") != "ISSUE_SIGNAL"
            or not isinstance(analysis.get("data_quality"), dict)
            or analysis["data_quality"].get("valid") is not True
            or not str(signal.get("analysis_text") or "").strip()
            or not isinstance(analysis_risk, dict)
            or not analysis_risk.get("entry")
            or not analysis_risk.get("stop_loss")
            or not analysis_risk.get("targets")
            or analysis_risk.get("rr") is None
            or risk.get("execution_allowed") is not False
        ):
            self.logger.warning("Refusing to send a signal without complete analysis and risk evidence")
            return False
        metadata = signal.get("metadata") or {}

        entry = signal.get("entry", risk.get("entry", metadata.get("entry", "N/A")))
        stop_loss = signal.get(
            "stop_loss",
            signal.get(
                "sl",
                risk.get("stop_loss", risk.get("sl", metadata.get("stop_loss", "N/A"))),
            ),
        )
        tp1 = signal.get("tp1", risk.get("tp1", metadata.get("tp1", "N/A")))
        tp2 = signal.get("tp2", risk.get("tp2", metadata.get("tp2", "N/A")))
        tp3 = signal.get("tp3", risk.get("tp3", metadata.get("tp3", "N/A")))

        score = signal.get("score", signal.get("final_score", "N/A"))
        confidence = signal.get("confidence")
        confidence_text = f"{confidence}%" if confidence is not None else "N/A"

        execution_allowed = bool(risk.get("execution_allowed", False))
        if execution_allowed:
            status_line = "📌 <b>Execution status: ENABLED</b>"
        else:
            status_line = "🧪 <b>RESEARCH ONLY — LIVE EXECUTION DISABLED</b>"

        # Summarize evidence without inventing reasons or warnings.
        supporting = analysis.get("supporting_evidence") or []
        opposing = analysis.get("opposing_evidence") or []
        def evidence_line(item):
            if not isinstance(item, dict):
                return ""
            return ": ".join(str(item.get(k) or "").strip() for k in ("label", "reason") if item.get(k))
        reasons = [line for item in supporting[:3] if (line := evidence_line(item))]
        warnings = [line for item in opposing[:1] if (line := evidence_line(item))]
        rationale = "Why this signal?\\n" + "\\n".join("- " + line for line in reasons or ["No supporting evidence recorded"])
        rationale += "\\nWarning: " + (warnings[0] if warnings else "No opposing evidence recorded")
        rationale = html.escape(rationale)

        analysis_text = str(signal.get("analysis_text") or "").strip()
        if analysis_text:
            analysis_text = html.escape(analysis_text)
            if len(analysis_text) > 2600:
                analysis_text = analysis_text[:2600] + "…\n[Full analysis is saved in the signal journal]"

        analysis_section = (
            f"\n\n🧠 <b>Pre-issuance analysis</b>\n{analysis_text}"
            if analysis_text
            else ""
        )

        text = f"""
📊 <b>AI Signal Engine</b>

{status_line}

🪙 Symbol : {signal.get('symbol', 'N/A')}
📈 Signal : {signal.get('signal', 'N/A')}
⏰ TF : {signal.get('timeframe', 'N/A')}

💰 Entry : {entry}
🛑 Stop : {stop_loss}

🎯 TP1 : {tp1}
🎯 TP2 : {tp2}
🎯 TP3 : {tp3}

⭐ Score : {score}
🎯 Confidence : {confidence_text}

📅 {signal.get('created_at', 'N/A')}
<b>{rationale}</b>
{analysis_section}
"""

        return self.send_message(
            report_id,
            text,
        )

    # Error Message
    # -------------------------------------------------

    def send_error(

        self,

        text

    ):

        """
        ارسال خطا
        """

        return self.send_message(

            "SYSTEM",

            f"❌ {text}"

        )

    # -------------------------------------------------
    # Retry
    # -------------------------------------------------

    def retry_send(

        self,

        callback,

        retry=3

    ):

        """
        تلاش مجدد
        """

        for i in range(retry):

            try:

                if callback():

                    return True

            except Exception:

                self.logger.exception(

                    traceback.format_exc()

                )

        return False

    # -------------------------------------------------
    # Ping
    # -------------------------------------------------

    def ping(self):

        """
        تست اتصال تلگرام
        """

        return self.request(

            "getMe"

        )

    # -------------------------------------------------
    # Test Connection
    # -------------------------------------------------

    def test_connection(self):

        """
        تست اتصال
        """

        ok = self.ping()

        if ok:

            self.logger.info(

                "Telegram Connected"

            )

        else:

            self.logger.error(

                "Telegram Connection Failed"

            )

        return ok
    # -------------------------------------------------
    # Statistics
    # -------------------------------------------------

    def statistics(self):
        """
        آمار Telegram Sender
        """

        return {

            "sent":

                self.total_sent,

            "failed":

                self.total_failed,

            "timeout":

                self.timeout,

            "chat_id":

                self.chat_id

        }

    # -------------------------------------------------
    # Health Check
    # -------------------------------------------------

    def health_check(self):
        """
        بررسی وضعیت Sender
        """

        return {

            "status":

                "READY",

            "connected":

                self.ping(),

            "statistics":

                self.statistics()

        }

    # -------------------------------------------------
    # Reset Statistics
    # -------------------------------------------------

    def reset_statistics(self):
        """
        ریست آمار
        """

        self.total_sent = 0

        self.total_failed = 0

        self.logger.info(

            "Telegram Statistics Reset"

        )

    # -------------------------------------------------
    # Close Session
    # -------------------------------------------------

    def close(self):
        """
        بستن Session
        """

        try:

            if self.session:

                self.session.close()

        except Exception:

            self.logger.exception(

                traceback.format_exc()

            )

    # -------------------------------------------------
    # Cleanup
    # -------------------------------------------------

    def cleanup(self):
        """
        پاکسازی
        """

        self.close()

        self.logger.info(

            "Telegram Cleanup Done"

        )
    # -------------------------------------------------
    # Shutdown
    # -------------------------------------------------

    def shutdown(self):
        """
        خاموش کردن Telegram Sender
        """

        self.logger.info("")

        self.logger.info("=" * 60)

        self.logger.info(

            "TELEGRAM SENDER SHUTDOWN"

        )

        self.logger.info("=" * 60)

        try:

            self.cleanup()

            stats = self.statistics()

            self.logger.info(

                f"Total Sent   : {stats['sent']}"

            )

            self.logger.info(

                f"Total Failed : {stats['failed']}"

            )

            self.logger.info(

                "Telegram Sender Closed"

            )

        except Exception:

            self.logger.exception(

                traceback.format_exc()

            )

    # -------------------------------------------------
    # Destructor
    # -------------------------------------------------

    def __del__(self):
        """
        پاکسازی هنگام حذف شیء
        """

        try:

            self.close()

        except Exception:

            pass