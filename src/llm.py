"""Provider-independent language model configuration."""

import os
from pathlib import Path

from dotenv import load_dotenv
from langchain.chat_models import init_chat_model


load_dotenv(Path(__file__).resolve().parents[1] / ".env")

PROVIDERS = {
    "openai": ("openai", "OPENAI_MODEL", "OPENAI_API_KEY"),
    "gemini": ("google_genai", "GEMINI_MODEL", "GOOGLE_API_KEY"),
}


def get_model(provider: str | None = None):
    """Initialise the selected language model."""

    provider = provider or os.getenv("LLM_PROVIDER", "openai")

    if provider not in PROVIDERS:
        raise ValueError(f"Unsupported LLM provider: {provider}")

    integration, model_var, key_var = PROVIDERS[provider]

    for variable in (model_var, key_var):
        if not os.getenv(variable):
            raise ValueError(f"Missing configuration: {variable}")

    return init_chat_model(
        model=os.environ[model_var],
        model_provider=integration,
        timeout=60,
        max_retries=2,
    )


if __name__ == "__main__":
    for provider in PROVIDERS:
        print(f"\nTesting {provider}...")

        try:
            model = get_model(provider)
            response = model.invoke("Reply with exactly: CONNECTION_OK")

            print(f"Response: {response.content}")
            print(f"{provider}: API request successful")
            print(f"Token usage: {response.usage_metadata}")

        except Exception as error:
            print(f"{provider}: FAILED")
            print(f"{type(error).__name__}: {error}")

def summarise_usage(messages):
    """Aggregate model token usage and provider cache statistics."""

    usage = [
        message.usage_metadata
        for message in messages
        if getattr(message, "usage_metadata", None)
    ]

    input_tokens = sum(u.get("input_tokens", 0) for u in usage)
    output_tokens = sum(u.get("output_tokens", 0) for u in usage)

    cached_tokens = sum(
        (u.get("input_token_details") or {}).get("cache_read", 0)
        for u in usage
    )

    return {
        "input_tokens": input_tokens,
        "output_tokens": output_tokens,
        "total_tokens": sum(
            u.get("total_tokens", 0) for u in usage
        ),
        "cached_input_tokens": cached_tokens,
        "uncached_input_tokens": input_tokens - cached_tokens,
        "cache_hit_rate": round(
            cached_tokens / input_tokens * 100, 2
        ) if input_tokens else 0.0,
    }