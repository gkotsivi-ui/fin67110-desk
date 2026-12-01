"""Shared key-prefix recognition. A recognized shape does not establish live API access."""

GOOGLE_KEY_PREFIXES = ('AIza', 'AQ.')
KEY_PREFIXES = {'anthropic': ('sk-ant-',), 'google': GOOGLE_KEY_PREFIXES, 'openai': ('sk-',)}


def provider_of(key: str) -> str:
    """Identify supported prefixes, checking Anthropic before the broader OpenAI prefix."""
    for provider, prefixes in KEY_PREFIXES.items():
        if key.startswith(prefixes):
            return provider
    return ''


def has_key_payload(key: str) -> bool:
    """Reject bare prefixes and whitespace without inferring that the credential is valid."""
    provider = provider_of(key)
    return bool(provider and key not in KEY_PREFIXES[provider] and not any(char.isspace() for char in key))
