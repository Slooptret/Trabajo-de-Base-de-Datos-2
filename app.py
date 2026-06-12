"""
App Flask = el "Query Service" del diagrama (flujo UI <-> VIEW DATA).

Flujo de cada consulta:
    1. Mira en Redis (caché).
       - Si la encuentra  -> devuelve el resultado marcando source = "REDIS".
    2. Si no está en Redis -> consulta MySQL,
       guarda el resultado en Redis (TTL = 5 min) y devuelve marcando "MYSQL".

En cada respuesta se incluye:
    - source        : "REDIS" o "MYSQL"
    - elapsed_ms    : cuánto tardó en obtener los datos
    - row_count     : número de filas
    - ttl_remaining : segundos que la data seguirá viva en Redis
"""

import time

from flask import Flask, render_template, request, jsonify

import config
import db
import cache
import benchmark

app = Flask(__name__)


@app.route("/")
def index():
    return render_template(
        "index.html",
        ttl_seconds=config.CACHE_TTL_SECONDS,
        ttl_minutes=round(config.CACHE_TTL_SECONDS / 60, 1),
        database=config.MYSQL["database"],
        read_only=config.READ_ONLY,
        max_rows=config.MAX_ROWS_RETURNED,
    )


def _is_allowed(sql):
    """Si READ_ONLY está activo, solo deja pasar consultas de lectura."""
    if not config.READ_ONLY:
        return True
    if not sql:
        return False
    first_word = sql.lstrip("(").split(None, 1)[0].upper()
    return first_word in config.ALLOWED_STATEMENTS


@app.route("/query", methods=["POST"])
def query():
    sql = (request.get_json(silent=True) or {}).get("sql", "").strip()
    sql = sql.rstrip(";").strip()  # quitar ';' final si lo hay

    if not sql:
        return jsonify({"ok": False, "error": "La consulta está vacía."}), 400

    if not _is_allowed(sql):
        return jsonify({
            "ok": False,
            "error": "Solo se permiten consultas de lectura "
                     "(READ_ONLY=True en config.py).",
        }), 400

    key = cache.make_key(sql)

    # --- 1) Intentar Redis primero ---
    t0 = time.perf_counter()
    try:
        cached = cache.get(key)
    except Exception as e:
        return jsonify({"ok": False, "error": f"No se pudo conectar a Redis: {e}"}), 500

    if cached is not None:
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        return jsonify({
            "ok": True,
            "source": "REDIS",
            "elapsed_ms": round(elapsed_ms, 3),
            "columns": cached["columns"],
            "rows": cached["rows"],
            "row_count": len(cached["rows"]),
            "ttl_remaining": cache.ttl(key),
        })

    # --- 2) No estaba en caché: consultar MySQL ---
    t0 = time.perf_counter()
    try:
        columns, rows = db.run_query(sql)
    except Exception as e:
        return jsonify({"ok": False, "error": f"Error de MySQL: {e}"}), 400
    elapsed_ms = (time.perf_counter() - t0) * 1000.0

    payload = cache.normalize({"columns": columns, "rows": rows})

    # Guardar en Redis para la próxima vez (si Redis falla, igual respondemos)
    try:
        cache.set(key, payload)
    except Exception:
        pass

    return jsonify({
        "ok": True,
        "source": "MYSQL",
        "elapsed_ms": round(elapsed_ms, 3),
        "columns": payload["columns"],
        "rows": payload["rows"],
        "row_count": len(payload["rows"]),
        "ttl_remaining": config.CACHE_TTL_SECONDS,
    })


@app.route("/flush", methods=["POST"])
def flush():
    """Vacía la caché para volver a forzar consultas a MySQL (útil al demostrar)."""
    try:
        deleted = cache.flush()
    except Exception as e:
        return jsonify({"ok": False, "error": f"No se pudo conectar a Redis: {e}"}), 500
    return jsonify({"ok": True, "deleted": deleted})


@app.route("/benchmark", methods=["POST"])
def benchmark_route():
    """Corre la prueba completa (MySQL frío / caliente / Redis) y devuelve
    min, promedio y OPS de cada escenario. Es lo que dispara el botón
    'Reproducir prueba' de la interfaz."""
    data = request.get_json(silent=True) or {}
    sql = (data.get("sql") or "").strip().rstrip(";").strip()
    try:
        n = int(data.get("n", 50))
    except (TypeError, ValueError):
        n = 50
    n = max(1, min(n, 500))  # límite de seguridad

    if not sql:
        return jsonify({"ok": False, "error": "Escribe una consulta para la prueba."}), 400
    if not _is_allowed(sql):
        return jsonify({
            "ok": False,
            "error": "Solo se permiten consultas de lectura "
                     "(READ_ONLY=True en config.py).",
        }), 400

    try:
        result = benchmark.run_benchmark(sql, n)
    except Exception as e:
        return jsonify({"ok": False, "error": f"Error en la prueba: {e}"}), 400

    result["ok"] = True
    return jsonify(result)


@app.route("/health")
def health():
    """Chequeo rápido de Redis y MySQL."""
    redis_ok = cache.ping()
    try:
        db.run_query("SELECT 1")
        mysql_ok = True
    except Exception:
        mysql_ok = False
    return jsonify({"redis": redis_ok, "mysql": mysql_ok})


if __name__ == "__main__":
    print(f"  UI en:  http://{config.APP_HOST}:{config.APP_PORT}")
    print(f"  MySQL:  {config.MYSQL['host']}:{config.MYSQL['port']} / db={config.MYSQL['database']}")
    print(f"  Redis:  {config.REDIS['host']}:{config.REDIS['port']}  (TTL={config.CACHE_TTL_SECONDS}s)")
    app.run(host=config.APP_HOST, port=config.APP_PORT, debug=True, threaded=True)