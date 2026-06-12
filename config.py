# =====================================================================
#  CONFIGURACIÓN CENTRAL
#  ---------------------------------------------------------------
#  Aquí está TODO lo que puedes cambiar: credenciales, puertos,
#  tiempo de vida de la caché, límites, modo de seguridad, etc.
#  (Los colores y textos de la interfaz están en templates/index.html)
# =====================================================================

# ---------------------------------------------------------------------
#  MySQL  (tu "Query Database" del diagrama, corriendo en Docker)
# ---------------------------------------------------------------------
MYSQL = {
    "host": "127.0.0.1",     # si MySQL está en Docker en tu misma máquina, déjalo así
    "port": 3305,            # puerto por defecto de MySQL
    "user": "root",          # <-- pon tu usuario
    "password": "1234567890",      # <-- pon tu contraseña
    "database": "employees", # <-- la base con la que trabajas ahora
}

# ---------------------------------------------------------------------
#  Redis  (la caché)
# ---------------------------------------------------------------------
REDIS = {
    "host": "127.0.0.1",     # Redis en Docker en tu misma máquina
    "port": 6379,            # puerto por defecto de Redis
    "db": 0,
    "password": None,        # pon la contraseña si tu Redis la tiene
}

# ---------------------------------------------------------------------
#  Comportamiento de la caché
# ---------------------------------------------------------------------
CACHE_TTL_SECONDS = 300          # <-- duración de la data en Redis. 300 = 5 minutos
CACHE_PREFIX = "sqlcache:"       # prefijo de las llaves guardadas en Redis

# ---------------------------------------------------------------------
#  Seguridad / modo solo-lectura
#  Como el experimento sigue el flujo UI <-> VIEW DATA (solo lectura),
#  por defecto solo se permiten consultas que leen datos.
#  Pon READ_ONLY = False si quieres permitir cualquier sentencia.
# ---------------------------------------------------------------------
READ_ONLY = True
ALLOWED_STATEMENTS = ("SELECT", "SHOW", "DESCRIBE", "DESC", "EXPLAIN", "WITH")

# ---------------------------------------------------------------------
#  Límites de la interfaz
# ---------------------------------------------------------------------
MAX_ROWS_RETURNED = 500          # máximo de filas que se devuelven y dibujan en la tabla

# ---------------------------------------------------------------------
#  Servidor web (la UI)
# ---------------------------------------------------------------------
APP_HOST = "127.0.0.1"
APP_PORT = 5000
