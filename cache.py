"""
Capa de caché sobre Redis.

- La "llave" de cada consulta es el hash MD5 de la consulta normalizada
  (sin espacios extra, en minúsculas), con un prefijo configurable.
- El valor se guarda como JSON. Como MySQL devuelve fechas, Decimal, bytes,
  etc. (que JSON no entiende), usamos un encoder que los convierte a texto.
- Cada valor expira solo a los CACHE_TTL_SECONDS segundos (TTL de Redis).
"""

import json
import hashlib
import datetime
import decimal

import redis

import config

# Cliente único y reutilizable (conexión "caliente").
_client = redis.Redis(
    host=config.REDIS["host"],
    port=config.REDIS["port"],
    db=config.REDIS["db"],
    password=config.REDIS["password"],
    decode_responses=True,
)


class _Encoder(json.JSONEncoder):
    """Convierte tipos de MySQL que JSON no soporta de forma nativa."""
    def default(self, o):
        if isinstance(o, (datetime.datetime, datetime.date, datetime.time)):
            return o.isoformat()
        if isinstance(o, datetime.timedelta):
            return str(o)
        if isinstance(o, decimal.Decimal):
            return float(o)
        if isinstance(o, (bytes, bytearray)):
            return o.decode("utf-8", errors="replace")
        return super().default(o)


def make_key(sql):
    """Genera la llave de Redis para una consulta dada."""
    normalized = " ".join(sql.strip().lower().split())
    digest = hashlib.md5(normalized.encode("utf-8")).hexdigest()
    return config.CACHE_PREFIX + digest


def normalize(payload):
    """Pasa el payload por el encoder para dejar tipos 'limpios' (str/num).

    Así la respuesta desde MySQL y la respuesta desde Redis tienen
    exactamente el mismo formato.
    """
    return json.loads(json.dumps(payload, cls=_Encoder))


def get(key):
    """Devuelve el payload cacheado (dict) o None si no existe / expiró."""
    raw = _client.get(key)
    return json.loads(raw) if raw is not None else None


def set(key, payload):
    """Guarda el payload con expiración automática a los CACHE_TTL_SECONDS."""
    _client.set(key, json.dumps(payload, cls=_Encoder), ex=config.CACHE_TTL_SECONDS)


def ttl(key):
    """Segundos que le quedan a la llave antes de expirar."""
    return _client.ttl(key)


def flush():
    """Borra todas las llaves de caché creadas por esta app. Devuelve cuántas."""
    keys = list(_client.scan_iter(match=config.CACHE_PREFIX + "*"))
    if keys:
        _client.delete(*keys)
    return len(keys)


def ping():
    """True si Redis responde."""
    try:
        return _client.ping()
    except Exception:
        return False
