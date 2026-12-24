# Recurring-pattern research and DNA admission policy

## Purpose
Discover repeatable behaviour for each instrument rather than assume that a
pattern found in BTC, EUR/USD or an index transfers to another market.

## Discovery dimensions
Each experiment is keyed by market, symbol, timeframe (30m and higher), BUY/SELL
direction, UTC hour, exchange/trading session, weekday/month, trend regime,
volatility regime, relative-volume bucket, event proximity, spread/cost bucket
and data source. Test sample size and timestamp quality are mandatory fields.

## Candidate families
- Trend: time-series momentum, session continuation, pullbacks, multi-timeframe
  alignment and momentum exhaustion.
- Reversal: mean reversion, overextension, support/resistance rejection, failed
  breakouts and range-boundary reversals.
- Structure: opening range, break/retest, gaps, inside/outside bars, engulfing,
  pin bars, double tops/bottoms, triangles and flags.
- Volatility: compression, squeeze/expansion, clustering, jumps and regime shifts.
- Volume/flow: relative volume, volume-price divergence, climax, order-book
  imbalance, absorption, liquidity sweeps, OI and funding extremes.
- Calendar/session: hour-of-day, weekday, month-end, weekend, session open/close,
  session overlap and scheduled-event windows.
- Cross-asset: rolling correlation, relative strength, breadth confirmation,
  dynamic leader/follower and divergence.

## DNA storage and admission
The DNA profile is specific to market + symbol + timeframe. Pattern reactions
must additionally preserve direction, session, regime and other available
context; observations from BUY and SELL or different sessions must not be
silently pooled. Existing context-free DNA records remain readable.

A candidate remains research-only until it has adequate sample size, point-in-time
data, realistic costs, walk-forward validation, untouched out-of-sample
confirmation, confidence intervals and multiple-testing controls. Report
inconclusive groups explicitly. A passing historical pattern may inform DNA
research; it does not automatically become a live signal trigger or alter score
weights. Score-table calibration remains a separate end-stage validation task.

## Dynamic cross-market leadership
For related assets (for example BTC/ETH or USD-quoted FX pairs), measure rolling
correlation, lagged return/volatility response and lead-lag stability. Do not
hard-code a permanent leader. The ordering may reverse by session, timeframe,
news, liquidity and regime. Same-direction signals and leader/follower evidence
are separate observations; a related asset without its own trigger is
confirmation-watch only, never a generated signal.

## Transaction-cost baseline for $1,000 scenario
Until actual venue fee schedules are configured, estimate commission at 0.10%
per side on entry and exit notionals. On equal $1,000 entry and exit notionals,
this is $2.00 round-trip commission. This is a provisional generic estimate,
not an exchange quote. Spread, slippage, funding and currency conversion must
be supplied independently; if any are unknown, net P&L remains incomplete.
The $1,000 baseline is a scenario, not an account statement. No fixed 2% equity
risk is assumed; actual structural stop and recorded quantity determine risk.

## Safety and scope
R&D and DNA are research-only. No order placement, execution or simulated claim
of live operation is authorized by this specification.
