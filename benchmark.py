# -*- coding: utf-8 -*-
"""
benchmark.py — mide los tres escenarios del informe de rendimiento:

    1) MySQL 1.ª lectura (fría)      -> conexión nueva, primera ejecución
    2) MySQL 2.ª lectura (caliente)  -> N ejecuciones con el buffer pool ya cargado
    3) Redis (caché en memoria)      -> N lecturas del resultado cacheado

Se usa de dos formas (misma lógica en ambas):

  - Por consola:        python benchmark.py
  - Desde la app:       app.py importa run_benchmark() y la expone en el
                        botón "Reproducir prueba" de la interfaz.

Reutiliza tu config.py (mismas credenciales y puertos) y cache.py
(misma forma de llave y serialización que la app).
"""

import time
import statistics

import pymysql
from pymysql.cursors import DictCursor

import config
import cache

# =============================== AJUSTES ===============================
N = 100  # iteraciones por escenario al correr por consola

QUERIES = [
    ("Agregacion pesada", "SELECT AVG(salary) AS promedio, COUNT(*) AS filas FROM salaries"),
    # ("JOIN", "SELECT d.dept_name, COUNT(*) FROM dept_emp de JOIN departments d ON d.dept_no=de.dept_no GROUP BY d.dept_name"),
    # ("Liviana", "SELECT * FROM employees LIMIT 100"),
]
# ======================================================================


def _mysql_conn():
    return pymysql.connect(
        host=config.MYSQL["host"], port=config.MYSQL["port"],
        user=config.MYSQL["user"], password=config.MYSQL["password"],
        database=config.MYSQL["database"], charset="utf8mb4",
        cursorclass=DictCursor,
    )


def _time_mysql_once(conn, sql):
    """Ejecuta la consulta y devuelve el tiempo en ms (ejecución + fetch)."""
    t0 = time.perf_counter()
    with conn.cursor() as cur:
        cur.execute(sql)
        if cur.description:
            cur.fetchmany(config.MAX_ROWS_RETURNED)
    return (time.perf_counter() - t0) * 1000.0


def _fetch_rows(conn, sql):
    with conn.cursor() as cur:
        cur.execute(sql)
        cols = [d[0] for d in cur.description] if cur.description else []
        rows = cur.fetchmany(config.MAX_ROWS_RETURNED) if cur.description else []
    return cols, rows


def _ops(avg_ms):
    return 1000.0 / avg_ms if avg_ms > 0 else 0.0


def run_benchmark(sql, n=N):
    """Corre los 3 escenarios y devuelve un dict con min/avg/OPS de cada uno.

    Esta es la función que también usa la app (endpoint /benchmark).
    """
    sql = sql.strip().rstrip(";").strip()

    # 1) MySQL FRÍO
    conn = _mysql_conn()
    cold = _time_mysql_once(conn, sql)
    # 2) MySQL CALIENTE
    warm = [_time_mysql_once(conn, sql) for _ in range(n)]
    cols, rows = _fetch_rows(conn, sql)
    conn.close()
    warm_min, warm_avg = min(warm), statistics.mean(warm)

    # 3) REDIS (mismo camino que la app: set una vez, get N veces)
    key = cache.make_key(sql) + ":bench"
    cache.set(key, cache.normalize({"columns": cols, "rows": rows}))
    rds = []
    for _ in range(n):
        t0 = time.perf_counter()
        cache.get(key)
        rds.append((time.perf_counter() - t0) * 1000.0)
    rds_min, rds_avg = min(rds), statistics.mean(rds)

    return {
        "sql": sql,
        "n": n,
        "scenarios": {
            "mysql_cold": {"min": round(cold, 3), "avg": round(cold, 3), "ops": round(_ops(cold))},
            "mysql_warm": {"min": round(warm_min, 3), "avg": round(warm_avg, 3), "ops": round(_ops(warm_avg))},
            "redis": {"min": round(rds_min, 3), "avg": round(rds_avg, 3), "ops": round(_ops(rds_avg))},
        },
        "improvement": {
            "redis_vs_warm_x": round(warm_avg / rds_avg) if rds_avg else None,
            "redis_vs_warm_pct": round((1 - rds_avg / warm_avg) * 100, 1) if warm_avg else None,
            "redis_vs_cold_x": round(cold / rds_avg) if rds_avg else None,
        },
    }


def _print(label, r):
    s = r["scenarios"]
    print("=" * 70)
    print(label)
    print("Consulta:", r["sql"])
    print("\n--- Pega estos valores en la tabla del informe ---")
    print("                          Tiempo Mínimo   Tiempo Medio   OPS")
    print("MySQL (Primera Lectura):  %9.3f ms   %9.3f ms   %9d ops/s" % (s["mysql_cold"]["min"], s["mysql_cold"]["avg"], s["mysql_cold"]["ops"]))
    print("MySQL (Segunda Lectura):  %9.3f ms   %9.3f ms   %9d ops/s" % (s["mysql_warm"]["min"], s["mysql_warm"]["avg"], s["mysql_warm"]["ops"]))
    print("Redis (Caché en Memoria): %9.3f ms   %9.3f ms   %9d ops/s" % (s["redis"]["min"], s["redis"]["avg"], s["redis"]["ops"]))
    imp = r["improvement"]
    print("\nImpacto en la latencia (sección 6):")
    print("  Redis vs MySQL caliente: ~%s%% menos tiempo (unas %s× más rápido)" % (imp["redis_vs_warm_pct"], imp["redis_vs_warm_x"]))
    print("  Redis vs MySQL frío:     unas %s× más rápido" % imp["redis_vs_cold_x"])


if __name__ == "__main__":
    print("N = %d iteraciones por escenario\n" % N)
    for label, sql in QUERIES:
        try:
            _print(label, run_benchmark(sql, N))
        except Exception as e:
            print("ERROR en '%s': %s" % (label, e))
    print("=" * 70)
    print("Nota: 'fría' = primera ejecución con conexión nueva. El estado")
    print("totalmente frío (buffer pool vacío) requeriría reiniciar MySQL.")