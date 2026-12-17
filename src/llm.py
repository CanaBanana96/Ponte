"""Single place where the application talks to the local Llama model through Ollama."""

import ollama

import config


def ask_llama(prompt, system=None):
    """Send one prompt to the local model and return its text answer."""
    messages = []
    if system:
        messages.append({"role": "system", "content": system})
    messages.append({"role": "user", "content": prompt})
    response = ollama.chat(model=config.OLLAMA_MODEL, messages=messages, options={"temperature": 0})
    return response["message"]["content"].strip()


def llama_status():
    """Return (True, model name) when Ollama answers, otherwise (False, the reason)."""
    try:
        ollama.show(config.OLLAMA_MODEL)
        return True, config.OLLAMA_MODEL
    except Exception as error:
        return False, f"Local model not available: {error}"
