"""One private Hermes operation. Only the credential reader runs in the saved account home."""
import json
import os
from pathlib import Path
import sys

BASES = {
    'openai-api': 'https://api.openai.com/v1',
    'openai-codex': 'https://chatgpt.com/backend-api/codex',
    'anthropic': 'https://api.anthropic.com',
}
IDENTITY = (
    'You are Jarvis, a composed personal assistant. Give a concise direct answer in natural '
    'spoken language unless detail is requested. This conversation has no device, file, '
    'web search, or saved memory access. Never claim an action or live lookup.'
)


def credential(provider):
    from agent.credential_pool import load_pool
    entry = load_pool(provider).select()
    if not entry or entry.label != 'Jarvis' or not entry.runtime_api_key:
        raise ValueError
    if entry.base_url and entry.base_url.rstrip('/') not in (BASES[provider], BASES[provider] + '/v1'):
        raise ValueError
    return {'key': entry.runtime_api_key, 'account': entry.id}


def catalog(provider, key):
    import httpx
    base = BASES[provider]
    with httpx.Client(timeout=12, trust_env=False, follow_redirects=False) as client:
        if provider == 'openai-codex':
            from agent.codex_headers import codex_account_headers
            from agent.model_metadata import fetch_codex_catalog_entries
            headers = {'Authorization': 'Bearer ' + key, **codex_account_headers(key)}
            entries, _ = fetch_codex_catalog_entries(lambda url: client.get(url, headers=headers), base)
            return [item.get('slug') for item in entries
                    if str(item.get('visibility', '')).lower() not in ('hide', 'hidden')]
        if provider == 'anthropic':
            response = client.get(base + '/v1/models?limit=1000', headers={
                'x-api-key': key, 'anthropic-version': '2023-06-01'})
        else:
            response = client.get(base + '/models', headers={'Authorization': 'Bearer ' + key})
        response.raise_for_status()
        return [row['id'] for row in response.json()['data'] if row.get('lifecycle') != 'retired']


def reply(provider, key, model, text, history):
    from hermes_cli.runtime_provider import resolve_runtime_provider
    from run_agent import AIAgent

    base = BASES[provider]
    runtime = resolve_runtime_provider(requested=provider, explicit_api_key=key,
                                       explicit_base_url=base, target_model=model)
    if runtime['provider'] != provider or runtime['base_url'].rstrip('/') != base:
        raise ValueError
    agent = AIAgent(
        model=model, provider=provider, base_url=base, api_key=key, api_mode=runtime['api_mode'],
        enabled_toolsets=['no_mcp'], skip_context_files=True, skip_memory=True,
        skip_background_review=True, save_trajectories=False, quiet_mode=True,
        fallback_model={}, max_iterations=2, max_tokens=1536, run_budget_seconds=95,
    )
    if (agent.tools or agent.valid_tool_names or agent.provider != provider or agent.model != model
            or agent.base_url.rstrip('/') != base):
        raise ValueError
    result = agent.run_conversation(user_message=text, system_message=IDENTITY, conversation_history=history)
    answer = result.get('final_response')
    if (result.get('failed') or result.get('interrupted') or result.get('error')
            or result.get('completed') is False or not isinstance(answer, str)
            or not answer.strip() or key in answer):
        raise ValueError
    return answer.strip()


def main():
    os.umask(0o077)
    # Keep native library output, exceptions and provider diagnostics off the JSON pipe.
    with os.fdopen(os.dup(1), 'w') as output:
        os.dup2(2, 1)
        data = json.load(sys.stdin)
        operation = data.pop('operation')
        if operation == 'reply':
            Path('SOUL.md').write_text(IDENTITY)
        result = {'credential': credential, 'catalog': catalog, 'reply': reply}[operation](**data)
        json.dump(result, output)


if __name__ == '__main__':
    main()
