"""Phase 0 capability probe: can each provider emit a valid tool call?

Standalone stdlib script. Reads keys from a local .env passed via --env-file.
Never prints credentials or full provider bodies. No retries, no fallback.
"""
import argparse
import json
import os
import time
import urllib.error
import urllib.request
from pathlib import Path

WEATHER_TOOL = {
    'name': 'get_weather',
    'description': 'Get the current weather for a city.',
    'parameters': {
        'type': 'object',
        'properties': {'city': {'type': 'string', 'description': 'City name'}},
        'required': ['city'],
    },
}

TOOL_PROMPT = (
    'Use the get_weather tool to check the current weather in Mumbai. '
    'Do not answer without calling the tool.'
)

ACTION_PROMPT = (
    'You are a discovery agent. Reply with ONE JSON object and nothing else. '
    'Schema: {"tool":"search_public","args":{"query":"<string>"}}. '
    'Available tool: search_public finds real businesses on the web. '
    'User request: find dental clinics in Mumbai. '
    'You must call search_public.'
)

PROVIDERS = {
    'groq': {
        'kind': 'openai',
        'url': 'https://api.groq.com/openai/v1/chat/completions',
        'model': 'openai/gpt-oss-20b',
        'key_env': 'GROQ_API_KEY',
    },
    'gemini': {
        'kind': 'gemini',
        'url': 'https://generativelanguage.googleapis.com/v1beta/models/gemini-3.5-flash-lite:generateContent',
        'model': 'gemini-3.5-flash-lite',
        'key_env': 'GEMINI_API_KEY',
    },
    'nvidia': {
        'kind': 'openai',
        'url': 'https://integrate.api.nvidia.com/v1/chat/completions',
        'model': None,  # discovered from /v1/models
        'models_url': 'https://integrate.api.nvidia.com/v1/models',
        'key_env': 'NVIDIA_API_KEY',
    },
    'openrouter': {
        'kind': 'openai',
        'url': 'https://openrouter.ai/api/v1/chat/completions',
        'model': 'z-ai/glm-5.3:free',
        'key_env': 'OPEN_ROUTER_API_KEY',
    },
    'freeai': {
        'kind': 'openai',
        'url': 'https://www.freeai.com/api/v1/chat/completions',
        'model': 'auto/chat:free',
        'key_env': 'FREEAI_API_KEY',
    },
    'kilo': {
        'kind': 'openai',
        'url': 'https://ai-gateway.kilo.ai/api/v1/chat/completions',
        'model': 'kilo-code',
        'key_env': 'KILO_API_KEY',
    },
}


def load_env(path):
    env = {}
    for line in Path(path).read_text(encoding='utf-8').splitlines():
        line = line.strip()
        if not line or line.startswith('#') or '=' not in line:
            continue
        key, _, value = line.partition('=')
        env[key.strip()] = value.strip()
    return env


def post_json(url, headers, body, timeout=60):
    data = json.dumps(body).encode('utf-8')
    headers = {'User-Agent': 'vsph-agent-runtime-phase0/0.1', **headers}
    req = urllib.request.Request(url, data=data, headers=headers, method='POST')
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.status, json.loads(resp.read().decode('utf-8'))
    except urllib.error.HTTPError as exc:
        detail = ''
        try:
            detail = exc.read().decode('utf-8', 'replace')[:200]
        except Exception:
            pass
        return exc.code, {'_error': f'HTTP {exc.code}: {exc.reason} {detail}'.strip()}
    except urllib.error.URLError as exc:
        return 0, {'_error': f'connection: {exc.reason}'}
    except Exception as exc:
        return 0, {'_error': f'{type(exc).__name__}: {exc}'}


def discover_nvidia_model(key):
    req = urllib.request.Request(
        PROVIDERS['nvidia']['models_url'],
        headers={'Authorization': f'Bearer {key}'},
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            data = json.loads(resp.read().decode('utf-8'))
    except Exception as exc:
        return None, f'models lookup failed: {type(exc).__name__}: {exc}'
    ids = [m.get('id') for m in data.get('data', []) if m.get('id')]
    if not ids:
        return None, 'no models returned'
    for preferred in ('nvidia/nemotron-3-super-120b-a12b', 'nvidia/nemotron-3.5-super-vl-120b-a12b'):
        if preferred in ids:
            return preferred, f'{len(ids)} models; picked {preferred}'
    nemotron = [i for i in ids if 'nemotron' in i.lower()]
    pick = (nemotron or ids)[0]
    return pick, f'{len(ids)} models; picked {pick}'


def parse_openai_tool_calls(response):
    try:
        message = response['choices'][0]['message']
    except (KeyError, IndexError, TypeError):
        return []
    calls = []
    for call in message.get('tool_calls') or []:
        fn = call.get('function') or {}
        args = fn.get('arguments')
        if isinstance(args, str):
            try:
                args = json.loads(args)
            except json.JSONDecodeError:
                args = None
        calls.append({'name': fn.get('name'), 'args': args})
    return calls


def parse_gemini_tool_calls(response):
    try:
        parts = response['candidates'][0]['content']['parts']
    except (KeyError, IndexError, TypeError):
        return []
    calls = []
    for part in parts:
        fc = part.get('functionCall')
        if isinstance(fc, dict):
            calls.append({'name': fc.get('name'), 'args': fc.get('args')})
    return calls


def extract_text(kind, response):
    if kind == 'gemini':
        try:
            parts = response['candidates'][0]['content']['parts']
            return ''.join(p.get('text', '') for p in parts if isinstance(p.get('text'), str))
        except (KeyError, IndexError, TypeError):
            return ''
    try:
        return response['choices'][0]['message'].get('content') or ''
    except (KeyError, IndexError, TypeError):
        return ''


def parse_action_json(text):
    text = text.strip()
    if text.startswith('```'):
        text = text.split('\n', 1)[-1]
        if text.endswith('```'):
            text = text[:-3]
    start, end = text.find('{'), text.rfind('}')
    if start < 0 or end < start:
        return None, 'no JSON object'
    try:
        obj = json.loads(text[start:end + 1])
    except json.JSONDecodeError as exc:
        return None, f'malformed JSON: {exc}'
    if not isinstance(obj, dict):
        return None, 'not an object'
    return obj, None


def test_tool_call(name, cfg, key):
    kind = cfg['kind']
    if kind == 'gemini':
        body = {
            'contents': [{'role': 'user', 'parts': [{'text': TOOL_PROMPT}]}],
            'tools': [{'functionDeclarations': [{
                'name': WEATHER_TOOL['name'],
                'description': WEATHER_TOOL['description'],
                'parameters': WEATHER_TOOL['parameters'],
            }]}],
            'generationConfig': {'temperature': 0, 'maxOutputTokens': 512},
        }
        url = cfg['url'] + f'?key={key}'
        headers = {'Content-Type': 'application/json'}
    else:
        body = {
            'model': cfg['model'],
            'messages': [{'role': 'user', 'content': TOOL_PROMPT}],
            'tools': [{'type': 'function', 'function': WEATHER_TOOL}],
            'tool_choice': 'auto',
            'max_tokens': 512,
            'temperature': 0,
        }
        url = cfg['url']
        headers = {'Content-Type': 'application/json', 'Authorization': f'Bearer {key}'}
    start = time.perf_counter()
    status, response = post_json(url, headers, body)
    elapsed = round(time.perf_counter() - start, 2)
    if '_error' in response:
        return {'status': 'error', 'http': status, 'seconds': elapsed, 'detail': response['_error'][:220]}
    calls = parse_gemini_tool_calls(response) if kind == 'gemini' else parse_openai_tool_calls(response)
    if not calls:
        text = extract_text(kind, response)[:120].replace('\n', ' ')
        return {'status': 'no_tool_call', 'http': status, 'seconds': elapsed, 'detail': f'text={text!r}'}
    first = calls[0]
    valid = first.get('name') == 'get_weather' and isinstance(first.get('args'), dict) and bool(first['args'].get('city'))
    return {
        'status': 'tool_call_valid' if valid else 'tool_call_invalid',
        'http': status,
        'seconds': elapsed,
        'detail': json.dumps(calls)[:220],
    }


def test_action_fallback(name, cfg, key):
    kind = cfg['kind']
    if kind == 'gemini':
        body = {
            'contents': [{'role': 'user', 'parts': [{'text': ACTION_PROMPT}]}],
            'generationConfig': {'temperature': 0, 'maxOutputTokens': 512},
        }
        url = cfg['url'] + f'?key={key}'
        headers = {'Content-Type': 'application/json'}
    else:
        body = {
            'model': cfg['model'],
            'messages': [{'role': 'user', 'content': ACTION_PROMPT}],
            'max_tokens': 512,
            'temperature': 0,
        }
        url = cfg['url']
        headers = {'Content-Type': 'application/json', 'Authorization': f'Bearer {key}'}
    start = time.perf_counter()
    status, response = post_json(url, headers, body)
    elapsed = round(time.perf_counter() - start, 2)
    if '_error' in response:
        return {'status': 'error', 'http': status, 'seconds': elapsed, 'detail': response['_error'][:220]}
    text = extract_text(kind, response)
    obj, err = parse_action_json(text)
    if err:
        return {'status': 'invalid_action', 'http': status, 'seconds': elapsed, 'detail': f'{err}; text={text[:120]!r}'}
    valid = obj.get('tool') == 'search_public' and isinstance(obj.get('args'), dict) and bool(obj['args'].get('query'))
    return {
        'status': 'action_valid' if valid else 'action_invalid',
        'http': status,
        'seconds': elapsed,
        'detail': json.dumps(obj)[:220],
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--env-file', required=True)
    parser.add_argument('--providers', default=','.join(PROVIDERS))
    parser.add_argument('--json-out', default='')
    args = parser.parse_args()
    env = load_env(args.env_file)
    results = {}
    for name in [p.strip() for p in args.providers.split(',') if p.strip()]:
        cfg = dict(PROVIDERS[name])
        key = env.get(cfg['key_env']) or os.environ.get(cfg['key_env'])
        if not key:
            results[name] = {'model': cfg['model'], 'tool': {'status': 'skipped', 'detail': f'missing {cfg["key_env"]}'}, 'action': {'status': 'skipped'}}
            print(f'{name:11} SKIP missing {cfg["key_env"]}')
            continue
        note = ''
        if cfg['model'] is None and name == 'nvidia':
            cfg['model'], note = discover_nvidia_model(key)
            if not cfg['model']:
                results[name] = {'model': None, 'tool': {'status': 'error', 'detail': note}, 'action': {'status': 'skipped'}}
                print(f'{name:11} ERROR {note}')
                continue
        tool_res = test_tool_call(name, cfg, key)
        action_res = test_action_fallback(name, cfg, key)
        results[name] = {'model': cfg['model'], 'note': note, 'tool': tool_res, 'action': action_res}
        print(f'{name:11} model={cfg["model"]}')
        print(f'  native tool : {tool_res["status"]:18} {tool_res.get("seconds","")}s  {tool_res.get("detail","")}')
        print(f'  json action : {action_res["status"]:18} {action_res.get("seconds","")}s  {action_res.get("detail","")}')
    if args.json_out:
        Path(args.json_out).write_text(json.dumps(results, indent=2), encoding='utf-8')
        print(f'\nWrote {args.json_out}')


if __name__ == '__main__':
    main()
