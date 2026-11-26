# Tanda anual del Módulo de Rehabilitación — Plan de implementación

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** En un solo guardado, crear el año de turnos grupales de un paciente en varios grupos de rehabilitación, y al eliminar uno borrar también los posteriores de ese paciente en ese grupo.

**Architecture:** La regla de fechas y la superposición viven en funciones puras de `turnos_routes.py`. `POST /api/turnos/grupales` con `modo: "tanda_anual"` inserta todas las filas en una transacción sobre `turnos_grupales`, sin tabla nueva. `GET /api/turnos/grupales/<id>/baja` cuenta y `DELETE` borra en cascada solo si el grupo tiene `es_rehabilitacion = 1`. La pantalla de Rehabilitación arma las líneas y el resumen con `frontend/src/utils/tandaAnual.js`; FKT y el turno simple siguen el formulario actual.

**Tech Stack:** Flask, pytest con `FakeConnection`, Vue 3, Vitest, PrimeVue.

## Global Constraints

- No cambiar `db/init.sql` ni agregar tablas.
- Roles que crean, editan y eliminan: `director`, `administrativo`, `area`.
- `modo: "simple"` y `modo: "tanda"` siguen con su contrato actual. `PUT /api/turnos/grupales/<id>` sigue actualizando una sola fila.
- `dias_semana`: 0 = lunes … 6 = domingo. Frecuencia solo 1, 2, 3 o 4. Duración entera de 5 minutos o más.
- Cada grupo de `tanda_anual` tiene que existir y tener `es_rehabilitacion = 1`.
- El año es calendario: la fecha de inicio entra si corresponde, el aniversario queda afuera. El 29 de febrero limita al 28 de febrero del año siguiente.
- Superposición de `[inicio, fin)`: cada uno empieza antes de que el otro termine. Terminar justo cuando el otro empieza no es superposición. Se compara después de la grilla de 30 minutos.
- La baja de rehabilitación borra filas de `turnos_grupales` con el mismo `paciente_id` y `grupo_id` y `fecha_inicio` mayor o igual. No toca la tabla `turnos`.
- Textos nuevos de Vue: tokens ya usados (`bg-card`, `bg-subtle`, `text-color`, `text-muted-color`, `border-surface`). Sin `bg-white`, `gray-*`, `dark:*` ni hex en `<template>` o `<style>`.

---

### Task 1: Fechas de la tanda anual

**Files:**
- Modify: `backend_flask/app/routes/turnos_routes.py` (junto a `_generar_fechas_tanda`)
- Test: `backend_flask/tests/test_turnos_routes.py`

**Interfaces:**
- Consumes: `_parse_iso_datetime`, `_normalize_datetime`, `_parse_weekdays`, `_parse_batch_time`
- Produces: `_limite_anual(fecha: date) -> date` y `_generar_fechas_tanda_anual(fecha_inicio_raw, raw_weekdays, raw_hora, frecuencia_semanas=1) -> tuple[datetime | None, list[datetime] | None, str | None]`

- [ ] **Step 1: Write the failing test**

Agregar al final de `backend_flask/tests/test_turnos_routes.py`:

```python
def test_generar_fechas_tanda_anual_lunes_y_miercoles():
    from app.routes.turnos_routes import _generar_fechas_tanda_anual

    _fecha_base, fechas, err = _generar_fechas_tanda_anual(
        fecha_inicio_raw="2026-11-24",
        raw_weekdays=[0, 2],
        raw_hora="09:00",
        frecuencia_semanas=1,
    )

    assert err is None
    assert fechas[0].strftime("%Y-%m-%d %H:%M") == "2026-11-25 09:00"
    assert fechas[-1].strftime("%Y-%m-%d %H:%M") == "2027-11-22 09:00"
    assert len(fechas) == 104
    assert all(item.strftime("%Y-%m-%d") != "2027-11-24" for item in fechas)


def test_generar_fechas_tanda_anual_cada_dos_semanas_salta_la_semana_intermedia():
    from app.routes.turnos_routes import _generar_fechas_tanda_anual

    _fecha_base, fechas, err = _generar_fechas_tanda_anual(
        fecha_inicio_raw="2026-11-24",
        raw_weekdays=[0],
        raw_hora="09:00",
        frecuencia_semanas=2,
    )

    assert err is None
    assert fechas[0].strftime("%Y-%m-%d") == "2026-12-07"
    assert "2026-11-30" not in {item.strftime("%Y-%m-%d") for item in fechas}


def test_generar_fechas_tanda_anual_29_de_febrero_corta_el_28():
    from app.routes.turnos_routes import _generar_fechas_tanda_anual

    _fecha_base, fechas, err = _generar_fechas_tanda_anual(
        fecha_inicio_raw="2024-02-29",
        raw_weekdays=[0],
        raw_hora="09:00",
        frecuencia_semanas=1,
    )

    assert err is None
    assert fechas[0].strftime("%Y-%m-%d") == "2024-03-04"
    assert fechas[-1].strftime("%Y-%m-%d") == "2025-02-24"
    assert all(item.date().isoformat() < "2025-02-28" for item in fechas)


def test_generar_fechas_tanda_anual_rechaza_frecuencia_fuera_de_rango():
    from app.routes.turnos_routes import _generar_fechas_tanda_anual

    _fecha_base, fechas, err = _generar_fechas_tanda_anual(
        fecha_inicio_raw="2026-11-24",
        raw_weekdays=[0],
        raw_hora="09:00",
        frecuencia_semanas=5,
    )

    assert fechas is None
    assert "frecuencia" in err.lower()
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd backend_flask && python -m pytest tests/test_turnos_routes.py::test_generar_fechas_tanda_anual_lunes_y_miercoles tests/test_turnos_routes.py::test_generar_fechas_tanda_anual_cada_dos_semanas_salta_la_semana_intermedia tests/test_turnos_routes.py::test_generar_fechas_tanda_anual_29_de_febrero_corta_el_28 tests/test_turnos_routes.py::test_generar_fechas_tanda_anual_rechaza_frecuencia_fuera_de_rango -q`

Expected: FAIL con `ImportError` o `cannot import name '_generar_fechas_tanda_anual'`

- [ ] **Step 3: Write minimal implementation**

En `backend_flask/app/routes/turnos_routes.py`, inmediatamente después de `_generar_fechas_tanda`:

```python
def _limite_anual(fecha):
    try:
        return fecha.replace(year=fecha.year + 1)
    except ValueError:
        return fecha.replace(year=fecha.year + 1, day=28)


def _generar_fechas_tanda_anual(fecha_inicio_raw, raw_weekdays, raw_hora, frecuencia_semanas=1):
    fecha_base = _normalize_datetime(_parse_iso_datetime(fecha_inicio_raw))
    if not fecha_base:
        return None, None, "Formato de fecha invalido"

    try:
        frecuencia_semanas = int(frecuencia_semanas)
    except (TypeError, ValueError):
        return None, None, "frecuencia_semanas invalida"
    if frecuencia_semanas not in (1, 2, 3, 4):
        return None, None, "frecuencia_semanas debe ser 1, 2, 3 o 4"

    weekdays, err = _parse_weekdays(raw_weekdays)
    if err:
        return None, None, err

    hora, minuto, err = _parse_batch_time(raw_hora, fecha_base)
    if err:
        return None, None, err

    limite = _limite_anual(fecha_base.date())
    fechas = []
    cursor_day = fecha_base.date()
    base_monday = fecha_base.date() - timedelta(days=fecha_base.date().weekday())
    while cursor_day < limite:
        candidate = datetime.combine(cursor_day, time(hour=hora, minute=minuto))
        if candidate.weekday() in weekdays and candidate.date() >= fecha_base.date():
            candidate_monday = cursor_day - timedelta(days=cursor_day.weekday())
            weeks_diff = (candidate_monday - base_monday).days // 7
            if weeks_diff % frecuencia_semanas == 0:
                fechas.append(candidate)
        cursor_day += timedelta(days=1)

    if not fechas:
        return None, None, "No se pudieron generar fechas para la tanda anual"
    return fecha_base, fechas, None
```

- [ ] **Step 4: Run test to verify it passes**

Run the same pytest command from Step 2.

Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add backend_flask/app/routes/turnos_routes.py backend_flask/tests/test_turnos_routes.py
git commit -m "feat: generar las fechas de un año para la tanda de rehabilitación"
```

---

### Task 2: Superposición de intervalos

**Files:**
- Modify: `backend_flask/app/routes/turnos_routes.py` (junto a `_limite_anual`)
- Test: `backend_flask/tests/test_turnos_routes.py`

**Interfaces:**
- Consumes: nada de Task 1
- Produces: `_intervalos_se_superponen(inicio_a, fin_a, inicio_b, fin_b) -> bool` y `_primera_superposicion(citas) -> dict | None`. `citas` es una lista de dicts `{linea, grupo_id, inicio, fin}`. El resultado es `{"linea": int, "horario": datetime}` o `None`. `linea` es el índice de la cita posterior en la lista.

- [ ] **Step 1: Write the failing test**

```python
def test_intervalos_que_se_tocan_en_el_extremo_no_se_superponen():
    from datetime import datetime
    from app.routes.turnos_routes import _intervalos_se_superponen

    inicio = datetime(2026, 11, 25, 9, 0)
    medio = datetime(2026, 11, 25, 9, 45)
    fin = datetime(2026, 11, 25, 10, 30)

    assert _intervalos_se_superponen(inicio, medio, medio, fin) is False
    assert _intervalos_se_superponen(inicio, fin, datetime(2026, 11, 25, 9, 30), datetime(2026, 11, 25, 10, 0)) is True


def test_primera_superposicion_senala_la_linea_posterior_del_mismo_grupo():
    from datetime import datetime
    from app.routes.turnos_routes import _primera_superposicion

    citas = [
        {"linea": 1, "grupo_id": 3, "inicio": datetime(2026, 11, 25, 9, 0), "fin": datetime(2026, 11, 25, 9, 45)},
        {"linea": 2, "grupo_id": 5, "inicio": datetime(2026, 11, 25, 9, 0), "fin": datetime(2026, 11, 25, 9, 30)},
        {"linea": 2, "grupo_id": 3, "inicio": datetime(2026, 11, 25, 9, 30), "fin": datetime(2026, 11, 25, 10, 0)},
    ]

    hallazgo = _primera_superposicion(citas)

    assert hallazgo["linea"] == 2
    assert hallazgo["horario"] == datetime(2026, 11, 25, 9, 30)


def test_primera_superposicion_ignora_grupos_distintos():
    from datetime import datetime
    from app.routes.turnos_routes import _primera_superposicion

    citas = [
        {"linea": 1, "grupo_id": 3, "inicio": datetime(2026, 11, 25, 9, 0), "fin": datetime(2026, 11, 25, 10, 0)},
        {"linea": 2, "grupo_id": 5, "inicio": datetime(2026, 11, 25, 9, 15), "fin": datetime(2026, 11, 25, 9, 45)},
    ]

    assert _primera_superposicion(citas) is None
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd backend_flask && python -m pytest tests/test_turnos_routes.py::test_intervalos_que_se_tocan_en_el_extremo_no_se_superponen tests/test_turnos_routes.py::test_primera_superposicion_senala_la_linea_posterior_del_mismo_grupo tests/test_turnos_routes.py::test_primera_superposicion_ignora_grupos_distintos -q`

Expected: FAIL con `cannot import name '_intervalos_se_superponen'`

- [ ] **Step 3: Write minimal implementation**

Después de `_limite_anual`:

```python
def _intervalos_se_superponen(inicio_a, fin_a, inicio_b, fin_b):
    return inicio_a < fin_b and inicio_b < fin_a


def _primera_superposicion(citas):
    por_grupo = {}
    for cita in citas:
        por_grupo.setdefault(cita["grupo_id"], []).append(cita)
    for grupo_citas in por_grupo.values():
        ordenadas = sorted(grupo_citas, key=lambda cita: (cita["inicio"], cita["linea"]))
        for anterior, actual in zip(ordenadas, ordenadas[1:]):
            if _intervalos_se_superponen(anterior["inicio"], anterior["fin"], actual["inicio"], actual["fin"]):
                return {"linea": actual["linea"], "horario": actual["inicio"]}
    return None
```

- [ ] **Step 4: Run test to verify it passes**

Run the same pytest command from Step 2.

Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add backend_flask/app/routes/turnos_routes.py backend_flask/tests/test_turnos_routes.py
git commit -m "feat: detectar superposición de turnos del mismo grupo"
```

---

### Task 3: Alta `tanda_anual`

**Files:**
- Modify: `backend_flask/app/routes/turnos_routes.py` (`crear_turno_grupal` y una función nueva `_crear_tanda_anual`)
- Test: `backend_flask/tests/test_turnos_routes.py`

**Interfaces:**
- Consumes: `_generar_fechas_tanda_anual`, `_primera_superposicion`, `_alinear_turno_grupal`, `_to_db_iso`, `get_connection`, `ROLES_TURNOS_GRUPALES`
- Produces: `POST /api/turnos/grupales` con `modo: "tanda_anual"`. Respuesta `201` con `modo`, `cantidad_creada` y `lineas[].cantidad_creada`. Error `400` con `error`, `linea` (desde 1) y, si hay horario, `horario` en `AAAA-MM-DDTHH:MM:SS`.

- [ ] **Step 1: Write the failing test**

```python
def _cursor_que_numera_inserts(fetchone_results=None, fetchall_results=None):
    class InsertAwareCursor(FakeCursor):
        def __init__(self):
            super().__init__(fetchone_results=fetchone_results, fetchall_results=fetchall_results, lastrowid=0)
            self._insert_counter = 0

        def execute(self, query, params=None):
            super().execute(query, params)
            if "INSERT INTO turnos_grupales" in query:
                self._insert_counter += 1
                self.lastrowid = self._insert_counter

    return InsertAwareCursor()


def test_crear_tanda_anual_inserta_las_dos_lineas_en_una_transaccion(client, monkeypatch):
    login_as(client, MockUser(user_id=2, rol="administrativo"))
    fake_cursor = _cursor_que_numera_inserts(
        fetchone_results=[
            {"id": 9},
            {"id": 3, "es_rehabilitacion": 1},
            {"id": 5, "es_rehabilitacion": 1},
        ],
        fetchall_results=[[], []],
    )
    fake_connection = FakeConnection(fake_cursor)
    monkeypatch.setattr(turnos_routes, "get_connection", lambda: fake_connection)

    response = client.post(
        "/api/turnos/grupales",
        json={
            "modo": "tanda_anual",
            "paciente_id": 9,
            "fecha_inicio": "2026-11-24",
            "lineas": [
                {
                    "grupo_id": 3,
                    "dias_semana": [2],
                    "hora": "09:00",
                    "frecuencia_semanas": 1,
                    "duracion_minutos": 45,
                    "motivo": "Kinesiología",
                    "observaciones": "Trae orden",
                },
                {
                    "grupo_id": 5,
                    "dias_semana": [0],
                    "hora": "11:00",
                    "frecuencia_semanas": 2,
                    "duracion_minutos": 30,
                    "motivo": "Fono",
                    "observaciones": "",
                },
            ],
        },
    )

    assert response.status_code == 201
    payload = response.get_json()
    assert payload["modo"] == "tanda_anual"
    assert payload["cantidad_creada"] == payload["lineas"][0]["cantidad_creada"] + payload["lineas"][1]["cantidad_creada"]
    assert payload["lineas"] == [
        {"grupo_id": 3, "cantidad_creada": payload["lineas"][0]["cantidad_creada"]},
        {"grupo_id": 5, "cantidad_creada": payload["lineas"][1]["cantidad_creada"]},
    ]
    assert payload["lineas"][0]["cantidad_creada"] > payload["lineas"][1]["cantidad_creada"]
    assert fake_connection.committed is True
    inserts = [params for query, params in fake_cursor.executed if "INSERT INTO turnos_grupales" in query]
    assert inserts[0][0] == 3
    assert inserts[0][4] == "Kinesiología"
    assert inserts[0][6] == "Trae orden"
    assert any(params[0] == 5 and params[4] == "Fono" for params in inserts)
    assert fake_connection.rolled_back is False


def test_crear_tanda_anual_no_abre_la_base_si_la_frecuencia_es_invalida(client, monkeypatch):
    login_as(client, MockUser(user_id=2, rol="administrativo"))

    def _no_db():
        raise AssertionError("No deberia abrir conexion")

    monkeypatch.setattr(turnos_routes, "get_connection", _no_db)
    response = client.post(
        "/api/turnos/grupales",
        json={
            "modo": "tanda_anual",
            "paciente_id": 9,
            "fecha_inicio": "2026-11-24",
            "lineas": [{
                "grupo_id": 3,
                "dias_semana": [0],
                "hora": "09:00",
                "frecuencia_semanas": 5,
                "duracion_minutos": 30,
            }],
        },
    )

    assert response.status_code == 400
    assert response.get_json()["linea"] == 1


def test_crear_tanda_anual_rechaza_grupo_que_no_es_de_rehabilitacion(client, monkeypatch):
    login_as(client, MockUser(user_id=2, rol="administrativo"))
    fake_cursor = FakeCursor(fetchone_results=[{"id": 9}, {"id": 7, "es_rehabilitacion": 0}])
    fake_connection = FakeConnection(fake_cursor)
    monkeypatch.setattr(turnos_routes, "get_connection", lambda: fake_connection)

    response = client.post(
        "/api/turnos/grupales",
        json={
            "modo": "tanda_anual",
            "paciente_id": 9,
            "fecha_inicio": "2026-11-24",
            "lineas": [{
                "grupo_id": 7,
                "dias_semana": [0],
                "hora": "09:00",
                "frecuencia_semanas": 1,
                "duracion_minutos": 30,
            }],
        },
    )

    assert response.status_code == 400
    assert response.get_json()["linea"] == 1
    assert fake_connection.committed is False
    assert not any("INSERT INTO turnos_grupales" in query for query, _params in fake_cursor.executed)


def test_crear_tanda_anual_rechaza_superposicion_existente_sin_insertar(client, monkeypatch):
    login_as(client, MockUser(user_id=2, rol="administrativo"))
    fake_cursor = FakeCursor(
        fetchone_results=[{"id": 9}, {"id": 3, "es_rehabilitacion": 1}],
        fetchall_results=[[{
            "fecha_inicio": datetime(2026, 11, 25, 9, 0),
            "fecha_fin": datetime(2026, 11, 25, 9, 30),
        }]],
    )
    fake_connection = FakeConnection(fake_cursor)
    monkeypatch.setattr(turnos_routes, "get_connection", lambda: fake_connection)

    response = client.post(
        "/api/turnos/grupales",
        json={
            "modo": "tanda_anual",
            "paciente_id": 9,
            "fecha_inicio": "2026-11-24",
            "lineas": [{
                "grupo_id": 3,
                "dias_semana": [2],
                "hora": "09:00",
                "frecuencia_semanas": 1,
                "duracion_minutos": 45,
            }],
        },
    )

    assert response.status_code == 400
    body = response.get_json()
    assert body["linea"] == 1
    assert body["horario"] == "2026-11-25T09:00:00"
    assert fake_connection.rolled_back is True
    assert not any("INSERT INTO turnos_grupales" in query for query, _params in fake_cursor.executed)


def test_crear_tanda_anual_informa_ajuste_de_grilla(client, monkeypatch):
    login_as(client, MockUser(user_id=2, rol="administrativo"))
    fake_cursor = _cursor_que_numera_inserts(
        fetchone_results=[{"id": 9}, {"id": 3, "es_rehabilitacion": 1}],
        fetchall_results=[[]],
    )
    monkeypatch.setattr(turnos_routes, "get_connection", lambda: FakeConnection(fake_cursor))

    response = client.post(
        "/api/turnos/grupales",
        json={
            "modo": "tanda_anual",
            "paciente_id": 9,
            "fecha_inicio": "2026-11-24",
            "lineas": [{
                "grupo_id": 3,
                "dias_semana": [2],
                "hora": "09:10",
                "frecuencia_semanas": 1,
                "duracion_minutos": 45,
            }],
        },
    )

    assert response.status_code == 201
    assert response.get_json()["ajustes_horario"][0]["aplicado"] is True
    primer_insert = next(params for query, params in fake_cursor.executed if "INSERT INTO turnos_grupales" in query)
    assert primer_insert[2] == "2026-11-25T09:30:00"
    assert primer_insert[3] == "2026-11-25T10:15:00"
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd backend_flask && python -m pytest tests/test_turnos_routes.py::test_crear_tanda_anual_inserta_las_dos_lineas_en_una_transaccion tests/test_turnos_routes.py::test_crear_tanda_anual_no_abre_la_base_si_la_frecuencia_es_invalida tests/test_turnos_routes.py::test_crear_tanda_anual_rechaza_grupo_que_no_es_de_rehabilitacion tests/test_turnos_routes.py::test_crear_tanda_anual_rechaza_superposicion_existente_sin_insertar tests/test_turnos_routes.py::test_crear_tanda_anual_informa_ajuste_de_grilla -q`

Expected: FAIL con 404 o 400 por el modo desconocido, no 201

- [ ] **Step 3: Write minimal implementation**

Al inicio de `crear_turno_grupal`, después de leer `data` y antes de exigir `grupo_id`:

```python
    modo = str(data.get("modo", "simple")).strip().lower()
    if modo == "tanda_anual":
        return _crear_tanda_anual(data)
```

Quitar el `modo = ...` que ya existe más abajo en esa función y dejar el resto de la función simple/tanda igual. Agregar esta función antes de `crear_turno_grupal`:

```python
def _crear_tanda_anual(data):
    paciente_id = data.get("paciente_id")
    fecha_inicio = data.get("fecha_inicio")
    lineas = data.get("lineas")
    if not isinstance(lineas, list) or not lineas or not paciente_id or not fecha_inicio:
        return jsonify({"error": "paciente_id, fecha_inicio y lineas son obligatorios"}), 400
    try:
        paciente_id = int(paciente_id)
    except (TypeError, ValueError):
        return jsonify({"error": "paciente_id debe ser entero"}), 400

    preparadas = []
    for indice, linea in enumerate(lineas, start=1):
        if not isinstance(linea, dict):
            return jsonify({"error": "linea invalida", "linea": indice}), 400
        try:
            grupo_id = int(linea.get("grupo_id"))
            duracion = int(linea.get("duracion_minutos"))
        except (TypeError, ValueError):
            return jsonify({"error": "grupo_id y duracion_minutos deben ser enteros", "linea": indice}), 400
        if duracion < 5:
            return jsonify({"error": "duracion_minutos debe ser 5 o mas", "linea": indice}), 400
        _base, fechas, err = _generar_fechas_tanda_anual(
            fecha_inicio,
            linea.get("dias_semana"),
            linea.get("hora"),
            linea.get("frecuencia_semanas", 1),
        )
        if err:
            return jsonify({"error": err, "linea": indice}), 400
        preparadas.append({
            "linea": indice,
            "grupo_id": grupo_id,
            "duracion": timedelta(minutes=duracion),
            "fechas": fechas,
            "motivo": linea.get("motivo") or "",
            "observaciones": linea.get("observaciones"),
        })

    conn = get_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute("SELECT id FROM pacientes WHERE id = %s", (paciente_id,))
        if not cursor.fetchone():
            return jsonify({"error": "Paciente no encontrado"}), 404

        citas = []
        ajustes = []
        for preparada in preparadas:
            cursor.execute(
                "SELECT id, es_rehabilitacion FROM grupos_profesionales WHERE id = %s",
                (preparada["grupo_id"],),
            )
            grupo = cursor.fetchone()
            if not grupo or not grupo.get("es_rehabilitacion"):
                conn.rollback()
                return jsonify({"error": "El grupo tiene que ser de rehabilitacion", "linea": preparada["linea"]}), 400
            for inicio_base in preparada["fechas"]:
                fin_base = inicio_base + preparada["duracion"]
                inicio, fin, ajuste, err = _alinear_turno_grupal(inicio_base, fin_base)
                if err:
                    conn.rollback()
                    return jsonify({"error": err, "linea": preparada["linea"]}), 400
                if ajuste:
                    ajustes.append(ajuste)
                citas.append({
                    "linea": preparada["linea"],
                    "grupo_id": preparada["grupo_id"],
                    "inicio": inicio,
                    "fin": fin,
                    "motivo": preparada["motivo"],
                    "observaciones": preparada["observaciones"],
                })

        hallazgo = _primera_superposicion(citas)
        if hallazgo:
            conn.rollback()
            return jsonify({
                "error": "Dos lineas de la tanda se superponen en el mismo grupo",
                "linea": hallazgo["linea"],
                "horario": _to_db_iso(hallazgo["horario"]),
            }), 400

        for preparada in preparadas:
            de_la_linea = [cita for cita in citas if cita["linea"] == preparada["linea"]]
            inicio_min = min(cita["inicio"] for cita in de_la_linea)
            fin_max = max(cita["fin"] for cita in de_la_linea)
            cursor.execute(
                """
                SELECT fecha_inicio, fecha_fin
                FROM turnos_grupales
                WHERE paciente_id = %s AND grupo_id = %s
                  AND fecha_inicio < %s AND fecha_fin > %s
                """,
                (paciente_id, preparada["grupo_id"], _to_db_iso(fin_max), _to_db_iso(inicio_min)),
            )
            existentes = cursor.fetchall()
            for cita in de_la_linea:
                for existente in existentes:
                    if _intervalos_se_superponen(cita["inicio"], cita["fin"], existente["fecha_inicio"], existente["fecha_fin"]):
                        conn.rollback()
                        return jsonify({
                            "error": "El paciente ya tiene un turno superpuesto en este grupo",
                            "linea": preparada["linea"],
                            "horario": _to_db_iso(cita["inicio"]),
                        }), 400

        conteo = {}
        for cita in citas:
            cursor.execute(
                """
                INSERT INTO turnos_grupales (grupo_id, paciente_id, fecha_inicio, fecha_fin, motivo, creado_por, observaciones)
                VALUES (%s, %s, %s, %s, %s, %s, %s)
                """,
                (
                    cita["grupo_id"],
                    paciente_id,
                    _to_db_iso(cita["inicio"]),
                    _to_db_iso(cita["fin"]),
                    cita["motivo"],
                    current_user.id,
                    cita["observaciones"],
                ),
            )
            conteo[cita["linea"]] = conteo.get(cita["linea"], 0) + 1

        conn.commit()
        resumen = [
            {"grupo_id": preparada["grupo_id"], "cantidad_creada": conteo.get(preparada["linea"], 0)}
            for preparada in preparadas
        ]
        payload = {
            "message": "Tanda anual creada correctamente",
            "modo": "tanda_anual",
            "cantidad_creada": sum(item["cantidad_creada"] for item in resumen),
            "lineas": resumen,
        }
        if ajustes:
            payload["ajustes_horario"] = ajustes
        return jsonify(payload), 201
    except Exception as e:
        conn.rollback()
        return jsonify({"error": str(e)}), 500
    finally:
        cursor.close()
        conn.close()
```

- [ ] **Step 4: Run test to verify it passes**

Run the pytest command from Step 2, and also:

`cd backend_flask && python -m pytest tests/test_turnos_routes.py::test_crear_turno_grupal_tanda_crea_multiples_turnos tests/test_turnos_routes.py::test_crear_turno_grupal_tanda_rechaza_cantidad_invalida -q`

Expected: PASS, incluidos los dos tests viejos de tanda por cantidad

- [ ] **Step 5: Commit**

```bash
git add backend_flask/app/routes/turnos_routes.py backend_flask/tests/test_turnos_routes.py
git commit -m "feat: crear en una transacción la tanda anual de rehabilitación"
```

---

### Task 4: Conteo de baja y borrado en cascada

**Files:**
- Modify: `backend_flask/app/routes/turnos_routes.py` (`eliminar_turno_grupal` y una ruta nueva)
- Test: `backend_flask/tests/test_turnos_routes.py`

**Interfaces:**
- Consumes: `get_connection`, `ROLES_TURNOS_GRUPALES`
- Produces:
  - `GET /api/turnos/grupales/<id>/baja` → `{cantidad, alcance, grupo_id, grupo_nombre, paciente_id, paciente_nombre}` con `paciente_nombre` = apellido, espacio, nombre. `alcance` es `posteriores_del_grupo` o `este_turno`.
  - `DELETE /api/turnos/grupales/<id>` → el JSON actual más `cantidad_eliminada`.

- [ ] **Step 1: Write the failing test**

```python
def test_baja_de_rehabilitacion_cuenta_el_turno_y_los_posteriores(client, monkeypatch):
    login_as(client, MockUser(user_id=2, rol="administrativo"))
    fake_cursor = FakeCursor(
        fetchone_results=[
            {
                "id": 10,
                "grupo_id": 3,
                "paciente_id": 9,
                "fecha_inicio": datetime(2027, 3, 3, 9, 0),
                "es_rehabilitacion": 1,
                "grupo_nombre": "Kinesiología",
                "paciente_nombre": "Pérez María",
            },
            {"cantidad": 87},
        ]
    )
    fake_connection = FakeConnection(fake_cursor)
    monkeypatch.setattr(turnos_routes, "get_connection", lambda: fake_connection)

    response = client.get("/api/turnos/grupales/10/baja")

    assert response.status_code == 200
    assert response.get_json() == {
        "cantidad": 87,
        "alcance": "posteriores_del_grupo",
        "grupo_id": 3,
        "grupo_nombre": "Kinesiología",
        "paciente_id": 9,
        "paciente_nombre": "Pérez María",
    }
    consulta = fake_cursor.executed[1][0]
    assert "fecha_inicio >=" in consulta
    assert "turnos_grupales" in consulta


def test_baja_de_un_grupo_comun_cuenta_un_turno(client, monkeypatch):
    login_as(client, MockUser(user_id=2, rol="administrativo"))
    fake_cursor = FakeCursor(fetchone_results=[{
        "id": 4,
        "grupo_id": 7,
        "paciente_id": 9,
        "fecha_inicio": datetime(2026, 11, 24, 9, 0),
        "es_rehabilitacion": 0,
        "grupo_nombre": "FKT",
        "paciente_nombre": "Pérez María",
    }])
    monkeypatch.setattr(turnos_routes, "get_connection", lambda: FakeConnection(fake_cursor))

    response = client.get("/api/turnos/grupales/4/baja")

    assert response.status_code == 200
    body = response.get_json()
    assert body["cantidad"] == 1
    assert body["alcance"] == "este_turno"


def test_delete_de_rehabilitacion_borra_posteriores_y_deja_el_resto(client, monkeypatch):
    login_as(client, MockUser(user_id=2, rol="administrativo"))
    fake_cursor = FakeCursor(
        fetchone_results=[{
            "id": 10,
            "grupo_id": 3,
            "paciente_id": 9,
            "fecha_inicio": datetime(2027, 3, 3, 9, 0),
            "es_rehabilitacion": 1,
        }],
        rowcount=4,
    )
    fake_connection = FakeConnection(fake_cursor)
    monkeypatch.setattr(turnos_routes, "get_connection", lambda: fake_connection)

    response = client.delete("/api/turnos/grupales/10")

    assert response.status_code == 200
    assert response.get_json()["cantidad_eliminada"] == 4
    deletes = [(query, params) for query, params in fake_cursor.executed if query.strip().upper().startswith("DELETE")]
    assert len(deletes) == 1
    assert "turnos_grupales" in deletes[0][0]
    assert "fecha_inicio >=" in deletes[0][0]
    assert deletes[0][1][0] == 9
    assert deletes[0][1][1] == 3
    assert "2027-03-03T09:00:00" in deletes[0][1][2]
    assert fake_connection.committed is True


def test_delete_fuera_de_rehabilitacion_borra_solo_esa_fila(client, monkeypatch):
    login_as(client, MockUser(user_id=2, rol="administrativo"))
    fake_cursor = FakeCursor(fetchone_results=[{
        "id": 4,
        "grupo_id": 7,
        "paciente_id": 9,
        "fecha_inicio": datetime(2026, 11, 24, 9, 0),
        "es_rehabilitacion": 0,
    }])
    monkeypatch.setattr(turnos_routes, "get_connection", lambda: FakeConnection(fake_cursor))

    response = client.delete("/api/turnos/grupales/4")

    assert response.status_code == 200
    assert response.get_json()["cantidad_eliminada"] == 1
    deletes = [query for query, _params in fake_cursor.executed if "DELETE" in query.upper()]
    assert len(deletes) == 1
    assert "fecha_inicio" not in deletes[0]


def test_delete_de_un_turno_inexistente_no_borra_otros(client, monkeypatch):
    login_as(client, MockUser(user_id=2, rol="administrativo"))
    fake_cursor = FakeCursor(fetchone_results=[None])
    fake_connection = FakeConnection(fake_cursor)
    monkeypatch.setattr(turnos_routes, "get_connection", lambda: fake_connection)

    response = client.delete("/api/turnos/grupales/99")

    assert response.status_code == 404
    assert not any("DELETE" in query.upper() for query, _params in fake_cursor.executed)
    assert fake_connection.committed is False
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd backend_flask && python -m pytest tests/test_turnos_routes.py::test_baja_de_rehabilitacion_cuenta_el_turno_y_los_posteriores tests/test_turnos_routes.py::test_baja_de_un_grupo_comun_cuenta_un_turno tests/test_turnos_routes.py::test_delete_de_rehabilitacion_borra_posteriores_y_deja_el_resto tests/test_turnos_routes.py::test_delete_fuera_de_rehabilitacion_borra_solo_esa_fila tests/test_turnos_routes.py::test_delete_de_un_turno_inexistente_no_borra_otros -q`

Expected: FAIL. El GET responde 404 o 405. El DELETE actual no devuelve `cantidad_eliminada` o no filtra por `fecha_inicio`.

- [ ] **Step 3: Write minimal implementation**

Reemplazar `eliminar_turno_grupal` y agregar la ruta de conteo justo encima:

```python
def _fila_para_baja(cursor, turno_grupal_id):
    cursor.execute(
        """
        SELECT
            tg.id,
            tg.grupo_id,
            tg.paciente_id,
            tg.fecha_inicio,
            gp.es_rehabilitacion,
            gp.nombre AS grupo_nombre,
            TRIM(CONCAT(COALESCE(p.apellido, ''), ' ', COALESCE(p.nombre, ''))) AS paciente_nombre
        FROM turnos_grupales tg
        JOIN grupos_profesionales gp ON gp.id = tg.grupo_id
        JOIN pacientes p ON p.id = tg.paciente_id
        WHERE tg.id = %s
        """,
        (turno_grupal_id,),
    )
    return cursor.fetchone()


@bp_turnos.route("/api/turnos/grupales/<int:turno_grupal_id>/baja", methods=["GET"])
@login_required
@requiere_rol(*ROLES_TURNOS_GRUPALES)
def previsualizar_baja_turno_grupal(turno_grupal_id):
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        fila = _fila_para_baja(cursor, turno_grupal_id)
        if not fila:
            return jsonify({"error": "Turno grupal no encontrado"}), 404
        if fila["es_rehabilitacion"]:
            cursor.execute(
                """
                SELECT COUNT(*) AS cantidad
                FROM turnos_grupales
                WHERE paciente_id = %s AND grupo_id = %s AND fecha_inicio >= %s
                """,
                (fila["paciente_id"], fila["grupo_id"], _to_db_iso(fila["fecha_inicio"])),
            )
            cantidad = int(cursor.fetchone()["cantidad"])
            alcance = "posteriores_del_grupo"
        else:
            cantidad = 1
            alcance = "este_turno"
        return jsonify({
            "cantidad": cantidad,
            "alcance": alcance,
            "grupo_id": fila["grupo_id"],
            "grupo_nombre": fila["grupo_nombre"],
            "paciente_id": fila["paciente_id"],
            "paciente_nombre": fila["paciente_nombre"],
        })
    finally:
        cursor.close()
        conn.close()


@bp_turnos.route("/api/turnos/grupales/<int:turno_grupal_id>", methods=["DELETE"])
@login_required
@requiere_rol(*ROLES_TURNOS_GRUPALES)
def eliminar_turno_grupal(turno_grupal_id):
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        fila = _fila_para_baja(cursor, turno_grupal_id)
        if not fila:
            return jsonify({"error": "Turno grupal no encontrado"}), 404
        if fila["es_rehabilitacion"]:
            cursor.execute(
                """
                DELETE FROM turnos_grupales
                WHERE paciente_id = %s AND grupo_id = %s AND fecha_inicio >= %s
                """,
                (fila["paciente_id"], fila["grupo_id"], _to_db_iso(fila["fecha_inicio"])),
            )
            cantidad = cursor.rowcount
        else:
            cursor.execute("DELETE FROM turnos_grupales WHERE id=%s", (turno_grupal_id,))
            cantidad = 1
        conn.commit()
        return jsonify({"message": "Turno grupal eliminado", "cantidad_eliminada": cantidad})
    except Exception as e:
        conn.rollback()
        return jsonify({"error": str(e)}), 500
    finally:
        cursor.close()
        conn.close()
```

El `DELETE` de un grupo común no filtra por `fecha_inicio`. El de rehabilitación sí, con `>=`, así que un turno más temprano del mismo día no entra.

- [ ] **Step 4: Run test to verify it passes**

Run the pytest command from Step 2.

Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add backend_flask/app/routes/turnos_routes.py backend_flask/tests/test_turnos_routes.py
git commit -m "feat: borrar los turnos posteriores del paciente en el grupo de rehabilitación"
```

---

### Task 5: Regla de fechas en el navegador

**Files:**
- Create: `frontend/src/utils/tandaAnual.js`
- Create: `frontend/src/utils/tandaAnual.test.js`
- Modify: `frontend/src/service/turnosService.js`

**Interfaces:**
- Consumes: nada del backend en el navegador
- Produces:
  - `generarFechasTandaAnual({ fechaInicio, dias, hora, frecuencia })` → `Date[]`
  - `previewTandaAnual({ fechaInicio, lineas })` → `{ total, porLinea: number[], error: null | { linea, horario } }`
  - `turnosService.consultarBajaGrupal(id)` → `GET /turnos/grupales/${id}/baja`

- [ ] **Step 1: Write the failing test**

Crear `frontend/src/utils/tandaAnual.test.js`:

```javascript
import { describe, expect, it } from 'vitest';
import { generarFechasTandaAnual, previewTandaAnual } from './tandaAnual';

function iso(fecha) {
    const mes = String(fecha.getMonth() + 1).padStart(2, '0');
    const dia = String(fecha.getDate()).padStart(2, '0');
    return `${fecha.getFullYear()}-${mes}-${dia}`;
}

describe('generarFechasTandaAnual', () => {
    it('empieza el 25/11/2026 y termina el 22/11/2027', () => {
        const fechas = generarFechasTandaAnual({
            fechaInicio: '2026-11-24',
            dias: [0, 2],
            hora: '09:00',
            frecuencia: 1
        });

        expect(iso(fechas[0])).toBe('2026-11-25');
        expect(iso(fechas[fechas.length - 1])).toBe('2027-11-22');
        expect(fechas).toHaveLength(104);
        expect(fechas.some((fecha) => iso(fecha) === '2027-11-24')).toBe(false);
    });
});

describe('previewTandaAnual', () => {
    it('suma las líneas y frena si el mismo grupo se superpone', () => {
        const ok = previewTandaAnual({
            fechaInicio: '2026-11-24',
            lineas: [
                { grupo_id: 3, dias: [2], hora: '09:00', frecuencia: 1, duracion_minutos: 45 },
                { grupo_id: 5, dias: [0], hora: '11:00', frecuencia: 2, duracion_minutos: 30 }
            ]
        });
        expect(ok.error).toBeNull();
        expect(ok.porLinea).toHaveLength(2);
        expect(ok.total).toBe(ok.porLinea[0] + ok.porLinea[1]);

        const choque = previewTandaAnual({
            fechaInicio: '2026-11-24',
            lineas: [
                { grupo_id: 3, dias: [2], hora: '09:00', frecuencia: 1, duracion_minutos: 45 },
                { grupo_id: 3, dias: [2], hora: '09:30', frecuencia: 1, duracion_minutos: 30 }
            ]
        });
        expect(choque.error.linea).toBe(2);
        expect(choque.error.horario.startsWith('2026-11-25T09:30')).toBe(true);
    });
});
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd frontend && npx vitest run src/utils/tandaAnual.test.js`

Expected: FAIL porque el módulo no existe

- [ ] **Step 3: Write minimal implementation**

Crear `frontend/src/utils/tandaAnual.js`:

```javascript
function parseFecha(isoDate) {
    const [anio, mes, dia] = isoDate.split('-').map(Number);
    return new Date(anio, mes - 1, dia);
}

function limiteAnual(fecha) {
    const limite = new Date(fecha.getFullYear() + 1, fecha.getMonth(), fecha.getDate());
    if (limite.getMonth() !== fecha.getMonth()) {
        return new Date(fecha.getFullYear() + 1, 1, 28);
    }
    return limite;
}

function mondayIndex(fecha) {
    return (fecha.getDay() + 6) % 7;
}

function alinearInicio(fecha, slotMinutes = 30) {
    const medianoche = new Date(fecha.getFullYear(), fecha.getMonth(), fecha.getDate());
    const elapsed = fecha.getTime() - medianoche.getTime();
    const slotMs = slotMinutes * 60 * 1000;
    if (elapsed % slotMs === 0) return new Date(fecha.getTime());
    const next = Math.floor(elapsed / slotMs) + 1;
    return new Date(medianoche.getTime() + next * slotMs);
}

function isoLocal(fecha) {
    const pad = (n) => String(n).padStart(2, '0');
    return `${fecha.getFullYear()}-${pad(fecha.getMonth() + 1)}-${pad(fecha.getDate())}T${pad(fecha.getHours())}:${pad(fecha.getMinutes())}:00`;
}

export function generarFechasTandaAnual({ fechaInicio, dias, hora, frecuencia }) {
    const base = parseFecha(fechaInicio);
    const [hh, mm] = hora.split(':').map(Number);
    const limite = limiteAnual(base);
    const baseMonday = new Date(base.getFullYear(), base.getMonth(), base.getDate() - mondayIndex(base));
    const fechas = [];
    for (let cursor = new Date(base); cursor < limite; cursor.setDate(cursor.getDate() + 1)) {
        const dia = new Date(cursor.getFullYear(), cursor.getMonth(), cursor.getDate(), hh, mm, 0, 0);
        if (!dias.includes(mondayIndex(dia))) continue;
        const monday = new Date(dia.getFullYear(), dia.getMonth(), dia.getDate() - mondayIndex(dia));
        const weeks = Math.round((monday - baseMonday) / (7 * 24 * 60 * 60 * 1000));
        if (weeks % frecuencia === 0) fechas.push(dia);
    }
    return fechas;
}

function seSuperponen(inicioA, finA, inicioB, finB) {
    return inicioA < finB && inicioB < finA;
}

export function previewTandaAnual({ fechaInicio, lineas }) {
    const citas = [];
    const porLinea = lineas.map((linea, indice) => {
        const fechas = generarFechasTandaAnual({
            fechaInicio,
            dias: linea.dias,
            hora: linea.hora,
            frecuencia: Number(linea.frecuencia)
        });
        fechas.forEach((fecha) => {
            const inicio = alinearInicio(fecha);
            const fin = new Date(inicio.getTime() + Number(linea.duracion_minutos) * 60 * 1000);
            citas.push({ linea: indice + 1, grupo_id: Number(linea.grupo_id), inicio, fin });
        });
        return fechas.length;
    });

    const porGrupo = new Map();
    citas.forEach((cita) => {
        const lista = porGrupo.get(cita.grupo_id) || [];
        lista.push(cita);
        porGrupo.set(cita.grupo_id, lista);
    });
    for (const grupo of porGrupo.values()) {
        grupo.sort((a, b) => a.inicio - b.inicio || a.linea - b.linea);
        for (let i = 1; i < grupo.length; i += 1) {
            if (seSuperponen(grupo[i - 1].inicio, grupo[i - 1].fin, grupo[i].inicio, grupo[i].fin)) {
                return { total: 0, porLinea, error: { linea: grupo[i].linea, horario: isoLocal(grupo[i].inicio) } };
            }
        }
    }
    return { total: porLinea.reduce((suma, n) => suma + n, 0), porLinea, error: null };
}
```

En `frontend/src/service/turnosService.js`, junto a `eliminarGrupal`:

```javascript
    consultarBajaGrupal(id) {
        return api.get(`/turnos/grupales/${id}/baja`, { withCredentials: true });
    },
```

- [ ] **Step 4: Run test to verify it passes**

Run: `cd frontend && npx vitest run src/utils/tandaAnual.test.js`

Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add frontend/src/utils/tandaAnual.js frontend/src/utils/tandaAnual.test.js frontend/src/service/turnosService.js
git commit -m "feat: calcular en el navegador el año de la tanda de rehabilitación"
```

---

### Task 6: Formulario de líneas en Rehabilitación

**Files:**
- Modify: `frontend/src/components/turnos/AgendaBloquesGrupales.vue`
- Test: `frontend/src/components/turnos/AgendaBloquesGrupales.test.js`

**Interfaces:**
- Consumes: `previewTandaAnual` de `frontend/src/utils/tandaAnual.js` y `turnosService.crearGrupal`
- Produces: en modo Rehabilitación + Tanda, el diálogo muestra líneas, el resumen `data-testid="resumen-tanda-anual"` y envía `modo: "tanda_anual"`. FKT sigue enviando `modo: "tanda"` con `cantidad`.

- [ ] **Step 1: Write the failing test**

En el mock de `turnosService` dentro de `AgendaBloquesGrupales.test.js`, agregar `consultarBajaGrupal: vi.fn()`.

Agregar este test dentro del `describe`:

```javascript
    it('en rehabilitación la tanda arma varias líneas y envía tanda_anual', async () => {
        vi.mocked(turnosService.buscarPacientes).mockResolvedValue({
            data: { pacientes: [{ id: 500, nombre: 'Laura', apellido: 'Gómez', dni: '34912110' }] }
        });
        vi.mocked(turnosService.crearGrupal).mockResolvedValue({
            data: { message: 'ok', modo: 'tanda_anual', cantidad_creada: 104, lineas: [{ grupo_id: 1, cantidad_creada: 104 }] }
        });
        const wrapper = await mountComponent({ modo: 'rehab' });

        await wrapper.find('[data-testid="btn-nuevo-turno"]').trigger('click');
        await wrapper.find('[data-testid="btn-carga-tanda"]').trigger('click');
        await wrapper.find('[data-testid="input-tanda-fecha-base"]').setValue('2026-11-24');
        await wrapper.find('[data-testid="select-linea-grupo-0"]').setValue('1');
        await wrapper.find('[data-testid="dia-linea-0-0"]').trigger('click');
        await wrapper.find('[data-testid="dia-linea-0-2"]').trigger('click');
        await wrapper.find('[data-testid="input-linea-hora-0"]').setValue('09:00');
        await wrapper.find('[data-testid="input-linea-motivo-0"]').setValue('Kinesiología');

        expect(wrapper.find('[data-testid="btn-quitar-linea-0"]').exists()).toBe(false);
        expect(wrapper.find('[data-testid="resumen-tanda-anual"]').text()).toContain('104');

        await wrapper.find('[data-testid="btn-sumar-linea"]').trigger('click');
        expect(wrapper.find('[data-testid="linea-tanda-1"]').exists()).toBe(true);
        await wrapper.find('[data-testid="btn-quitar-linea-1"]').trigger('click');
        expect(wrapper.find('[data-testid="linea-tanda-1"]').exists()).toBe(false);

        await wrapper.find('[data-testid="input-buscar-paciente"]').setValue('Gómez');
        await wrapper.find('[data-testid="input-buscar-paciente"]').trigger('input');
        await flushPromises();
        await wrapper.find('ul li').trigger('click');

        const saveBtn = wrapper.findAll('[data-testid="modal-dialog"] button').find((b) => b.text().includes('Guardar'));
        await saveBtn.trigger('click');
        await flushPromises();

        expect(turnosService.crearGrupal).toHaveBeenCalledWith(
            expect.objectContaining({
                modo: 'tanda_anual',
                paciente_id: 500,
                fecha_inicio: '2026-11-24',
                lineas: [
                    expect.objectContaining({
                        grupo_id: 1,
                        dias_semana: [0, 2],
                        hora: '09:00',
                        frecuencia_semanas: 1,
                        motivo: 'Kinesiología'
                    })
                ]
            })
        );
    });
```

Agregar otro test:

```javascript
    it('no envía la tanda anual si dos líneas del mismo grupo se superponen', async () => {
        vi.mocked(turnosService.buscarPacientes).mockResolvedValue({
            data: { pacientes: [{ id: 500, nombre: 'Laura', apellido: 'Gómez', dni: '34912110' }] }
        });
        const wrapper = await mountComponent({ modo: 'rehab' });
        await wrapper.find('[data-testid="btn-nuevo-turno"]').trigger('click');
        await wrapper.find('[data-testid="btn-carga-tanda"]').trigger('click');
        await wrapper.find('[data-testid="input-tanda-fecha-base"]').setValue('2026-11-24');
        await wrapper.find('[data-testid="input-buscar-paciente"]').setValue('Gómez');
        await wrapper.find('[data-testid="input-buscar-paciente"]').trigger('input');
        await flushPromises();
        await wrapper.find('ul li').trigger('click');

        await wrapper.find('[data-testid="select-linea-grupo-0"]').setValue('1');
        await wrapper.find('[data-testid="dia-linea-0-2"]').trigger('click');
        await wrapper.find('[data-testid="input-linea-hora-0"]').setValue('09:00');
        await wrapper.find('[data-testid="btn-sumar-linea"]').trigger('click');
        await wrapper.find('[data-testid="select-linea-grupo-1"]').setValue('1');
        await wrapper.find('[data-testid="dia-linea-1-2"]').trigger('click');
        await wrapper.find('[data-testid="input-linea-hora-1"]').setValue('09:30');

        const saveBtn = wrapper.findAll('[data-testid="modal-dialog"] button').find((b) => b.text().includes('Guardar'));
        await saveBtn.trigger('click');
        await flushPromises();

        expect(turnosService.crearGrupal).not.toHaveBeenCalled();
        expect(wrapper.find('[data-testid="error-tanda-anual"]').text()).toContain('2');
        expect(wrapper.find('[data-testid="modal-dialog"]').exists()).toBe(true);
    });
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd frontend && npx vitest run src/components/turnos/AgendaBloquesGrupales.test.js`

Expected: FAIL porque `select-linea-grupo-0` no existe. El test de FKT que ya está en el archivo sigue pasando.

- [ ] **Step 3: Write minimal implementation**

Importar `previewTandaAnual` desde `@/utils/tandaAnual`.

Agregar estado:

```javascript
function lineaTandaVacia(hora = '') {
    return {
        grupo_id: '',
        dias: [],
        hora,
        frecuencia_semanas: 1,
        duracion_minutos: DURACION_GRUPAL_DEFAULT,
        motivo: '',
        observaciones: ''
    };
}
const lineasTanda = ref([lineaTandaVacia()]);
const errorTandaAnual = ref('');
```

En `abrirModalNuevo`, después de asignar `nuevo.hora_tanda`, agregar `lineasTanda.value = [lineaTandaVacia(hora)]; errorTandaAnual.value = '';`.

Ocultar el selector de grupo compartido cuando la tanda es de rehabilitación. El `v-if="!esModoFkt"` de ese bloque pasa a `v-if="!esModoFkt && nuevo.modo_creacion === 'simple'"`.

El bloque actual `<!-- Tanda mode -->` queda envuelto en `v-if="nuevo.modo_creacion === 'tanda' && esModoFkt"`. Inmediatamente después, para rehabilitación:

```html
<div v-else-if="nuevo.modo_creacion === 'tanda'" class="space-y-3">
    <div>
        <label class="font-heading font-semibold text-sm block mb-1.5 text-color">Fecha de inicio</label>
        <InputText data-testid="input-tanda-fecha-base" type="date" v-model="nuevo.fecha_base" class="w-full" />
    </div>
    <div
        v-for="(linea, indice) in lineasTanda"
        :key="indice"
        class="space-y-3 p-3 rounded-xl bg-subtle border border-surface"
        :data-testid="`linea-tanda-${indice}`"
    >
        <div class="flex items-center justify-between">
            <span class="font-heading font-semibold text-sm text-color">Línea {{ indice + 1 }}</span>
            <button
                v-if="lineasTanda.length > 1"
                type="button"
                class="text-sm text-muted-color cursor-pointer border-0 bg-transparent"
                :data-testid="`btn-quitar-linea-${indice}`"
                @click="lineasTanda.splice(indice, 1)"
            >
                Quitar
            </button>
        </div>
        <select v-model="linea.grupo_id" :data-testid="`select-linea-grupo-${indice}`" class="w-full px-3 py-2 rounded-lg border border-surface bg-surface-0 text-sm text-color">
            <option value="" disabled>Seleccionar grupo</option>
            <option v-for="g in gruposRehab" :key="g.id" :value="g.id">{{ g.nombre }}</option>
        </select>
        <div class="flex flex-wrap gap-1.5">
            <button
                v-for="d in DIAS_TANDA"
                :key="d.value"
                type="button"
                class="w-10 h-10 rounded-lg text-sm font-semibold cursor-pointer border"
                :class="linea.dias.includes(d.value) ? 'bg-primary text-primary-contrast border-primary' : 'bg-card text-muted-color border-surface'"
                :data-testid="`dia-linea-${indice}-${d.value}`"
                @click="toggleDiaLinea(indice, d.value)"
            >
                {{ d.label }}
            </button>
        </div>
        <InputText type="time" v-model="linea.hora" :data-testid="`input-linea-hora-${indice}`" class="w-full" />
        <select v-model.number="linea.frecuencia_semanas" :data-testid="`select-linea-frecuencia-${indice}`" class="w-full px-3 py-2 rounded-lg border border-surface bg-surface-0 text-sm text-color">
            <option v-for="op in opcionesFrecuencia" :key="op.value" :value="op.value">{{ op.label }}</option>
        </select>
        <InputText type="number" min="5" step="5" v-model.number="linea.duracion_minutos" class="w-full" />
        <InputText v-model="linea.motivo" :data-testid="`input-linea-motivo-${indice}`" class="w-full" placeholder="Motivo" />
        <Textarea v-model="linea.observaciones" rows="2" autoResize class="w-full" placeholder="Observaciones" />
    </div>
    <button type="button" data-testid="btn-sumar-linea" class="text-sm font-semibold text-primary cursor-pointer border-0 bg-transparent" @click="lineasTanda.push(lineaTandaVacia())">
        Sumar grupo
    </button>
    <p data-testid="resumen-tanda-anual" class="text-sm text-color">{{ textoResumenTandaAnual }}</p>
    <p v-if="errorTandaAnual" data-testid="error-tanda-anual" class="text-sm text-color">{{ errorTandaAnual }}</p>
</div>
```

Funciones:

```javascript
function toggleDiaLinea(indice, day) {
    const dias = lineasTanda.value[indice].dias;
    const pos = dias.indexOf(day);
    if (pos >= 0) dias.splice(pos, 1);
    else dias.push(day);
    dias.sort((a, b) => a - b);
}

const previewAnual = computed(() => {
    if (esModoFkt.value || nuevo.modo_creacion !== 'tanda' || !nuevo.fecha_base) {
        return { total: 0, porLinea: [], error: null };
    }
    const completas = lineasTanda.value.filter((linea) => linea.grupo_id && linea.dias.length && linea.hora && Number(linea.duracion_minutos) >= 5);
    if (!completas.length) return { total: 0, porLinea: [], error: null };
    return previewTandaAnual({
        fechaInicio: nuevo.fecha_base,
        lineas: completas.map((linea) => ({
            grupo_id: linea.grupo_id,
            dias: linea.dias,
            hora: linea.hora,
            frecuencia: linea.frecuencia_semanas,
            duracion_minutos: linea.duracion_minutos
        }))
    });
});

const textoResumenTandaAnual = computed(() => {
    if (!previewAnual.value.porLinea.length) return 'Completá cada línea para ver cuántos turnos se van a crear.';
    const detalle = previewAnual.value.porLinea.map((n, i) => `Línea ${i + 1}: ${n}`).join(' · ');
    return `${previewAnual.value.total} turnos en total. ${detalle}`;
});
```

En `crearTurno`, antes de la rama actual, si `nuevo.modo_creacion === 'tanda' && !esModoFkt.value`, ejecutar esta rama y salir:

```javascript
if (!nuevo.fecha_base || !nuevo.paciente) return;
if (lineasTanda.value.some((linea) => !linea.grupo_id || !linea.dias.length || !linea.hora || Number(linea.duracion_minutos) < 5)) {
    errorTandaAnual.value = 'Cada línea necesita grupo, día, hora y duración de 5 minutos o más.';
    return;
}
const preview = previewTandaAnual({
    fechaInicio: nuevo.fecha_base,
    lineas: lineasTanda.value.map((linea) => ({
        grupo_id: linea.grupo_id,
        dias: linea.dias,
        hora: linea.hora,
        frecuencia: linea.frecuencia_semanas,
        duracion_minutos: linea.duracion_minutos
    }))
});
if (preview.error) {
    errorTandaAnual.value = `La línea ${preview.error.linea} se superpone a las ${preview.error.horario.slice(11, 16)}.`;
    return;
}
errorTandaAnual.value = '';
guardandoNuevo.value = true;
try {
    const resp = await turnosService.crearGrupal({
        modo: 'tanda_anual',
        paciente_id: nuevo.paciente.id,
        fecha_inicio: nuevo.fecha_base,
        lineas: lineasTanda.value.map((linea) => ({
            grupo_id: Number(linea.grupo_id),
            dias_semana: [...linea.dias],
            hora: linea.hora,
            frecuencia_semanas: Number(linea.frecuencia_semanas),
            duracion_minutos: Number(linea.duracion_minutos),
            motivo: linea.motivo,
            observaciones: linea.observaciones
        }))
    });
    toast.add({ severity: 'success', summary: 'Tanda creada', detail: `Se crearon ${resp.data.cantidad_creada} turnos grupales.`, life: 4200 });
    modalNuevoVisible.value = false;
    await cargarTurnos();
} catch (e) {
    errorTandaAnual.value = e?.response?.data?.error || 'No se pudo crear la tanda.';
} finally {
    guardandoNuevo.value = false;
}
return;
```

El aviso de 3 o más ausencias sin aviso queda donde está, arriba de las líneas, y no bloquea el guardado.

- [ ] **Step 4: Run test to verify it passes**

Run: `cd frontend && npx vitest run src/components/turnos/AgendaBloquesGrupales.test.js src/utils/tandaAnual.test.js`

Expected: PASS, incluido el test existente de tanda FKT con `cantidad: 4`

- [ ] **Step 5: Commit**

```bash
git add frontend/src/components/turnos/AgendaBloquesGrupales.vue frontend/src/components/turnos/AgendaBloquesGrupales.test.js
git commit -m "feat: cargar varias líneas en la tanda de rehabilitación"
```

---

### Task 7: Confirmación de la baja

**Files:**
- Modify: `frontend/src/components/turnos/AgendaBloquesGrupales.vue`
- Test: `frontend/src/components/turnos/AgendaBloquesGrupales.test.js`

**Interfaces:**
- Consumes: `turnosService.consultarBajaGrupal` y `turnosService.eliminarGrupal`. El turno de la agenda ya trae `es_rehabilitacion`.
- Produces: en rehabilitación, Eliminar abre `data-testid="confirmacion-baja"` y solo entonces llama a `DELETE`. En FKT, Eliminar llama a `DELETE` en el acto.

- [ ] **Step 1: Write the failing test**

Reemplazar el tramo de borrado del test `permite editar y eliminar un turno desde el modal de detalle`. Ese test hoy hace click en Eliminar del turno 11 y espera `eliminarGrupal(11)` inmediato. Dejar la parte de editar igual. La parte de borrar queda así:

```javascript
        vi.mocked(turnosService.consultarBajaGrupal).mockResolvedValue({
            data: {
                cantidad: 10,
                alcance: 'posteriores_del_grupo',
                grupo_nombre: 'Módulo 3 · Comunicación (CAA)',
                paciente_nombre: 'Ríos Benjamín'
            }
        });
        vi.mocked(turnosService.eliminarGrupal).mockResolvedValue({
            data: { message: 'Turno grupal eliminado', cantidad_eliminada: 8 }
        });

        await wrapper.find('[data-testid="paciente-row-11"]').trigger('click');
        await flushPromises();
        const deleteBtn = wrapper.findAll('[data-testid="modal-dialog"] button').find((b) => b.text().includes('Eliminar'));
        await deleteBtn.trigger('click');
        await flushPromises();

        expect(turnosService.eliminarGrupal).not.toHaveBeenCalled();
        const confirmacion = wrapper.find('[data-testid="confirmacion-baja"]');
        expect(confirmacion.text()).toContain('10');
        expect(confirmacion.text()).toContain('Ríos Benjamín');
        expect(confirmacion.text()).toContain('Módulo 3 · Comunicación (CAA)');

        await wrapper.find('[data-testid="btn-cancelar-baja"]').trigger('click');
        expect(turnosService.eliminarGrupal).not.toHaveBeenCalled();

        const deleteOtraVez = wrapper.findAll('[data-testid="modal-dialog"] button').find((b) => b.text().includes('Eliminar'));
        await deleteOtraVez.trigger('click');
        await flushPromises();
        await wrapper.find('[data-testid="btn-confirmar-baja"]').trigger('click');
        await flushPromises();
        expect(turnosService.eliminarGrupal).toHaveBeenCalledWith(11);
```

Agregar:

```javascript
    it('en FKT eliminar saca solo el turno abierto', async () => {
        vi.mocked(turnosService.eliminarGrupal).mockResolvedValue({ data: { message: 'ok', cantidad_eliminada: 1 } });
        const wrapper = await mountComponent({ modo: 'fkt' });

        await wrapper.find('[data-testid="paciente-row-201"]').trigger('click');
        await flushPromises();
        const deleteBtn = wrapper.findAll('[data-testid="modal-dialog"] button').find((b) => b.text().includes('Eliminar'));
        await deleteBtn.trigger('click');
        await flushPromises();

        expect(turnosService.consultarBajaGrupal).not.toHaveBeenCalled();
        expect(turnosService.eliminarGrupal).toHaveBeenCalledWith(201);
    });
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd frontend && npx vitest run src/components/turnos/AgendaBloquesGrupales.test.js`

Expected: FAIL. El test de rehabilitación ve `eliminarGrupal` llamado antes de confirmar. El de FKT puede pasar si el click sigue borrando directo; si el turno 201 no es editable para el rol del mock, FAIL por el botón ausente. El mock de FKT ya trae `editable: true` en el turno 201. Si no estuviera, agregarlo en `TURNOS_FKT_MOCK`.

- [ ] **Step 3: Write minimal implementation**

Estado: `const confirmacionBaja = ref(null);`

Reemplazar el click de Eliminar del detalle para que llame a `pedirBaja` en lugar de `eliminarTurno`.

```javascript
async function pedirBaja() {
    if (!seleccionado.value) return;
    if (!seleccionado.value.es_rehabilitacion) {
        await eliminarTurno();
        return;
    }
    try {
        const res = await turnosService.consultarBajaGrupal(seleccionado.value.id);
        confirmacionBaja.value = {
            cantidad: res.data.cantidad,
            paciente: res.data.paciente_nombre,
            grupo: res.data.grupo_nombre
        };
    } catch (e) {
        toast.add({ severity: 'error', summary: 'Error', detail: e?.response?.data?.error || 'No se pudo preparar la baja.', life: 4000 });
    }
}

async function confirmarBaja() {
    if (!seleccionado.value) return;
    eliminando.value = true;
    try {
        const resp = await turnosService.eliminarGrupal(seleccionado.value.id);
        const cantidad = resp.data?.cantidad_eliminada;
        detalleVisible.value = false;
        confirmacionBaja.value = null;
        await cargarTurnos();
        toast.add({
            severity: 'success',
            summary: 'Turnos eliminados',
            detail: `Se eliminaron ${cantidad} turnos.`,
            life: 3000
        });
    } catch (e) {
        toast.add({ severity: 'error', summary: 'Error', detail: e?.response?.data?.error || 'No se pudo eliminar el turno.', life: 4000 });
    } finally {
        eliminando.value = false;
    }
}
```

`eliminarTurno` queda para FKT y conserva su toast de un solo turno.

Diálogo, junto al de detalle:

```html
<Dialog v-model:visible="confirmacionBajaVisible" modal header="Eliminar turnos del grupo" :style="{ width: '420px' }">
    <p data-testid="confirmacion-baja" class="text-sm text-color">
        Se eliminan {{ confirmacionBaja?.cantidad }} turnos de {{ confirmacionBaja?.paciente }} en {{ confirmacionBaja?.grupo }}.
        Entran este turno y los que empiezan a esa hora o después.
    </p>
    <template #footer>
        <Button data-testid="btn-cancelar-baja" label="Cancelar" text severity="secondary" @click="confirmacionBaja = null" />
        <Button data-testid="btn-confirmar-baja" label="Eliminar" icon="pi pi-trash" severity="danger" :loading="eliminando" @click="confirmarBaja" />
    </template>
</Dialog>
```

`confirmacionBajaVisible` es un computed con get `return confirmacionBaja.value !== null` y set que, si recibe `false`, pone `confirmacionBaja.value = null`. El `Dialog` stub del test solo renderiza el slot cuando `visible` es verdadero, así que la confirmación aparece como otro `[data-testid="modal-dialog"]`. El `data-testid="confirmacion-baja"` está en el párrafo.

- [ ] **Step 4: Run test to verify it passes**

Run: `cd frontend && npx vitest run src/components/turnos/AgendaBloquesGrupales.test.js`

Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add frontend/src/components/turnos/AgendaBloquesGrupales.vue frontend/src/components/turnos/AgendaBloquesGrupales.test.js
git commit -m "feat: confirmar cuántos turnos de rehabilitación se van a borrar"
```

---

### Task 8: Verificación de la porción tocada

**Files:**
- Modify: ninguno, salvo que un comando de esta tarea falle por algo introducido en las tareas anteriores

**Interfaces:**
- Consumes: el código de las tareas 1 a 7
- Produces: la suite de turnos grupales y la de la agenda en verde

- [ ] **Step 1: Run the focused suites**

Run:

```bash
cd backend_flask && python -m pytest tests/test_turnos_routes.py -q
cd frontend && npx vitest run src/components/turnos/AgendaBloquesGrupales.test.js src/utils/tandaAnual.test.js
cd frontend && npm run check:tokens
```

Expected: las tres terminan sin errores. `check:tokens` no reporta `bg-white`, `gray-*`, `dark:*` ni hex en los archivos tocados.

- [ ] **Step 2: Commit only if a fix was required**

Si el Step 1 obligó a tocar código, commitear ese ajuste con un mensaje que diga qué suite fallaba. Si no hubo cambios, no crear un commit vacío.
