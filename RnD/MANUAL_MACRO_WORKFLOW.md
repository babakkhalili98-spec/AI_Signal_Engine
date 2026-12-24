# Macro news briefing and market universe

Before each high-impact release, send a Persian pre-event briefing to the configured
messengers at approximately 60 and 30 minutes. Include event time, currency, impact,
consensus, previous value, source timestamp, conditional above/below/in-line scenarios,
and the affected markets: all relevant pairs from the 19-pair FX universe, BTC/ETH,
S&P 500/Nasdaq 100/Dow futures, Brent/WTI, gold and silver.

Consensus is not the same as market-implied pricing. Unless current rate futures,
bond yields or options pricing are actually collected, say that the degree of pricing-in
cannot be established from the calendar feed alone. Never invent consensus or a
directional price target. Explain the policy, growth, risk-sentiment and commodity
channels, including cases where the channels conflict.

## Research universe
- FX (19): EURUSD, GBPUSD, USDJPY, USDCHF, USDCAD, AUDUSD, NZDUSD, EURGBP,
  EURJPY, EURCHF, EURCAD, EURAUD, GBPJPY, GBPCHF, GBPCAD, GBPAUD, AUDJPY,
  AUDCAD, NZDJPY.
- US equity index futures: ES (S&P 500), NQ (Nasdaq 100), YM (Dow).
- Energy: Brent crude (ICE Brent), WTI crude (NYMEX CL).
- Precious metals: Gold (COMEX GC), Silver (COMEX SI).

These are research-universe labels and contract roots, not validated live provider
symbols. Keep activation disabled until a market-data adapter confirms actual symbols,
roll rules, trading sessions, timezone, candle history and data quality.

No post-news remaining-impact percentage or time-decay estimate is produced. The
backtest implementation may be developed, but execution remains disabled until
the user explicitly requests it.
