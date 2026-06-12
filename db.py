"""
Acceso a MySQL.

Abre una conexión por consulta y usa un cursor "streaming" (SSDictCursor)
para no cargar millones de filas en memoria cuando la base es pesada:
solo trae hasta MAX_ROWS_RETURNED filas y luego cierra la conexión.

Nota sobre los tiempos: el tiempo de MySQL que mide la app incluye
abrir la conexión + ejecutar + traer las filas (el costo real de una
petición sin caché). Si quieres comparar contra una conexión "caliente"
(pool persistente), aquí es donde lo cambiarías.
"""

import pymysql
from pymysql.cursors import SSDictCursor

import config


def run_query(sql):
    """Ejecuta `sql` y devuelve (columnas, filas).

    - columnas: lista de nombres en orden.
    - filas: lista de dicts (hasta MAX_ROWS_RETURNED).
    """
    conn = pymysql.connect(
        host=config.MYSQL["host"],
        port=config.MYSQL["port"],
        user=config.MYSQL["user"],
        password=config.MYSQL["password"],
        database=config.MYSQL["database"],
        charset="utf8mb4",
        cursorclass=SSDictCursor,   # streaming: no buffea todo el resultado
    )
    try:
        with conn.cursor() as cur:
            cur.execute(sql)
            if cur.description:  # la consulta devuelve filas (SELECT, SHOW, etc.)
                columns = [d[0] for d in cur.description]
                rows = cur.fetchmany(config.MAX_ROWS_RETURNED)
            else:                # la consulta no devuelve filas
                columns, rows = [], []
        return columns, rows
    finally:
        # Cerrar la conexión también descarta cualquier fila no leída del
        # cursor streaming, evitando errores de "commands out of sync".
        conn.close()
