"""Server-only OpenAI-compatible transport. Never surface credentials or raw HTTP errors."""
import asyncio
import ipaddress
import os
import socket
from pathlib import Path
from urllib.parse import urlparse
import httpx


PROXY_DNS_RANGES = (ipaddress.ip_network('198.18.0.0/15'), ipaddress.ip_network('2001:2::/48'))


class ModelError(Exception):
    pass


def compatible_url(value):
    url = httpx.URL(value)
    if (url.scheme != 'https' or not url.host or url.userinfo or '?' in value or '#' in value
            or url.path.rstrip('/').endswith('/chat/completions')):
        raise ValueError('请填写 HTTPS API 根地址，例如 https://provider.example/v1')
    return str(url).rstrip('/')


async def public_model_address(url):
    # Pin the checked address for the connection, while verifying TLS against the original host.
    hostname = url.raw_host.decode('ascii')
    try:
        records = await asyncio.wait_for(asyncio.get_running_loop().getaddrinfo(
            hostname, url.port or 443, type=socket.SOCK_STREAM), timeout=4)
        addresses = list(dict.fromkeys(ipaddress.ip_address(row[4][0]) for row in records))
    except (OSError, ValueError, TimeoutError):
        raise ModelError('无法解析模型服务地址') from None
    if any(ip in network for ip in addresses for network in PROXY_DNS_RANGES):
        raise ModelError('域名解析到了代理使用的保留地址。新增模型地址需要解析到真实公网 IP，请调整该域名的代理 DNS 设置')
    for ip in addresses:
        if (not ip.is_global or ip.is_multicast or ip.is_reserved
                or getattr(ip, 'ipv4_mapped', None) or getattr(ip, 'sixtofour', None) or getattr(ip, 'teredo', None)):
            raise ModelError('自定义模型只允许访问公网 HTTPS 地址')
    if not addresses:
        raise ModelError('未找到模型服务地址')
    address = next((ip for ip in addresses if ip.version == 4), addresses[0])
    return url.copy_with(host=str(address)), hostname


def environment_settings():
    values = {}
    path = Path(__file__).resolve().parents[1] / '.env'
    if path.exists():
        for line in path.read_text(encoding='utf-8-sig').splitlines():
            if line.strip() and not line.lstrip().startswith('#') and '=' in line:
                key, value = line.split('=', 1)
                values[key.strip()] = value.strip().strip('"').strip("'")
    return {'base_url': os.environ.get('LLM_BASE_URL', values.get('LLM_BASE_URL', '')),
            'api_key': os.environ.get('LLM_API_KEY', values.get('LLM_API_KEY', '')),
            'model': os.environ.get('LLM_MODEL', values.get('LLM_MODEL', '')), 'disable_thinking': True}


class ModelClient:
    def __init__(self, settings=None):
        self.custom = settings is not None
        environment = environment_settings()
        if settings is None:
            settings = environment
        self.base = settings['base_url'].rstrip('/')
        self.key = settings['api_key']
        self.model = settings['model']
        self.disable_thinking = settings.get('disable_thinking', False)
        self.configured = bool(self.key and self.model and urlparse(self.base).scheme == 'https')
        self.requires_public_address = self.custom
        if self.custom:
            # Only the exact root configured by the server operator can use the trusted transport.
            try:
                self.requires_public_address = compatible_url(self.base) != compatible_url(environment['base_url'])
            except (ValueError, httpx.InvalidURL):
                pass

    async def complete(self, messages, tools, *, tool_choice='auto', timeout=35, max_tokens=1800):
        if not self.configured:
            raise ModelError('模型尚未配置，请检查后端本地配置')
        payload = {'model': self.model, 'messages': messages, 'tools': tools,
                   'tool_choice': tool_choice, 'temperature': 0.1, 'max_tokens': max_tokens}
        if self.disable_thinking:
            payload['enable_thinking'] = False
        url = self.base + '/chat/completions'
        headers = {'Authorization': 'Bearer ' + self.key}
        extensions = {}
        try:
            if self.requires_public_address:
                original = httpx.URL(url)
                url, hostname = await public_model_address(original)
                headers['Host'] = original.netloc.decode('ascii')
                extensions['sni_hostname'] = hostname
            async with httpx.AsyncClient(timeout=timeout, follow_redirects=False, trust_env=not self.requires_public_address) as client:
                response = await client.post(url, headers=headers, json=payload, extensions=extensions)
            if response.status_code != 200:
                raise ModelError(f'模型服务返回 HTTP {response.status_code}，请检查配置、权限或额度')
            data = response.json()
            message = data['choices'][0]['message']
            if not isinstance(message, dict):
                raise ValueError('Invalid model message')
            # Do not retain reasoning_content, provider extras or HTTP bodies.
            return {'role': 'assistant', 'content': message.get('content'),
                    **({'tool_calls': message['tool_calls']} if message.get('tool_calls') else {})}, data.get('usage') or {}
        except (httpx.HTTPError, ValueError, KeyError, IndexError, TypeError) as exc:
            raise ModelError('模型连接超时、网络异常或响应格式不正确，可重试或切换规则模式') from None
