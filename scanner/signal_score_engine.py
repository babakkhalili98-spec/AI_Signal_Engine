"""Deprecated compatibility path for the single canonical signal score validator.

The active 100-point technical scoring model lives in score.score_engine.ScoreEngine.
Legacy raw-analysis payloads are intentionally not scored by this adapter.
"""

from score.score_engine import ScoreEngine


class SignalScoreEngine(ScoreEngine):
    def __init__(
        self,
        config=None,
        logger=None,
        learning_engine=None,
        market_dna_engine=None,
        dna_selector=None,
    ):
        super().__init__(dna_selector=dna_selector or market_dna_engine)
        self.config = config
        self.learning = learning_engine
        if logger is not None:
            self.logger = logger

    def calculate(self, signal):
        if not isinstance(signal, dict):
            return 0
        if not all(signal.get(key) for key in ("signal", "symbol", "timeframe")):
            return 0
        return super().calculate(signal)


__all__ = ["SignalScoreEngine"]
