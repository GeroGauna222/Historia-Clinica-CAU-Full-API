# Pantalla de llamados Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers-extended-cc:executing-plans to implement this plan task-by-task.

**Goal:** Un televisor en la sala de espera muestra, por consultorio, los pacientes en atención y los que siguen; el profesional llama al paciente desde el sistema y la pantalla se actualiza sola con un tono.

**Architecture:** El estado de atención se guarda como `atencion_inicio`/`atencion_fin` en `turnos` y `turnos_grupales` y se **deriva al leer** (esperando / en atención / atendido) con funciones Python puras. Un blueprint nuevo `pantalla_routes.py` expone endpoints con sesión (configuración) y dos endpoints sin sesión (vinculación y llamados) protegidos por una clave de televisor guardada solo como hash (ADR 0001). El frontend agrega la ruta pública `/pantalla` (fuera del layout) que consulta cada 5 s, y una vista de administración con vista previa, visibles y televisores.

**Tech Stack:** Flask + mysql-connector (SQL crudo, tests con `FakeConnection`/`FakeCursor`), MySQL 8, Vue 3 + Vite + PrimeVue 4 + Pinia + Vue Router, Vitest (jsdom), pytest.

**Documentos de referencia (leer antes de empezar):**
- Diseño: [`docs/superpowers/specs/2026-11-16-pantalla-de-llamados-design.md`](../specs/2026-11-16-pantalla-de-llamados-design.md)
- Vocabulario: [`CONTEXT.md`](../../../CONTEXT.md) (usar *Consultorio*, *Llamar*, *En atención*, *Nombre abreviado*, *Vincular*; evitar los términos que el glosario descarta)
- Decisión de acceso sin sesión: [`docs/adr/0001-pantalla-de-llamados-sin-sesion.md`](../../adr/0001-pantalla-de-llamados-sin-sesion.md)

**Reglas del repo que aplican a todas las tareas** (CLAUDE.md):
- SQL parametrizado (`%s`), cerrar cursor y conexión (`try/finally`).
- Cambios de esquema: `db/init.sql` + `db/migrations/YYYYMMDD_*.sql` + todos los llamadores, en el mismo cambio.
- Roles exactos: `director`, `profesional`, `administrativo`, `area`.
- El frontend llama al backend solo desde `src/service/*`.
- No cambiar contratos `/api/*` existentes: solo se **agregan** campos.

**Comandos de prueba:**
- Backend: `cd backend_flask && python -m pytest tests/ -q` (un archivo: `python -m pytest tests/test_x.py -q`)
- Frontend: `cd frontend && npm test` (un archivo: `npx vitest run src/ruta/archivo.test.js`)
- Lint de tokens: `cd frontend && npm run check:tokens` y `npm run lint`

**Nota sobre los commits:** cada mensaje de commit termina con la línea `Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>`. Los pasos "Commit" de este plan los ejecuta quien implementa; este plan en sí no se commitea hasta que el usuario lo pida.

**Alcance acotado (YAGNI):** los formularios de *creación* de usuario y de grupo no llevan el campo Consultorio (se completa al editar o desde la lista de visibles); la agenda recibe `estado_atencion` solo en `GET /api/turnos` y `GET /api/turnos/grupales`.

---

## Mapa de archivos

**Crear**
- `frontend/public/prueba-tv.html` (temporal, Task 0)
- `db/migrations/20261116_pantalla_de_llamados.sql`
- `backend_flask/app/utils/pantalla.py`
- `backend_flask/app/routes/pantalla_routes.py`
- `backend_flask/tests/test_pantalla_utils.py`
- `backend_flask/tests/test_turnos_llamar.py`
- `backend_flask/tests/test_pantalla_routes.py`
- `frontend/src/utils/avisoSonoro.js`
- `frontend/src/utils/pantallaTarjetas.js` + `.test.js`
- `frontend/src/service/pantallaService.js`
- `frontend/src/composables/usePantallaTV.js` + `.test.js`
- `frontend/src/components/pantalla/PantallaTarjetas.vue`
- `frontend/src/views/pages/pantalla/PantallaTV.vue`
- `frontend/src/views/pages/pantalla/PantallaLlamados.vue`
- `frontend/src/api/axios.test.js`

**Modificar**
- `db/init.sql`
- `backend_flask/app/__init__.py` (registrar `bp_pantalla`)
- `backend_flask/app/routes/turnos_routes.py`
- `backend_flask/app/routes/dashboard_routes.py`
- `backend_flask/app/routes/usuarios_routes.py`
- `backend_flask/app/routes/grupos_routes.py`
- `backend_flask/tests/conftest.py` (`rowcount` en `FakeCursor`)
- `backend_flask/tests/test_integridad_schema.py`, `test_dashboard_routes.py`, `test_turnos_routes.py`, `test_usuarios_routes.py`, `test_grupos_routes.py`
- `frontend/src/api/axios.js`, `frontend/src/router/index.js`
- `frontend/src/service/turnosService.js`
- `frontend/src/layout/composables/usePacientesPresentes.js` (+ `.test.js`)
- `frontend/src/layout/AppMenu.vue`
- `frontend/src/components/ArrivalNoticeDialog.vue` (+ `.test.js`)
- `frontend/src/components/dashboard/PacientesPresentesMenu.vue`
- `frontend/src/views/Dashboard.vue`
- `frontend/src/views/pages/usuarios/EditarUsuario.vue`, `frontend/src/views/pages/grupos/EditarGrupo.vue`
- `CLAUDE.md`

---

### Task 0: Página de prueba en el televisor real

El diseño pide hacer esto primero: confirmar que el navegador del televisor carga una página del frontend, ejecuta JS moderno, guarda en `localStorage`, hace `fetch` al API y reproduce audio tras un gesto. Si falla, se decide entre compilar para navegadores viejos solo para `/pantalla` o el plan B estático (página HTML servida por Nginx) **antes** de seguir.

**Files:**
- Create: `frontend/public/prueba-tv.html` (Vite copia `public/` tal cual al build; Nginx la sirve en `/prueba-tv.html`)

**Step 1: Crear la página de prueba**

```html
<!doctype html>
<html lang="es">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>Prueba TV</title>
<style>
  body { background:#0b1220; color:#e5e7eb; font-family:sans-serif; margin:0; padding:2rem; font-size:2rem; }
  li { margin:.6rem 0; } .ok { color:#4ade80; } .mal { color:#f87171; }
  button { font-size:2rem; padding:1rem 2rem; margin-top:1rem; }
</style>
</head>
<body>
<h1>Prueba de televisor</h1>
<p id="hora"></p>
<ul id="resultados"></ul>
<button id="sonido" autofocus>Probar sonido</button>
<p id="ua" style="font-size:1rem;opacity:.7"></p>
<script>
  function linea(nombre, ok, detalle) {
    var li = document.createElement('li');
    li.className = ok ? 'ok' : 'mal';
    li.textContent = (ok ? 'OK  ' : 'FALLA  ') + nombre + (detalle ? ' — ' + detalle : '');
    document.getElementById('resultados').appendChild(li);
  }
  function probar(nombre, fn) {
    try { var r = fn(); linea(nombre, !!r, typeof r === 'string' ? r : ''); }
    catch (e) { linea(nombre, false, String(e)); }
  }
  document.getElementById('ua').textContent = navigator.userAgent;
  setInterval(function () { document.getElementById('hora').textContent = new Date().toLocaleTimeString(); }, 1000);

  probar('localStorage', function () { localStorage.setItem('t', '1'); return localStorage.getItem('t') === '1'; });
  probar('Promise / async', function () { return typeof Promise === 'function' && (new Function('return async () => 1'))() ; });
  probar('optional chaining', function () { return new Function('var a={}; return a?.b === undefined')(); });
  probar('fetch', function () { return typeof fetch === 'function'; });
  probar('AudioContext', function () { return !!(window.AudioContext || window.webkitAudioContext); });
  probar('CSS grid', function () { return CSS && CSS.supports && CSS.supports('display', 'grid'); });
  fetch('/api/health/public').then(function (r) { linea('GET /api/health/public', r.ok, 'HTTP ' + r.status); })
    .catch(function (e) { linea('GET /api/health/public', false, String(e)); });

  document.getElementById('sonido').addEventListener('click', function () {
    try {
      var C = window.AudioContext || window.webkitAudioContext, ctx = new C(), o = ctx.createOscillator(), g = ctx.createGain();
      o.frequency.value = 880; g.gain.value = 0.2; o.connect(g); g.connect(ctx.destination); o.start(); o.stop(ctx.currentTime + 0.4);
      linea('Sonido reproducido (¿se escuchó?)', true);
    } catch (e) { linea('Sonido', false, String(e)); }
  });
</script>
</body>
</html>
```

**Step 2: Servir y abrir en el televisor**

Run: `docker compose --env-file .env up -d --build frontend` y abrir `http://<ip-del-servidor>/prueba-tv.html` en el navegador del televisor.
Expected: todas las líneas en verde y se escucha el tono al presionar el botón con el control remoto. Si alguna línea falla: **detenerse y avisar al usuario** (decidir entre build legacy solo para `/pantalla` o plan B estático) antes de continuar con el resto del plan.

**Step 3: Commit** (la página queda hasta el final; se borra en Task 18)

```bash
git add frontend/public/prueba-tv.html
git commit -m "chore: pagina temporal de prueba para el televisor de la sala de espera"
```

---

### Task 1: Esquema — migración, `init.sql` y prueba de esquema

**Files:**
- Create: `db/migrations/20261116_pantalla_de_llamados.sql`
- Modify: `db/init.sql` (tablas `usuarios`, `turnos`, `grupos_profesionales`, `turnos_grupales` y tabla nueva `pantallas`)
- Test: `backend_flask/tests/test_integridad_schema.py`

**Step 1: Escribir la prueba que falla**

Agregar al final de `backend_flask/tests/test_integridad_schema.py`:

```python
def test_schema_pantalla_de_llamados_en_init_y_migracion():
    init_sql = (ROOT / "db" / "init.sql").read_text(encoding="utf-8")
    migration_sql = (
        ROOT / "db" / "migrations" / "20261116_pantalla_de_llamados.sql"
    ).read_text(encoding="utf-8")

    for sql in (init_sql, migration_sql):
        assert "consultorio VARCHAR(50)" in sql
        assert "mostrar_en_pantalla TINYINT(1) NOT NULL DEFAULT 0" in sql
        assert "atencion_inicio DATETIME NULL" in sql
        assert "atencion_fin DATETIME NULL" in sql
        assert "CREATE TABLE" in sql and "pantallas" in sql
        assert "clave_hash CHAR(64) NOT NULL" in sql

    statements = split_statements(migration_sql)
    # 4 ALTER (usuarios, grupos_profesionales, turnos, turnos_grupales) + 1 CREATE TABLE
    assert len(statements) == 5
```

**Step 2: Ver que falla**

Run: `cd backend_flask && python -m pytest tests/test_integridad_schema.py -q`
Expected: FAIL (`FileNotFoundError` de la migración).

**Step 3: Crear la migración**

`db/migrations/20261116_pantalla_de_llamados.sql`:

```sql
-- Pantalla de llamados: consultorio y visibilidad en profesionales y grupos,
-- atencion en turnos, y registro de televisores vinculados.
-- Fecha: 2026-11-16

ALTER TABLE usuarios
    ADD COLUMN consultorio VARCHAR(50) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci NULL,
    ADD COLUMN mostrar_en_pantalla TINYINT(1) NOT NULL DEFAULT 0;

ALTER TABLE grupos_profesionales
    ADD COLUMN consultorio VARCHAR(50) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci NULL,
    ADD COLUMN mostrar_en_pantalla TINYINT(1) NOT NULL DEFAULT 0;

ALTER TABLE turnos
    ADD COLUMN atencion_inicio DATETIME NULL,
    ADD COLUMN atencion_fin DATETIME NULL;

ALTER TABLE turnos_grupales
    ADD COLUMN atencion_inicio DATETIME NULL,
    ADD COLUMN atencion_fin DATETIME NULL;

CREATE TABLE pantallas (
    id INT AUTO_INCREMENT PRIMARY KEY,
    nombre VARCHAR(100) NULL,
    codigo VARCHAR(6) NULL,
    codigo_expira DATETIME NULL,
    clave_hash CHAR(64) NOT NULL,
    vinculada_en DATETIME NULL,
    vinculada_por INT NULL,
    revocada_en DATETIME NULL,
    ultimo_acceso DATETIME NULL,
    creado_en DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE KEY uq_pantallas_codigo (codigo),
    UNIQUE KEY uq_pantallas_clave_hash (clave_hash),
    FOREIGN KEY (vinculada_por) REFERENCES usuarios(id) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
```

**Step 4: Reflejarlo en `db/init.sql`** (releer cada tabla antes de editar; los textos de ancla deben ser únicos)

- `usuarios`: después de la línea `duracion_turno INT NOT NULL DEFAULT 20,` agregar
  `consultorio VARCHAR(50) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci NULL,` y `mostrar_en_pantalla TINYINT(1) NOT NULL DEFAULT 0,`.
- `grupos_profesionales`: después de `es_rehabilitacion ...,` agregar las mismas dos columnas.
- `turnos`: después de `es_sobreturno TINYINT(1) NOT NULL DEFAULT 0,` agregar `atencion_inicio DATETIME NULL,` y `atencion_fin DATETIME NULL,`.
- `turnos_grupales`: después de la columna `estado_asistencia ENUM(...) NOT NULL DEFAULT 'programado',` (la de esa tabla, ~L370) agregar las dos columnas `atencion_*`.
- Agregar al final del archivo (o después de `grupo_miembros`) el `CREATE TABLE pantallas (...)` idéntico al de la migración.

**Step 5: Ver que pasa**

Run: `cd backend_flask && python -m pytest tests/test_integridad_schema.py -q`
Expected: PASS.

**Step 6: Commit**

```bash
git add db/init.sql db/migrations/20261116_pantalla_de_llamados.sql backend_flask/tests/test_integridad_schema.py
git commit -m "feat(db): esquema de la pantalla de llamados (consultorio, atencion y televisores)"
```

---

### Task 2: Funciones puras — estado de atención, Nombre abreviado, códigos

Como la base está simulada en los tests, la lógica de dominio vive en funciones Python que se prueban directo.

**Files:**
- Create: `backend_flask/app/utils/pantalla.py`
- Test: `backend_flask/tests/test_pantalla_utils.py`

**Step 1: Escribir las pruebas que fallan**

`backend_flask/tests/test_pantalla_utils.py`:

```python
from datetime import datetime, timedelta

from app.utils.pantalla import (
    ALFABETO_CODIGO,
    abreviar_pacientes,
    anotar_estado_atencion,
    ahora_de,
    cierre_grupal,
    estado_atencion,
    generar_codigo,
    hash_clave,
)

AHORA = datetime(2026, 11, 16, 10, 40)


def turno(**kw):
    base = {
        "estado_asistencia": "presente",
        "atencion_inicio": None,
        "atencion_fin": None,
        "es_grupal": 0,
        "fecha_inicio": datetime(2026, 11, 16, 10, 0),
        "fecha_fin": datetime(2026, 11, 16, 10, 30),
    }
    base.update(kw)
    return base


# ---- estado de atención ----

def test_presente_sin_llamar_esta_esperando():
    assert estado_atencion(turno(), AHORA) == "esperando"


def test_no_presente_no_tiene_estado():
    assert estado_atencion(turno(estado_asistencia="programado"), AHORA) is None
    assert estado_atencion(turno(estado_asistencia="con_aviso"), AHORA) is None


def test_individual_llamado_esta_en_atencion():
    t = turno(atencion_inicio=datetime(2026, 11, 16, 10, 35))
    assert estado_atencion(t, AHORA) == "en_atencion"


def test_individual_con_atencion_fin_esta_atendido():
    t = turno(atencion_inicio=datetime(2026, 11, 16, 10, 5), atencion_fin=datetime(2026, 11, 16, 10, 20))
    assert estado_atencion(t, AHORA) == "atendido"


def test_atencion_de_otro_dia_esta_atendida():
    t = turno(atencion_inicio=datetime(2026, 11, 15, 10, 5))
    assert estado_atencion(t, AHORA) == "atendido"


def test_grupal_cierra_a_la_hora_de_fin():
    t = turno(es_grupal=1, atencion_inicio=datetime(2026, 11, 16, 10, 5))
    assert estado_atencion(t, datetime(2026, 11, 16, 10, 29)) == "en_atencion"
    assert estado_atencion(t, datetime(2026, 11, 16, 10, 30)) == "atendido"


def test_grupal_llamado_tarde_cierra_con_la_duracion_desde_el_llamado():
    # turno 10:00-10:30, llamado 10:35 -> cierra 11:05
    t = turno(es_grupal=1, atencion_inicio=datetime(2026, 11, 16, 10, 35))
    assert cierre_grupal(t["fecha_inicio"], t["fecha_fin"], t["atencion_inicio"]) == datetime(2026, 11, 16, 11, 5)
    assert estado_atencion(t, datetime(2026, 11, 16, 11, 4)) == "en_atencion"
    assert estado_atencion(t, datetime(2026, 11, 16, 11, 5)) == "atendido"


def test_individual_no_cierra_solo_por_hora():
    t = turno(atencion_inicio=datetime(2026, 11, 16, 10, 5))
    assert estado_atencion(t, datetime(2026, 11, 16, 18, 0)) == "en_atencion"


def test_anotar_estado_atencion_usa_ahora_db_y_la_quita():
    fila = turno(atencion_inicio=datetime(2026, 11, 16, 10, 35), ahora_db=AHORA)
    filas = [fila]
    anotar_estado_atencion(filas)
    assert fila["estado_atencion"] == "en_atencion"
    assert "ahora_db" not in fila
    assert "atencion_inicio" in fila


def test_anotar_quita_tiempos_si_se_pide():
    fila = turno(atencion_inicio=datetime(2026, 11, 16, 10, 35), ahora_db=AHORA)
    anotar_estado_atencion([fila], quitar_tiempos=True)
    assert "atencion_inicio" not in fila and "atencion_fin" not in fila


def test_ahora_de_cae_a_datetime_now_si_no_hay_ahora_db():
    antes = datetime.now() - timedelta(seconds=1)
    assert ahora_de([{"id": 1}]) >= antes
    assert ahora_de([]) >= antes
    assert ahora_de([{"ahora_db": AHORA}]) == AHORA


# ---- Nombre abreviado ----

def pac(i, nombre, apellido):
    return {"id": i, "nombre": nombre, "apellido": apellido}


def test_nombre_abreviado_basico():
    assert abreviar_pacientes([pac(1, "maría", "gómez")]) == {1: "María G."}


def test_nombre_abreviado_compuestos_usa_primera_palabra():
    r = abreviar_pacientes([pac(1, "Juan Carlos", "Pérez Díaz")])
    assert r == {1: "Juan P."}


def test_nombre_abreviado_coincidencia_agrega_letras():
    r = abreviar_pacientes([pac(1, "María", "Gómez"), pac(2, "María", "García")])
    assert r[1] == "María Gó."
    assert r[2] == "María Ga."


def test_nombre_abreviado_mismo_paciente_dos_veces_no_es_coincidencia():
    r = abreviar_pacientes([pac(1, "María", "Gómez"), pac(1, "María", "Gómez")])
    assert r == {1: "María G."}


def test_nombre_abreviado_sin_apellido():
    assert abreviar_pacientes([pac(1, "Ana", "")]) == {1: "Ana"}


# ---- códigos y claves ----

def test_codigo_tiene_6_caracteres_sin_confundibles():
    for _ in range(200):
        codigo = generar_codigo()
        assert len(codigo) == 6
        assert not set(codigo) & set("0O1IL")
        assert set(codigo) <= set(ALFABETO_CODIGO)


def test_hash_clave_es_sha256_hex_estable():
    assert len(hash_clave("abc")) == 64
    assert hash_clave("abc") == hash_clave("abc")
    assert hash_clave("abc") != hash_clave("abd")
```

**Step 2: Ver que falla**

Run: `cd backend_flask && python -m pytest tests/test_pantalla_utils.py -q`
Expected: FAIL (`ModuleNotFoundError: app.utils.pantalla`).

**Step 3: Implementación**

`backend_flask/app/utils/pantalla.py`:

```python
"""Lógica pura de la Pantalla de llamados (sin acceso a base de datos)."""
import hashlib
import secrets
from datetime import datetime

# Sin 0, O, 1, I, L (se confunden al leerlos en un televisor).
ALFABETO_CODIGO = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"
LARGO_CODIGO = 6
MINUTOS_VIGENCIA_CODIGO = 10
MAX_CODIGOS_PENDIENTES = 20


def generar_codigo():
    return "".join(secrets.choice(ALFABETO_CODIGO) for _ in range(LARGO_CODIGO))


def generar_clave():
    return secrets.token_urlsafe(32)


def hash_clave(clave):
    # La clave tiene 256 bits de entropía: SHA-256 alcanza (no es una contraseña elegida por una persona).
    return hashlib.sha256((clave or "").encode("utf-8")).hexdigest()


def cierre_grupal(fecha_inicio, fecha_fin, atencion_inicio):
    """Hora a la que se cierra sola la atención de un turno grupal."""
    if atencion_inicio <= fecha_fin:
        return fecha_fin
    return atencion_inicio + (fecha_fin - fecha_inicio)


def estado_atencion(turno, ahora):
    """'esperando' | 'en_atencion' | 'atendido' | None (si el paciente no está presente)."""
    if turno.get("estado_asistencia") != "presente":
        return None
    inicio = turno.get("atencion_inicio")
    if inicio is None:
        return "esperando"
    if turno.get("atencion_fin") is not None:
        return "atendido"
    if inicio.date() != ahora.date():
        return "atendido"
    if turno.get("es_grupal"):
        fecha_inicio, fecha_fin = turno.get("fecha_inicio"), turno.get("fecha_fin")
        if fecha_inicio and fecha_fin and ahora >= cierre_grupal(fecha_inicio, fecha_fin, inicio):
            return "atendido"
    return "en_atencion"


def ahora_de(rows):
    """Reloj de MySQL tomado de la columna `ahora_db` de la primera fila; si no hay, el del servidor web."""
    for row in rows or []:
        valor = row.get("ahora_db") if hasattr(row, "get") else None
        if valor:
            return valor
    return datetime.now()


def anotar_estado_atencion(rows, quitar_tiempos=False):
    """Agrega `estado_atencion` a cada fila (dict con datetimes). Quita `ahora_db`; con
    `quitar_tiempos` quita además `atencion_inicio`/`atencion_fin` (para respuestas JSON directas)."""
    ahora = ahora_de(rows)
    for row in rows or []:
        row["estado_atencion"] = estado_atencion(row, ahora)
        row.pop("ahora_db", None)
        if quitar_tiempos:
            row.pop("atencion_inicio", None)
            row.pop("atencion_fin", None)
    return rows


def _primera_palabra(texto):
    partes = (texto or "").split()
    return partes[0] if partes else ""


def _abreviado(nombre, apellido, letras):
    n = _primera_palabra(nombre).capitalize()
    a = _primera_palabra(apellido)
    if not a:
        return n or "Paciente"
    return f"{n} {a[:letras].capitalize()}.".strip()


def abreviar_pacientes(pacientes):
    """{paciente_id: Nombre abreviado}. Si dos pacientes distintos coinciden, suma una letra del apellido."""
    unicos = {p["id"]: p for p in pacientes}
    letras = {pid: 1 for pid in unicos}
    for _ in range(30):
        grupos = {}
        for pid, p in unicos.items():
            grupos.setdefault(_abreviado(p["nombre"], p["apellido"], letras[pid]), []).append(pid)
        avanzo = False
        for pids in grupos.values():
            if len(pids) < 2:
                continue
            for pid in pids:
                if letras[pid] < len(_primera_palabra(unicos[pid]["apellido"])):
                    letras[pid] += 1
                    avanzo = True
        if not avanzo:
            break
    return {pid: _abreviado(p["nombre"], p["apellido"], letras[pid]) for pid, p in unicos.items()}
```

**Step 4: Ver que pasa**

Run: `cd backend_flask && python -m pytest tests/test_pantalla_utils.py -q`
Expected: PASS (todas).

**Step 5: Commit**

```bash
git add backend_flask/app/utils/pantalla.py backend_flask/tests/test_pantalla_utils.py
git commit -m "feat(pantalla): funciones puras de estado de atencion, nombre abreviado y codigos"
```

---

### Task 3: Llamar y finalizar un turno individual

Permiso propio: solo el dueño del turno (`turnos.usuario_id == current_user.id`), sin depender de `ROLES_TURNOS`. No copiar el patrón laxo de `PATCH /api/turnos/<id>/asistencia`.

**Files:**
- Modify: `backend_flask/app/routes/turnos_routes.py` (agregar rutas después de `api_actualizar_ausencia_turno_grupal`, ~L1515)
- Test: `backend_flask/tests/test_turnos_llamar.py`

**Step 1: Escribir las pruebas que fallan**

`backend_flask/tests/test_turnos_llamar.py`:

```python
from conftest import FakeConnection, FakeCursor, MockUser, login_as

from app.routes import turnos_routes


def preparar(monkeypatch, fetchone):
    cursor = FakeCursor(fetchone_results=fetchone)
    conn = FakeConnection(cursor)
    monkeypatch.setattr(turnos_routes, "get_connection", lambda: conn)
    return cursor, conn


def turno(**kw):
    base = {"id": 10, "usuario_id": 7, "estado_asistencia": "programado", "es_hoy": 1}
    base.update(kw)
    return base


def test_llamar_abre_atencion_y_cierra_la_anterior(client, monkeypatch):
    login_as(client, MockUser(user_id=7, rol="profesional"))
    cursor, conn = preparar(monkeypatch, [turno()])

    r = client.post("/api/turnos/10/llamar")

    assert r.status_code == 200
    sqls = [q for q, _ in cursor.executed]
    assert any("SET atencion_fin = NOW()" in q and "id <> %s" in q for q in sqls)
    abrir = [q for q in sqls if "atencion_inicio = NOW()" in q][0]
    assert "atencion_fin = NULL" in abrir and "estado_asistencia = 'presente'" in abrir
    assert conn.committed and cursor.closed and conn.closed


def test_llamar_turno_ajeno_devuelve_403(client, monkeypatch):
    login_as(client, MockUser(user_id=7, rol="profesional"))
    cursor, conn = preparar(monkeypatch, [turno(usuario_id=99)])
    assert client.post("/api/turnos/10/llamar").status_code == 403
    assert not conn.committed


def test_director_no_llama_en_nombre_de_otro(client, monkeypatch):
    login_as(client, MockUser(user_id=1, rol="director"))
    preparar(monkeypatch, [turno(usuario_id=7)])
    assert client.post("/api/turnos/10/llamar").status_code == 403


def test_llamar_turno_inexistente_devuelve_404(client, monkeypatch):
    login_as(client, MockUser(user_id=7, rol="profesional"))
    preparar(monkeypatch, [None])
    assert client.post("/api/turnos/10/llamar").status_code == 404


def test_llamar_ausente_devuelve_409_sin_cambios(client, monkeypatch):
    login_as(client, MockUser(user_id=7, rol="profesional"))
    cursor, conn = preparar(monkeypatch, [turno(estado_asistencia="sin_aviso")])
    r = client.post("/api/turnos/10/llamar")
    assert r.status_code == 409
    assert "ausente" in r.get_json()["error"].lower()
    assert not conn.committed


def test_llamar_turno_de_otro_dia_devuelve_409(client, monkeypatch):
    login_as(client, MockUser(user_id=7, rol="profesional"))
    cursor, conn = preparar(monkeypatch, [turno(es_hoy=0)])
    assert client.post("/api/turnos/10/llamar").status_code == 409
    assert not conn.committed


def test_llamar_sin_sesion_devuelve_401(client):
    assert client.post("/api/turnos/10/llamar").status_code == 401


def test_llamar_turno_ya_presente_o_atendido_lo_reabre(client, monkeypatch):
    login_as(client, MockUser(user_id=7, rol="area"))
    cursor, conn = preparar(monkeypatch, [turno(estado_asistencia="presente")])
    assert client.post("/api/turnos/10/llamar").status_code == 200
    assert conn.committed


def test_finalizar_cierra_la_atencion(client, monkeypatch):
    login_as(client, MockUser(user_id=7, rol="profesional"))
    cursor, conn = preparar(
        monkeypatch,
        [{"id": 10, "usuario_id": 7, "atencion_inicio": "x", "atencion_fin": None}],
    )
    r = client.post("/api/turnos/10/finalizar")
    assert r.status_code == 200
    assert any("SET atencion_fin = NOW()" in q for q, _ in cursor.executed)
    assert conn.committed


def test_finalizar_turno_ajeno_devuelve_403(client, monkeypatch):
    login_as(client, MockUser(user_id=7, rol="profesional"))
    preparar(monkeypatch, [{"id": 10, "usuario_id": 99, "atencion_inicio": "x", "atencion_fin": None}])
    assert client.post("/api/turnos/10/finalizar").status_code == 403


def test_finalizar_turno_que_no_esta_en_atencion_devuelve_409(client, monkeypatch):
    login_as(client, MockUser(user_id=7, rol="profesional"))
    preparar(monkeypatch, [{"id": 10, "usuario_id": 7, "atencion_inicio": None, "atencion_fin": None}])
    assert client.post("/api/turnos/10/finalizar").status_code == 409
```

**Step 2: Ver que falla**

Run: `cd backend_flask && python -m pytest tests/test_turnos_llamar.py -q`
Expected: FAIL (404 en cada POST: la ruta no existe).

**Step 3: Implementación** — agregar en `turnos_routes.py` después del PATCH grupal de asistencia:

```python
ESTADOS_AUSENTE = ("con_aviso", "sin_aviso")


def _motivo_no_llamable(estado_asistencia, es_hoy):
    if estado_asistencia in ESTADOS_AUSENTE:
        return "El paciente figura como ausente"
    if not es_hoy:
        return "Solo se pueden llamar turnos de hoy"
    return None


@bp_turnos.route("/api/turnos/<int:id>/llamar", methods=["POST"])
@login_required
def llamar_turno(id):
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute(
            """
            SELECT id, usuario_id, estado_asistencia, DATE(fecha_inicio) = CURDATE() AS es_hoy
            FROM turnos WHERE id = %s
            """,
            (id,),
        )
        turno = cursor.fetchone()
        if not turno:
            return jsonify({"error": "Turno no encontrado"}), 404
        if turno["usuario_id"] != current_user.id:
            return jsonify({"error": "Solo el profesional del turno puede llamar al paciente"}), 403

        motivo = _motivo_no_llamable(turno["estado_asistencia"], turno["es_hoy"])
        if motivo:
            return jsonify({"error": motivo}), 409

        # Un profesional tiene una sola atención abierta: llamar al siguiente cierra la anterior.
        cursor.execute(
            """
            UPDATE turnos SET atencion_fin = NOW()
            WHERE usuario_id = %s AND id <> %s
              AND atencion_inicio IS NOT NULL AND atencion_fin IS NULL
            """,
            (current_user.id, id),
        )
        # Siempre refresca atencion_inicio: así "Volver a llamar" cambia el valor y el televisor suena.
        cursor.execute(
            """
            UPDATE turnos
            SET atencion_inicio = NOW(), atencion_fin = NULL,
                estado_asistencia = 'presente', ausencia = NULL
            WHERE id = %s
            """,
            (id,),
        )
        conn.commit()
        return jsonify({"message": "Paciente llamado", "estado_atencion": "en_atencion"})
    except Exception:
        conn.rollback()
        raise
    finally:
        cursor.close()
        conn.close()


@bp_turnos.route("/api/turnos/<int:id>/finalizar", methods=["POST"])
@login_required
def finalizar_turno(id):
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute(
            "SELECT id, usuario_id, atencion_inicio, atencion_fin FROM turnos WHERE id = %s",
            (id,),
        )
        turno = cursor.fetchone()
        if not turno:
            return jsonify({"error": "Turno no encontrado"}), 404
        if turno["usuario_id"] != current_user.id:
            return jsonify({"error": "Solo el profesional del turno puede finalizar la atención"}), 403
        if turno["atencion_inicio"] is None or turno["atencion_fin"] is not None:
            return jsonify({"error": "El turno no está en atención"}), 409

        cursor.execute("UPDATE turnos SET atencion_fin = NOW() WHERE id = %s", (id,))
        conn.commit()
        return jsonify({"message": "Atención finalizada", "estado_atencion": "atendido"})
    except Exception:
        conn.rollback()
        raise
    finally:
        cursor.close()
        conn.close()
```

**Step 4: Ver que pasa**

Run: `cd backend_flask && python -m pytest tests/test_turnos_llamar.py tests/test_turnos_routes.py -q`
Expected: PASS.

**Step 5: Commit**

```bash
git add backend_flask/app/routes/turnos_routes.py backend_flask/tests/test_turnos_llamar.py
git commit -m "feat(turnos): llamar y finalizar atencion de un turno individual"
```

---

### Task 4: Llamar un turno grupal

Cualquier miembro del grupo (vía `grupo_miembros`) puede llamar; no cierra las demás atenciones ni existe `finalizar` para grupales (cierran solas, Task 2).

**Files:**
- Modify: `backend_flask/app/routes/turnos_routes.py`
- Test: `backend_flask/tests/test_turnos_llamar.py`

**Step 1: Pruebas que fallan** (agregar al archivo)

```python
def grupal(**kw):
    base = {"id": 5, "grupo_id": 3, "estado_asistencia": "programado", "es_hoy": 1}
    base.update(kw)
    return base


def test_llamar_grupal_miembro_abre_atencion_sin_cerrar_otras(client, monkeypatch):
    login_as(client, MockUser(user_id=7, rol="area"))
    cursor, conn = preparar(monkeypatch, [grupal(), {"1": 1}])

    r = client.post("/api/turnos/grupales/5/llamar")

    assert r.status_code == 200
    sqls = [q for q, _ in cursor.executed]
    assert any("FROM grupo_miembros" in q for q in sqls)
    assert not any("SET atencion_fin" in q for q in sqls)
    abrir = [q for q in sqls if "UPDATE turnos_grupales" in q][0]
    assert "atencion_inicio = NOW()" in abrir and "atencion_fin = NULL" in abrir
    assert conn.committed


def test_llamar_grupal_no_miembro_devuelve_403(client, monkeypatch):
    login_as(client, MockUser(user_id=7, rol="administrativo"))
    cursor, conn = preparar(monkeypatch, [grupal(), None])
    assert client.post("/api/turnos/grupales/5/llamar").status_code == 403
    assert not conn.committed


def test_llamar_grupal_inexistente_devuelve_404(client, monkeypatch):
    login_as(client, MockUser(user_id=7, rol="area"))
    preparar(monkeypatch, [None])
    assert client.post("/api/turnos/grupales/5/llamar").status_code == 404


def test_llamar_grupal_ausente_devuelve_409(client, monkeypatch):
    login_as(client, MockUser(user_id=7, rol="area"))
    cursor, conn = preparar(monkeypatch, [grupal(estado_asistencia="con_aviso"), {"1": 1}])
    assert client.post("/api/turnos/grupales/5/llamar").status_code == 409
    assert not conn.committed
```

**Step 2:** Run `cd backend_flask && python -m pytest tests/test_turnos_llamar.py -q` → FAIL (404 por ruta inexistente, o 405).

**Step 3: Implementación** (junto a las rutas de Task 3):

```python
@bp_turnos.route("/api/turnos/grupales/<int:turno_grupal_id>/llamar", methods=["POST"])
@login_required
def llamar_turno_grupal(turno_grupal_id):
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute(
            """
            SELECT id, grupo_id, estado_asistencia, DATE(fecha_inicio) = CURDATE() AS es_hoy
            FROM turnos_grupales WHERE id = %s
            """,
            (turno_grupal_id,),
        )
        turno = cursor.fetchone()
        if not turno:
            return jsonify({"error": "Turno grupal no encontrado"}), 404

        cursor.execute(
            "SELECT 1 FROM grupo_miembros WHERE grupo_id = %s AND usuario_id = %s LIMIT 1",
            (turno["grupo_id"], current_user.id),
        )
        if not cursor.fetchone():
            return jsonify({"error": "Solo los miembros del grupo pueden llamar al paciente"}), 403

        motivo = _motivo_no_llamable(turno["estado_asistencia"], turno["es_hoy"])
        if motivo:
            return jsonify({"error": motivo}), 409

        cursor.execute(
            """
            UPDATE turnos_grupales
            SET atencion_inicio = NOW(), atencion_fin = NULL,
                estado_asistencia = 'presente', ausencia = NULL
            WHERE id = %s
            """,
            (turno_grupal_id,),
        )
        conn.commit()
        return jsonify({"message": "Paciente llamado", "estado_atencion": "en_atencion"})
    except Exception:
        conn.rollback()
        raise
    finally:
        cursor.close()
        conn.close()
```

**Step 4:** Run `cd backend_flask && python -m pytest tests/test_turnos_llamar.py -q` → PASS.

**Step 5: Commit**

```bash
git add backend_flask/app/routes/turnos_routes.py backend_flask/tests/test_turnos_llamar.py
git commit -m "feat(turnos): llamar un turno grupal por cualquier miembro del grupo"
```

---

### Task 5: Reglas de limpieza de la atención

Cambiar la asistencia a algo distinto de `presente` borra la atención; reprogramar (cambia fecha u hora) también, y si cambia de día `estado_asistencia` vuelve a `programado`.

**Files:**
- Modify: `backend_flask/app/routes/turnos_routes.py` (los 4 PATCH de asistencia/ausencia —individual y grupal, con sus dos rutas de alias cada uno— y los `PUT` `editar_turno` y `editar_turno_grupal`)
- Test: `backend_flask/tests/test_turnos_llamar.py`

Estrategia: **no tocar** los `UPDATE` existentes; agregar un `UPDATE` extra con un helper, para no romper las pruebas que ya miran esos `UPDATE`.

**Step 1: Pruebas que fallan**

Leer `test_actualizar_ausencia_turno_propio_devuelve_200` (en `test_turnos_routes.py`, ~L461) y `test_editar_turno_allows_overlap_for_area_role` (~L10): son el modelo para armar los `fetchone_results` de estas rutas. Agregar a `test_turnos_llamar.py`, copiando la forma de esos fixtures:

```python
from datetime import datetime


def test_marcar_ausente_borra_la_atencion(client, monkeypatch):
    login_as(client, MockUser(user_id=7, rol="profesional"))
    # mismo fixture que test_actualizar_ausencia_turno_propio_devuelve_200
    cursor, conn = preparar(monkeypatch, [{"usuario_id": 7}])

    r = client.patch("/api/turnos/10/asistencia", json={"estado_asistencia": "sin_aviso"})

    assert r.status_code == 200
    limpiezas = [q for q, _ in cursor.executed if "atencion_inicio = NULL" in q]
    assert len(limpiezas) == 1


def test_marcar_presente_no_borra_la_atencion(client, monkeypatch):
    login_as(client, MockUser(user_id=7, rol="profesional"))
    cursor, conn = preparar(monkeypatch, [{"usuario_id": 7}])

    r = client.patch("/api/turnos/10/asistencia", json={"estado_asistencia": "presente"})

    assert r.status_code == 200
    assert not any("atencion_inicio = NULL" in q for q, _ in cursor.executed)


def test_volver_a_programado_borra_la_atencion(client, monkeypatch):
    login_as(client, MockUser(user_id=7, rol="profesional"))
    cursor, conn = preparar(monkeypatch, [{"usuario_id": 7}])
    client.patch("/api/turnos/10/asistencia", json={"estado_asistencia": "programado"})
    assert any("atencion_inicio = NULL" in q for q, _ in cursor.executed)
```

Para `PUT` agregar dos pruebas basadas en `test_editar_turno_allows_overlap_for_area_role`: (a) mover el turno a otra hora del **mismo día** → existe un `UPDATE ... atencion_inicio = NULL` **sin** `estado_asistencia = 'programado'`; (b) moverlo a **otro día** → el `UPDATE` incluye `estado_asistencia = 'programado'` y `ausencia = NULL`; (c) cambiar solo `motivo` → no hay `UPDATE ... atencion_inicio = NULL`. Mismo patrón para `PUT /api/turnos/grupales/<id>` con `FakeCursor(fetchone_results=[actual, {"id": 3}])` (turno actual, luego el grupo). Si el fixture de un test existente de `PUT` difiere, **ajustar el fixture copiado, no el código**.

**Step 2:** Run `cd backend_flask && python -m pytest tests/test_turnos_llamar.py -q` → FAIL (los tests nuevos: no hay `UPDATE ... atencion_inicio = NULL`).

**Step 3: Implementación**

Helper (cerca de `_resolver_asistencia`):

```python
_TABLAS_ATENCION = {"turnos", "turnos_grupales"}


def _limpiar_atencion(cursor, tabla, turno_id, volver_a_programado=False):
    if tabla not in _TABLAS_ATENCION:  # nombre de tabla nunca viene del usuario; defensa en profundidad
        raise ValueError("tabla invalida")
    extra = ", estado_asistencia = 'programado', ausencia = NULL" if volver_a_programado else ""
    cursor.execute(
        f"UPDATE {tabla} SET atencion_inicio = NULL, atencion_fin = NULL{extra} WHERE id = %s",
        (turno_id,),
    )
```

En cada PATCH de asistencia/ausencia (individual, su fallback a `turnos_grupales`, y el PATCH grupal), inmediatamente después del `UPDATE ... SET ausencia = %s, estado_asistencia = %s` y antes del `commit`, agregar:

```python
        if estado != "presente":
            _limpiar_atencion(cursor, "turnos", id)          # "turnos_grupales" / turno_grupal_id en las ramas grupales
```
(`estado` es la variable que devuelve `_resolver_asistencia`; usar el nombre real de la variable en cada función.)

En `editar_turno` (PUT individual), después del `UPDATE turnos SET fecha_inicio=...` y antes del `commit`:

```python
        cambio_hora = _to_db_iso(turno["fecha_inicio"]) != fecha_inicio or _to_db_iso(turno["fecha_fin"]) != fecha_fin
        if cambio_hora:
            cambio_dia = turno["fecha_inicio"].date() != inicio_dt.date()
            _limpiar_atencion(cursor, "turnos", id, volver_a_programado=cambio_dia)
```

En `editar_turno_grupal`, después de su `UPDATE`:

```python
        cambio_hora = _to_db_iso(actual["fecha_inicio"]) != _to_db_iso(inicio_dt) or _to_db_iso(actual["fecha_fin"]) != _to_db_iso(fin_dt)
        if cambio_hora:
            cambio_dia = actual["fecha_inicio"].date() != inicio_dt.date()
            _limpiar_atencion(cursor, "turnos_grupales", turno_grupal_id, volver_a_programado=cambio_dia)
```

**Step 4:** Run `cd backend_flask && python -m pytest tests/ -q` → PASS (toda la suite; si un test previo cuenta `executed`, ajustar el conteo esperado).

**Step 5: Commit**

```bash
git add backend_flask/app/routes/turnos_routes.py backend_flask/tests/test_turnos_llamar.py
git commit -m "feat(turnos): borrar la atencion al marcar ausente, volver a programado o reprogramar"
```

---

### Task 6: `estado_atencion` en presentes-hoy y agenda

Solo se **agregan** campos (`estado_atencion`); `presentes-hoy` sigue devolviendo también los turnos en atención (siguen `presente`) pero marcados.

**Files:**
- Modify: `backend_flask/app/routes/turnos_routes.py` (`api_turnos_presentes_hoy` ~L1517; `api_turnos` GET ~L374; `listar_turnos_grupales` ~L1135)
- Test: `backend_flask/tests/test_turnos_routes.py`

**Step 1: Pruebas que fallan**

Leer `test_listar_turnos_grupales_incluye_datos_de_cobertura` (~L218) como modelo. Agregar:

```python
def test_listar_turnos_grupales_incluye_estado_atencion(client, monkeypatch):
    # copiar el fixture de test_listar_turnos_grupales_incluye_datos_de_cobertura y agregar a la fila:
    #   "estado_asistencia": "presente", "atencion_inicio": datetime(2026, 11, 16, 10, 5),
    #   "atencion_fin": None, "ahora_db": datetime(2026, 11, 16, 10, 10),
    # (la fila ya trae fecha_inicio 10:00 y fecha_fin 10:30)
    ...
    assert response.get_json()[0]["estado_atencion"] == "en_atencion"


def test_presentes_hoy_marca_estado_atencion(client, monkeypatch):
    login_as(client, MockUser(user_id=7, rol="profesional"))
    filas = [
        {"id": 1, "paciente_id": 1, "fecha_inicio": datetime(2026, 11, 16, 10, 0), "fecha_fin": datetime(2026, 11, 16, 10, 30),
         "estado_asistencia": "presente", "es_grupal": 0, "grupo_id": None,
         "atencion_inicio": None, "atencion_fin": None, "ahora_db": datetime(2026, 11, 16, 10, 5), "paciente": "Ana Gomez"},
        {"id": 2, "paciente_id": 2, "fecha_inicio": datetime(2026, 11, 16, 10, 30), "fecha_fin": datetime(2026, 11, 16, 11, 0),
         "estado_asistencia": "presente", "es_grupal": 0, "grupo_id": None,
         "atencion_inicio": datetime(2026, 11, 16, 10, 31), "atencion_fin": None, "ahora_db": datetime(2026, 11, 16, 10, 5), "paciente": "Luis Perez"},
    ]
    cursor = FakeCursor(fetchall_results=[filas])
    monkeypatch.setattr(turnos_routes, "get_connection", lambda: FakeConnection(cursor))

    r = client.get("/api/turnos/presentes-hoy")

    estados = {t["turnoId"]: t["estado_atencion"] for t in r.get_json()}
    assert estados == {1: "esperando", 2: "en_atencion"}
    assert "ahora_db" not in r.get_json()[0]
```
(Completar las claves que `api_turnos_presentes_hoy` lea de cada fila — releer sus `for` de armado — con valores de relleno; el test debe fallar por `estado_atencion` ausente, no por `KeyError`.)

**Step 2:** Run `cd backend_flask && python -m pytest tests/test_turnos_routes.py -q` → FAIL.

**Step 3: Implementación**

- Importar arriba: `from app.utils.pantalla import anotar_estado_atencion`.
- `presentes-hoy`: en las **dos** consultas (profesional y resto), en **ambas mitades** del `UNION ALL`, agregar a la lista de columnas `t.atencion_inicio, t.atencion_fin, NOW() AS ahora_db` (mitad grupal: `tg.atencion_inicio, tg.atencion_fin, NOW() AS ahora_db`). Antes del bucle que arma `start`/`end`/`turnoId`: `anotar_estado_atencion(rows, quitar_tiempos=True)`.
- `api_turnos` (GET, ambas ramas del `if`): agregar `t.atencion_inicio, t.atencion_fin, NOW() AS ahora_db` al `SELECT`, llamar `anotar_estado_atencion(turnos)` tras `fetchall()` y sumar `"estado_atencion": t.get("estado_atencion")` al diccionario del evento.
- `listar_turnos_grupales`: igual (`tg.atencion_inicio, tg.atencion_fin, NOW() AS ahora_db`, `1 AS es_grupal` si no existe en el `SELECT`, `anotar_estado_atencion(rows)`, y `"estado_atencion": row.get("estado_atencion")` en el payload). Para que `estado_atencion` de un grupal cierre bien, la fila necesita `es_grupal` truthy: si el SELECT no la trae, agregar `1 AS es_grupal`.

**Step 4:** Run `cd backend_flask && python -m pytest tests/ -q` → PASS.

**Step 5: Commit**

```bash
git add backend_flask/app/routes/turnos_routes.py backend_flask/tests/test_turnos_routes.py
git commit -m "feat(turnos): estado_atencion en presentes-hoy y en la agenda"
```

---

### Task 7: Dashboard — "en curso" sale de los turnos en atención

`turno_en_curso` y `atenciones_en_curso` conservan sus nombres de campo; ahora salen de `estado_atencion == 'en_atencion'` y quedan vacíos si nadie fue llamado. Además cada turno del día lleva `estado_atencion`.

**Files:**
- Modify: `backend_flask/app/routes/dashboard_routes.py` (consulta de roles personales ~L207-249 y de administración ~L364-411)
- Test: `backend_flask/tests/test_dashboard_routes.py`

**Step 1: Pruebas que fallan**

```python
from app.routes import dashboard_routes


def test_atenciones_en_curso_solo_incluye_turnos_en_atencion_ordenados():
    turnos = [
        {"id": 1, "estado_atencion": "esperando", "atencion_inicio": None},
        {"id": 2, "estado_atencion": "en_atencion", "atencion_inicio": "2026-11-16T10:20:00"},
        {"id": 3, "estado_atencion": "atendido", "atencion_inicio": "2026-11-16T09:00:00"},
        {"id": 4, "estado_atencion": "en_atencion", "atencion_inicio": "2026-11-16T10:05:00"},
    ]
    en_curso = dashboard_routes._atenciones_en_curso(turnos)
    assert [t["id"] for t in en_curso] == [4, 2]


def test_atenciones_en_curso_vacio_si_nadie_fue_llamado():
    assert dashboard_routes._atenciones_en_curso([{"id": 1, "estado_atencion": "esperando"}]) == []
    assert dashboard_routes._atenciones_en_curso([]) == []
```

Además: buscar en `test_dashboard_routes.py` las aserciones sobre `turno_en_curso`/`atenciones_en_curso` (`grep -n "en_curso" backend_flask/tests/test_dashboard_routes.py`). Las que partían de un turno solo `presente` se **actualizan**: agregar `atencion_inicio` (datetime) y `ahora_db` a la fila del fixture para que quede `en_atencion`, y agregar un caso nuevo: turno `presente` sin llamar → `turno_en_curso is None`.

**Step 2:** Run `cd backend_flask && python -m pytest tests/test_dashboard_routes.py -q` → FAIL.

**Step 3: Implementación**

```python
from app.utils.pantalla import anotar_estado_atencion


def _atenciones_en_curso(turnos):
    en_atencion = [t for t in turnos if t.get("estado_atencion") == "en_atencion"]
    return sorted(en_atencion, key=lambda t: str(t.get("atencion_inicio") or ""))
```

- En las dos consultas del día (personal y administración), agregar a **cada mitad** del `UNION ALL` las columnas `t.atencion_inicio, t.atencion_fin, NOW() AS ahora_db` (mitad grupal `tg.…`; ambas mitades ya tienen `es_grupal`). No agregar `fetchone`s (los tests dependen del orden de la cola).
- Reemplazar `data["turnos"] = _formatear_turnos(cursor.fetchall())` por:

```python
            filas = cursor.fetchall()
            anotar_estado_atencion(filas)          # antes de _formatear_turnos: necesita los datetime crudos
            data["turnos"] = _formatear_turnos(filas)
```
- Personal (~L247-249) y administración (~L401-411): reemplazar el cálculo basado en `turnos_presentes` por

```python
            data["atenciones_en_curso"] = _atenciones_en_curso(data["turnos"])
            data["turno_en_curso"] = data["atenciones_en_curso"][-1] if data["atenciones_en_curso"] else None
```
  y borrar `turnos_presentes`/`ultimos_por_profesional` si quedan sin uso.
- `_formatear_turnos` ya conserva el resto de las claves, así que `estado_atencion` viaja sin más cambios (verificar con la prueba).

**Step 4:** Run `cd backend_flask && python -m pytest tests/ -q` → PASS.

**Step 5: Commit**

```bash
git add backend_flask/app/routes/dashboard_routes.py backend_flask/tests/test_dashboard_routes.py
git commit -m "feat(dashboard): atencion en curso a partir de los turnos en atencion"
```

---

### Task 8: Consultorio en usuarios y grupos

El `PUT` de usuario y de grupo acepta `consultorio` (los formularios siguen siendo solo del director). `mostrar_en_pantalla` **no** se edita aquí: se maneja desde la vista de pantalla (Task 9). Un grupo visible no puede quedar sin consultorio.

**Files:**
- Modify: `backend_flask/app/routes/usuarios_routes.py` (GET detalle ~L174-194, PUT ~L200-283)
- Modify: `backend_flask/app/routes/grupos_routes.py` (GET lista ~L47, GET uno ~L74, PUT ~L149)
- Test: `backend_flask/tests/test_usuarios_routes.py`, `backend_flask/tests/test_grupos_routes.py`

**Step 1: Pruebas que fallan**

Usuarios: buscar un test existente de `client.put("/api/usuarios/` en `test_usuarios_routes.py` y copiar su fixture/cola de `fetchone`. Nueva prueba:

```python
def test_actualizar_usuario_guarda_consultorio(client, monkeypatch):
    # fixture copiado del test de PUT existente
    ...
    response = client.put("/api/usuarios/5", json={"consultorio": "  3  "})
    assert response.status_code == 200
    update = [(q, p) for q, p in cursor.executed if q.strip().upper().startswith("UPDATE USUARIOS")][0]
    assert "consultorio = %s" in update[0]
    assert "3" in update[1]            # recortado
```
y una para vacío: `{"consultorio": "   "}` → el parámetro es `None`. Para el detalle: la fila devuelta por `GET /api/usuarios/5` incluye `consultorio`.

Grupos (modelo: fixtures de `test_grupos_routes.py`):

```python
def test_actualizar_grupo_guarda_consultorio(client, monkeypatch): ...      # UPDATE contiene "consultorio = %s"
def test_no_se_puede_quitar_consultorio_a_grupo_visible(client, monkeypatch):
    # fetchone del SELECT previo: {"mostrar_en_pantalla": 1}
    response = client.put("/api/grupos/3", json={"consultorio": ""})
    assert response.status_code == 400
    assert "visible" in response.get_json()["error"].lower()
```

**Step 2:** Run `cd backend_flask && python -m pytest tests/test_usuarios_routes.py tests/test_grupos_routes.py -q` → FAIL.

**Step 3: Implementación**

Helper compartido en `backend_flask/app/utils/pantalla.py`:

```python
def normalizar_consultorio(valor):
    """None si viene vacío; error si supera 50 caracteres. Devuelve (valor, error)."""
    if valor is None:
        return None, None
    texto = str(valor).strip()
    if not texto:
        return None, None
    if len(texto) > 50:
        return None, "El consultorio no puede superar los 50 caracteres"
    return texto, None
```
(agregar su prueba trivial a `test_pantalla_utils.py`: `"  3 "→"3"`, `"   "→None`, 51 caracteres → error).

- `usuarios_routes.py`: agregar `consultorio` al `SELECT` del GET detalle (y del GET lista). En el `PUT`, antes de armar el `UPDATE`: `if "consultorio" in data: consultorio, err = normalizar_consultorio(data["consultorio"]); if err: return 400; sets.append("consultorio = %s"); params.append(consultorio)`. No tocar `PROFESSIONAL_FIELDS`.
- `grupos_routes.py`: agregar `consultorio, mostrar_en_pantalla` a los `SELECT` de lista y detalle (y a la serialización: `"mostrar_en_pantalla": bool(...)`). En el `PUT`: si `"consultorio" in data`, normalizar; si el resultado es `None`, hacer `SELECT mostrar_en_pantalla FROM grupos_profesionales WHERE id = %s` y, si es 1, devolver `400 {"error": "El grupo está visible en la pantalla de llamados: ocultalo antes de quitarle el consultorio"}`; si no, `UPDATE grupos_profesionales SET consultorio = %s WHERE id = %s`.

**Step 4:** Run `cd backend_flask && python -m pytest tests/ -q` → PASS.

**Step 5: Commit**

```bash
git add backend_flask/app/utils/pantalla.py backend_flask/app/routes/usuarios_routes.py backend_flask/app/routes/grupos_routes.py backend_flask/tests/
git commit -m "feat: campo consultorio en profesionales y grupos"
```

---

### Task 9: Blueprint de pantalla — tarjetas, vista previa, visibles

**Files:**
- Create: `backend_flask/app/routes/pantalla_routes.py`
- Modify: `backend_flask/app/__init__.py` (import y `app.register_blueprint(bp_pantalla)` junto a los demás)
- Modify: `backend_flask/tests/conftest.py` (`FakeCursor` con `rowcount`)
- Test: `backend_flask/tests/test_pantalla_routes.py`

**Step 1: `FakeCursor.rowcount`** — en `conftest.py`, agregar parámetro `rowcount=1` al `__init__` y `self.rowcount = rowcount` (compatible hacia atrás).

**Step 2: Pruebas que fallan**

`backend_flask/tests/test_pantalla_routes.py`:

```python
import json
from datetime import datetime

from conftest import FakeConnection, FakeCursor, MockUser, login_as

from app.routes import pantalla_routes

AHORA = datetime(2026, 11, 16, 10, 40)


def preparar(monkeypatch, fetchone=None, fetchall=None, rowcount=1):
    cursor = FakeCursor(fetchone_results=fetchone, fetchall_results=fetchall, rowcount=rowcount)
    conn = FakeConnection(cursor)
    monkeypatch.setattr(pantalla_routes, "get_connection", lambda: conn)
    return cursor, conn


def turno_fila(tipo, entidad_id, tid, paciente_id, nombre, apellido, estado="presente",
               atencion_inicio=None, grupal=0, hora=(10, 0)):
    return {
        "tipo": tipo, "entidad_id": entidad_id, "id": tid,
        "fecha_inicio": datetime(2026, 11, 16, *hora), "fecha_fin": datetime(2026, 11, 16, hora[0], hora[1] + 30 if hora[1] == 0 else 0),
        "estado_asistencia": estado, "atencion_inicio": atencion_inicio, "atencion_fin": None,
        "es_grupal": grupal, "paciente_id": paciente_id,
        "paciente_nombre": nombre, "paciente_apellido": apellido, "ahora_db": AHORA,
    }


ENTIDADES = [
    {"tipo": "usuario", "id": 7, "nombre": "Dra. Pérez", "consultorio": "3"},
    {"tipo": "grupo", "id": 2, "nombre": "Rehabilitación", "consultorio": "Gimnasio"},
    {"tipo": "usuario", "id": 8, "nombre": "Dr. Sin Turnos", "consultorio": "4"},
]


def test_construir_tarjetas_separa_en_atencion_y_siguientes_con_nombre_abreviado():
    turnos = [
        turno_fila("usuario", 7, 1, 11, "María Elena", "Gómez", atencion_inicio=datetime(2026, 11, 16, 10, 35)),
        turno_fila("usuario", 7, 2, 12, "Juan", "Pérez", hora=(10, 30)),
        turno_fila("usuario", 7, 3, 13, "Ana", "López", estado="programado", hora=(11, 0)),
        turno_fila("grupo", 2, 4, 14, "Luis", "Díaz", grupal=1, atencion_inicio=datetime(2026, 11, 16, 10, 20)),
    ]
    cursor = FakeCursor(fetchall_results=[ENTIDADES, turnos])

    tarjetas = pantalla_routes.construir_tarjetas(cursor)

    assert [t["nombre"] for t in tarjetas] == ["Dra. Pérez", "Rehabilitación"]  # sin turnos hoy -> no aparece
    pérez = tarjetas[0]
    assert pérez["consultorio"] == "3"
    assert pérez["en_atencion"] == [{"nombre": "María G.", "atencion_inicio": "2026-11-16T10:35:00"}]
    assert pérez["siguientes"] == [{"nombre": "Juan P."}]       # el programado (no presente) no aparece
    assert tarjetas[1]["en_atencion"][0]["nombre"] == "Luis D."


def test_siguientes_son_maximo_tres_ordenados_por_horario():
    turnos = [turno_fila("usuario", 7, i, 20 + i, f"Paciente{i}", "Zeta", hora=(10 + i, 0)) for i in (4, 2, 3, 1)]
    cursor = FakeCursor(fetchall_results=[ENTIDADES, turnos])
    tarjetas = pantalla_routes.construir_tarjetas(cursor)
    assert [s["nombre"] for s in tarjetas[0]["siguientes"]] == ["Paciente1 Z.", "Paciente2 Z.", "Paciente3 Z."]


def test_tarjetas_no_exponen_datos_del_paciente():
    turnos = [turno_fila("usuario", 7, 1, 11, "María", "Gómez")]
    cursor = FakeCursor(fetchall_results=[ENTIDADES, turnos])
    texto = json.dumps(pantalla_routes.construir_tarjetas(cursor), ensure_ascii=False)
    assert "Gómez" not in texto and "paciente_id" not in texto and "dni" not in texto.lower()
    assert "motivo" not in texto and "especialidad" not in texto


def test_vista_previa_requiere_director_o_administrativo(client, monkeypatch):
    preparar(monkeypatch, fetchall=[[], []])
    login_as(client, MockUser(user_id=3, rol="profesional"))
    assert client.get("/api/pantalla/vista-previa").status_code == 403


def test_vista_previa_para_administrativo(client, monkeypatch):
    preparar(monkeypatch, fetchall=[ENTIDADES, []])
    login_as(client, MockUser(user_id=3, rol="administrativo"))
    r = client.get("/api/pantalla/vista-previa")
    assert r.status_code == 200 and r.get_json()["tarjetas"] == []


def test_visibles_lista_con_flag_de_turnos_hoy(client, monkeypatch):
    filas = [{"tipo": "usuario", "id": 7, "nombre": "Dra. Pérez", "consultorio": "3", "mostrar_en_pantalla": 1, "tiene_turnos_hoy": 1}]
    preparar(monkeypatch, fetchall=[filas])
    login_as(client, MockUser(user_id=3, rol="director"))
    r = client.get("/api/pantalla/visibles")
    assert r.status_code == 200
    assert r.get_json()[0] == {"tipo": "usuario", "id": 7, "nombre": "Dra. Pérez", "consultorio": "3",
                               "mostrar_en_pantalla": True, "tiene_turnos_hoy": True}


def test_patch_visible_activa_usuario(client, monkeypatch):
    cursor, conn = preparar(monkeypatch, fetchone=[{"id": 7, "consultorio": None, "mostrar_en_pantalla": 0}])
    login_as(client, MockUser(user_id=3, rol="administrativo"))
    r = client.patch("/api/pantalla/visibles/usuario/7", json={"mostrar_en_pantalla": True, "consultorio": " 3 "})
    assert r.status_code == 200 and conn.committed
    update = [(q, p) for q, p in cursor.executed if q.startswith("UPDATE usuarios")][0]
    assert update[1] == ("3", 1, 7)


def test_patch_grupo_visible_sin_consultorio_se_rechaza(client, monkeypatch):
    cursor, conn = preparar(monkeypatch, fetchone=[{"id": 2, "consultorio": None, "mostrar_en_pantalla": 0}])
    login_as(client, MockUser(user_id=3, rol="director"))
    r = client.patch("/api/pantalla/visibles/grupo/2", json={"mostrar_en_pantalla": True})
    assert r.status_code == 400 and not conn.committed


def test_patch_quitar_consultorio_a_grupo_visible_se_rechaza(client, monkeypatch):
    preparar(monkeypatch, fetchone=[{"id": 2, "consultorio": "Gimnasio", "mostrar_en_pantalla": 1}])
    login_as(client, MockUser(user_id=3, rol="director"))
    assert client.patch("/api/pantalla/visibles/grupo/2", json={"consultorio": ""}).status_code == 400


def test_patch_tipo_invalido_devuelve_404(client, monkeypatch):
    preparar(monkeypatch)
    login_as(client, MockUser(user_id=3, rol="director"))
    assert client.patch("/api/pantalla/visibles/otro/2", json={"mostrar_en_pantalla": True}).status_code == 404


def test_patch_visible_prohibido_para_profesional(client, monkeypatch):
    preparar(monkeypatch)
    login_as(client, MockUser(user_id=3, rol="profesional"))
    assert client.patch("/api/pantalla/visibles/usuario/7", json={"mostrar_en_pantalla": True}).status_code == 403
```

**Step 3:** Run `cd backend_flask && python -m pytest tests/test_pantalla_routes.py -q` → FAIL (`ModuleNotFoundError`).

**Step 4: Implementación** — `backend_flask/app/routes/pantalla_routes.py`:

```python
from flask import Blueprint, jsonify, request
from flask_login import current_user, login_required

from app.database import get_connection
from app.utils.pantalla import (
    abreviar_pacientes,
    anotar_estado_atencion,
    normalizar_consultorio,
)
from app.utils.permisos import requiere_rol

bp_pantalla = Blueprint("pantalla", __name__)

ROLES_CONFIG_PANTALLA = ("director", "administrativo")
MAX_SIGUIENTES = 3
TABLAS_VISIBLES = {"usuario": "usuarios", "grupo": "grupos_profesionales"}

SQL_ENTIDADES_VISIBLES = """
    SELECT 'usuario' AS tipo, u.id, u.nombre, u.consultorio
    FROM usuarios u
    WHERE u.mostrar_en_pantalla = 1 AND u.activo = 1 AND u.rol IN ('profesional', 'area')
    UNION ALL
    SELECT 'grupo' AS tipo, g.id, g.nombre, g.consultorio
    FROM grupos_profesionales g
    WHERE g.mostrar_en_pantalla = 1 AND g.consultorio IS NOT NULL AND g.consultorio <> ''
"""

SQL_TURNOS_HOY = """
    SELECT 'usuario' AS tipo, t.usuario_id AS entidad_id, t.id, t.fecha_inicio, t.fecha_fin,
           t.estado_asistencia, t.atencion_inicio, t.atencion_fin, 0 AS es_grupal,
           p.id AS paciente_id, p.nombre AS paciente_nombre, p.apellido AS paciente_apellido,
           NOW() AS ahora_db
    FROM turnos t
    JOIN pacientes p ON p.id = t.paciente_id
    WHERE DATE(t.fecha_inicio) = CURDATE()
    UNION ALL
    SELECT 'grupo' AS tipo, tg.grupo_id AS entidad_id, tg.id, tg.fecha_inicio, tg.fecha_fin,
           tg.estado_asistencia, tg.atencion_inicio, tg.atencion_fin, 1 AS es_grupal,
           p.id AS paciente_id, p.nombre AS paciente_nombre, p.apellido AS paciente_apellido,
           NOW() AS ahora_db
    FROM turnos_grupales tg
    JOIN pacientes p ON p.id = tg.paciente_id
    WHERE DATE(tg.fecha_inicio) = CURDATE()
"""

SQL_VISIBLES = """
    SELECT 'usuario' AS tipo, u.id, u.nombre, u.consultorio, u.mostrar_en_pantalla,
           EXISTS(SELECT 1 FROM turnos t WHERE t.usuario_id = u.id AND DATE(t.fecha_inicio) = CURDATE()) AS tiene_turnos_hoy
    FROM usuarios u
    WHERE u.activo = 1 AND u.rol IN ('profesional', 'area')
    UNION ALL
    SELECT 'grupo' AS tipo, g.id, g.nombre, g.consultorio, g.mostrar_en_pantalla,
           EXISTS(SELECT 1 FROM turnos_grupales tg WHERE tg.grupo_id = g.id AND DATE(tg.fecha_inicio) = CURDATE()) AS tiene_turnos_hoy
    FROM grupos_profesionales g
    ORDER BY tipo, nombre
"""


def _iso(dt):
    return dt.strftime("%Y-%m-%dT%H:%M:%S") if dt else None


def construir_tarjetas(cursor):
    """Función única que usan el televisor y la vista previa. Solo devuelve Nombre abreviado."""
    cursor.execute(SQL_ENTIDADES_VISIBLES)
    entidades = cursor.fetchall()
    cursor.execute(SQL_TURNOS_HOY)
    turnos = cursor.fetchall()
    anotar_estado_atencion(turnos)

    por_entidad = {}
    for t in turnos:
        por_entidad.setdefault((t["tipo"], t["entidad_id"]), []).append(t)

    crudas = []
    mostrados = []
    for e in entidades:
        del_dia = por_entidad.get((e["tipo"], e["id"]))
        if not del_dia:
            continue  # de los visibles, solo aparecen los que tienen turnos hoy
        en_atencion = sorted(
            (t for t in del_dia if t["estado_atencion"] == "en_atencion"), key=lambda t: t["atencion_inicio"]
        )
        siguientes = sorted(
            (t for t in del_dia if t["estado_atencion"] == "esperando"), key=lambda t: t["fecha_inicio"]
        )[:MAX_SIGUIENTES]
        crudas.append((e, en_atencion, siguientes))
        mostrados.extend(en_atencion + siguientes)

    nombres = abreviar_pacientes(
        [{"id": t["paciente_id"], "nombre": t["paciente_nombre"], "apellido": t["paciente_apellido"]} for t in mostrados]
    )
    return [
        {
            "tipo": e["tipo"],
            "id": e["id"],
            "consultorio": e["consultorio"] or None,
            "nombre": e["nombre"],
            "en_atencion": [
                {"nombre": nombres[t["paciente_id"]], "atencion_inicio": _iso(t["atencion_inicio"])} for t in en_atencion
            ],
            "siguientes": [{"nombre": nombres[t["paciente_id"]]} for t in siguientes],
        }
        for e, en_atencion, siguientes in crudas
    ]


@bp_pantalla.route("/api/pantalla/vista-previa", methods=["GET"])
@login_required
@requiere_rol(*ROLES_CONFIG_PANTALLA)
def vista_previa():
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        return jsonify({"tarjetas": construir_tarjetas(cursor)})
    finally:
        cursor.close()
        conn.close()


@bp_pantalla.route("/api/pantalla/visibles", methods=["GET"])
@login_required
@requiere_rol(*ROLES_CONFIG_PANTALLA)
def listar_visibles():
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute(SQL_VISIBLES)
        return jsonify(
            [
                {
                    "tipo": r["tipo"],
                    "id": r["id"],
                    "nombre": r["nombre"],
                    "consultorio": r["consultorio"],
                    "mostrar_en_pantalla": bool(r["mostrar_en_pantalla"]),
                    "tiene_turnos_hoy": bool(r["tiene_turnos_hoy"]),
                }
                for r in cursor.fetchall()
            ]
        )
    finally:
        cursor.close()
        conn.close()


@bp_pantalla.route("/api/pantalla/visibles/<tipo>/<int:entidad_id>", methods=["PATCH"])
@login_required
@requiere_rol(*ROLES_CONFIG_PANTALLA)
def actualizar_visible(tipo, entidad_id):
    tabla = TABLAS_VISIBLES.get(tipo)
    if not tabla:
        return jsonify({"error": "Tipo inválido"}), 404
    data = request.get_json(silent=True) or {}

    conn = get_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute(f"SELECT id, consultorio, mostrar_en_pantalla FROM {tabla} WHERE id = %s", (entidad_id,))
        actual = cursor.fetchone()
        if not actual:
            return jsonify({"error": "No encontrado"}), 404

        consultorio = actual["consultorio"]
        if "consultorio" in data:
            consultorio, err = normalizar_consultorio(data["consultorio"])
            if err:
                return jsonify({"error": err}), 400
        visible = bool(actual["mostrar_en_pantalla"])
        if "mostrar_en_pantalla" in data:
            visible = bool(data["mostrar_en_pantalla"])

        if tipo == "grupo" and visible and not consultorio:
            return jsonify({"error": "Un grupo necesita consultorio para estar visible en la pantalla"}), 400

        cursor.execute(
            f"UPDATE {tabla} SET consultorio = %s, mostrar_en_pantalla = %s WHERE id = %s",
            (consultorio, 1 if visible else 0, entidad_id),
        )
        conn.commit()
        return jsonify({"consultorio": consultorio, "mostrar_en_pantalla": visible})
    except Exception:
        conn.rollback()
        raise
    finally:
        cursor.close()
        conn.close()
```

Registrar en `backend_flask/app/__init__.py`: `from app.routes.pantalla_routes import bp_pantalla` y `app.register_blueprint(bp_pantalla)`.

**Step 5:** Run `cd backend_flask && python -m pytest tests/ -q` → PASS.

**Step 6: Commit**

```bash
git add backend_flask/app/routes/pantalla_routes.py backend_flask/app/__init__.py backend_flask/tests/conftest.py backend_flask/tests/test_pantalla_routes.py
git commit -m "feat(pantalla): tarjetas, vista previa y lista de visibles"
```

---

### Task 10: Vincular televisores y endpoints públicos (ADR 0001)

Sin sesión: `POST /api/pantalla/vinculacion` y `GET /api/pantalla/llamados` (clave en `X-Pantalla-Clave`). Con sesión (director): `GET/POST /api/pantalla/televisores`, `DELETE /api/pantalla/televisores/<id>`.

**Files:**
- Modify: `backend_flask/app/routes/pantalla_routes.py`
- Test: `backend_flask/tests/test_pantalla_routes.py`

**Step 1: Pruebas que fallan** (agregar)

```python
from mysql.connector import IntegrityError

from app.utils.pantalla import hash_clave


def test_vinculacion_crea_codigo_y_clave_sin_sesion(client, monkeypatch):
    cursor, conn = preparar(monkeypatch, fetchone=[{"n": 0}])
    r = client.post("/api/pantalla/vinculacion")
    assert r.status_code == 201
    body = r.get_json()
    assert len(body["codigo"]) == 6 and len(body["clave"]) >= 32
    insert = [(q, p) for q, p in cursor.executed if q.startswith("INSERT INTO pantallas")][0]
    assert insert[1][1] == hash_clave(body["clave"])        # se guarda el hash...
    assert body["clave"] not in str(insert[1])              # ...nunca la clave
    assert any(q.startswith("DELETE FROM pantallas") for q, _ in cursor.executed)  # limpia vencidos
    assert conn.committed


def test_vinculacion_con_20_pendientes_devuelve_429(client, monkeypatch):
    cursor, conn = preparar(monkeypatch, fetchone=[{"n": 20}])
    r = client.post("/api/pantalla/vinculacion")
    assert r.status_code == 429
    assert not any(q.startswith("INSERT") for q, _ in cursor.executed)


def test_vinculacion_reintenta_si_el_codigo_ya_existe(client, monkeypatch):
    cursor = FakeCursor(fetchone_results=[{"n": 0}], execute_side_effects=[None, None, IntegrityError("dup")])
    conn = FakeConnection(cursor)
    monkeypatch.setattr(pantalla_routes, "get_connection", lambda: conn)
    assert client.post("/api/pantalla/vinculacion").status_code == 201
    assert len([q for q, _ in cursor.executed if q.startswith("INSERT INTO pantallas")]) == 2


def test_llamados_sin_clave_devuelve_401(client):
    assert client.get("/api/pantalla/llamados").status_code == 401


def test_llamados_clave_desconocida_devuelve_401(client, monkeypatch):
    preparar(monkeypatch, fetchone=[None])
    assert client.get("/api/pantalla/llamados", headers={"X-Pantalla-Clave": "x"}).status_code == 401


def test_llamados_pendiente_devuelve_el_codigo(client, monkeypatch):
    fila = {"id": 1, "codigo": "K7M2QX", "vinculada_en": None, "revocada_en": None, "segundos_restantes": 400}
    preparar(monkeypatch, fetchone=[fila])
    r = client.get("/api/pantalla/llamados", headers={"X-Pantalla-Clave": "abc"})
    assert r.status_code == 200
    assert r.get_json() == {"estado": "pendiente", "codigo": "K7M2QX", "expira_en_segundos": 400}


def test_llamados_codigo_vencido_devuelve_401(client, monkeypatch):
    fila = {"id": 1, "codigo": "K7M2QX", "vinculada_en": None, "revocada_en": None, "segundos_restantes": -5}
    preparar(monkeypatch, fetchone=[fila])
    assert client.get("/api/pantalla/llamados", headers={"X-Pantalla-Clave": "abc"}).status_code == 401


def test_llamados_revocada_devuelve_401(client, monkeypatch):
    fila = {"id": 1, "codigo": None, "vinculada_en": AHORA, "revocada_en": AHORA, "segundos_restantes": None}
    preparar(monkeypatch, fetchone=[fila])
    assert client.get("/api/pantalla/llamados", headers={"X-Pantalla-Clave": "abc"}).status_code == 401


def test_llamados_vinculada_devuelve_tarjetas_y_registra_acceso(client, monkeypatch):
    fila = {"id": 1, "codigo": None, "vinculada_en": AHORA, "revocada_en": None, "segundos_restantes": None}
    cursor, conn = preparar(monkeypatch, fetchone=[fila], fetchall=[ENTIDADES, [turno_fila("usuario", 7, 1, 11, "María", "Gómez")]])
    r = client.get("/api/pantalla/llamados", headers={"X-Pantalla-Clave": "abc"})
    assert r.status_code == 200
    body = r.get_json()
    assert body["estado"] == "vinculada" and body["tarjetas"][0]["siguientes"] == [{"nombre": "María G."}]
    assert any("SET ultimo_acceso = NOW()" in q for q, _ in cursor.executed)
    assert cursor.executed[0][1] == (hash_clave("abc"),)    # busca por hash


def test_vincular_televisor_requiere_director(client, monkeypatch):
    preparar(monkeypatch)
    login_as(client, MockUser(user_id=3, rol="administrativo"))
    assert client.post("/api/pantalla/televisores", json={"codigo": "K7M2QX", "nombre": "Sala"}).status_code == 403


def test_vincular_televisor_ok(client, monkeypatch):
    cursor, conn = preparar(monkeypatch, rowcount=1)
    login_as(client, MockUser(user_id=3, rol="director"))
    r = client.post("/api/pantalla/televisores", json={"codigo": " k7m2qx ", "nombre": "Sala principal"})
    assert r.status_code == 200 and conn.committed
    assert cursor.executed[0][1] == ("Sala principal", 3, "K7M2QX")      # código normalizado a mayúsculas


def test_vincular_codigo_invalido_o_vencido_devuelve_400(client, monkeypatch):
    preparar(monkeypatch, rowcount=0)
    login_as(client, MockUser(user_id=3, rol="director"))
    r = client.post("/api/pantalla/televisores", json={"codigo": "ZZZZZZ", "nombre": "Sala"})
    assert r.status_code == 400 and "inválido" in r.get_json()["error"].lower()


def test_vincular_exige_nombre_y_codigo(client, monkeypatch):
    preparar(monkeypatch)
    login_as(client, MockUser(user_id=3, rol="director"))
    assert client.post("/api/pantalla/televisores", json={"codigo": "K7M2QX"}).status_code == 400


def test_listar_televisores_director(client, monkeypatch):
    fila = {"id": 4, "nombre": "Sala", "vinculada_en": AHORA, "ultimo_acceso": AHORA}
    preparar(monkeypatch, fetchall=[[fila]])
    login_as(client, MockUser(user_id=3, rol="director"))
    r = client.get("/api/pantalla/televisores")
    assert r.status_code == 200 and r.get_json()[0]["nombre"] == "Sala"
    assert "clave" not in str(r.get_json())


def test_desvincular_televisor(client, monkeypatch):
    cursor, conn = preparar(monkeypatch, rowcount=1)
    login_as(client, MockUser(user_id=3, rol="director"))
    assert client.delete("/api/pantalla/televisores/4").status_code == 200
    assert "SET revocada_en = NOW()" in cursor.executed[0][0] and conn.committed


def test_desvincular_inexistente_devuelve_404(client, monkeypatch):
    preparar(monkeypatch, rowcount=0)
    login_as(client, MockUser(user_id=3, rol="director"))
    assert client.delete("/api/pantalla/televisores/4").status_code == 404
```

**Step 2:** Run `cd backend_flask && python -m pytest tests/test_pantalla_routes.py -q` → FAIL.

**Step 3: Implementación** (agregar a `pantalla_routes.py`)

```python
from mysql.connector import IntegrityError

from app.utils.pantalla import (
    MAX_CODIGOS_PENDIENTES,
    MINUTOS_VIGENCIA_CODIGO,
    generar_clave,
    generar_codigo,
    hash_clave,
)

CABECERA_CLAVE = "X-Pantalla-Clave"


# ---------- Sin sesión (ADR 0001) ----------

@bp_pantalla.route("/api/pantalla/vinculacion", methods=["POST"])
def solicitar_vinculacion():
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute("DELETE FROM pantallas WHERE vinculada_en IS NULL AND codigo_expira < NOW()")
        cursor.execute("SELECT COUNT(*) AS n FROM pantallas WHERE vinculada_en IS NULL AND revocada_en IS NULL")
        if cursor.fetchone()["n"] >= MAX_CODIGOS_PENDIENTES:
            conn.commit()
            return jsonify({"error": "Hay demasiados pedidos pendientes. Probá en unos minutos."}), 429

        clave = generar_clave()
        for _ in range(5):
            codigo = generar_codigo()
            try:
                cursor.execute(
                    """
                    INSERT INTO pantallas (codigo, codigo_expira, clave_hash)
                    VALUES (%s, DATE_ADD(NOW(), INTERVAL %s MINUTE), %s)
                    """,
                    (codigo, MINUTOS_VIGENCIA_CODIGO, hash_clave(clave)),
                )
            except IntegrityError:
                continue  # código repetido: probar otro
            conn.commit()
            return (
                jsonify({"codigo": codigo, "clave": clave, "expira_en_segundos": MINUTOS_VIGENCIA_CODIGO * 60}),
                201,
            )
        conn.rollback()
        return jsonify({"error": "No se pudo generar un código. Reintentá."}), 503
    except Exception:
        conn.rollback()
        raise
    finally:
        cursor.close()
        conn.close()


@bp_pantalla.route("/api/pantalla/llamados", methods=["GET"])
def llamados():
    clave = request.headers.get(CABECERA_CLAVE, "").strip()
    if not clave:
        return jsonify({"error": "No autorizado"}), 401

    conn = get_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute(
            """
            SELECT id, codigo, vinculada_en, revocada_en,
                   TIMESTAMPDIFF(SECOND, NOW(), codigo_expira) AS segundos_restantes
            FROM pantallas WHERE clave_hash = %s
            """,
            (hash_clave(clave),),
        )
        fila = cursor.fetchone()
        if not fila or fila["revocada_en"]:
            return jsonify({"error": "No autorizado"}), 401

        if not fila["vinculada_en"]:
            if fila["segundos_restantes"] is None or fila["segundos_restantes"] <= 0:
                return jsonify({"error": "Código vencido"}), 401
            return jsonify(
                {"estado": "pendiente", "codigo": fila["codigo"], "expira_en_segundos": fila["segundos_restantes"]}
            )

        cursor.execute("UPDATE pantallas SET ultimo_acceso = NOW() WHERE id = %s", (fila["id"],))
        conn.commit()
        return jsonify({"estado": "vinculada", "tarjetas": construir_tarjetas(cursor)})
    finally:
        cursor.close()
        conn.close()


# ---------- Con sesión: televisores (solo director) ----------

@bp_pantalla.route("/api/pantalla/televisores", methods=["GET"])
@login_required
@requiere_rol("director")
def listar_televisores():
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute(
            """
            SELECT id, nombre, vinculada_en, ultimo_acceso
            FROM pantallas
            WHERE vinculada_en IS NOT NULL AND revocada_en IS NULL
            ORDER BY vinculada_en DESC
            """
        )
        return jsonify(
            [
                {
                    "id": r["id"],
                    "nombre": r["nombre"],
                    "vinculada_en": _iso(r["vinculada_en"]),
                    "ultimo_acceso": _iso(r["ultimo_acceso"]),
                }
                for r in cursor.fetchall()
            ]
        )
    finally:
        cursor.close()
        conn.close()


@bp_pantalla.route("/api/pantalla/televisores", methods=["POST"])
@login_required
@requiere_rol("director")
def vincular_televisor():
    data = request.get_json(silent=True) or {}
    codigo = str(data.get("codigo") or "").strip().upper()
    nombre = str(data.get("nombre") or "").strip()
    if not codigo or not nombre:
        return jsonify({"error": "Código y nombre son obligatorios"}), 400
    if len(nombre) > 100:
        return jsonify({"error": "El nombre no puede superar los 100 caracteres"}), 400

    conn = get_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute(
            """
            UPDATE pantallas
            SET nombre = %s, vinculada_en = NOW(), vinculada_por = %s, codigo = NULL, codigo_expira = NULL
            WHERE codigo = %s AND vinculada_en IS NULL AND revocada_en IS NULL AND codigo_expira >= NOW()
            """,
            (nombre, current_user.id, codigo),
        )
        if cursor.rowcount == 0:
            conn.rollback()
            return jsonify({"error": "Código inválido o vencido"}), 400
        conn.commit()
        return jsonify({"message": "Televisor vinculado"})
    except Exception:
        conn.rollback()
        raise
    finally:
        cursor.close()
        conn.close()


@bp_pantalla.route("/api/pantalla/televisores/<int:tv_id>", methods=["DELETE"])
@login_required
@requiere_rol("director")
def desvincular_televisor(tv_id):
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute(
            "UPDATE pantallas SET revocada_en = NOW() WHERE id = %s AND vinculada_en IS NOT NULL AND revocada_en IS NULL",
            (tv_id,),
        )
        if cursor.rowcount == 0:
            conn.rollback()
            return jsonify({"error": "Televisor no encontrado"}), 404
        conn.commit()
        return jsonify({"message": "Televisor desvinculado"})
    except Exception:
        conn.rollback()
        raise
    finally:
        cursor.close()
        conn.close()
```

**Step 4:** Run `cd backend_flask && python -m pytest tests/ -q` → PASS (toda la suite del backend).

**Step 5: Commit**

```bash
git add backend_flask/app/routes/pantalla_routes.py backend_flask/tests/test_pantalla_routes.py
git commit -m "feat(pantalla): vinculacion de televisores y endpoint publico de llamados"
```

---

### Task 11: Frontend — servicios y extracción del tono

**Files:**
- Create: `frontend/src/service/pantallaService.js`, `frontend/src/utils/avisoSonoro.js`
- Modify: `frontend/src/service/turnosService.js`, `frontend/src/layout/composables/usePacientesPresentes.js`
- Test: `frontend/src/layout/composables/usePacientesPresentes.test.js` (debe seguir pasando)

**Step 1: Mover el tono** — crear `frontend/src/utils/avisoSonoro.js` con la función `reproducirAvisoSonoro` copiada **tal cual** de `usePacientesPresentes.js` (L53-83, dos tonos senoidales 659.25 Hz y 880 Hz), exportada:

```js
export function reproducirAvisoSonoro() {
    // ... cuerpo idéntico al actual (AudioContext, osc1/osc2 con sus ganancias, try/catch vacío con el mismo comentario)
}
```
En `usePacientesPresentes.js`, borrar la función local y agregar `import { reproducirAvisoSonoro } from '@/utils/avisoSonoro';`.

**Step 2: Verificar que no se rompió nada**

Run: `cd frontend && npx vitest run src/layout/composables/usePacientesPresentes.test.js`
Expected: PASS (mismo comportamiento).

**Step 3: Servicios**

Agregar a `turnosService.js` (dentro del objeto exportado):

```js
    llamar(id) {
        return api.post(`/turnos/${id}/llamar`, {}, { withCredentials: true });
    },
    finalizar(id) {
        return api.post(`/turnos/${id}/finalizar`, {}, { withCredentials: true });
    },
    llamarGrupal(turnoGrupalId) {
        return api.post(`/turnos/grupales/${turnoGrupalId}/llamar`, {}, { withCredentials: true });
    }
```

`frontend/src/service/pantallaService.js`:

```js
import api from '@/api/axios';

export const CABECERA_CLAVE = 'X-Pantalla-Clave';

export default {
    // Televisor (sin sesión)
    solicitarVinculacion() {
        return api.post('/pantalla/vinculacion', {}, { withCredentials: false });
    },
    obtenerLlamados(clave) {
        return api.get('/pantalla/llamados', { headers: { [CABECERA_CLAVE]: clave }, withCredentials: false });
    },
    // Configuración (con sesión)
    vistaPrevia() {
        return api.get('/pantalla/vista-previa');
    },
    listarVisibles() {
        return api.get('/pantalla/visibles');
    },
    actualizarVisible(tipo, id, cambios) {
        return api.patch(`/pantalla/visibles/${tipo}/${id}`, cambios);
    },
    listarTelevisores() {
        return api.get('/pantalla/televisores');
    },
    vincularTelevisor({ codigo, nombre }) {
        return api.post('/pantalla/televisores', { codigo, nombre });
    },
    desvincularTelevisor(id) {
        return api.delete(`/pantalla/televisores/${id}`);
    }
};
```

**Step 4: Commit**

```bash
git add frontend/src/service frontend/src/utils/avisoSonoro.js frontend/src/layout/composables/usePacientesPresentes.js
git commit -m "feat(frontend): servicios de pantalla y llamado; tono de aviso reutilizable"
```

---

### Task 12: Frontend — helpers de tarjetas y lógica del televisor

**Files:**
- Create: `frontend/src/utils/pantallaTarjetas.js` + `frontend/src/utils/pantallaTarjetas.test.js`
- Create: `frontend/src/composables/usePantallaTV.js` + `frontend/src/composables/usePantallaTV.test.js`

**Step 1: Pruebas que fallan** — `frontend/src/utils/pantallaTarjetas.test.js`:

```js
import { describe, it, expect } from 'vitest';
import { ordenarTarjetas, paginar, detectarLlamadosNuevos } from './pantallaTarjetas';

const t = (nombre, consultorio, extra = {}) => ({ tipo: 'usuario', id: nombre, nombre, consultorio, en_atencion: [], siguientes: [], ...extra });

describe('ordenarTarjetas', () => {
    it('numerados ascendente, luego espacios con nombre, luego sin consultorio', () => {
        const orden = ordenarTarjetas([
            t('Zeta', null),
            t('Gim', 'Gimnasio'),
            t('Dos', '10'),
            t('Uno', '2'),
            t('Alfa', null),
            t('Sala', 'Box A')
        ]).map((x) => x.nombre);
        expect(orden).toEqual(['Uno', 'Dos', 'Sala', 'Gim', 'Alfa', 'Zeta']);
    });

    it('no modifica el arreglo original', () => {
        const original = [t('B', '2'), t('A', '1')];
        ordenarTarjetas(original);
        expect(original[0].nombre).toBe('B');
    });
});

describe('paginar', () => {
    it('divide en páginas de hasta 12', () => {
        const tarjetas = Array.from({ length: 25 }, (_, i) => t(`P${i}`, String(i)));
        const paginas = paginar(tarjetas, 12);
        expect(paginas.map((p) => p.length)).toEqual([12, 12, 1]);
    });
    it('sin tarjetas devuelve cero páginas', () => {
        expect(paginar([], 12)).toEqual([]);
    });
});

describe('detectarLlamadosNuevos', () => {
    const conLlamado = (inicio) => [t('Dra', '3', { en_atencion: [{ nombre: 'Ana G.', atencion_inicio: inicio }] })];

    it('la primera carga nunca suena', () => {
        const r = detectarLlamadosNuevos(null, conLlamado('2026-11-16T10:00:00'));
        expect(r.nuevos).toBe(false);
        expect(r.vistos.size).toBe(1);
    });
    it('mismo llamado no suena', () => {
        const a = detectarLlamadosNuevos(null, conLlamado('2026-11-16T10:00:00'));
        expect(detectarLlamadosNuevos(a.vistos, conLlamado('2026-11-16T10:00:00')).nuevos).toBe(false);
    });
    it('paciente nuevo suena', () => {
        const a = detectarLlamadosNuevos(null, []);
        expect(detectarLlamadosNuevos(a.vistos, conLlamado('2026-11-16T10:05:00')).nuevos).toBe(true);
    });
    it('volver a llamar (atencion_inicio cambió) suena', () => {
        const a = detectarLlamadosNuevos(null, conLlamado('2026-11-16T10:00:00'));
        expect(detectarLlamadosNuevos(a.vistos, conLlamado('2026-11-16T10:07:00')).nuevos).toBe(true);
    });
    it('que termine una atención no suena', () => {
        const a = detectarLlamadosNuevos(null, conLlamado('2026-11-16T10:00:00'));
        expect(detectarLlamadosNuevos(a.vistos, []).nuevos).toBe(false);
    });
});
```

`frontend/src/composables/usePantallaTV.test.js`:

```js
import { describe, it, expect, vi, beforeEach } from 'vitest';

vi.mock('@/service/pantallaService', () => ({
    default: { solicitarVinculacion: vi.fn(), obtenerLlamados: vi.fn() }
}));
vi.mock('@/utils/avisoSonoro', () => ({ reproducirAvisoSonoro: vi.fn() }));

import pantallaService from '@/service/pantallaService';
import { reproducirAvisoSonoro } from '@/utils/avisoSonoro';
import { usePantallaTV, CLAVE_STORAGE } from './usePantallaTV';

const tarjeta = (inicio) => ({ tipo: 'usuario', id: 1, nombre: 'Dra', consultorio: '3', siguientes: [], en_atencion: inicio ? [{ nombre: 'Ana G.', atencion_inicio: inicio }] : [] });

describe('usePantallaTV', () => {
    beforeEach(() => {
        vi.clearAllMocks();
        window.localStorage.clear();
    });

    it('sin clave guardada pide vinculación y muestra el código', async () => {
        pantallaService.solicitarVinculacion.mockResolvedValue({ data: { codigo: 'K7M2QX', clave: 'clave-1' } });
        pantallaService.obtenerLlamados.mockResolvedValue({ data: { estado: 'pendiente', codigo: 'K7M2QX' } });
        const tv = usePantallaTV();
        await tv.ciclo();
        expect(window.localStorage.getItem(CLAVE_STORAGE)).toBe('clave-1');
        expect(tv.estado.value).toBe('pendiente');
        expect(tv.codigo.value).toBe('K7M2QX');
    });

    it('con clave guardada no pide otra vinculación', async () => {
        window.localStorage.setItem(CLAVE_STORAGE, 'guardada');
        pantallaService.obtenerLlamados.mockResolvedValue({ data: { estado: 'vinculada', tarjetas: [tarjeta()] } });
        const tv = usePantallaTV();
        await tv.ciclo();
        expect(pantallaService.solicitarVinculacion).not.toHaveBeenCalled();
        expect(pantallaService.obtenerLlamados).toHaveBeenCalledWith('guardada');
        expect(tv.estado.value).toBe('vinculada');
        expect(tv.tarjetas.value).toHaveLength(1);
    });

    it('401 borra la clave y vuelve a empezar', async () => {
        window.localStorage.setItem(CLAVE_STORAGE, 'revocada');
        pantallaService.obtenerLlamados.mockRejectedValue({ response: { status: 401 } });
        const tv = usePantallaTV();
        await tv.ciclo();
        expect(window.localStorage.getItem(CLAVE_STORAGE)).toBeNull();
        expect(tv.estado.value).toBe('iniciando');
        expect(tv.tarjetas.value).toEqual([]);
    });

    it('429 muestra el aviso de límite', async () => {
        pantallaService.solicitarVinculacion.mockRejectedValue({ response: { status: 429 } });
        const tv = usePantallaTV();
        await tv.ciclo();
        expect(tv.estado.value).toBe('limite');
    });

    it('suena solo con un llamado posterior a la primera carga y solo con sonido activado', async () => {
        window.localStorage.setItem(CLAVE_STORAGE, 'k');
        const tv = usePantallaTV();
        pantallaService.obtenerLlamados.mockResolvedValueOnce({ data: { estado: 'vinculada', tarjetas: [tarjeta('2026-11-16T10:00:00')] } });
        await tv.ciclo();
        expect(reproducirAvisoSonoro).not.toHaveBeenCalled(); // primera carga

        pantallaService.obtenerLlamados.mockResolvedValueOnce({ data: { estado: 'vinculada', tarjetas: [tarjeta('2026-11-16T10:05:00')] } });
        await tv.ciclo();
        expect(reproducirAvisoSonoro).not.toHaveBeenCalled(); // sonido sin activar

        tv.activarSonido();
        expect(reproducirAvisoSonoro).toHaveBeenCalledTimes(1); // el tono de prueba al activar
        pantallaService.obtenerLlamados.mockResolvedValueOnce({ data: { estado: 'vinculada', tarjetas: [tarjeta('2026-11-16T10:09:00')] } });
        await tv.ciclo();
        expect(reproducirAvisoSonoro).toHaveBeenCalledTimes(2);
    });

    it('un error de red solo oculta las tarjetas después de 30 s sin respuesta', async () => {
        vi.useFakeTimers();
        window.localStorage.setItem(CLAVE_STORAGE, 'k');
        const tv = usePantallaTV();
        pantallaService.obtenerLlamados.mockResolvedValueOnce({ data: { estado: 'vinculada', tarjetas: [tarjeta()] } });
        await tv.ciclo();
        pantallaService.obtenerLlamados.mockRejectedValue(new Error('network'));
        vi.advanceTimersByTime(10000);
        await tv.ciclo();
        expect(tv.reconectando.value).toBe(false);
        expect(tv.tarjetas.value).toHaveLength(1); // sigue mostrando lo último
        vi.advanceTimersByTime(25000);
        await tv.ciclo();
        expect(tv.reconectando.value).toBe(true);
        vi.useRealTimers();
    });
});
```

**Step 2:** Run `cd frontend && npx vitest run src/utils/pantallaTarjetas.test.js src/composables/usePantallaTV.test.js` → FAIL (módulos inexistentes).

**Step 3: Implementación**

`frontend/src/utils/pantallaTarjetas.js`:

```js
const ES_NUMERICO = /^\d+$/;

function grupoDe(t) {
    const c = (t.consultorio || '').trim();
    if (!c) return 2;
    return ES_NUMERICO.test(c) ? 0 : 1;
}

export function ordenarTarjetas(tarjetas) {
    return [...tarjetas].sort((a, b) => {
        const ga = grupoDe(a);
        const gb = grupoDe(b);
        if (ga !== gb) return ga - gb;
        if (ga === 0) return Number(a.consultorio) - Number(b.consultorio) || a.nombre.localeCompare(b.nombre, 'es');
        const ka = ga === 1 ? a.consultorio : a.nombre;
        const kb = gb === 1 ? b.consultorio : b.nombre;
        return ka.localeCompare(kb, 'es', { sensitivity: 'base' });
    });
}

export function paginar(tarjetas, porPagina = 12) {
    const paginas = [];
    for (let i = 0; i < tarjetas.length; i += porPagina) {
        paginas.push(tarjetas.slice(i, i + porPagina));
    }
    return paginas;
}

/** `previos` es null en la primera carga (no suena). Devuelve { nuevos, vistos }. */
export function detectarLlamadosNuevos(previos, tarjetas) {
    const vistos = new Set();
    for (const t of tarjetas) {
        for (const p of t.en_atencion || []) {
            vistos.add(`${t.tipo}-${t.id}|${p.atencion_inicio}`);
        }
    }
    if (previos === null) return { nuevos: false, vistos };
    let nuevos = false;
    for (const clave of vistos) {
        if (!previos.has(clave)) nuevos = true;
    }
    return { nuevos, vistos };
}
```

`frontend/src/composables/usePantallaTV.js`:

```js
import { ref } from 'vue';
import pantallaService from '@/service/pantallaService';
import { detectarLlamadosNuevos } from '@/utils/pantallaTarjetas';
import { reproducirAvisoSonoro } from '@/utils/avisoSonoro';

export const CLAVE_STORAGE = 'cau-pantalla-clave';
export const INTERVALO_MS = 5000;
export const SIN_RESPUESTA_MS = 30000;

function leerClave() {
    try {
        return window.localStorage.getItem(CLAVE_STORAGE);
    } catch {
        return null;
    }
}
function guardarClave(clave) {
    try {
        window.localStorage.setItem(CLAVE_STORAGE, clave);
    } catch {
        // sin localStorage: la clave queda solo en memoria hasta recargar
    }
}
function borrarClave() {
    try {
        window.localStorage.removeItem(CLAVE_STORAGE);
    } catch {
        // nada que borrar
    }
}

export function usePantallaTV() {
    const estado = ref('iniciando'); // iniciando | pendiente | vinculada | limite
    const codigo = ref('');
    const tarjetas = ref([]);
    const reconectando = ref(false);
    const sonidoActivo = ref(false);

    let claveMemoria = null;
    let vistos = null;
    let ultimaRespuesta = Date.now();
    let timer = null;
    let enCurso = false;

    function reiniciarEstado() {
        estado.value = 'iniciando';
        codigo.value = '';
        tarjetas.value = [];
        vistos = null;
    }

    async function ciclo() {
        if (enCurso) return;
        enCurso = true;
        try {
            let clave = leerClave() || claveMemoria;
            if (!clave) {
                const { data } = await pantallaService.solicitarVinculacion();
                clave = data.clave;
                claveMemoria = clave;
                guardarClave(clave);
            }
            const { data } = await pantallaService.obtenerLlamados(clave);
            ultimaRespuesta = Date.now();
            reconectando.value = false;

            if (data.estado === 'pendiente') {
                estado.value = 'pendiente';
                codigo.value = data.codigo;
                tarjetas.value = [];
                vistos = null;
                return;
            }
            estado.value = 'vinculada';
            codigo.value = '';
            tarjetas.value = data.tarjetas || [];
            const r = detectarLlamadosNuevos(vistos, tarjetas.value);
            vistos = r.vistos;
            if (r.nuevos && sonidoActivo.value) reproducirAvisoSonoro();
        } catch (e) {
            const status = e?.response?.status;
            if (status === 401) {
                borrarClave();
                claveMemoria = null;
                reiniciarEstado(); // el próximo ciclo pide un código nuevo
            } else if (status === 429) {
                estado.value = 'limite';
            } else if (Date.now() - ultimaRespuesta > SIN_RESPUESTA_MS) {
                reconectando.value = true;
            }
        } finally {
            enCurso = false;
        }
    }

    function activarSonido() {
        sonidoActivo.value = true;
        reproducirAvisoSonoro(); // tono de prueba: confirma que se escucha
    }

    function iniciar() {
        ultimaRespuesta = Date.now();
        ciclo();
        timer = setInterval(ciclo, INTERVALO_MS);
    }

    function detener() {
        if (timer) clearInterval(timer);
        timer = null;
    }

    return { estado, codigo, tarjetas, reconectando, sonidoActivo, ciclo, activarSonido, iniciar, detener };
}
```

**Step 4:** Run `cd frontend && npx vitest run src/utils/pantallaTarjetas.test.js src/composables/usePantallaTV.test.js` → PASS.

**Step 5: Commit**

```bash
git add frontend/src/utils/pantallaTarjetas.js frontend/src/utils/pantallaTarjetas.test.js frontend/src/composables
git commit -m "feat(frontend): logica del televisor (orden, paginado, deteccion de llamados, reconexion)"
```

---

### Task 13: Frontend — ruta pública `/pantalla`, página del televisor y excepción del 401

**Files:**
- Create: `frontend/src/components/pantalla/PantallaTarjetas.vue`, `frontend/src/views/pages/pantalla/PantallaTV.vue`, `frontend/src/api/axios.test.js`
- Modify: `frontend/src/api/axios.js`, `frontend/src/router/index.js`

**Step 1: Prueba que falla** — `frontend/src/api/axios.test.js`:

```js
import { describe, it, expect, vi, beforeEach } from 'vitest';

const push = vi.fn();
let rutaActual = '/';
vi.mock('@/router', () => ({
    default: { push: (...a) => push(...a), currentRoute: { get value() { return { path: rutaActual }; } } }
}));

import api from './axios';

async function simular401(path) {
    rutaActual = path;
    const handler = api.interceptors.response.handlers[0].rejected;
    await handler({ response: { status: 401 } }).catch(() => {});
}

describe('interceptor 401', () => {
    beforeEach(() => push.mockClear());

    it('en una página privada redirige al login', async () => {
        await simular401('/turnos');
        expect(push).toHaveBeenCalledWith('/auth/login');
    });
    it('en /pantalla no redirige al login', async () => {
        await simular401('/pantalla');
        expect(push).not.toHaveBeenCalled();
    });
});
```

Run: `cd frontend && npx vitest run src/api/axios.test.js` → el caso de `/pantalla` FAIL.

**Step 2: Implementación**

`frontend/src/api/axios.js`: cambiar `publicPaths` a `['/auth/login', '/recuperar', '/logout', '/pantalla']`.

`frontend/src/router/index.js` (releer el archivo antes):
- Agregar, como ruta de nivel superior (hermana de `/auth/login`, **fuera** de los hijos de `AppLayout`):

```js
    {
        path: '/pantalla',
        name: 'pantalla',
        component: () => import('@/views/pages/pantalla/PantallaTV.vue'),
        meta: { publica: true }
    },
```
- En el guard `beforeEach`, agregar `'/pantalla'` al arreglo `publicPages`.
- Agregar la ruta de administración (se usa en Task 14).

**Step 3: `PantallaTarjetas.vue`** (compartido por el televisor y la vista previa)

```vue
<script setup>
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue';
import { ordenarTarjetas, paginar } from '@/utils/pantallaTarjetas';

const props = defineProps({
    tarjetas: { type: Array, default: () => [] },
    porPagina: { type: Number, default: 12 },
    rotacionMs: { type: Number, default: 10000 }
});

const pagina = ref(0);
const paginas = computed(() => paginar(ordenarTarjetas(props.tarjetas), props.porPagina));
const visibles = computed(() => paginas.value[pagina.value] || []);
const columnas = computed(() => {
    const n = visibles.value.length;
    if (n <= 1) return 1;
    if (n <= 4) return 2;
    if (n <= 9) return 3;
    return 4;
});

let timer = null;
onMounted(() => {
    timer = setInterval(() => {
        if (paginas.value.length > 1) pagina.value = (pagina.value + 1) % paginas.value.length;
    }, props.rotacionMs);
});
onBeforeUnmount(() => clearInterval(timer));
watch(
    () => paginas.value.length,
    (n) => {
        if (pagina.value >= n) pagina.value = 0;
    }
);
</script>

<template>
    <div class="tarjetas">
        <p v-if="!tarjetas.length" class="vacio">No hay turnos para mostrar por ahora</p>
        <div v-else class="grilla" :style="{ gridTemplateColumns: `repeat(${columnas}, 1fr)` }">
            <article v-for="t in visibles" :key="`${t.tipo}-${t.id}`" class="tarjeta">
                <header>
                    <span v-if="t.consultorio" class="consultorio">{{ t.consultorio }}</span>
                    <span class="profesional">{{ t.nombre }}</span>
                </header>
                <section class="bloque">
                    <h3>En atención</h3>
                    <p v-if="!t.en_atencion.length" class="nadie">—</p>
                    <p v-for="p in t.en_atencion" :key="p.atencion_inicio + p.nombre" class="en-atencion">{{ p.nombre }}</p>
                </section>
                <section class="bloque">
                    <h3>Siguientes</h3>
                    <p v-if="!t.siguientes.length" class="nadie">—</p>
                    <p v-for="(p, i) in t.siguientes" :key="i" class="siguiente">{{ p.nombre }}</p>
                </section>
            </article>
        </div>
        <p v-if="paginas.length > 1" class="paginas">Página {{ pagina + 1 }} de {{ paginas.length }}</p>
    </div>
</template>

<style scoped>
.tarjetas { height: 100%; display: flex; flex-direction: column; gap: 0.75rem; }
.grilla { flex: 1; display: grid; grid-auto-rows: 1fr; gap: 1rem; min-height: 0; }
.tarjeta { background: var(--pantalla-tarjeta, #111c33); border: 2px solid var(--pantalla-borde, #24365e); border-radius: 1rem; padding: 1rem 1.25rem; display: flex; flex-direction: column; gap: 0.5rem; overflow: hidden; }
header { display: flex; align-items: baseline; gap: 0.75rem; flex-wrap: wrap; }
.consultorio { font-size: clamp(2.5rem, 5vw, 5rem); font-weight: 800; line-height: 1; color: var(--pantalla-acento, #fbbf24); }
.profesional { font-size: clamp(1.1rem, 2vw, 2rem); color: var(--pantalla-texto-suave, #9fb0d0); }
h3 { font-size: clamp(0.9rem, 1.4vw, 1.4rem); text-transform: uppercase; letter-spacing: 0.08em; color: var(--pantalla-texto-suave, #9fb0d0); margin: 0; }
.en-atencion { font-size: clamp(1.8rem, 3.6vw, 3.6rem); font-weight: 800; color: var(--pantalla-ok, #4ade80); margin: 0; }
.siguiente { font-size: clamp(1.2rem, 2.2vw, 2.2rem); color: var(--pantalla-texto, #e5e7eb); margin: 0; }
.nadie { font-size: 1.5rem; color: var(--pantalla-texto-suave, #9fb0d0); margin: 0; }
.vacio { margin: auto; font-size: 2rem; color: var(--pantalla-texto-suave, #9fb0d0); }
.paginas { text-align: right; margin: 0; color: var(--pantalla-texto-suave, #9fb0d0); }
</style>
```

**Step 4: `PantallaTV.vue`**

```vue
<script setup>
import { onBeforeUnmount, onMounted, ref } from 'vue';
import PantallaTarjetas from '@/components/pantalla/PantallaTarjetas.vue';
import { usePantallaTV } from '@/composables/usePantallaTV';

const { estado, codigo, tarjetas, reconectando, sonidoActivo, activarSonido, iniciar, detener } = usePantallaTV();

const hora = ref('');
let relojTimer = null;
function actualizarHora() {
    hora.value = new Date().toLocaleTimeString('es-AR', { hour: '2-digit', minute: '2-digit' });
}

onMounted(() => {
    actualizarHora();
    relojTimer = setInterval(actualizarHora, 10000);
    iniciar();
});
onBeforeUnmount(() => {
    clearInterval(relojTimer);
    detener();
});
</script>

<template>
    <main class="pantalla-tv">
        <header class="barra">
            <span class="titulo">Turnos</span>
            <span class="reloj">{{ hora }}</span>
            <button v-if="estado === 'vinculada' && !sonidoActivo" class="sonido" autofocus @click="activarSonido">Activar sonido</button>
        </header>

        <section v-if="estado === 'vinculada' && !reconectando" class="contenido">
            <PantallaTarjetas :tarjetas="tarjetas" />
        </section>
        <section v-else-if="estado === 'vinculada'" class="centro">
            <p class="mensaje">Reconectando…</p>
        </section>
        <section v-else-if="estado === 'pendiente'" class="centro">
            <p class="indicacion">Pedile al director que cargue este código en el sistema</p>
            <p class="codigo">{{ codigo }}</p>
        </section>
        <section v-else-if="estado === 'limite'" class="centro">
            <p class="mensaje">Probá en unos minutos</p>
        </section>
        <section v-else class="centro">
            <p class="mensaje">Iniciando…</p>
        </section>
    </main>
</template>

<style scoped>
.pantalla-tv { position: fixed; inset: 0; display: flex; flex-direction: column; background: var(--pantalla-fondo, #0b1220); color: var(--pantalla-texto, #e5e7eb); font-family: system-ui, sans-serif; padding: 1.25rem 1.75rem; gap: 1rem; overflow: hidden; }
.barra { display: flex; align-items: center; gap: 1.5rem; }
.titulo { font-size: 2rem; font-weight: 700; }
.reloj { margin-left: auto; font-size: 2.5rem; font-weight: 700; font-variant-numeric: tabular-nums; }
.sonido { font-size: 1.5rem; padding: 0.6rem 1.4rem; border-radius: 0.6rem; border: 2px solid var(--pantalla-acento, #fbbf24); background: transparent; color: var(--pantalla-acento, #fbbf24); }
.contenido { flex: 1; min-height: 0; }
.centro { flex: 1; display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 2rem; text-align: center; }
.indicacion, .mensaje { font-size: clamp(1.5rem, 3vw, 3rem); color: var(--pantalla-texto-suave, #9fb0d0); margin: 0; }
.codigo { font-size: clamp(5rem, 14vw, 14rem); font-weight: 800; letter-spacing: 0.15em; color: var(--pantalla-acento, #fbbf24); margin: 0; }
</style>
```

**Step 5: Verificar**

Run: `cd frontend && npm test && npm run check:tokens && npm run lint`
Expected: todo en verde. Si `check:tokens` rechaza los colores de fallback hexadecimales de las vistas del televisor, mover esas variables `--pantalla-*` a un bloque único `:root`-style dentro de `PantallaTV.vue` (o su excepción documentada en el script) y reintentar — el televisor debe seguir siendo oscuro y no depender del tema de la app.

**Step 6: Commit**

```bash
git add frontend/src
git commit -m "feat(frontend): pagina publica /pantalla para el televisor"
```

---

### Task 14: Frontend — vista "Pantalla de llamados" y entrada de menú

**Files:**
- Create: `frontend/src/views/pages/pantalla/PantallaLlamados.vue`
- Modify: `frontend/src/router/index.js` (ruta bajo `AppLayout`), `frontend/src/layout/AppMenu.vue`

**Step 1: Ruta y menú**

Router (hijo de `AppLayout`, ruta relativa como las demás):

```js
            {
                path: 'pantalla-de-llamados',
                name: 'pantalla-llamados',
                component: () => import('@/views/pages/pantalla/PantallaLlamados.vue'),
                meta: { roles: ['director', 'administrativo'] }
            },
```
`AppMenu.vue`: releer el `model` computed y agregar una sección siguiendo el formato exacto de las existentes (con `visible` por rol):

```js
        {
            label: 'Pantalla de llamados',
            visible: ['director', 'administrativo'].includes(userStore.rol?.toLowerCase().trim()),
            items: [{ label: 'Pantalla de llamados', icon: 'pi pi-fw pi-desktop', to: '/pantalla-de-llamados' }]
        },
```
(usar la misma forma de `to`/`visible` que las secciones vecinas).

**Step 2: Vista** — `PantallaLlamados.vue`. Tabs de PrimeVue 4 (`Tabs`, `TabList`, `Tab`, `TabPanels`, `TabPanel`); "Televisores" solo si `userStore.rol === 'director'`. Contenido:

```vue
<script setup>
import { computed, onBeforeUnmount, onMounted, ref } from 'vue';
import Tabs from 'primevue/tabs';
import TabList from 'primevue/tablist';
import Tab from 'primevue/tab';
import TabPanels from 'primevue/tabpanels';
import TabPanel from 'primevue/tabpanel';
import DataTable from 'primevue/datatable';
import Column from 'primevue/column';
import InputText from 'primevue/inputtext';
import ToggleSwitch from 'primevue/toggleswitch';
import Button from 'primevue/button';
import Message from 'primevue/message';
import PantallaTarjetas from '@/components/pantalla/PantallaTarjetas.vue';
import pantallaService from '@/service/pantallaService';
import { useUserStore } from '@/stores/user';

const userStore = useUserStore();
const esDirector = computed(() => (userStore.rol || '').toLowerCase().trim() === 'director');

const tarjetas = ref([]);
const visibles = ref([]);
const televisores = ref([]);
const error = ref('');
const codigo = ref('');
const nombreTv = ref('');
let timerPrevia = null;

function mensajeDe(e, defecto) {
    return e?.response?.data?.error || defecto;
}

async function cargarPrevia() {
    try {
        tarjetas.value = (await pantallaService.vistaPrevia()).data.tarjetas;
    } catch (e) {
        error.value = mensajeDe(e, 'No se pudo cargar la vista previa');
    }
}
async function cargarVisibles() {
    try {
        visibles.value = (await pantallaService.listarVisibles()).data;
    } catch (e) {
        error.value = mensajeDe(e, 'No se pudo cargar la lista');
    }
}
async function cargarTelevisores() {
    if (!esDirector.value) return;
    try {
        televisores.value = (await pantallaService.listarTelevisores()).data;
    } catch (e) {
        error.value = mensajeDe(e, 'No se pudo cargar la lista de televisores');
    }
}

async function guardar(fila, cambios) {
    error.value = '';
    try {
        const { data } = await pantallaService.actualizarVisible(fila.tipo, fila.id, cambios);
        fila.consultorio = data.consultorio;
        fila.mostrar_en_pantalla = data.mostrar_en_pantalla;
        cargarPrevia();
    } catch (e) {
        error.value = mensajeDe(e, 'No se pudo guardar');
        cargarVisibles(); // vuelve al valor real
    }
}

const ocultosConTurnos = computed(() => visibles.value.filter((v) => !v.mostrar_en_pantalla && v.tiene_turnos_hoy));

async function vincular() {
    error.value = '';
    try {
        await pantallaService.vincularTelevisor({ codigo: codigo.value, nombre: nombreTv.value });
        codigo.value = '';
        nombreTv.value = '';
        cargarTelevisores();
    } catch (e) {
        error.value = mensajeDe(e, 'No se pudo vincular');
    }
}
async function desvincular(tv) {
    if (!window.confirm(`¿Desvincular "${tv.nombre}"? El televisor dejará de mostrar la pantalla.`)) return;
    try {
        await pantallaService.desvincularTelevisor(tv.id);
        cargarTelevisores();
    } catch (e) {
        error.value = mensajeDe(e, 'No se pudo desvincular');
    }
}

onMounted(() => {
    cargarPrevia();
    cargarVisibles();
    cargarTelevisores();
    timerPrevia = setInterval(cargarPrevia, 5000);
});
onBeforeUnmount(() => clearInterval(timerPrevia));
</script>

<template>
    <div class="card">
        <h1 class="text-2xl font-bold mb-4">Pantalla de llamados</h1>
        <Message v-if="error" severity="error" class="mb-3" :closable="false">{{ error }}</Message>

        <Tabs value="previa">
            <TabList>
                <Tab value="previa">Vista previa</Tab>
                <Tab value="visibles">Visibles</Tab>
                <Tab v-if="esDirector" value="televisores">Televisores</Tab>
            </TabList>
            <TabPanels>
                <TabPanel value="previa">
                    <div class="previa"><PantallaTarjetas :tarjetas="tarjetas" :porPagina="12" /></div>
                </TabPanel>

                <TabPanel value="visibles">
                    <Message v-if="ocultosConTurnos.length" severity="warn" class="mb-3" :closable="false">
                        Tienen turnos hoy y no se ven en la pantalla: {{ ocultosConTurnos.map((v) => v.nombre).join(', ') }}
                    </Message>
                    <DataTable :value="visibles" dataKey="tipo-id" size="small">
                        <Column header="Nombre"><template #body="{ data }">{{ data.nombre }}</template></Column>
                        <Column header="Tipo"><template #body="{ data }">{{ data.tipo === 'grupo' ? 'Grupo' : 'Profesional' }}</template></Column>
                        <Column header="Consultorio">
                            <template #body="{ data }">
                                <InputText v-model="data.consultorio" maxlength="50" size="small" placeholder="Ej: 3 o Gimnasio" @change="guardar(data, { consultorio: data.consultorio })" />
                            </template>
                        </Column>
                        <Column header="Turnos hoy"><template #body="{ data }">{{ data.tiene_turnos_hoy ? 'Sí' : 'No' }}</template></Column>
                        <Column header="Visible">
                            <template #body="{ data }">
                                <ToggleSwitch :modelValue="data.mostrar_en_pantalla" @update:modelValue="(v) => guardar(data, { mostrar_en_pantalla: v })" />
                            </template>
                        </Column>
                    </DataTable>
                </TabPanel>

                <TabPanel v-if="esDirector" value="televisores">
                    <form class="flex flex-wrap items-end gap-3 mb-4" @submit.prevent="vincular">
                        <div class="flex flex-col gap-1">
                            <label for="codigo-tv">Código del televisor</label>
                            <InputText id="codigo-tv" v-model="codigo" maxlength="6" class="uppercase" />
                        </div>
                        <div class="flex flex-col gap-1">
                            <label for="nombre-tv">Nombre</label>
                            <InputText id="nombre-tv" v-model="nombreTv" maxlength="100" placeholder="Sala de espera" />
                        </div>
                        <Button type="submit" label="Vincular" :disabled="!codigo || !nombreTv" />
                    </form>
                    <DataTable :value="televisores" size="small">
                        <Column field="nombre" header="Nombre" />
                        <Column header="Vinculado"><template #body="{ data }">{{ new Date(data.vinculada_en).toLocaleString('es-AR') }}</template></Column>
                        <Column header="Último acceso"><template #body="{ data }">{{ data.ultimo_acceso ? new Date(data.ultimo_acceso).toLocaleString('es-AR') : '—' }}</template></Column>
                        <Column header=""><template #body="{ data }"><Button label="Desvincular" severity="danger" text size="small" @click="desvincular(data)" /></template></Column>
                    </DataTable>
                </TabPanel>
            </TabPanels>
        </Tabs>
    </div>
</template>

<style scoped>
.previa { background: #0b1220; border-radius: 0.75rem; padding: 1rem; min-height: 24rem; aspect-ratio: 16 / 9; color: #e5e7eb; }
</style>
```

(En `DataTable`, `dataKey` debe ser un campo; como `tipo-id` no existe, quitar `dataKey` o usar `:rowKey` equivalente — si el `check:tokens`/lint objeta el color del fondo de `.previa`, usar la variable `--pantalla-fondo`.)

**Step 3: Verificar**

Run: `cd frontend && npm test && npm run lint && npm run check:tokens`
Luego, con el stack arriba (`docker compose --env-file .env up -d --build`), iniciar sesión como director y abrir `/pantalla-de-llamados`: se ven las tres pestañas, la tabla de visibles carga y el interruptor guarda (comprobar en la pestaña Vista previa). Iniciar como administrativo: no aparece "Televisores".

**Step 4: Commit**

```bash
git add frontend/src
git commit -m "feat(frontend): vista Pantalla de llamados (vista previa, visibles y televisores)"
```

---

### Task 15: Frontend — Llamar / Finalizar / Volver a llamar en la lista de turnos del día

**Files:**
- Modify: `frontend/src/views/Dashboard.vue`

**Step 1: Leer** `Dashboard.vue` (columna de acciones de "Turnos de Hoy", `actualizarAsistencia`, y la función que vuelve a pedir `/dashboard`) y reutilizar **esa** función de recarga.

**Step 2: Script** — importar `turnosService from '@/service/turnosService'` (si no está) y agregar:

```js
const llamando = ref(null); // `${es_grupal}-${turnoId}` del turno con una acción en curso

function claveTurno(t) {
    return `${t.es_grupal ? 'g' : 'i'}-${t.turnoId || t.id}`;
}

// Solo turnos propios (individual) o de un grupo del que se es miembro; el backend valida igual.
function puedeLlamar(t) {
    if (t.estado_asistencia === 'con_aviso' || t.estado_asistencia === 'sin_aviso') return false;
    if (!esAdmin.value) return true; // la lista personal ya trae solo mis turnos y los de mis grupos
    return !t.es_grupal && t.usuario_id === userStore.id;
}

async function ejecutarAtencion(t, accion) {
    llamando.value = claveTurno(t);
    try {
        const id = t.turnoId || t.id;
        if (accion === 'finalizar') await turnosService.finalizar(id);
        else if (t.es_grupal) await turnosService.llamarGrupal(id);
        else await turnosService.llamar(id);
        await recargarDashboard(); // <- usar el nombre real de la función existente de recarga
    } catch (e) {
        toast.add({ severity: 'error', summary: 'No se pudo completar la acción', detail: e?.response?.data?.error || 'Reintentá', life: 4000 });
    } finally {
        llamando.value = null;
    }
}
```
(`esAdmin`, `userStore`, `toast` y `ref` ya existen en el componente; si `toast` no existe, usar el mecanismo de aviso que ya emplea la vista.)

**Step 3: Template** — en la columna de acciones, junto al botón "Marcar presente" y antes del botón de carpeta:

```vue
<Button v-if="puedeLlamar(data) && data.estado_atencion !== 'en_atencion'" :label="data.estado_atencion === 'atendido' ? 'Volver a llamar' : 'Llamar'" icon="pi pi-megaphone" size="small" :loading="llamando === claveTurno(data)" @click="ejecutarAtencion(data, 'llamar')" />
<template v-if="puedeLlamar(data) && data.estado_atencion === 'en_atencion'">
    <Button v-if="!data.es_grupal" label="Finalizar" icon="pi pi-check" size="small" severity="secondary" :loading="llamando === claveTurno(data)" @click="ejecutarAtencion(data, 'finalizar')" />
    <Button label="Volver a llamar" icon="pi pi-megaphone" size="small" text :loading="llamando === claveTurno(data)" @click="ejecutarAtencion(data, 'llamar')" />
</template>
```
y una etiqueta de estado en la fila: `<Tag v-if="data.estado_atencion === 'en_atencion'" value="En atención" severity="success" />` (usar el mismo componente de etiqueta que ya use la tabla para `estado_asistencia`).

**Step 4: Verificar**

Run: `cd frontend && npm test && npm run lint`
Con el stack arriba, iniciando como profesional con un turno de hoy: "Llamar" lo pasa a "En atención" (aparece "Finalizar" y "Volver a llamar"); llamar a otro turno cierra el anterior; "Finalizar" lo marca atendido ("Volver a llamar").

**Step 5: Commit**

```bash
git add frontend/src/views/Dashboard.vue
git commit -m "feat(dashboard): llamar, finalizar y volver a llamar desde la lista de turnos del dia"
```

---

### Task 16: Frontend — aviso de llegada y menú de presentes

El botón **Llamar** por paciente llama y da por informado solo a ese paciente; **Informado** sigue cerrando sin llamar. Si falla la red, el paciente no se da por informado.

**Files:**
- Modify: `frontend/src/layout/composables/usePacientesPresentes.js`, `frontend/src/components/ArrivalNoticeDialog.vue`, `frontend/src/components/dashboard/PacientesPresentesMenu.vue`
- Test: `frontend/src/components/ArrivalNoticeDialog.test.js`, `frontend/src/layout/composables/usePacientesPresentes.test.js`

**Step 1: Pruebas que fallan**

`ArrivalNoticeDialog.test.js` — el mock del composable pasa a devolver también `llamarYMarcar`; agregar:

```js
it('muestra un botón Llamar por paciente y llama a ese paciente', async () => {
    llamarYMarcar.mockResolvedValue();
    const wrapper = montar([{ id: 'grupal-9', turnoId: 9, es_grupal: 1, paciente: 'Ana Gomez', dni: '1', start: '2026-11-16T10:30:00' }]);
    const botones = wrapper.findAll('button').filter((b) => b.text() === 'Llamar');
    expect(botones).toHaveLength(1);
    await botones[0].trigger('click');
    expect(llamarYMarcar).toHaveBeenCalledWith(expect.objectContaining({ turnoId: 9 }));
});

it('si llamar falla, muestra el error y deja disponible el botón', async () => {
    llamarYMarcar.mockRejectedValue({ response: { data: { error: 'El paciente figura como ausente' } } });
    const wrapper = montar([{ id: 1, turnoId: 1, es_grupal: 0, paciente: 'Ana Gomez' }]);
    await wrapper.findAll('button').find((b) => b.text() === 'Llamar').trigger('click');
    await flushPromises();
    expect(wrapper.text()).toContain('El paciente figura como ausente');
});
```
(`montar`, `llamarYMarcar` y `flushPromises` siguen el patrón del archivo: leerlo y reutilizar su `vi.mock` ajustando el objeto devuelto a `{ pendientes, marcarInformado, llamarYMarcar }`.)

`usePacientesPresentes.test.js` — agregar un caso con `loadFresh()`: con un turno pendiente, `llamarYMarcar(turno)` llama a `turnosService.llamar` (o `llamarGrupal` si `es_grupal`), saca **solo** a ese paciente de `pendientes` y deja a los demás; si el servicio rechaza, `pendientes` queda intacto y la promesa se rechaza.

**Step 2:** Run `cd frontend && npx vitest run src/components/ArrivalNoticeDialog.test.js src/layout/composables/usePacientesPresentes.test.js` → FAIL.

**Step 3: Implementación**

`usePacientesPresentes.js`: importar `turnosService from '@/service/turnosService'` y agregar (y exportar en el `return`):

```js
    async function llamarYMarcar(turno) {
        if (turno.es_grupal) await turnosService.llamarGrupal(turno.turnoId);
        else await turnosService.llamar(turno.turnoId);
        // Solo después de que el backend confirmó: el paciente se da por informado.
        informados.add(turno.id);
        pendientes.value = pendientes.value.filter((t) => t.id !== turno.id);
        if (usuarioEstadoId != null) guardarInformados(usuarioEstadoId);
        await cargarPresentes(true);
    }
```

`ArrivalNoticeDialog.vue`:

```js
import { ref } from 'vue';
const { pendientes, marcarInformado, llamarYMarcar } = usePacientesPresentes();
const llamandoId = ref(null);
const errorLlamado = ref('');

async function llamar(t) {
    errorLlamado.value = '';
    llamandoId.value = t.id;
    try {
        await llamarYMarcar(t);
    } catch (e) {
        errorLlamado.value = e?.response?.data?.error || 'No se pudo llamar al paciente. Reintentá.';
    } finally {
        llamandoId.value = null;
    }
}
```
En el template, dentro de cada paciente (`v-for="t in pendientes"`), agregar a la derecha del nombre un `<Button label="Llamar" icon="pi pi-megaphone" size="small" :loading="llamandoId === t.id" @click="llamar(t)" />` y, sobre el botón "Informado", `<p v-if="errorLlamado" class="text-sm text-red-600" role="alert">{{ errorLlamado }}</p>`. Mantener intacto el botón "Informado".

`PacientesPresentesMenu.vue` (leerlo primero): agrupar `presentes` por `estado_atencion` con un computed y mostrar tres secciones —"Esperando", "En atención", "Atendidos"— conservando el contenido actual de cada fila (nombre, DNI, hora, motivo, `irAgenda`):

```js
const grupos = computed(() => ({
    esperando: presentes.value.filter((t) => t.estado_atencion === 'esperando'),
    enAtencion: presentes.value.filter((t) => t.estado_atencion === 'en_atencion'),
    atendidos: presentes.value.filter((t) => t.estado_atencion === 'atendido')
}));
```
Solo las filas de "Esperando" llevan botón **Llamar** (mismo manejo de error que el diálogo, `@click.stop` para no disparar `irAgenda`). Los atendidos **no** se pueden volver a llamar desde acá (regla de CONTEXT.md).

**Step 4:** Run `cd frontend && npm test && npm run lint` → PASS.

**Step 5: Commit**

```bash
git add frontend/src
git commit -m "feat(frontend): llamar por paciente desde el aviso de llegada y el menu de presentes"
```

---

### Task 17: Frontend — campo Consultorio en los formularios de edición

**Files:**
- Modify: `frontend/src/views/pages/usuarios/EditarUsuario.vue`, `frontend/src/views/pages/grupos/EditarGrupo.vue`

**Step 1:** En `EditarUsuario.vue` agregar `consultorio: ''` al objeto `form` reactivo, y en el grid de campos (visible solo si `form.rol` es `profesional` o `area`):

```vue
<div v-if="['profesional', 'area'].includes(form.rol)" class="flex flex-col gap-2">
    <label for="consultorio">Consultorio</label>
    <InputText id="consultorio" v-model="form.consultorio" maxlength="50" placeholder="Ej: 3" />
</div>
```
Verificar que el `PUT` envía `form` completo (o agregar `consultorio` a la lista de campos enviados) y que `Object.assign(form, res.data)` trae `consultorio` (agregado al GET detalle en Task 8). Un valor `null` del backend debe mostrarse vacío (`form.consultorio ?? ''`).

**Step 2:** En `EditarGrupo.vue` agregar `consultorio: ''` al `ref` de `grupo` y el campo:

```vue
<div class="flex flex-col gap-2">
    <label for="consultorio">Consultorio</label>
    <InputText id="consultorio" v-model="grupo.consultorio" maxlength="50" placeholder="Ej: Gimnasio" />
    <small v-if="grupo.mostrar_en_pantalla" class="text-muted-color">Este grupo está visible en la pantalla de llamados: para quitarle el consultorio ocultalo primero.</small>
</div>
```
Mostrar el error del backend (400) con el mecanismo de aviso que ya usa el formulario.

**Step 3: Verificar**

Run: `cd frontend && npm test && npm run lint`
Manual: como director, editar un profesional y poner Consultorio "3" → recargar y persiste; en `/pantalla-de-llamados` pestaña Visibles aparece "3". Editar un grupo visible e intentar vaciar el consultorio → mensaje de rechazo.

**Step 4: Commit**

```bash
git add frontend/src/views/pages
git commit -m "feat(frontend): campo Consultorio al editar profesionales y grupos"
```

---

### Task 18: Documentación, limpieza y recorrido manual completo

**Files:**
- Modify: `CLAUDE.md`
- Delete: `frontend/public/prueba-tv.html`

**Step 1: Limpieza y docs**
- `git rm frontend/public/prueba-tv.html`.
- `CLAUDE.md`: en la tabla de backend cambiar "11 total" por "12 total" y agregar `pantalla` a la lista; en "Frontend structure" mencionar `views/pages/pantalla/` y la ruta pública `/pantalla`; en "Key Patterns" agregar una línea: *"Pantalla de llamados: televisor sin sesión con clave por hash (ver `docs/adr/0001-…`); el estado de atención se deriva al leer en `app/utils/pantalla.py`."* y una línea sobre las migraciones nuevas (`20261116_pantalla_de_llamados.sql`).
- Verificar que `CONTEXT.md` y el diseño sigan coincidiendo con lo implementado (nombres de endpoints y campos); corregir el doc, no el código, si hubo una desviación aceptada.

**Step 2: Suites completas**

Run:
```bash
cd backend_flask && python -m pytest tests/ -q
cd ../frontend && npm test && npm run lint && npm run check:tokens
```
Expected: todo en verde.

**Step 3: Migración sobre la base de desarrollo** (comparar con `init.sql`)

```bash
docker compose --env-file .env up -d --build
docker compose logs web | grep -i migra     # la migración 20261116 se aplica una sola vez
docker compose exec db mysql -uroot -p -e "DESCRIBE hc_bfa.turnos; DESCRIBE hc_bfa.pantallas;"
```
Expected: `turnos` con `atencion_inicio`/`atencion_fin`, `pantallas` creada; y la misma estructura que una base nueva creada desde `init.sql`.

**Step 4: Recorrido manual (checklist del diseño §5)**
1. Director: abrir `/pantalla` en el televisor real (o un navegador) → muestra un código grande. En `/pantalla-de-llamados` → Televisores, cargar código y nombre → el televisor pasa a mostrar tarjetas en menos de 5 s.
2. Director/administrativo: en Visibles, poner consultorio "3" a un profesional con turno hoy y activarlo; poner "Gimnasio" a un grupo y activarlo (probar que un grupo sin consultorio no se deja activar).
3. Paciente presente (marcar presente) → aparece como **siguiente** con Nombre abreviado; con dos pacientes de apellidos que arrancan igual aparece una letra más.
4. Iniciar sesión como el profesional: en el aviso de llegada tocar **Llamar** → en el televisor pasa a "En atención" con el tono en menos de 5 s (tras presionar "Activar sonido" una vez). **Informado** solo cierra el aviso sin llamar.
5. Llamar a otro paciente → el anterior desaparece de "En atención". "Volver a llamar" sobre el actual → suena de nuevo sin cambiar nada más.
6. Turno grupal: dos miembros llaman a dos pacientes → ambos quedan en atención; terminan solos al llegar la hora de fin.
7. Marcar ausente a un paciente en atención → desaparece de la pantalla. Reprogramar a otro día → vuelve a "programado".
8. Cortar la red del televisor ~35 s → "Reconectando…"; al volver, retoma sola. Recargar la página del televisor → no suena por llamados ya hechos.
9. Director: **Desvincular** → el televisor muestra un código nuevo.
10. Dashboard: "Atención en curso" muestra al paciente llamado y queda vacío si nadie fue llamado.

**Step 5: Commit**

```bash
git add -A
git commit -m "docs: pantalla de llamados en CLAUDE.md y limpieza de la pagina de prueba"
```
