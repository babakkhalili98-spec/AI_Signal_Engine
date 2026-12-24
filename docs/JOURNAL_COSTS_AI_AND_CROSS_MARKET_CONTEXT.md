# Journal and analysis roadmap

## 1. Stop-based journal

- Each published signal keeps its original entry, structural SL, up to three TPs,
  timestamp, source and evidence snapshot.
- Actual risk is calculated from position quantity × contract multiplier ×
  entry-to-SL distance, then converted to USD only when the quote-to-USD rate is
  known. No fixed 2% account-risk assumption.
- Reports separate gross R, actual/estimated costs and net result. Costs include
  commission, spread, slippage, funding and currency conversion; unknown costs
  stay marked unavailable.
- Until venue schedules are configured, use a provisional 0.10% commission per
  side on entry and exit notional (0.20% round trip for equal notionals). This
  is an illustrative estimate only; actual exchange/broker fees replace it.
  Spread, slippage, funding and conversion remain unknown unless supplied.
- The $1,000 starting-capital view remains a scenario, not an account statement.
  Dollar P&L needs recorded position size; compounding needs a capital-aware
  sizing rule. Do not invent either.

## 2. Two initial public data sources

- Swiftedge — https://swiftedge.uk/order-book-heatmap
  Public order-book/footprint view and keyless API; venue-specific perpetual
  books, not consolidated spot/CME depth. Current free API limits must be
  rechecked before integration.
- Marketlight — https://marketlight.ai/developers
  Public keyless crypto OI/funding/liquidation JSON; published limits and
  attribution terms apply. Not a universal feed for FX, equities or commodities.

Free access and quotas can change. Cache data, respect limits, store source and
timestamp, and leave unsupported markets explicitly unavailable.

## 3. Optional AI analyst

AI may explain/challenge signals, compare pattern candidates, summarize sourced
news, review journal strengths/weaknesses and flag data anomalies. It is advisory
only: it cannot create, alter, publish or close signals, change SL/TP or execute
orders. The deterministic engine must work without AI credentials. OpenAI API
billing is separate from a ChatGPT subscription; credentials belong only in
server-side secrets. No email account or SMTP service is required.

## 4. Cross-market context and recurring behaviour

When a valid signal appears, scan related instruments for same-direction or
conflicting evidence. A related market without its own trigger is
`WATCHING_FOR_CONFIRMATION`, never a new signal. Rank competing signals by
validated score first, then asset-class-specific importance and data/liquidity
quality; market capitalization is not a Forex ranking metric.

Recurring patterns are hypotheses, not rules. Test each instrument/timeframe
and BUY/SELL direction against timestamped history, costs, regimes, hour,
session, weekday, relative volume and event proximity. Include trend continuation,
mean reversion, breakout/retest, failed breakout, candle/price structures,
volatility compression/expansion, volume/order-flow, calendar/session effects
and cross-asset lead/lag. Use the catalogue in
`core/recurring_pattern_research.py`. DNA stores separate pattern reactions by
direction/session/regime context; leader/follower order is rolling and may reverse.
Only independently validated findings may influence production DNA.
The 15m timeframe remains raw-data only; signal research starts at 30m.
