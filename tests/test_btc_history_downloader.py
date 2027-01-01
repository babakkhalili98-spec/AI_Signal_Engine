import csv
import io
import zipfile
from datetime import date, timedelta

import pytest
import requests

from RnD import download_btc_history as downloader


def _archive_for_day(day):
    start = downloader.utc_seconds(day)
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        text = io.StringIO()
        writer = csv.writer(text)
        for index in range(96):
            stamp_ms = (start + index * 900) * 1000
            writer.writerow([stamp_ms, 100, 101, 99, 100, 1])
        archive.writestr("candles.csv", text.getvalue())
    return buffer.getvalue()


class _Response:
    def __init__(self, content=b"", status=200):
        self.content = content
        self.status_code = status

    def raise_for_status(self):
        if self.status_code >= 400:
            error = requests.HTTPError(f"HTTP {self.status_code}")
            error.response = self
            raise error


class _Session:
    def __init__(self, month):
        self.month = month
        self.calls = []

    def get(self, url, timeout):
        self.calls.append(url)
        if "/monthly/" in url:
            return _Response(status=404)
        period = url.rsplit("/", 1)[-1].split("-15m-", 1)[1].removesuffix(".zip")
        day = date.fromisoformat(period)
        return _Response(_archive_for_day(day))


def test_periods_uses_monthly_for_complete_month():
    assert list(downloader.periods(date(2026, 1, 1), date(2026, 2, 1))) == [
        ("monthly", "2026-01")
    ]


def test_monthly_404_falls_back_to_daily_and_cached_archives_resume(tmp_path, monkeypatch):
    session = _Session("2026-01")
    monkeypatch.setattr(downloader, "make_session", lambda: session)
    output = tmp_path / "annual"

    downloader.download("2026-01-01", "2026-02-01", output, refresh=True)

    source = output / "datasets" / "BTCUSDT_15m.csv.gz"
    assert source.exists()
    assert len(session.calls) == 32  # one monthly 404 plus 31 daily archives
    assert (output / "archive_cache" / "daily_2026-01-31.zip").exists()

    first_call_count = len(session.calls)
    downloader.download("2026-01-01", "2026-02-01", output, refresh=True)

    # The unavailable monthly index is checked again, but every daily ZIP is
    # restored from the local archive cache without another network request.
    assert len(session.calls) == first_call_count + 1
    assert (output / "BTCUSDT_download_manifest.json").read_text().find(
        '"cache_hit": true'
    ) >= 0
