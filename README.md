# Redis vs MySQL — comparador de velocidad

Mini experimento que implementa el flujo **UI ⇄ VIEW DATA** del diagrama:
escribes una consulta SQL en una interfaz simple y el servicio (Query Service)
**primero busca en Redis**; si la encuentra te la devuelve desde la caché, y si
no, consulta **MySQL**, guarda el resultado en Redis (5 min) y te lo devuelve.

En cada consulta verás **cuánto tardó** y **quién respondió (REDIS o MYSQL)**.

```
   UI (navegador)  ──►  Query Service (Flask)  ──►  ¿está en Redis?
                                                    │ sí → REDIS  (rapidísimo)
                                                    │ no  → MySQL → guarda en Redis → MYSQL
```

## Requisitos

- Python 3.9+
- Tu **Redis** y tu **MySQL** corriendo en Docker en los puertos por defecto
  (6379 y 3306). La app se conecta a ellos como cliente; no los levanta.

## Instalación y uso

```bash
pip install -r requirements.txt     # Flask, redis, PyMySQL
python app.py
```

Abre http://127.0.0.1:5000 y escribe una consulta. Atajos:
- **Ctrl/Cmd + Enter** ejecuta la consulta.
- Botón **Vaciar caché**: borra lo guardado en Redis para volver a forzar MySQL
  (ideal para la demo: ejecuta → sale MySQL; ejecuta otra vez → sale Redis;
  vacía caché → vuelve a salir MySQL).

### Para que se note la diferencia
Usa consultas que obliguen a MySQL a trabajar de verdad (agregaciones, JOINs,
GROUP BY sobre tablas pesadas). Ejemplos sobre la base `employees`:

```sql
SELECT AVG(salary) FROM salaries;
SELECT dept_no, COUNT(*) FROM dept_emp GROUP BY dept_no;
```

Un `SELECT * ... LIMIT 100` casi no tarda en MySQL, así que el contraste se ve
menos. La caché siempre responde en ~décimas de milisegundo.

## Funciona con cualquier base / tabla
La app no asume ninguna tabla concreta: ejecuta el SQL que le mandes contra la
base configurada y cachea el resultado. Cambia `database` en `config.py` y listo.

---

## Dónde cambiar cada cosa

### `config.py` — casi todo
| Quieres cambiar… | Variable |
|---|---|
| Usuario / contraseña / base de MySQL | `MYSQL` |
| Host o puerto de MySQL | `MYSQL["host"]`, `MYSQL["port"]` |
| Host / puerto / contraseña de Redis | `REDIS` |
| **Cuánto dura la data en caché** (ahora 5 min) | `CACHE_TTL_SECONDS` |
| Permitir escrituras (no solo lectura) | `READ_ONLY = False` |
| Qué tipos de consulta se permiten | `ALLOWED_STATEMENTS` |
| Máximo de filas que se devuelven | `MAX_ROWS_RETURNED` |
| Puerto de la interfaz web | `APP_PORT` |

### `templates/index.html` — apariencia y textos
- **Colores**: bloque `:root { ... }` al inicio del `<style>`. Ahí están
  `--redis`, `--mysql`, fondo, acento del botón, etc.
- **Textos de la UI** (título, botones, etiquetas): en el HTML, fáciles de ubicar.
- **Consultas de ejemplo** (los "chips"): busca `class="chip" data-q="..."`.

### Otros archivos
- `db.py` — cómo se conecta y consulta MySQL.
- `cache.py` — llaves, serialización y TTL de Redis.
- `app.py` — la lógica del flujo (Redis primero, MySQL después).

## Cómo se miden los tiempos (para que sepas qué estás comparando)
- **REDIS**: tiempo de leer la llave en Redis + deserializar el JSON.
- **MYSQL**: tiempo de abrir la conexión + ejecutar + traer las filas
  (el costo real de una petición sin caché). Si prefieres comparar contra una
  conexión "caliente" reutilizada, ese cambio va en `db.py`.

## Seguridad
Por defecto `READ_ONLY = True`: solo se aceptan `SELECT/SHOW/DESCRIBE/EXPLAIN/WITH`,
acorde al flujo "VIEW DATA". La app ejecuta el SQL tal cual lo escribas, así que
úsala en un entorno de confianza (es una herramienta de laboratorio, no para
exponer a internet).
