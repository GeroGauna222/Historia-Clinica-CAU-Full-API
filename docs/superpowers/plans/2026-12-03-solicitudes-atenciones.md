# Solicitudes de atención — Plan de implementación

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Una persona sin sesión pide un turno en `/atenciones`, y dirección o administración lo contacta o lo agenda desde esa solicitud.

**Architecture:** El catálogo y la validación de respuestas viven en `backend_flask/app/atenciones/catalogo.py`. La ventana de cuatro semanas y los huecos, en `backend_flask/app/atenciones/horarios.py`. `atenciones_routes.py` persiste `solicitudes_atencion` y, solo al agendar, inserta en `turnos` o `turnos_grupales`. El formulario público no tiene sesión: la visita se sostiene con un token en memoria de la página. La bandeja es una ruta autenticada para `director` y `administrativo`.

**Tech Stack:** Flask, pytest con `FakeConnection`, Vue 3, Vitest, PrimeVue, MySQL 8.

## Global Constraints

- `/atenciones` es pública (`meta.publica: true`). Recargar o cerrar obliga a escribir el DNI otra vez.
- Consultar un DNI devuelve solo `nombre`, `apellido` y `faltantes`. No devuelve historia clínica, mail, domicilio ni cobertura.
- Datos de ingreso, solo los que falten: nombre, apellido, fecha de nacimiento, sexo (`Masculino`, `Femenino`, `Otro`), celular, mail, domicilio (`direccion`), código postal, obra social (`cobertura`), número de cobertura (`nro_certificado`).
- El número de historia es `MAX(CAST(nro_hc AS UNSIGNED)) + 1` sobre `nro_hc` numérico, igual que `GET /api/pacientes/proximo-nro-hc`. Nombre y apellido se guardan en mayúsculas, como el alta interna.
- Confirmar la identidad crea o actualiza la ficha y reutiliza la solicitud pendiente o contactada sin especialidad. No abre otra vacía. Pedir otra especialidad abre una solicitud nueva.
- Enviar la especialidad no crea el turno y no reserva el hueco. Si ese hueco ya no está libre al enviar, la respuesta es 409 y no se guarda el horario.
- Horarios: desde ahora hasta hoy más 28 días. La primera vista es lo que queda de la semana en curso (lunes a domingo). Se puede ir a la semana siguiente y volver. No se lista un hueco fuera de esa ventana.
- Agenda de un profesional: huecos de `duracion_turno` (30 si es nula) dentro de `disponibilidades` activas, sin `ausencias` y sin solape con `turnos`. Usar `medico_disponible`.
- Agenda de un grupo: grilla de 30 minutos, lunes a viernes, de 08:00 a 20:00, sin solape de `[inicio, fin)` con otro `turnos_grupales` del mismo grupo.
- Kinesiología y Plantillas sin orden se envían sin motivo y sin archivo. Con orden, el archivo es obligatorio. RPG sin orden pide motivo. Con orden, el archivo es obligatorio. Biomecánica: uno o más estudios; «otro» exige texto; estudios complementarios pueden ir vacíos.
- Archivos: PDF o imagen, máximo 20 MB, misma regla que el resto de los adjuntos. Se guardan en `UPLOAD_FOLDER/atenciones/<solicitud_id>/`.
- Contactar solo desde `pendiente` y no crea turno. Descartar desde `pendiente` o `contactada`. Agendar desde `pendiente` o `contactada` y solo con especialidad. `agendada` y `descartada` no cambian.
- Roles de la bandeja: `director` y `administrativo`.
- No crear usuarios profesionales. Si el destino no existe, esa especialidad no se ofrece. El grupo `Laboratorio de Rendimiento Humano` se inserta si no existe, con `es_rehabilitacion = 0`.
- Textos nuevos de Vue: tokens ya usados (`bg-card`, `bg-subtle`, `text-color`, `text-muted-color`, `border-surface`). Sin `bg-white`, `gray-*`, `dark:*` ni hex en `<template>` o `<style>`.

---

### Task 1: Catálogo y validación de respuestas

**Files:**
- Create: `backend_flask/app/atenciones/__init__.py`
- Create: `backend_flask/app/atenciones/catalogo.py`
- Test: `backend_flask/tests/test_atenciones_catalogo.py`

**Interfaces:**
- Consumes: nada
- Produces: `ESPECIALIDADES: tuple[dict, ...]`, `CAMPOS_INGRESO: tuple[str, ...]`, `faltantes_ingreso(paciente: dict) -> list[str]`, `especialidad_por_codigo(codigo: str) -> dict | None`, `validar_respuestas(codigo: str, respuestas: dict, archivos: set[str]) -> str | None`

- [ ] **Step 1: Write the failing test**

```python
from app.atenciones.catalogo import faltantes_ingreso, validar_respuestas


def test_faltantes_ingreso_pide_solo_lo_vacio():
    faltan = faltantes_ingreso({
        "nombre": "ANA",
        "apellido": "GOMEZ",
        "fecha_nacimiento": "1990-04-12",
        "sexo": "Femenino",
        "celular": "",
        "email": "ana@example.com",
        "direccion": "Calle 1",
        "codigo_postal": "1870",
        "cobertura": "IOMA",
        "nro_certificado": "123",
    })
    assert faltan == ["celular"]


def test_kinesiologia_sin_orden_no_exige_motivo_ni_archivo():
    assert validar_respuestas("kinesiologia", {"orden_medica": "no"}, set()) is None


def test_kinesiologia_con_orden_exige_archivo():
    error = validar_respuestas("kinesiologia", {"orden_medica": "si"}, set())
    assert error == "Adjuntá la orden médica"


def test_rpg_sin_orden_exige_motivo():
    error = validar_respuestas("rpg", {"orden_medica": "no", "motivo": "  "}, set())
    assert error == "El motivo es obligatorio"


def test_biomecanica_otro_exige_texto_y_complementarios_pueden_faltar():
    error = validar_respuestas("biomecanica", {
        "estudios": ["otro"],
        "otro_estudio": "",
        "orden_derivacion": "no",
        "experiencia_deportiva": "federada",
        "lesiones_pasadas": "ninguna",
        "frecuencia_entrenamiento": "3 veces",
        "tipo_entrenamiento": "running",
        "estado_actual": "condicion_optima",
        "detalles": "",
    }, set())
    assert error == "Describí el otro estudio"
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd backend_flask && python -m pytest tests/test_atenciones_catalogo.py -q`

Expected: FAIL with `ModuleNotFoundError` or `ImportError`.

- [ ] **Step 3: Write minimal implementation**

`backend_flask/app/atenciones/__init__.py` queda vacío.

`catalogo.py` define `CAMPOS_INGRESO` en este orden: `nombre`, `apellido`, `fecha_nacimiento`, `sexo`, `celular`, `email`, `direccion`, `codigo_postal`, `cobertura`, `nro_certificado`.

`ESPECIALIDADES` tiene estos códigos y destinos, sin preguntas repetidas en la tabla de destinos:

| codigo | nombre | destino_tipo | destino_nombre |
| --- | --- | --- | --- |
| traumatologia | Traumatología | profesional | Claudia Singal |
| clinica_medica | Clínica médica | profesional | Claudio del Prete |
| cardiologia_manana | Cardiología turno mañana | profesional | Claudio del Prete |
| cardiologia_tarde | Cardiología turno tarde | profesional | Gustavo Bernal |
| fisiatria | Fisiatría | profesional | JM Queirolo |
| neuropediatria | Neuropediatría | profesional | Gorga |
| ginecologia | Ginecología | profesional | Natalia Gómez |
| oftalmologia | Oftalmología | profesional | Verónica López |
| plantillas | Plantillas | grupo | Laboratorio de Rendimiento Humano |
| biomecanica | Biomecánica | grupo | Laboratorio de Rendimiento Humano |
| kinesiologia | Kinesiología | grupo | FKT |
| rpg | RPG | grupo | RPG |

`faltantes_ingreso` devuelve los campos de `CAMPOS_INGRESO` cuyo valor es `None` o una cadena en blanco.

`validar_respuestas`:

- Códigos de motivo (`traumatologia`, `clinica_medica`, `cardiologia_manana`, `cardiologia_tarde`, `fisiatria`, `neuropediatria`, `ginecologia`, `oftalmologia`): `motivo` no vacío.
- `kinesiologia` y `plantillas`: `orden_medica` es `si` o `no`. Si es `si`, `archivos` contiene `orden`. Si es `no`, no pide motivo.
- `rpg`: igual, y si es `no`, `motivo` no vacío.
- `biomecanica`: `estudios` es una lista no vacía dentro de `marcha_baropodometria_plantillas`, `evaluacion_deportiva`, `otro`. Si incluye `otro`, `otro_estudio` no vacío. `orden_derivacion` es `si` o `no`; si es `si`, `archivos` contiene `orden_derivacion`. Exige texto en `experiencia_deportiva`, `lesiones_pasadas`, `frecuencia_entrenamiento` y `tipo_entrenamiento`. `estado_actual` es uno de `con_dolor`, `compitiendo_con_dolor`, `rehabilitacion`, `condicion_optima`. `detalles` puede ir vacío. `estudios_complementarios` no se exige.

Cualquier código desconocido devuelve `"Especialidad desconocida"`.

- [ ] **Step 4: Run test to verify it passes**

Run: `cd backend_flask && python -m pytest tests/test_atenciones_catalogo.py -q`

Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add backend_flask/app/atenciones backend_flask/tests/test_atenciones_catalogo.py
git commit -m "feat: validar las respuestas de cada especialidad de atencion"
```

---

### Task 2: Ventana de cuatro semanas y huecos libres

**Files:**
- Create: `backend_flask/app/atenciones/horarios.py`
- Test: `backend_flask/tests/test_atenciones_horarios.py`

**Interfaces:**
- Consumes: nada de Task 1
- Produces: `limite_horario(ahora: datetime) -> datetime`, `semana_de(dia: date) -> date`, `huecos_libres(bloques: list[tuple[datetime, datetime]], ocupados: list[tuple[datetime, datetime]], ahora: datetime, paso_minutos: int) -> list[datetime]`

`bloques` son intervalos disponibles. `ocupados` se superponen en `[inicio, fin)`: hay cruce si cada uno empieza antes de que el otro termine.

- [ ] **Step 1: Write the failing test**

```python
from datetime import datetime, timedelta
from app.atenciones.horarios import huecos_libres, limite_horario


def test_limite_es_hoy_mas_28_dias():
    ahora = datetime(2026, 12, 3, 9, 0)
    assert limite_horario(ahora) == datetime(2026, 12, 31, 9, 0)


def test_huecos_libres_omiten_pasado_ocupado_y_fuera_de_ventana():
    ahora = datetime(2026, 12, 3, 9, 30)
    bloques = [
        (datetime(2026, 12, 3, 9, 0), datetime(2026, 12, 3, 11, 0)),
        (datetime(2027, 1, 7, 9, 0), datetime(2027, 1, 7, 10, 0)),
    ]
    ocupados = [(datetime(2026, 12, 3, 10, 0), datetime(2026, 12, 3, 10, 30))]
    huecos = huecos_libres(bloques, ocupados, ahora, 30)
    assert huecos == [datetime(2026, 12, 3, 10, 30)]
```

El hueco de las 09:00 queda afuera porque ya pasó. El de las 10:00 está ocupado. El de enero queda afuera de los 28 días.

- [ ] **Step 2: Run test to verify it fails**

Run: `cd backend_flask && python -m pytest tests/test_atenciones_horarios.py -q`

Expected: FAIL with `ImportError`

- [ ] **Step 3: Write minimal implementation**

`limite_horario` suma `timedelta(days=28)` a `ahora`.

`semana_de` resta `dia.weekday()` días y devuelve el lunes.

`huecos_libres` recorre cada bloque de `paso_minutos` en `paso_minutos`. Incluye el inicio si `inicio >= ahora`, `inicio + paso <= limite_horario(ahora)` y el turno cabe en el bloque. Lo excluye si se superpone con algún ocupado.

- [ ] **Step 4: Run test to verify it passes**

Run: `cd backend_flask && python -m pytest tests/test_atenciones_horarios.py -q`

Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add backend_flask/app/atenciones/horarios.py backend_flask/tests/test_atenciones_horarios.py
git commit -m "feat: calcular huecos libres dentro de cuatro semanas"
```

---

### Task 3: Tabla de solicitudes y grupo de biomecánica

**Files:**
- Create: `db/migrations/20261203_solicitudes_atencion.sql`
- Modify: `db/init.sql` (después de `turnos_grupales` y de los INSERT de FKT y RPG)
- Test: `backend_flask/tests/test_atenciones_schema.py`

**Interfaces:**
- Consumes: tablas `pacientes`, `turnos`, `turnos_grupales`, `usuarios`, `grupos_profesionales`
- Produces: `solicitudes_atencion`, `solicitud_atencion_archivos`, grupo `Laboratorio de Rendimiento Humano`

- [ ] **Step 1: Write the failing test**

```python
from pathlib import Path


def test_migracion_crea_solicitudes_y_el_grupo_de_biomecanica():
    sql = Path("db/migrations/20261203_solicitudes_atencion.sql").read_text(encoding="utf-8")
    assert "CREATE TABLE IF NOT EXISTS solicitudes_atencion" in sql
    assert "visita_token_hash" in sql
    assert "solicitud_atencion_archivos" in sql
    assert "Laboratorio de Rendimiento Humano" in sql
    assert "es_rehabilitacion" in sql


def test_init_tiene_la_misma_tabla():
    sql = Path("db/init.sql").read_text(encoding="utf-8")
    assert "CREATE TABLE solicitudes_atencion" in sql
    assert "Laboratorio de Rendimiento Humano" in sql
```

El test corre desde la raíz del repo: `python -m pytest backend_flask/tests/test_atenciones_schema.py`. Ajustar el `Path` a `backend_flask/../db` si el cwd es `backend_flask`.

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m pytest backend_flask/tests/test_atenciones_schema.py -q`

Expected: FAIL porque el archivo no existe.

- [ ] **Step 3: Write minimal implementation**

La migración es idempotente. La tabla:

```sql
CREATE TABLE IF NOT EXISTS solicitudes_atencion (
    id INT AUTO_INCREMENT PRIMARY KEY,
    paciente_id INT NOT NULL,
    especialidad_codigo VARCHAR(40) NULL,
    respuestas_json TEXT NULL,
    horario_preferido_inicio DATETIME NULL,
    horario_preferido_fin DATETIME NULL,
    estado ENUM('pendiente', 'contactada', 'agendada', 'descartada') NOT NULL DEFAULT 'pendiente',
    turno_id INT NULL,
    turno_grupal_id INT NULL,
    visita_token_hash CHAR(64) NOT NULL,
    creado_en DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    actualizado_en DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    contactada_por INT NULL,
    agendada_por INT NULL,
    FOREIGN KEY (paciente_id) REFERENCES pacientes(id),
    FOREIGN KEY (turno_id) REFERENCES turnos(id),
    FOREIGN KEY (turno_grupal_id) REFERENCES turnos_grupales(id),
    FOREIGN KEY (contactada_por) REFERENCES usuarios(id),
    FOREIGN KEY (agendada_por) REFERENCES usuarios(id)
);
```

`solicitud_atencion_archivos`: `id`, `solicitud_id`, `campo` (`orden`, `orden_derivacion` o `estudios_complementarios`), `nombre_original`, `ruta`, `creado_en`. Clave foránea a `solicitudes_atencion`.

El grupo se inserta con `INSERT ... SELECT ... WHERE NOT EXISTS` sobre `UPPER(TRIM(nombre)) = 'LABORATORIO DE RENDIMIENTO HUMANO'`, color `#0F766E`, `es_rehabilitacion = 0`.

Copiar el `CREATE TABLE` y el `INSERT` a `db/init.sql`.

- [ ] **Step 4: Run test to verify it passes**

Run: `python -m pytest backend_flask/tests/test_atenciones_schema.py -q`

Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add db/migrations/20261203_solicitudes_atencion.sql db/init.sql backend_flask/tests/test_atenciones_schema.py
git commit -m "feat: guardar solicitudes de atencion y el grupo de biomecanica"
```

---

### Task 4: Consultar DNI y confirmar la identidad

**Files:**
- Create: `backend_flask/app/routes/atenciones_routes.py`
- Modify: `backend_flask/app/__init__.py` (import y `register_blueprint`)
- Test: `backend_flask/tests/test_atenciones_routes.py`

**Interfaces:**
- Consumes: `faltantes_ingreso`, `get_connection`
- Produces: `POST /api/atenciones/identidad` con `{ "dni": "30111001" }` y `POST /api/atenciones/identidad/confirmar` con los campos de ingreso. La confirmación responde `{ "paciente_id", "solicitud_id", "visita_token", "nombre", "apellido" }`. El token en claro se devuelve una sola vez. En la base se guarda su SHA-256.

Estas rutas no llevan `@login_required`.

- [ ] **Step 1: Write the failing test**

Usar el `FakeConnection` de `backend_flask/tests/conftest.py`, el mismo patrón que `test_turnos_routes.py`.

```python
def test_consultar_dni_no_devuelve_la_historia(client, monkeypatch):
    # El cursor devuelve nombre, apellido, celular vacío y el resto completo.
    response = client.post("/api/atenciones/identidad", json={"dni": "30111001"})
    data = response.get_json()
    assert response.status_code == 200
    assert data["existe"] is True
    assert data["nombre"] == "ANA"
    assert data["faltantes"] == ["celular"]
    assert "email" not in data
    assert "direccion" not in data
    assert "diagnostico" not in data


def test_confirmar_dni_nuevo_crea_ficha_y_solicitud(client, monkeypatch):
    # Primera lectura de pacientes no encuentra el DNI.
    # La lectura del máximo nro_hc devuelve 2402.
    # No hay solicitud abierta.
    response = client.post("/api/atenciones/identidad/confirmar", json={
        "dni": "30111999",
        "nombre": "Nora",
        "apellido": "Diaz",
        "fecha_nacimiento": "1992-01-02",
        "sexo": "Femenino",
        "celular": "11 5555 0199",
        "email": "nora@example.com",
        "direccion": "Calle 10",
        "codigo_postal": "1870",
        "cobertura": "IOMA",
        "nro_certificado": "555",
    })
    assert response.status_code == 201
    assert response.get_json()["visita_token"]
    inserts = [q for q in fake.queries if q.strip().upper().startswith("INSERT INTO PACIENTES")]
    assert inserts
    assert "2403" in fake.params_de(inserts[0])


def test_confirmar_reutiliza_solicitud_sin_especialidad(client, monkeypatch):
    # Hay una solicitud pendiente con especialidad_codigo NULL para ese paciente.
    response = client.post("/api/atenciones/identidad/confirmar", json={
        "dni": "30111001",
        "nombre": "Ana",
        "apellido": "Gomez",
        "fecha_nacimiento": "1990-04-12",
        "sexo": "Femenino",
        "celular": "11 5555 0101",
        "email": "ana@example.com",
        "direccion": "Calle 1",
        "codigo_postal": "1870",
        "cobertura": "IOMA",
        "nro_certificado": "123",
    })
    assert response.status_code == 200
    assert not any(q.strip().upper().startswith("INSERT INTO SOLICITUDES_ATENCION") for q in fake.queries)
```

El helper `fake.params_de` se arma en el test leyendo los parámetros que el `FakeCursor` ya registra. Si el fake no guarda parámetros, assert sobre la tupla que el test inyecta al capturar `cursor.execute`.

- [ ] **Step 2: Run test to verify it fails**

Run: `cd backend_flask && python -m pytest tests/test_atenciones_routes.py -q`

Expected: FAIL con 404 porque la ruta no existe.

- [ ] **Step 3: Write minimal implementation**

`POST /api/atenciones/identidad` busca por DNI. Si no hay fila, `{ "existe": false, "faltantes": <los diez campos> }`. Si hay fila, devuelve nombre, apellido y `faltantes_ingreso`.

`POST /api/atenciones/identidad/confirmar`:

- Rechaza 400 si falta un campo de `CAMPOS_INGRESO` o si `sexo` no es `Masculino`, `Femenino` u `Otro`.
- Si el DNI no existe, inserta el paciente con el siguiente `nro_hc` y `registrado_por` NULL. Nombre y apellido van en mayúsculas.
- Si existe, actualiza solo las columnas que estaban vacías. No pisa un dato ya cargado.
- Si hay una fila de `solicitudes_atencion` de ese paciente con `especialidad_codigo IS NULL` y estado `pendiente` o `contactada`, la reutiliza y rota el token.
- Si no, inserta una solicitud `pendiente` sin especialidad.
- Ante `IntegrityError` de DNI duplicado, vuelve a leer la ficha y responde 200 con su nombre, sin crear otra.

Registrar el blueprint en `backend_flask/app/__init__.py` junto a `bp_pantalla`.

- [ ] **Step 4: Run test to verify it passes**

Run: `cd backend_flask && python -m pytest tests/test_atenciones_routes.py -q`

Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add backend_flask/app/routes/atenciones_routes.py backend_flask/app/__init__.py backend_flask/tests/test_atenciones_routes.py
git commit -m "feat: confirmar la identidad publica de una solicitud de atencion"
```

---

### Task 5: Especialidades, huecos y envío de la solicitud

**Files:**
- Modify: `backend_flask/app/routes/atenciones_routes.py`
- Modify: `backend_flask/tests/test_atenciones_routes.py`

**Interfaces:**
- Consumes: `ESPECIALIDADES`, `validar_respuestas`, `huecos_libres`, `medico_disponible`, token de Task 4
- Produces:
  - `GET /api/atenciones/especialidades` con header `X-Atencion-Visita: <token>`
  - `GET /api/atenciones/especialidades/<codigo>/huecos?semana=2026-12-07`
  - `POST /api/atenciones/solicitudes/<id>` multipart: `respuestas` JSON y archivos `orden`, `orden_derivacion`, `estudios_complementarios`

El header identifica la visita. Un token inválido responde 404, no 401, para no parecer una sesión.

- [ ] **Step 1: Write the failing test**

```python
def test_listar_especialidades_oculta_destino_inexistente(client, monkeypatch):
    # usuarios tiene a Claudia Singal. No existe el grupo FKT.
    response = client.get("/api/atenciones/especialidades", headers={"X-Atencion-Visita": "token-plano"})
    codigos = {item["codigo"] for item in response.get_json()}
    assert "traumatologia" in codigos
    assert "kinesiologia" not in codigos


def test_enviar_kinesiologia_sin_orden_no_crea_turno(client, monkeypatch):
    response = client.post(
        "/api/atenciones/solicitudes/8",
        data={"respuestas": '{"orden_medica":"no","horario_inicio":"2026-12-04T09:00:00"}'},
        headers={"X-Atencion-Visita": "token-plano"},
    )
    assert response.status_code == 200
    assert not any("INSERT INTO turnos" in q.lower() for q in fake.queries)
    assert any("especialidad_codigo" in q.lower() and "update solicitudes_atencion" in q.lower() for q in fake.queries)


def test_enviar_rechaza_hueco_que_ya_no_esta_libre(client, monkeypatch):
    # medico_disponible devuelve False para ese inicio.
    response = client.post(
        "/api/atenciones/solicitudes/8",
        data={"respuestas": '{"motivo":"control","horario_inicio":"2026-12-04T09:00:00"}'},
        headers={"X-Atencion-Visita": "token-plano"},
    )
    assert response.status_code == 409
```

El test de traumatología manda `motivo` porque ese código lo exige. El de kinesiología usa el código `kinesiologia` y un grupo FKT presente.

- [ ] **Step 2: Run test to verify it fails**

Run: `cd backend_flask && python -m pytest tests/test_atenciones_routes.py -q -k "especialidades or kinesiologia or hueco"`

Expected: FAIL con 404.

- [ ] **Step 3: Write minimal implementation**

`GET /especialidades` resuelve cada destino con `UPPER(TRIM(nombre))`. Profesional: `usuarios` activo. Grupo: `grupos_profesionales`. Omite los que no existen. No incluye el id interno en la respuesta pública; incluye `codigo`, `nombre` y `destino` legible.

`GET .../huecos` exige `semana` como lunes `YYYY-MM-DD`. Arma los bloques:

- Profesional: cada `disponibilidades` activa de ese día, partida en `duracion_turno` o 30. Resta turnos y ausencias llamando a `medico_disponible` por candidato.
- Grupo: de 08:00 a 20:00, de a 30 minutos, lunes a viernes. Ocupado si hay un `turnos_grupales` del mismo grupo que se cruce en `[inicio, fin)`.

Filtra con `huecos_libres`. Responde la lista de inicios ISO.

`POST` de la solicitud:

- El token hasheado coincide y la solicitud está `pendiente` o `contactada` y sin especialidad, o se está completando esa misma.
- `validar_respuestas` con los nombres de archivo presentes.
- El `horario_inicio` está en los huecos de esa especialidad para su semana. Si no, 409 y no se escribe el horario.
- Guarda `especialidad_codigo`, `respuestas_json`, inicio y fin. No inserta en `turnos` ni `turnos_grupales`.
- Guarda archivos válidos. Rechaza otra extensión con 400.

- [ ] **Step 4: Run test to verify it passes**

Run: `cd backend_flask && python -m pytest tests/test_atenciones_routes.py tests/test_atenciones_catalogo.py tests/test_atenciones_horarios.py -q`

Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add backend_flask/app/routes/atenciones_routes.py backend_flask/tests/test_atenciones_routes.py
git commit -m "feat: recibir la especialidad de una solicitud sin crear el turno"
```

---

### Task 6: Bandeja, contacto, descarte y agenda

**Files:**
- Modify: `backend_flask/app/routes/atenciones_routes.py`
- Modify: `backend_flask/tests/test_atenciones_routes.py`

**Interfaces:**
- Consumes: solicitudes de Task 5, `medico_disponible`, insert de `turnos` y `turnos_grupales` con el mismo SQL que `turnos_routes.py`
- Produces:
  - `GET /api/atenciones/solicitudes`
  - `POST /api/atenciones/solicitudes/<id>/contacto`
  - `POST /api/atenciones/solicitudes/<id>/descarte`
  - `POST /api/atenciones/solicitudes/<id>/agenda` con `{ "horario_inicio": "2026-12-04T09:00:00" }`

Las cuatro llevan `@login_required` y `@requiere_rol("director", "administrativo")`.

- [ ] **Step 1: Write the failing test**

```python
def test_sin_especialidad_no_se_agenda(client, monkeypatch, sesion_administrativo):
    response = client.post("/api/atenciones/solicitudes/2/agenda", json={"horario_inicio": "2026-12-04T09:00:00"})
    assert response.status_code == 400


def test_contactar_no_crea_turno(client, monkeypatch, sesion_administrativo):
    response = client.post("/api/atenciones/solicitudes/1/contacto")
    assert response.status_code == 200
    assert response.get_json()["estado"] == "contactada"
    assert not any("insert into turnos" in q.lower() for q in fake.queries)


def test_agendar_profesional_liga_el_turno(client, monkeypatch, sesion_administrativo):
    response = client.post("/api/atenciones/solicitudes/1/agenda", json={"horario_inicio": "2026-12-04T09:00:00"})
    assert response.status_code == 201
    body = response.get_json()
    assert body["estado"] == "agendada"
    assert body["turno_id"]
    assert any("insert into turnos" in q.lower() for q in fake.queries)


def test_agendada_no_se_vuelve_a_contactar(client, monkeypatch, sesion_administrativo):
    response = client.post("/api/atenciones/solicitudes/9/contacto")
    assert response.status_code == 409
```

`sesion_administrativo` fija `current_user.rol = "administrativo"` como los tests de turnos.

- [ ] **Step 2: Run test to verify it fails**

Run: `cd backend_flask && python -m pytest tests/test_atenciones_routes.py -q -k "agenda or contactar or agendada"`

Expected: FAIL con 404.

- [ ] **Step 3: Write minimal implementation**

`GET` devuelve todas las solicitudes con paciente, especialidad, estado, horario preferido y el turno ligado si existe. Incluye las que no tienen especialidad.

`contacto` solo si el estado es `pendiente`. Pasa a `contactada` y guarda `contactada_por`. No inserta turno.

`descarte` solo si el estado es `pendiente` o `contactada`.

`agenda`:

- 400 si no hay `especialidad_codigo`.
- 409 si el estado es `agendada` o `descartada`.
- Vuelve a calcular los huecos. Si `horario_inicio` no está, 409.
- Profesional: `INSERT INTO turnos (paciente_id, usuario_id, fecha_inicio, fecha_fin, motivo, observaciones, es_sobreturno, creado_por, creado_en)`. `motivo` sale de `respuestas_json.motivo` o queda vacío. `es_sobreturno` es 0.
- Grupo: `INSERT INTO turnos_grupales (grupo_id, paciente_id, fecha_inicio, fecha_fin, motivo, creado_por, observaciones)` después de alinear a 30 minutos con `_alinear_turno_grupal`.
- Guarda `turno_id` o `turno_grupal_id`, estado `agendada` y `agendada_por` en la misma transacción. Si el insert falla, rollback y la solicitud sigue como estaba.

- [ ] **Step 4: Run test to verify it passes**

Run: `cd backend_flask && python -m pytest tests/test_atenciones_routes.py -q`

Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add backend_flask/app/routes/atenciones_routes.py backend_flask/tests/test_atenciones_routes.py
git commit -m "feat: contactar, descartar y agendar una solicitud de atencion"
```

---

### Task 7: Formulario público

**Files:**
- Create: `frontend/src/service/atencionesService.js`
- Create: `frontend/src/views/pages/atenciones/AtencionesPublico.vue`
- Create: `frontend/src/views/pages/atenciones/AtencionesPublico.test.js`
- Modify: `frontend/src/router/index.js` (ruta hermana de `/pantalla`)

**Interfaces:**
- Consumes: los tres endpoints públicos de Task 4 y Task 5
- Produces: ruta `/atenciones` con `meta: { publica: true }`

El token de visita vive en un `ref` del componente. No se escribe en `localStorage` ni `sessionStorage`.

- [ ] **Step 1: Write the failing test**

```javascript
it('un DNI completo pasa a especialidad sin pedir otra vez los datos', async () => {
    atencionesService.consultarDni.mockResolvedValue({
        data: { existe: true, nombre: 'ANA', apellido: 'GOMEZ', faltantes: [] },
    });
    atencionesService.confirmarIdentidad.mockResolvedValue({
        data: { solicitud_id: 4, visita_token: 'tok', nombre: 'ANA', apellido: 'GOMEZ' },
    });
    const wrapper = mount(AtencionesPublico);
    await wrapper.get('[data-testid="input-dni"]').setValue('30111001');
    await wrapper.get('[data-testid="btn-continuar"]').trigger('click');
    expect(wrapper.text()).toContain('ANA GOMEZ');
    expect(wrapper.text()).toContain('Elegí una especialidad');
    expect(atencionesService.confirmarIdentidad).toHaveBeenCalled();
});

it('kinesiologia sin orden habilita el envio', async () => {
    // Montar el componente ya en el paso de pedido con codigo kinesiologia.
    await wrapper.get('[data-testid="orden-no"]').setValue(true);
    expect(wrapper.get('[data-testid="btn-enviar"]').attributes('disabled')).toBeUndefined();
});
```

El segundo test puede montar el paso con `visita` ya cargada exponiendo el estado inicial por props `inicioPaso` y `inicioEspecialidad` solo en test, o disparar la secuencia. Preferir la secuencia si el mock de huecos es corto.

- [ ] **Step 2: Run test to verify it fails**

Run: `cd frontend && npx vitest run src/views/pages/atenciones/AtencionesPublico.test.js`

Expected: FAIL porque el archivo no existe.

- [ ] **Step 3: Write minimal implementation**

`atencionesService.js` usa el axios de `@/api/axios` y manda `X-Atencion-Visita` cuando hay token.

La vista sigue el orden DNI, datos que falten, especialidad, preguntas y horario. El horario muestra la semana pedida y dos botones: semana anterior (oculto en la semana en curso) y semana siguiente (oculto cuando la semana siguiente se pasa de hoy más 28 días). El aviso dice que el horario todavía no está tomado.

Biomecánica muestra, antes de los estudios: «Asistí con ropa deportiva y con todos los calzados deportivos y de uso cotidiano para el día del estudio.»

Al enviar, si el servidor responde 409, se vuelven a pedir los huecos y se muestra el error. No se crea un turno en el cliente.

«Pedir otra especialidad» llama a confirmar identidad de nuevo con los datos ya conocidos para abrir otra solicitud, sin mostrar el DNI. «Cerrar» limpia el `ref` del token.

La ruta queda fuera de `AppLayout`, como `/pantalla`.

- [ ] **Step 4: Run test to verify it passes**

Run: `cd frontend && npx vitest run src/views/pages/atenciones/AtencionesPublico.test.js src/router/accesoRutas.test.js`

Expected: PASS. Agregar en `accesoRutas.test.js` que `/atenciones` no requiere sesión, leyendo la ruta declarada.

- [ ] **Step 5: Commit**

```bash
git add frontend/src/service/atencionesService.js frontend/src/views/pages/atenciones/AtencionesPublico.vue frontend/src/views/pages/atenciones/AtencionesPublico.test.js frontend/src/router/index.js frontend/src/router/accesoRutas.test.js
git commit -m "feat: publicar el formulario de solicitudes de atencion"
```

---

### Task 8: Bandeja del equipo

**Files:**
- Create: `frontend/src/views/pages/atenciones/SolicitudesAtencion.vue`
- Create: `frontend/src/views/pages/atenciones/SolicitudesAtencion.test.js`
- Modify: `frontend/src/router/index.js`
- Modify: `frontend/src/layout/AppMenu.vue`

**Interfaces:**
- Consumes: `GET /api/atenciones/solicitudes`, contacto, descarte y agenda
- Produces: ruta `/atenciones/solicitudes` dentro de `AppLayout`, `meta.roles: ['director', 'administrativo']`, entrada de menú «Solicitudes de atención»

- [ ] **Step 1: Write the failing test**

```javascript
it('abre la solicitud en un dialogo centrado', async () => {
    atencionesService.listar.mockResolvedValue({ data: [solicitudPendiente] });
    const wrapper = mount(SolicitudesAtencion, { global: { stubs: { Dialog: DialogStub } } });
    await flushPromises();
    await wrapper.get('[data-testid="fila-solicitud-1"]').trigger('click');
    expect(wrapper.get('[data-testid="dialogo-solicitud"]').isVisible()).toBe(true);
});

it('agendar manda el horario elegido y no cierra el turno antes de la respuesta', async () => {
    await wrapper.get('[data-testid="btn-agendar"]').trigger('click');
    await wrapper.get('[data-testid="hueco-2026-12-04T09:00:00"]').trigger('click');
    expect(atencionesService.agendar).toHaveBeenCalledWith(1, '2026-12-04T09:00:00');
});

it('sin especialidad el boton agendar esta deshabilitado', async () => {
    expect(wrapper.get('[data-testid="btn-agendar"]').attributes('disabled')).toBeDefined();
});
```

Usar el `Dialog` real de PrimeVue si el entorno de test ya lo monta en otras vistas. Si no, el stub tiene que respetar `visible` y un slot default.

- [ ] **Step 2: Run test to verify it fails**

Run: `cd frontend && npx vitest run src/views/pages/atenciones/SolicitudesAtencion.test.js`

Expected: FAIL porque la vista no existe.

- [ ] **Step 3: Write minimal implementation**

La página es una tarjeta con título «Solicitudes» y una tabla: paciente, DNI, especialidad o «Sin especialidad», estado. Un clic abre `Dialog` modal de PrimeVue, centrado, con el pedido. Contactar, descartar y agendar están en el footer. Agendar muestra los huecos de `GET .../huecos` de la semana y las flechas de Task 7. Confirmar llama a `agenda` y muestra el turno ligado. Un 409 vuelve a cargar los huecos.

El ítem de menú va después de Turnos, visible para `director` y `administrativo`, ícono `pi pi-fw pi-inbox`, ruta `/atenciones/solicitudes`.

- [ ] **Step 4: Run test to verify it passes**

Run: `cd frontend && npx vitest run src/views/pages/atenciones/SolicitudesAtencion.test.js`

Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add frontend/src/views/pages/atenciones/SolicitudesAtencion.vue frontend/src/views/pages/atenciones/SolicitudesAtencion.test.js frontend/src/router/index.js frontend/src/layout/AppMenu.vue frontend/src/service/atencionesService.js
git commit -m "feat: abrir las solicitudes de atencion desde la bandeja"
```

---

## Self-review

- Recorrido público, bandeja, datos de ingreso, catálogo, preguntas, archivos, ventana de cuatro semanas y pruebas del spec tienen tarea.
- Consultar DNI no devuelve clínica: Task 4.
- El hueco no se reserva y se rechaza si dejó de estar libre: Task 5. Al agendar se vuelve a comprobar: Task 6.
- Dos DNI nuevos simultáneos: Task 4, rama `IntegrityError`.
- Kinesiología, Plantillas, RPG y Biomecánica: Task 1 y Task 7.
- Grupo Laboratorio de Rendimiento Humano: Task 3. Profesionales que no existen no se crean y la especialidad no se ofrece: Task 5.
- No quedan marcadores `TBD` ni pasos sin código o sin comando.
