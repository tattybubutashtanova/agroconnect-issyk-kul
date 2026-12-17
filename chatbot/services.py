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
        # smaller instruct models first: they are usually included in the free tier
        mid = model_id.lower()
        if any(x in mid for x in ('thinking', 'r1', 'reason', 'qwq', 'think')):
            return 3  # reasoning models spend the token budget on hidden thoughts
        if 'instruct' in mid and any(x in mid for x in ('8b', '7b', '9b', '12b', '14b', '24b', 'mini', 'small')):
            return 0
        if 'instruct' in mid:
            return 1
        return 2

    return sorted([i for i in ids if i and 'embed' not in i.lower()], key=rank)


def _clean(text):
    # Some reasoning models wrap their thinking in <think> ... </think>
    text = re.sub(r'<think>.*?</think>', '', text or '', flags=re.S)
    return text.strip()


def _post(model, messages):
    return requests.post(
        f'{_base_url()}/chat/completions',
        headers=_headers(),
        json={'model': model, 'messages': messages, 'temperature': 0.6, 'max_tokens': 1200},
        timeout=40,
    )


def chat_completion(messages):
    """Return the assistant's reply text, or raise AIServiceError."""
    global _working_model
    preferred = _working_model or getattr(settings, 'IO_INTELLIGENCE_MODEL', 'nvidia/nemotron-3.5-super-vl')
    tried = []
    candidates = [preferred]
    last_error = ''
    listed = False
    while candidates and len(tried) < 30:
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
            if text:
                _working_model = model
                return text
            last_error = f'empty answer from {model}'
            if not listed:
                listed = True
                candidates += [m for m in _available_models() if m not in tried]
            continue
        last_error = f'{r.status_code}: {r.text[:200]}'
        if r.status_code in (401, 403):
            raise AIServiceError(f'API key rejected ({last_error})')
        if r.status_code in (400, 402, 404, 422) and not listed:
            # the model may be retired or not included in this account's tier: try what the API offers now
            listed = True
            candidates += [m for m in _available_models() if m not in tried]
    raise AIServiceError(f'All models failed ({len(tried)} tried: {", ".join(tried)[:400]}), last error {last_error}')
