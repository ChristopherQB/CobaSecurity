"""Acceso local para el equipo del plantel, mediante sesiones revocables en PostgreSQL."""
import hashlib
import os
import secrets
import threading
import time
from collections import deque
from urllib.parse import urlsplit

from flask import request
from werkzeug.security import check_password_hash, generate_password_hash

import pg_store as store

LOCAL_AUTH = os.environ.get('ZENKAY_LOCAL_AUTH') == '1'
COOKIE_NAME = 'zenkay_local'
SESSION_SECONDS = 8 * 60 * 60
LOCAL_HOSTS = {'127.0.0.1', 'localhost', '::1'}
LAN_ORIGIN = os.environ.get('ZENKAY_LAN_ORIGIN', '').strip().rstrip('/') if LOCAL_AUTH else ''
if LAN_ORIGIN:
    url = urlsplit(LAN_ORIGIN)
    if url.scheme != 'https' or not url.hostname or url.username or url.password or url.path or url.query or url.fragment:
        raise ValueError('ZENKAY_LAN_ORIGIN debe ser un origen HTTPS, sin ruta ni credenciales.')
LOCAL_ORIGINS = {LAN_ORIGIN} if LAN_ORIGIN else {'http://127.0.0.1:9002', 'http://localhost:9002'}
_attempts = deque()
_attempts_lock = threading.Lock()
_dummy_hash = generate_password_hash(secrets.token_urlsafe(24), method='scrypt:32768:8:3') if LOCAL_AUTH else None


def is_loopback_request():
    return request.remote_addr in {'127.0.0.1', '::1'} and urlsplit(request.host_url).hostname in LOCAL_HOSTS


def from_local_web():
    return is_loopback_request() and request.headers.get('Origin') in LOCAL_ORIGINS


def local_identity():
    if not LOCAL_AUTH or not is_loopback_request():
        return None
    if request.method not in ('GET', 'HEAD', 'OPTIONS') and not from_local_web():
        return None
    return resolve_local_token(request.cookies.get(COOKIE_NAME, ''))


def resolve_local_token(token):
    if len(token) != 43:
        return None
    with store.connection() as con:
        row = con.execute("""SELECT u.uid,u.role,u.school_id,a.username FROM local_sessions s
            JOIN local_accounts a ON a.uid=s.uid JOIN users u ON u.uid=a.uid
            WHERE s.token_hash=%s AND s.expires_at>now() AND u.active AND u.school_id=%s""",
            (_hash_token(token), store.SCHOOL_ID)).fetchone()
    if not row:
        return None
    return ({'uid': row['uid'], 'email': row['username']},
            {'active': True, 'role': row['role'], 'schoolId': row['school_id']})


def allow_attempt():
    now = time.monotonic()
    with _attempts_lock:
        while _attempts and _attempts[0] <= now - 60:
            _attempts.popleft()
        if len(_attempts) >= 12:
            return False
        _attempts.append(now)
        return True


def login(username, password):
    with store.connection() as con:
        row = con.execute("""SELECT a.uid,a.password_hash FROM local_accounts a JOIN users u ON u.uid=a.uid
            WHERE a.username=%s AND u.active AND u.school_id=%s""", (username, store.SCHOOL_ID)).fetchone()
    valid = check_password_hash(row['password_hash'] if row else _dummy_hash, password)
    if not row or not valid:
        return None
    token = secrets.token_urlsafe(32)
    with store.transaction() as con:
        con.execute('DELETE FROM local_sessions WHERE expires_at <= now() OR token_hash=%s',
                    (_hash_token(request.cookies.get(COOKIE_NAME, '')),))
        created = con.execute("""INSERT INTO local_sessions(token_hash,uid,expires_at)
            SELECT %s,a.uid,now()+(%s * interval '1 second') FROM local_accounts a JOIN users u ON u.uid=a.uid
            WHERE a.uid=%s AND a.password_hash=%s AND u.active AND u.school_id=%s
            FOR SHARE OF a,u""", (_hash_token(token), SESSION_SECONDS, row['uid'], row['password_hash'],
                                  store.SCHOOL_ID)).rowcount
    return token if created else None


def logout():
    token = request.cookies.get(COOKIE_NAME, '')
    if len(token) == 43:
        with store.transaction() as con:
            con.execute('DELETE FROM local_sessions WHERE token_hash=%s', (_hash_token(token),))


def _hash_token(token):
    return hashlib.sha256(token.encode()).hexdigest()
