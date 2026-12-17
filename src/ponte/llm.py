"""Ollama access for Ponte: one client with a timeout, the model kept loaded, a fixed seed and context size,
JSON-schema output for small structured calls, and token streaming for answers."""

import json

import ollama

import config

OPTIONS = {"temperature": 0, "seed": 42, "num_ctx": 4096}
_client = ollama.Client(timeout=90)


def chat(prompt, system=None, schema=None, max_tokens=400):
    messages = ([{"role": "system", "content": system}] if system else []) + [{"role": "user", "content": prompt}]
    response = _client.chat(model=config.OLLAMA_MODEL, messages=messages, format=schema, keep_alive=-1,
                            options=dict(OPTIONS, num_predict=max_tokens))
    content = response["message"]["content"].strip()
    return json.loads(content) if schema else content


def stream(prompt, system=None, max_tokens=450):
    messages = ([{"role": "system", "content": system}] if system else []) + [{"role": "user", "content": prompt}]
    for part in _client.chat(model=config.OLLAMA_MODEL, messages=messages, stream=True, keep_alive=-1,
                             options=dict(OPTIONS, num_predict=max_tokens)):
        yield part["message"]["content"]


def warm_up():
    _client.generate(model=config.OLLAMA_MODEL, prompt="ok", keep_alive=-1, options={"num_predict": 1})


def status():
    try:
        _client.show(config.OLLAMA_MODEL)
        return True, config.OLLAMA_MODEL
    except Exception as error:
        return False, f"Local model not available: {error}"
