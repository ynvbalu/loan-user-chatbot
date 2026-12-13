"""Standard text prices in USD per million tokens. Reviewed 2026-12-12."""
from dataclasses import dataclass
from decimal import Decimal

from src.config.provider import Provider


@dataclass(frozen=True)
class TextRates:
    input_rate: Decimal
    output_rate: Decimal
    cached_rate: Decimal | None = None
    cache_write_rate: Decimal | None = None
    long_context_threshold: int | None = None

    def estimate(self, usage: dict) -> Decimal | None:
        """Price one validated call. Cached tokens are a subset of input tokens."""
        inputs = usage["input_tokens"]
        outputs = usage["output_tokens"]
        details = usage.get("input_token_details", {})
        output_details = usage.get("output_token_details", {})
        for section in (details, output_details):
            if not isinstance(section, dict) or section.get("audio"):
                return None
            if any(str(key).startswith(("priority", "flex")) for key in section):
                return None
        if type(inputs) is not int or type(outputs) is not int or min(inputs, outputs) < 0:
            return None
        read = details.get("cache_read", 0)
        written = details.get("cache_creation", 0)
        if any(type(n) is not int or n < 0 for n in (read, written)) or read + written > inputs:
            return None
        if (written and self.cache_write_rate is None) or (read and self.cached_rate is None):
            return None
        input_cost = (
            (inputs - read - written) * self.input_rate
            + read * (self.cached_rate or Decimal(0))
            + written * (self.cache_write_rate or Decimal(0))
        )
        output_cost = outputs * self.output_rate
        if self.long_context_threshold is not None and inputs > self.long_context_threshold:
            input_cost *= 2
            output_cost *= Decimal("1.5")
        return (input_cost + output_cost) / 1_000_000


# https://docs.mistral.ai/models/mistral-small-4-0-26-03
# https://docs.mistral.ai/inference/pricing
_SMALL = TextRates(Decimal("0.15"), Decimal("0.60"), cached_rate=Decimal("0.015"))
# https://developers.openai.com/api/docs/models/gpt-5.6-terra
_TERRA = TextRates(Decimal("2"), Decimal("12"), cached_rate=Decimal("0.20"),
                   cache_write_rate=Decimal("2.50"), long_context_threshold=272_000)

RATES = {
    (Provider.MISTRAL, "mistral-small-latest"): _SMALL,
    (Provider.MISTRAL, "mistral-small-2603"): _SMALL,
    (Provider.MISTRAL, "mistral-small-4-0-26-03"): _SMALL,
    (Provider.OPENAI, "gpt-5.6-terra"): _TERRA,
}
