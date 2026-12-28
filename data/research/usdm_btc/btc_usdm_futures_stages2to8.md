# BTCUSDT Binance USD-M Futures R&D — stages 2 to 8

- Data: Binance Public Data USD-M Futures klines; 2024-01-01 through 2026-12-29 (end exclusive)
- Timeframes completed: 15m, 30m, 1h, 2h, 4h, 6h, 8h, 12h, 1d
- Directions: BUY and SELL; horizons: 1, 3, 6, 12 candles
- Candidate construction: strict AND; one variant per indicator family; optional independent helper filter
- Selection: Train-only beam; Validation-only final qualification; OOS never used for selection
- Illustrative round-trip cost deduction: 0.120% (funding, liquidation, market impact and account-specific fees not modeled)
- Beam width: 60; minimum events per Train/Validation: 30

## Stage-8 validation-qualified candidates

### 15m

**BUY / horizon 1** — S2: eval 110, eligible 0, retained 0 | S3: eval 0, eligible 0, retained 0
Validation-qualified: 0

**BUY / horizon 3** — S2: eval 110, eligible 2, retained 2 | S3: eval 23, eligible 0, retained 0
Validation-qualified: 0

**BUY / horizon 6** — S2: eval 110, eligible 13, retained 13 | S3: eval 139, eligible 1, retained 1 | S4: eval 9, eligible 0, retained 0
Validation-qualified: 0

**BUY / horizon 12** — S2: eval 110, eligible 40, retained 40 | S3: eval 434, eligible 6, retained 6 | S4: eval 62, eligible 0, retained 0
Validation-qualified: 0

**SELL / horizon 1** — S2: eval 110, eligible 0, retained 0 | S3: eval 0, eligible 0, retained 0
Validation-qualified: 0

**SELL / horizon 3** — S2: eval 110, eligible 0, retained 0 | S3: eval 0, eligible 0, retained 0
Validation-qualified: 0

**SELL / horizon 6** — S2: eval 110, eligible 9, retained 9 | S3: eval 95, eligible 2, retained 2 | S4: eval 17, eligible 0, retained 0
Validation-qualified: 0

**SELL / horizon 12** — S2: eval 110, eligible 16, retained 16 | S3: eval 178, eligible 0, retained 0
Validation-qualified: 0

### 30m

**BUY / horizon 1** — S2: eval 110, eligible 1, retained 1 | S3: eval 13, eligible 0, retained 0
Validation-qualified: 0

**BUY / horizon 3** — S2: eval 110, eligible 10, retained 10 | S3: eval 106, eligible 0, retained 0
Validation-qualified: 0

**BUY / horizon 6** — S2: eval 110, eligible 34, retained 34 | S3: eval 358, eligible 4, retained 4 | S4: eval 42, eligible 0, retained 0
Validation-qualified: 0

**BUY / horizon 12** — S2: eval 110, eligible 52, retained 52 | S3: eval 530, eligible 5, retained 5 | S4: eval 50, eligible 0, retained 0
Validation-qualified: 0

**SELL / horizon 1** — S2: eval 110, eligible 2, retained 2 | S3: eval 21, eligible 0, retained 0
Validation-qualified: 0

**SELL / horizon 3** — S2: eval 110, eligible 9, retained 9 | S3: eval 103, eligible 1, retained 1 | S4: eval 8, eligible 0, retained 0
Validation-qualified: 0

**SELL / horizon 6** — S2: eval 110, eligible 13, retained 13 | S3: eval 141, eligible 3, retained 3 | S4: eval 24, eligible 0, retained 0
Validation-qualified: 0

**SELL / horizon 12** — S2: eval 110, eligible 20, retained 20 | S3: eval 213, eligible 6, retained 6 | S4: eval 49, eligible 0, retained 0
Validation-qualified: 0

### 1h

**BUY / horizon 1** — S2: eval 110, eligible 0, retained 0 | S3: eval 0, eligible 0, retained 0
Validation-qualified: 0

**BUY / horizon 3** — S2: eval 110, eligible 16, retained 16 | S3: eval 181, eligible 0, retained 0
Validation-qualified: 0

**BUY / horizon 6** — S2: eval 110, eligible 24, retained 24 | S3: eval 260, eligible 1, retained 1 | S4: eval 8, eligible 0, retained 0
Validation-qualified: 0

**BUY / horizon 12** — S2: eval 110, eligible 44, retained 44 | S3: eval 447, eligible 6, retained 6 | S4: eval 48, eligible 0, retained 0
Validation-qualified: 0

**SELL / horizon 1** — S2: eval 110, eligible 0, retained 0 | S3: eval 0, eligible 0, retained 0
Validation-qualified: 0

**SELL / horizon 3** — S2: eval 110, eligible 6, retained 6 | S3: eval 62, eligible 0, retained 0
Validation-qualified: 0

**SELL / horizon 6** — S2: eval 110, eligible 25, retained 25 | S3: eval 252, eligible 2, retained 2 | S4: eval 16, eligible 0, retained 0
Validation-qualified: 0

**SELL / horizon 12** — S2: eval 110, eligible 29, retained 29 | S3: eval 298, eligible 3, retained 3 | S4: eval 24, eligible 0, retained 0
Validation-qualified: 0

### 2h

**BUY / horizon 1** — S2: eval 110, eligible 5, retained 5 | S3: eval 61, eligible 0, retained 0
Validation-qualified: 0

**BUY / horizon 3** — S2: eval 110, eligible 12, retained 12 | S3: eval 130, eligible 0, retained 0
Validation-qualified: 0

**BUY / horizon 6** — S2: eval 110, eligible 26, retained 26 | S3: eval 271, eligible 0, retained 0
Validation-qualified: 0

**BUY / horizon 12** — S2: eval 110, eligible 31, retained 31 | S3: eval 341, eligible 0, retained 0
Validation-qualified: 0

**SELL / horizon 1** — S2: eval 110, eligible 2, retained 2 | S3: eval 22, eligible 0, retained 0
Validation-qualified: 0

**SELL / horizon 3** — S2: eval 110, eligible 5, retained 5 | S3: eval 55, eligible 0, retained 0
Validation-qualified: 0

**SELL / horizon 6** — S2: eval 110, eligible 13, retained 13 | S3: eval 136, eligible 0, retained 0
Validation-qualified: 0

**SELL / horizon 12** — S2: eval 110, eligible 12, retained 12 | S3: eval 134, eligible 0, retained 0
Validation-qualified: 0

### 4h

**BUY / horizon 1** — S2: eval 110, eligible 0, retained 0 | S3: eval 0, eligible 0, retained 0
Validation-qualified: 0

**BUY / horizon 3** — S2: eval 110, eligible 1, retained 1 | S3: eval 11, eligible 0, retained 0
Validation-qualified: 0

**BUY / horizon 6** — S2: eval 110, eligible 0, retained 0 | S3: eval 0, eligible 0, retained 0
Validation-qualified: 0

**BUY / horizon 12** — S2: eval 110, eligible 4, retained 4 | S3: eval 43, eligible 0, retained 0
Validation-qualified: 0

**SELL / horizon 1** — S2: eval 110, eligible 0, retained 0 | S3: eval 0, eligible 0, retained 0
Validation-qualified: 0

**SELL / horizon 3** — S2: eval 110, eligible 0, retained 0 | S3: eval 0, eligible 0, retained 0
Validation-qualified: 0

**SELL / horizon 6** — S2: eval 110, eligible 0, retained 0 | S3: eval 0, eligible 0, retained 0
Validation-qualified: 0

**SELL / horizon 12** — S2: eval 110, eligible 1, retained 1 | S3: eval 11, eligible 0, retained 0
Validation-qualified: 0

### 6h

**BUY / horizon 1** — S2: eval 110, eligible 0, retained 0 | S3: eval 0, eligible 0, retained 0
Validation-qualified: 0

**BUY / horizon 3** — S2: eval 110, eligible 0, retained 0 | S3: eval 0, eligible 0, retained 0
Validation-qualified: 0

**BUY / horizon 6** — S2: eval 110, eligible 0, retained 0 | S3: eval 0, eligible 0, retained 0
Validation-qualified: 0

**BUY / horizon 12** — S2: eval 110, eligible 1, retained 1 | S3: eval 11, eligible 0, retained 0
Validation-qualified: 0

**SELL / horizon 1** — S2: eval 110, eligible 0, retained 0 | S3: eval 0, eligible 0, retained 0
Validation-qualified: 0

**SELL / horizon 3** — S2: eval 110, eligible 0, retained 0 | S3: eval 0, eligible 0, retained 0
Validation-qualified: 0

**SELL / horizon 6** — S2: eval 110, eligible 1, retained 1 | S3: eval 11, eligible 0, retained 0
Validation-qualified: 0

**SELL / horizon 12** — S2: eval 110, eligible 1, retained 1 | S3: eval 11, eligible 0, retained 0
Validation-qualified: 0

### 8h

**BUY / horizon 1** — S2: eval 110, eligible 0, retained 0 | S3: eval 0, eligible 0, retained 0
Validation-qualified: 0

**BUY / horizon 3** — S2: eval 110, eligible 0, retained 0 | S3: eval 0, eligible 0, retained 0
Validation-qualified: 0

**BUY / horizon 6** — S2: eval 110, eligible 0, retained 0 | S3: eval 0, eligible 0, retained 0
Validation-qualified: 0

**BUY / horizon 12** — S2: eval 110, eligible 0, retained 0 | S3: eval 0, eligible 0, retained 0
Validation-qualified: 0

**SELL / horizon 1** — S2: eval 110, eligible 0, retained 0 | S3: eval 0, eligible 0, retained 0
Validation-qualified: 0

**SELL / horizon 3** — S2: eval 110, eligible 0, retained 0 | S3: eval 0, eligible 0, retained 0
Validation-qualified: 0

**SELL / horizon 6** — S2: eval 110, eligible 0, retained 0 | S3: eval 0, eligible 0, retained 0
Validation-qualified: 0

**SELL / horizon 12** — S2: eval 110, eligible 0, retained 0 | S3: eval 0, eligible 0, retained 0
Validation-qualified: 0

### 12h

**BUY / horizon 1** — S2: eval 110, eligible 0, retained 0 | S3: eval 0, eligible 0, retained 0
Validation-qualified: 0

**BUY / horizon 3** — S2: eval 110, eligible 0, retained 0 | S3: eval 0, eligible 0, retained 0
Validation-qualified: 0

**BUY / horizon 6** — S2: eval 110, eligible 0, retained 0 | S3: eval 0, eligible 0, retained 0
Validation-qualified: 0

**BUY / horizon 12** — S2: eval 110, eligible 0, retained 0 | S3: eval 0, eligible 0, retained 0
Validation-qualified: 0

**SELL / horizon 1** — S2: eval 110, eligible 0, retained 0 | S3: eval 0, eligible 0, retained 0
Validation-qualified: 0

**SELL / horizon 3** — S2: eval 110, eligible 0, retained 0 | S3: eval 0, eligible 0, retained 0
Validation-qualified: 0

**SELL / horizon 6** — S2: eval 110, eligible 0, retained 0 | S3: eval 0, eligible 0, retained 0
Validation-qualified: 0

**SELL / horizon 12** — S2: eval 110, eligible 0, retained 0 | S3: eval 0, eligible 0, retained 0
Validation-qualified: 0

### 1d

**BUY / horizon 1** — S2: eval 110, eligible 0, retained 0 | S3: eval 0, eligible 0, retained 0
Validation-qualified: 0

**BUY / horizon 3** — S2: eval 110, eligible 0, retained 0 | S3: eval 0, eligible 0, retained 0
Validation-qualified: 0

**BUY / horizon 6** — S2: eval 110, eligible 0, retained 0 | S3: eval 0, eligible 0, retained 0
Validation-qualified: 0

**BUY / horizon 12** — S2: eval 110, eligible 0, retained 0 | S3: eval 0, eligible 0, retained 0
Validation-qualified: 0

**SELL / horizon 1** — S2: eval 110, eligible 0, retained 0 | S3: eval 0, eligible 0, retained 0
Validation-qualified: 0

**SELL / horizon 3** — S2: eval 110, eligible 0, retained 0 | S3: eval 0, eligible 0, retained 0
Validation-qualified: 0

**SELL / horizon 6** — S2: eval 110, eligible 0, retained 0 | S3: eval 0, eligible 0, retained 0
Validation-qualified: 0

**SELL / horizon 12** — S2: eval 110, eligible 0, retained 0 | S3: eval 0, eligible 0, retained 0
Validation-qualified: 0

## Interpretation

Number of top-five candidate records shown: 0. A candidate is not considered robust solely because its OOS return is positive; Train and Validation consistency, sample size, costs and independent follow-up are required.
This is a research screen, not a complete futures execution backtest. No operational DNA, live signal logic, capital allocation or orders are changed.
