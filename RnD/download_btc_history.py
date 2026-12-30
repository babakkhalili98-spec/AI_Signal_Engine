"""Download closed Binance USD-M BTCUSDT candles; no trading or backtesting."""
import argparse
import csv
import json
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import urlopen, Request

INTERVALS = {'15m':15, '30m':30, '1h':60, '2h':120, '4h':240, '6h':360, '8h':480, '12h':720, '1d':1440}
BASE = 'https://fapi.binance.com/fapi/v1/klines'

def main():
    p = argparse.ArgumentParser()
    p.add_argument('--interval', choices=INTERVALS, default='1h')
    p.add_argument('--start', default='2024-01-01')
    p.add_argument('--end', default='2026-12-25', help='exclusive UTC date')
    a = p.parse_args()
    def ms(s): return int(datetime.strptime(s, '%Y-%m-%d').replace(tzinfo=timezone.utc).timestamp()*1000)
    start, end = ms(a.start), ms(a.end)
    if start >= end or end > int(time.time()*1000):
        raise SystemExit('Invalid date range or end is in the future.')
    step = INTERVALS[a.interval]*60000
    if start % step or end % step: raise SystemExit('Dates must align with interval.')
    folder = Path('data/historical/binance_usdm/BTCUSDT')
    folder.mkdir(parents=True, exist_ok=True)
    dest = folder / f'BTCUSDT_{a.interval}_{a.start}_{a.end}.csv'
    tmp = dest.with_suffix('.partial')
    if dest.exists() or tmp.exists(): raise SystemExit(f'File already exists: {dest} or {tmp}; not overwriting.')
    cursor, count = start, 0
    try:
        with tmp.open('x', newline='', encoding='utf-8') as f:
            w = csv.writer(f)
            w.writerow(['open_time','open','high','low','close','volume','close_time','quote_volume','trades'])
            while cursor < end:
                q = urlencode({'symbol':'BTCUSDT','interval':a.interval,'startTime':cursor,'endTime':end-1,'limit':1000})
                with urlopen(Request(BASE+'?'+q, headers={'User-Agent':'BTC-research-downloader/1.0'}), timeout=45) as r:
                    rows = json.load(r)
                if not isinstance(rows, list) or not rows: raise RuntimeError(f'No data at {cursor}; incomplete download.')
                for row in rows:
                    t = int(row[0])
                    if t != cursor or t >= end or int(row[6]) >= end: raise RuntimeError(f'Unexpected candle or gap at {cursor}: {t}')
                    w.writerow([t,*row[1:7],row[7],row[8]])
                    cursor += step
                    count += 1
                f.flush()
                print(f'{count} candles; next UTC {datetime.fromtimestamp(cursor/1000, timezone.utc).isoformat()}', flush=True)
                time.sleep(0.3)
        tmp.rename(dest)
        print(f'Saved {count} candles to {dest.resolve()}')
    except Exception as e:
        raise SystemExit(f'Download incomplete; partial file kept at {tmp}: {e}')

if __name__ == '__main__': main()
