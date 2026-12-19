"""ASGI test clients have no real TCP connection or desktop."""
from unittest.mock import patch


async def sign_in(client):
    headers = {'origin': str(client.base_url).rstrip('/'), 'sec-fetch-site': 'same-origin'}
    with patch('app.local_login.owns_loopback_socket', return_value=True), \
            patch('app.local_login.ask_desktop', return_value=True):
        result = await client.post('/api/auth/login', headers=headers,
                                   json={'method': 'request', 'reference': '0123ABCD'})
    result.raise_for_status()
    return result
