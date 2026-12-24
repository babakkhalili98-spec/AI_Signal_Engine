# Journal accounting, AI assistance and cross-market signal context

## Stop-based risk: the signal's own geometry is authoritative

A signal's initial price risk is the actual distance between its published entry and
published stop-loss: `abs(entry - stop_loss)`. The journal calculates R-multiples
from this per-signal distance. A fixed 2% account-risk assumption is not a project
rule and must not be used as the default for dollar-return reporting.

The published entry, SL, TP levels, timestamp, instrument specification and
evidence snapshot are immutable journal inputs. Each price observation is compared
with those levels. Record which TP1/TP2/TP3 or SL was reached, the observed price,
timestamp and data source. If one price observation appears to cross both SL and
a target, use the conservative SL-first rule unless finer-grained trade data proves
the sequence.

## Costs and net performance

A lifecycle price touch is not an exchange fill. The report must distinguish:

- Gross price outcome from the published levels.
- Estimated costs: entry/exit commission, spread and slippage.
- Currency conversion cost when the quote currency differs from the portfolio
  currency.
- Funding payments for perpetuals, and borrow/financing costs where applicable.
- Taxes or other venue-specific charges only when their rules and inputs are known.

Every cost item must carry amount, currency, rate/basis, source, timestamp and a
status of `actual`, `estimated` or `unavailable`. Never silently assume a
broker/exchange fee schedule. Actual fees require actual fills and quantity; without
them the journal can only show a clearly labelled cost estimate. A missing cost
must remain unknown, not zero.

The USD 1,000 starting-capital view must not assume 2% risk per signal. Until the
position-sizing and capital-allocation policy is approved, report stop-normalized R
and gross/net outcome where measurable, but mark dollar P&L and compounded equity
as unavailable. Once sizing is defined, reconstruct capital from each signal's
actual stop distance, allocated notional/quantity, and cost model. Concurrent
signals must respect available capital and exposure limits; do not compound
overlapping signals as if they were sequential.

## Print-ready journal

The canonical output is a self-contained Persian RTL HTML file, readable in a
browser on desktop and mobile. It must include UTF-8, clear headings, restrained
table density, repeating table headers and print CSS. The user can open it in a
browser and use Print / Save as PDF; no special PDF reader or account is required.
Markdown remains a secondary export, not the primary print layout. Each report
must show the cohort period, data cut-off, sample size, unavailable inputs and
whether figures are actual or estimated.

## AI integration plan

The deterministic Python engine remains the source of truth. AI is an optional,
read-only analyst layer that receives frozen signal evidence, market snapshots,
news with source URLs/timestamps, and journal aggregates. It may:

1. Explain why a signal passed or failed, in Persian, separating facts from
   interpretation.
2. Challenge a candidate using opposing timeframes, nearby structure, liquidity,
   stale/missing data and alternative scenarios.
3. Compare alternative chart-pattern and Elliott-wave counts, preserving
   uncertainty and invalidation levels.
4. Summarize macro releases and speeches using sourced consensus and explicit
   above/below/in-line scenarios.
5. Find recurring strengths and failure modes by instrument, timeframe, direction,
   score band, regime and pattern family.
6. Flag anomalous or incomplete data and suggest research questions for later
   historical testing.

AI cannot create, modify, rank for publication, or publish a signal; change entry,
SL or TP; close a position; or execute an order. Its output must retain source
references, timestamp, model/provider, confidence and uncertainty, and require
human review. If the AI provider is unavailable, the deterministic engine works.

A future OpenAI adapter would use the OpenAI API from the backend. A ChatGPT
consumer subscription is not itself a backend API credential, and a custom GPT
inside the ChatGPT app cannot simply be called as an internal engine function.
API usage/billing is separate. Never share a ChatGPT password or session cookie;
store any API key only as a server-side secret, never in the repository or mobile
client. The core engine does not need an email address or an AI key.

## Concurrent signals, priority and cross-market alignment

Signals are first deduplicated by canonical instrument, direction and timeframe.
If several candidates compete for limited attention/capital, sort by:

1. Higher validated signal score.
2. Instrument importance within its own asset class.
3. Data quality, liquidity and freshness as explicit tie-breakers.

Do not apply market capitalization to forex pairs: use documented pair liquidity
and currency-system importance. For equities and crypto, market cap may be one
importance input, with timestamp and source. For indices and commodities, use
benchmark relevance and contract liquidity/open interest, not a fictional market
cap. A tie-break policy must never override a hard risk or data-quality rejection.

When one instrument generates a signal, the engine should scan related instruments
and currencies for same-direction or contradictory setups. Store a cross-market
context record with relation type, direction, timeframe, current state, score,
timestamp and evidence. A related instrument without its own valid trigger is
labelled `WATCHING_FOR_CONFIRMATION`, not a signal. This gives advance notice
without manufacturing trades.

Relationships are asset-class aware: shared currency exposure in FX; sector,
index and constituent relationships in equities; benchmark/constituent links for
indices; and documented macro/commodity links for metals and energy. Correlation
must be measured over a defined rolling window and regime; it is not assumed to be
permanent or causal.

## Recurring instrument behaviour and patterns

A general web search cannot reliably reveal the repeatable behaviour of a specific
pair on a specific timeframe. That requires timestamped historical OHLCV and
consistent definitions. Each published signal should preserve instrument,
timeframe, market regime, pattern candidates, indicator state, score evidence,
entry/SL/TP structure and eventual outcome. Historical research then tests
recurrence by instrument + timeframe + regime + pattern, with out-of-sample and
walk-forward validation. Do not tune a pair's rules on the same observations used
to claim success.

## Email requirement

No email address is required by the deterministic engine, local journal or the
selected public data sources. The repository currently has no configured SMTP or
email delivery integration. Email may later be an optional notification channel,
but it is not a prerequisite and no mailbox should be created now.

## Selected initial public data sources (reviewed 2026-12-24)

- Swiftedge: https://swiftedge.uk/order-book-heatmap — free public order-book
  heatmap and keyless API; current published API limit is 100 calls/day and
  10/minute. Books are venue-specific public perpetuals from Hyperliquid/Lighter,
  not consolidated exchange books. Free terms can change.
- Marketlight: https://marketlight.ai/developers — public no-key JSON for crypto
  derivatives OI, funding and liquidations; published free API limit is 120
  requests/minute/IP and public datasets are CC BY 4.0 with attribution. Paid
  products exist; free API terms and coverage can change.

These are the only two selected for initial adapter evaluation. Neither source
provides universal native order-book, OI, funding and volume-profile coverage for
all forex, equities, indices, metals and energy. Missing coverage remains
unavailable. The adapter must cache responses, honour rate limits, preserve
venue/source/time, record HTTP errors and avoid duplicate observations.
