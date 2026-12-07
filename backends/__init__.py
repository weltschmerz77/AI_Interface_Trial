"""Backend registry. To add another provider: write a class, import it here."""
from .ollama_backend import OllamaBackend


def get_backend():
    return OllamaBackend()
