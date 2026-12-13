import base64
import hashlib
import hmac
import os
import time
from runtime.validation import require, Problem
from runtime.codec import encode, decode

ROLES = ('viewer', 'operator', 'admin')


def pack(data):
    return base64.urlsafe_b64encode(data).rstrip(b'=').decode('ascii')


def signature(header, payload):
    key = os.getenv('SIGNING_KEY', 'replace-for-deployment').encode()
    return pack(hmac.new(key, f'{header}.{payload}'.encode(), hashlib.sha256).digest())


def login(role, password):
    require(role in ROLES and isinstance(password, str), 'invalid_login', status=401)
    secret = os.getenv(role.upper() + '_PASSWORD', role + '-demo')
    require(hmac.compare_digest(secret.encode(), password.encode()), 'invalid_login', status=401)
    header = pack(encode({'alg': 'HS256', 'typ': 'JWT'}).encode())
    payload = pack(encode({'sub': role, 'exp': int(time.time()) + 3600}).encode())
    return f'{header}.{payload}.{signature(header, payload)}'


def identity(header):
    try:
        scheme, token = header.split(' ', 1)
        prefix, payload, digest = token.split('.')
        if scheme != 'Bearer' or not hmac.compare_digest(signature(prefix, payload), digest):
            raise ValueError
        claims = decode(base64.urlsafe_b64decode(payload + '=' * (-len(payload) % 4)))
        if claims['exp'] > time.time() and claims['sub'] in ROLES:
            return claims['sub']
    except (ValueError, TypeError, KeyError):
        pass
    raise Problem('login_required', status=401)
