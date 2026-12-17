"""Chat-completion based search for NVIDIA, Gemini, Kilo Code, FreeAI, and OpenRouter.

These providers do not have a built-in browser_search tool like Groq.
Instead we ask the model to return businesses as structured JSON.
Results are provider-reported; not independently verified.
"""
import json
import os
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any


def _load_env():
    env_path = Path(__file__).resolve().parents[2] / '.env'
    if env_path.exists():
        for line in env_path.read_text().splitlines():
            line = line.strip()
            if not line or line.startswith('#') or '=' not in line:
                continue
            key, _, value = line.partition('=')
            os.environ.setdefault(key.strip(), value.strip())


_load_env()


class ProviderSearchError(Exception):
    pass


def _post_json(url: str, headers: dict, body: dict, timeout: int = 30) -> dict:
    data = json.dumps(body).encode('utf-8')
    req = urllib.request.Request(url, data=data, headers=headers, method='POST')
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode('utf-8'))
    except urllib.error.HTTPError as exc:
        raise ProviderSearchError(f'HTTP {exc.code}: {exc.reason}') from exc
    except urllib.error.URLError as exc:
        raise ProviderSearchError(f'connection: {exc.reason}') from exc


def _extract_text(response: dict, provider: str) -> str:
    if provider == 'nvidia':
        choices = response.get('choices', [])
        if choices:
            return choices[0].get('message', {}).get('content', '')
    elif provider == 'kilo':
        choices = response.get('choices', [])
        if choices:
            return choices[0].get('message', {}).get('content', '')
    elif provider == 'freeai':
        choices = response.get('choices', [])
        if choices:
            return choices[0].get('message', {}).get('content', '')
    elif provider == 'openrouter':
        choices = response.get('choices', [])
        if choices:
            return choices[0].get('message', {}).get('content', '')
    elif provider == 'gemini':
        candidates = response.get('candidates', [])
        if candidates:
            parts = candidates[0].get('content', {}).get('parts', [])
            return ''.join(p.get('text', '') for p in parts)
    raise ProviderSearchError('no text in provider response')


def _extract_json(text: str) -> dict:
    # Strip markdown code blocks if present
    import re
    text = text.strip()
    # Remove ```json ... ``` or ``` ... ``` wrappers
    text = re.sub(r'^```(?:json)?\s*', '', text, flags=re.MULTILINE)
    text = re.sub(r'\s*```$', '', text, flags=re.MULTILINE)
    text = text.strip()
    start = text.find('{')
    end = text.rfind('}')
    if start < 0 or end < start:
        raise ProviderSearchError('provider returned text rather than structured JSON')
    snippet = text[start:end + 1]
    try:
        return json.loads(snippet)
    except json.JSONDecodeError as exc:
        raise ProviderSearchError(f'provider returned malformed JSON: {exc}') from exc


def search_nvidia(query: str, key: str) -> tuple[dict, dict]:
    raise ProviderSearchError('NVIDIA chat completions not available for this account (function not found). Models endpoint works but chat requires a different NVIDIA NIM function.')


def search_gemini(query: str, key: str) -> tuple[dict, dict]:
    url = f'https://generativelanguage.googleapis.com/v1beta/models/gemini-3.5-flash-lite:generateContent?key={key}'
    body = {
        'contents': [
            {
                'parts': [
                    {
                        'text': 'You are a business research assistant. Return ONE plain JSON object with a "businesses" array. Each entry: name, location, website, phone, email, person, role, linkedin, instagram, size. Every field is null or an object with "value","url","quote". Name is mandatory. Return empty array if no candidates. Do not invent sources. No citation markers outside JSON strings.\n\nQuery: ' + query,
                    },
                ],
            },
        ],
        'generationConfig': {
            'temperature': 0.3,
            'maxOutputTokens': 4096,
        },
    }
    headers = {'Content-Type': 'application/json'}
    response = _post_json(url, headers, body)
    text = _extract_text(response, 'gemini')
    report = _extract_json(text)
    usage = response.get('usageMetadata', {}) if isinstance(response.get('usageMetadata'), dict) else {}
    return report, usage


def search_kilo(query: str, key: str) -> tuple[dict, dict]:
    body = {
        'model': 'kilo-code',
        'messages': [
            {
                'role': 'system',
                'content': 'You are a business research assistant. Return ONE plain JSON object with a "businesses" array. Each entry: name, location, website, phone, email, person, role, linkedin, instagram, size. Every field is null or an object with "value","url","quote". Name is mandatory. Return empty array if no candidates. Do not invent sources. No citation markers outside JSON strings.',
            },
            {
                'role': 'user',
                'content': f'Find real businesses matching: {query}. Return JSON only.',
            },
        ],
        'max_tokens': 4096,
        'temperature': 0.3,
    }
    headers = {
        'Authorization': f'Bearer {key}',
        'Content-Type': 'application/json',
        'Accept': 'application/json',
    }
    response = _post_json('https://ai-gateway.kilo.ai/api/v1/chat/completions', headers, body)
    text = _extract_text(response, 'kilo')
    report = _extract_json(text)
    usage = response.get('usage', {}) if isinstance(response.get('usage'), dict) else {}
    return report, usage


def search_freeai(query: str, key: str) -> tuple[dict, dict]:
    body = {
        'model': 'auto/chat:free',
        'messages': [
            {
                'role': 'system',
                'content': 'You are a business research assistant. Return ONE plain JSON object with a "businesses" array. Each entry: name, location, website, phone, email, person, role, linkedin, instagram, size. Every field is null or an object with "value","url","quote". Name is mandatory. Return empty array if no candidates. Do not invent sources. No citation markers outside JSON strings.',
            },
            {
                'role': 'user',
                'content': f'Find real businesses matching: {query}. Return JSON only.',
            },
        ],
        'max_tokens': 4096,
        'temperature': 0.3,
    }
    headers = {
        'Authorization': f'Bearer {key}',
        'Content-Type': 'application/json',
        'Accept': 'application/json',
    }
    response = _post_json('https://www.freeai.com/api/v1/chat/completions', headers, body)
    text = _extract_text(response, 'freeai')
    report = _extract_json(text)
    usage = response.get('usage', {}) if isinstance(response.get('usage'), dict) else {}
    return report, usage


def search_openrouter(query: str, key: str) -> tuple[dict, dict]:
    body = {
        'model': 'meta-llama/llama-3.1-8b-instruct:free',
        'messages': [
            {
                'role': 'system',
                'content': 'You are a business research assistant. Return ONE plain JSON object with a "businesses" array. Each entry: name, location, website, phone, email, person, role, linkedin, instagram, size. Every field is null or an object with "value","url","quote". Name is mandatory. Return empty array if no candidates. Do not invent sources. No citation markers outside JSON strings.',
            },
            {
                'role': 'user',
                'content': f'Find real businesses matching: {query}. Return JSON only.',
            },
        ],
        'max_tokens': 4096,
        'temperature': 0.3,
    }
    headers = {
        'Authorization': f'Bearer {key}',
        'Content-Type': 'application/json',
        'Accept': 'application/json',
    }
    response = _post_json('https://openrouter.ai/api/v1/chat/completions', headers, body)
    text = _extract_text(response, 'openrouter')
    report = _extract_json(text)
    usage = response.get('usage', {}) if isinstance(response.get('usage'), dict) else {}
    return report, usage


PROVIDERS = {
    'groq': None,  # handled by groq_search module
    'nvidia': search_nvidia,
    'gemini': search_gemini,
    'kilo': search_kilo,
    'freeai': search_freeai,
    'openrouter': search_openrouter,
}

PROVIDER_LABELS = {
    'groq': 'Groq (browser search)',
    'nvidia': 'NVIDIA Nemotron (chat)',
    'gemini': 'Gemini 1.5 Flash (chat)',
    'kilo': 'Kilo Code (chat)',
    'freeai': 'FreeAI (chat)',
    'openrouter': 'OpenRouter (chat)',
}

PROVIDER_KEYS = {
    'nvidia': 'NVIDIA_API_KEY',
    'gemini': 'GEMINI_API_KEY',
    'kilo': 'KILO_API_KEY',
    'groq': 'GROQ_API_KEY',
    'freeai': 'FREEAI_API_KEY',
    'openrouter': 'OPEN_ROUTER_API_KEY',
}
