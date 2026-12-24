# Manual macro research workflow (no API credentials)

This workflow is intentionally research-only. It does not scrape websites automatically,
place orders, or alter the technical signal score.

## Before a high-impact release

1. Check the official publisher's release calendar for the date, time, timezone and event definition:
   - US: https://www.bls.gov/schedule/news_release/
   - US GDP/PCE: https://www.bea.gov/news/schedule
   - US rates/FOMC: https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm
   - Euro area: https://www.ecb.europa.eu/press/calendars/html/index.en.html
   - UK: https://www.ons.gov.uk/releasecalendar
   - Canada: https://www.statcan.gc.ca/en/subjects-start/economic_accounts
   - Japan: https://www.boj.or.jp/en/
2. Check consensus and previous values on at least one public calendar, preferably cross-check:
   - https://www.investing.com/economic-calendar/
   - https://www.tradingview.com/economic-calendar/
   - https://www.forexfactory.com/calendar
   A calendar's consensus is an estimate, not the market's full priced-in probability. If sources disagree,
   show the range and name both sources; do not silently select one.
3. Publish a preparation note 60 minutes and again 30 minutes before high-impact releases when feasible.
   Include local timezone, official release time, importance, consensus, previous value and source timestamps.
4. Explain conditional scenarios, not unconditional price targets. For inflation, jobs and central-bank
   events, interpret the surprise through the current policy path, revisions, wages/core components,
   yields and risk sentiment. "Higher" is not automatically bullish or bearish for every asset.
5. Map exposure explicitly: relevant FX currencies/pairs, gold, crude oil where relevant, BTC/ETH and
   US equity indices. State when the link is indirect or uncertain.
6. After release, compare actual with consensus and revised previous values; summarize the initial
   cross-asset reaction only from observed price data. A later note must say whether the original thesis
   remains valid, weakened or invalidated. Do not invent a remaining-impact percentage.

## Source and data rules

- Prefer the official statistical agency or central bank for schedule and actual values.
- Use public calendars for consensus only; preserve source, retrieval time, timezone and disagreement.
- No API key is required to read many public calendar pages manually, but public page availability,
  terms and access can change. No automatic ingestion is implemented by this document.
- If consensus is unavailable, report "consensus unavailable"; do not substitute a model estimate.
- Distinguish forecast, previous, actual, revision and market-implied pricing.
- Do not claim that a release is fully priced in based only on one consensus number.
- No live notification can be guaranteed unless a scheduler and reliable calendar source are connected.

## Current implementation boundary

The code accepts normalized event observations and creates conditional above/below/in-line scenarios.
It does not fetch calendar pages, verify consensus, schedule alerts or measure post-news price impact.
The event recency field is a time-decay proxy only, not a calibrated percentage of remaining market impact.
Manual research reports are therefore required until a permitted, reliable ingestion path is implemented.
