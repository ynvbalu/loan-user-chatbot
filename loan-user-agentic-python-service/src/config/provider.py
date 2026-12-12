"""Provider selection shared by the Windows launcher and FastAPI."""
from enum import StrEnum


class Provider(StrEnum):
    OPENAI = "openai"
    MISTRAL = "mistral"

    @classmethod
    def parse(cls, value: str) -> "Provider":
        try:
            return cls(value.strip().lower())
        except ValueError:
            raise ValueError("LLM_PROVIDER must be openai or mistral") from None

    @property
    def key_name(self) -> str:
        return f"{self.name}_API_KEY"

    @property
    def default_model(self) -> str:
        return "mistral-small-latest" if self is Provider.MISTRAL else "gpt-5.6-terra"
