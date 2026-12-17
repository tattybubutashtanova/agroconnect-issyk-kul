# chatbot/services.py
"""Client for the IO Intelligence API (io.net), an OpenAI-compatible chat completions API.

Docs: https://io.net/docs/reference/ai-models/get-started-with-io-intelligence-api
Settings: IO_INTELLIGENCE_API_KEY, IO_INTELLIGENCE_BASE_URL, IO_INTELLIGENCE_MODEL.
"""

import logging
import re

import requests
from django.conf import settings

logger = logging.getLogger(__name__)

_working_model = None  # remembered after the first successful call


class AIServiceError(Exception):
    pass


def _headers():
    key = getattr(settings, 'IO_INTELLIGENCE_API_KEY', '')
    if not key:
        raise AIServiceError('IO_INTELLIGENCE_API_KEY is not set')
    return {'Authorization': f'Bearer {key}', 'Content-Type': 'application/json'}


def _base_url():
    return getattr(settings, 'IO_INTELLIGENCE_BASE_URL', 'https://api.intelligence.io.solutions/api/v1').rstrip('/')


def _available_models():
    """Chat models offered by the API, best candidates first."""
    try:
        r = requests.get(f'{_base_url()}/models', headers=_headers(), timeout=10)
        r.raise_for_status()
        ids = [m.get('id', '') for m in r.json().get('data', [])]
    except (requests.RequestException, ValueError) as exc:
        logger.warning('Could not list AI models: %s', exc)
        return []

    def rank(model_id):
        mid = model_id.lower()
        if 'llama-3.3-70b' in mid:
            return 0
        if 'llama' in mid and 'instruct' in mid:
            return 1
        if 'instruct' in mid:
            return 2
        return 3

    return sorted([i for i in ids if i and 'embed' not in i.lower()], key=rank)


def _clean(text):
    # Some reasoning models wrap their thinking in <think> ... </think>
    text = re.sub(r'<think>.*?</think>', '', text or '', flags=re.S)
    return text.strip()


def _post(model, messages):
    return requests.post(
        f'{_base_url()}/chat/completions',
        headers=_headers(),
        json={'model': model, 'messages': messages, 'temperature': 0.6, 'max_tokens': 700},
        timeout=40,
    )


def chat_completion(messages):
    """Return the assistant's reply text, or raise AIServiceError."""
    global _working_model
    preferred = _working_model or getattr(settings, 'IO_INTELLIGENCE_MODEL', 'meta-llama/Llama-3.3-70B-Instruct')
    tried = []
    candidates = [preferred]
    last_error = ''
    while candidates and len(tried) < 4:
        model = candidates.pop(0)
        if model in tried:
            continue
        tried.append(model)
        try:
            r = _post(model, messages)
        except requests.RequestException as exc:
            raise AIServiceError(f'Network error: {exc}')
        if r.status_code == 200:
            try:
                text = _clean(r.json()['choices'][0]['message']['content'])
            except (ValueError, KeyError, IndexError, TypeError):
                raise AIServiceError('Unexpected response format')
            if not text:
                raise AIServiceError('Empty answer')
            _working_model = model
            return text
        last_error = f'{r.status_code}: {r.text[:200]}'
        if r.status_code in (401, 403):
            raise AIServiceError(f'API key rejected ({last_error})')
        if r.status_code in (400, 404, 422) and len(tried) == 1:
            # the configured model may have been retired: try what the API offers now
            candidates += [m for m in _available_models() if m not in tried]
    raise AIServiceError(f'All models failed, last error {last_error}')
