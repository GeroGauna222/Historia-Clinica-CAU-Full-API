from datetime import datetime, timedelta

import pytest

from conftest import FakeConnection, FakeCursor, MockUser, login_as

from app.routes import ausencias_routes, turnos_routes


def test_editar_turno_allows_overlap_for_area_role(client, monkeypatch):
    login_as(client, MockUser(user_id=7, rol="area"))

    fake_cursor = FakeCursor(
        fetchone_results=[
            {"usuario_id": 7, "fecha_inicio": datetime(2026, 3, 20, 10, 0), "fecha_fin": datetime(2026, 3, 20, 10, 30)}
        ]
    )
    fake_connection = FakeConnection(fake_cursor)
    monkeypatch.setattr(turnos_routes, "get_connection", lambda: fake_connection)

    called = {}

    def fake_medico_disponible(usuario_id, fecha_inicio, fecha_fin, turno_excluir_id=None, permitir_solape=False):
        called["usuario_id"] = usuario_id
        called["turno_excluir_id"] = turno_excluir_id
        called["permitir_solape"] = permitir_solape
        return True

    monkeypatch.setattr(turnos_routes, "medico_disponible", fake_medico_disponible)

    response = client.put(
        "/api/turnos/15",
        json={
            "fecha_inicio": "2026-03-20T10:00:00",
            "fecha_fin": "2026-03-20T10:30:00",
            "motivo": "Control",
        },
    )

    assert response.status_code == 200
    assert called["usuario_id"] == 7
    assert called["turno_excluir_id"] == 15
    assert called["permitir_solape"] is True
    assert fake_connection.committed is True


def test_crear_turno_rechaza_si_medico_no_disponible(client, monkeypatch):
    login_as(client, MockUser(user_id=7, rol="profesional"))

    fake_cursor = FakeCursor()
    fake_connection = FakeConnection(fake_cursor)
    monkeypatch.setattr(turnos_routes, "get_connection", lambda: fake_connection)
    monkeypatch.setattr(turnos_routes, "medico_disponible", lambda *args, **kwargs: False)

    response = client.post(
        "/api/turnos",
        json={
            "paciente_id": 10,
            "usuario_id": 7,
            "fecha_inicio": "2026-03-20T10:00:00",
            "fecha_fin": "2026-03-20T10:30:00",
            "motivo": "Control",
        },
    )

    assert response.status_code == 400
    assert "no est" in response.get_json()["error"].lower()


def test_editar_turno_rechaza_si_medico_no_disponible(client, monkeypatch):
    login_as(client, MockUser(user_id=7, rol="profesional"))

    fake_cursor = FakeCursor(fetchone_results=[{"usuario_id": 7}])
    fake_connection = FakeConnection(fake_cursor)
    monkeypatch.setattr(turnos_routes, "get_connection", lambda: fake_connection)
    monkeypatch.setattr(turnos_routes, "medico_disponible", lambda *args, **kwargs: False)

    response = client.put(
        "/api/turnos/15",
        json={
            "fecha_inicio": "2026-03-20T10:00:00",
            "fecha_fin": "2026-03-20T10:30:00",
            "motivo": "Control",
        },
    )

    assert response.status_code == 400
    assert "no est" in response.get_json()["error"].lower()


def test_medico_disponible_considera_solape_general_con_ausencias(monkeypatch):
    fake_cursor = FakeCursor(
        fetchone_results=[
            {"rol": "profesional"},
            {"ok": 1},  # disponibilidad
            {"ok": 1},  # ausencia solapada
            None,  # ocupado
        ]
    )
    fake_connection = FakeConnection(fake_cursor)
    monkeypatch.setattr(turnos_routes, "get_connection", lambda: fake_connection)

    disponible = turnos_routes.medico_disponible(
        7,
        "2026-03-26T10:00:00",
        "2026-03-26T10:30:00",
    )

    assert disponible is False
    query_ausencias, params_ausencias = fake_cursor.executed[2]
    assert "fecha_inicio < %s" in query_ausencias
    assert "fecha_fin > %s" in query_ausencias
    assert params_ausencias == (7, "2026-03-26T10:30:00", "2026-03-26T10:00:00")


def test_alinear_turno_individual_no_corre_el_inicio(monkeypatch):
    monkeypatch.setattr(turnos_routes, "_obtener_duracion_turno", lambda usuario_id: 20)

    inicio, fin, ajuste, error = turnos_routes._alinear_turno_individual(7, "2026-03-20T08:30:00")

    assert error is None
    assert ajuste is None
    assert inicio == datetime(2026, 3, 20, 8, 30)
    assert fin == datetime(2026, 3, 20, 8, 50)


def test_alinear_turno_grupal_respeta_media_hora():
    inicio, fin, ajuste, error = turnos_routes._alinear_turno_grupal("2026-03-20T08:30:00")

    assert error is None
    assert ajuste is None
    assert inicio == datetime(2026, 3, 20, 8, 30)
    assert fin == datetime(2026, 3, 20, 9, 0)


def test_alinear_turno_grupal_redondea_a_la_siguiente_media_hora():
    inicio, fin, ajuste, error = turnos_routes._alinear_turno_grupal(
        "2026-03-20T08:40:00", "2026-03-20T09:10:00"
    )

    assert error is None
    assert inicio == datetime(2026, 3, 20, 9, 0)
    assert fin == datetime(2026, 3, 20, 9, 30)
    assert ajuste["aplicado"] is True


def test_crear_turno_grupal_tanda_crea_multiples_turnos(client, monkeypatch):
    login_as(client, MockUser(user_id=2, rol="administrativo"))

    class InsertAwareCursor(FakeCursor):
        def __init__(self, fetchone_results=None, fetchall_results=None):
            super().__init__(fetchone_results=fetchone_results, fetchall_results=fetchall_results, lastrowid=0)
            self._insert_counter = 0

        def execute(self, query, params=None):
            super().execute(query, params)
            if "INSERT INTO turnos_grupales" in query:
                self._insert_counter += 1
                self.lastrowid = self._insert_counter

    fake_cursor = InsertAwareCursor(
        fetchone_results=[
            {"id": 4},  # grupo existe
            {"id": 9},  # paciente existe
        ]
    )
    fake_connection = FakeConnection(fake_cursor)
    monkeypatch.setattr(turnos_routes, "get_connection", lambda: fake_connection)

    response = client.post(
        "/api/turnos/grupales",
        json={
            "modo": "tanda",
            "grupo_id": 4,
            "paciente_id": 9,
            "fecha_inicio": "2026-03-20T10:00:00",
            "fecha_fin": "2026-03-20T10:20:00",
            "hora": "10:00",
            "dias_semana": [0, 2, 4],
            "cantidad": 3,
            "motivo": "Rehab",
        },
    )

    assert response.status_code == 201
    payload = response.get_json()
    assert payload["modo"] == "tanda"
    assert payload["cantidad_creada"] == 3
    assert len(payload["ids"]) == 3
    assert fake_connection.committed is True

    insert_queries = [q for q, _ in fake_cursor.executed if "INSERT INTO turnos_grupales" in q]
    assert len(insert_queries) == 3


def test_crear_turno_grupal_tanda_rechaza_cantidad_invalida(client, monkeypatch):
    login_as(client, MockUser(user_id=2, rol="administrativo"))

    def _no_db():
        raise AssertionError("No deberia abrir conexion para validaciones de tanda invalidas")

    monkeypatch.setattr(turnos_routes, "get_connection", _no_db)

    response = client.post(
        "/api/turnos/grupales",
        json={
            "modo": "tanda",
            "grupo_id": 4,
            "paciente_id": 9,
            "fecha_inicio": "2026-03-20T10:00:00",
            "hora": "10:00",
            "dias_semana": [0, 2],
            "cantidad": 0,
            "motivo": "Rehab",
        },
    )

    assert response.status_code == 400
    assert "cantidad" in response.get_json()["error"].lower()


def test_listar_turnos_grupales_incluye_datos_de_cobertura(client, monkeypatch):
    login_as(client, MockUser(user_id=2, rol="administrativo"))

    fake_cursor = FakeCursor(fetchall_results=[[{
        "id": 12,
        "grupo_id": 4,
        "grupo_nombre": "Rehabilitación",
        "color": "#00936B",
        "es_rehabilitacion": 1,
        "paciente_id": 9,
        "paciente": "Ana Pérez",
        "dni": "12345678",
        "cobertura": "IOMA",
        "nro_certificado": "AF-9087",
        "fecha_inicio": datetime(2026, 9, 16, 10, 0),
        "fecha_fin": datetime(2026, 9, 16, 10, 30),
        "motivo": "Rehabilitación",
        "creado_por": 2,
        "observaciones": None,
        "ausencia": None,
        "estado_asistencia": "programado",
        "creado_por_nombre": "Administración",
        "creado_en": datetime(2026, 9, 15, 9, 0),
    }]])
    fake_connection = FakeConnection(fake_cursor)
    monkeypatch.setattr(turnos_routes, "get_connection", lambda: fake_connection)

    response = client.get("/api/turnos/grupales")

    assert response.status_code == 200
    turno = response.get_json()[0]
    assert turno["cobertura"] == "IOMA"
    assert turno["nro_certificado"] == "AF-9087"
    assert turno["nro_cobertura"] == "AF-9087"


def test_listar_turnos_grupales_incluye_estado_atencion(client, monkeypatch):
    login_as(client, MockUser(user_id=2, rol="administrativo"))

    fake_cursor = FakeCursor(fetchall_results=[[{
        "id": 12,
        "grupo_id": 4,
        "grupo_nombre": "Rehabilitación",
        "color": "#00936B",
        "es_rehabilitacion": 1,
        "paciente_id": 9,
        "paciente": "Ana Pérez",
        "dni": "12345678",
        "cobertura": "IOMA",
        "nro_certificado": "AF-9087",
        "fecha_inicio": datetime(2026, 11, 16, 10, 0),
        "fecha_fin": datetime(2026, 11, 16, 10, 30),
        "motivo": "Rehabilitación",
        "creado_por": 2,
        "observaciones": None,
        "ausencia": None,
        "estado_asistencia": "presente",
        "atencion_inicio": datetime(2026, 11, 16, 10, 5),
        "atencion_fin": None,
        "ahora_db": datetime(2026, 11, 16, 10, 10),
        "creado_por_nombre": "Administración",
        "creado_en": datetime(2026, 11, 15, 9, 0),
    }]])
    fake_connection = FakeConnection(fake_cursor)
    monkeypatch.setattr(turnos_routes, "get_connection", lambda: fake_connection)

    response = client.get("/api/turnos/grupales")

    assert response.status_code == 200
    turno = response.get_json()[0]
    assert turno["estado_atencion"] == "en_atencion"
    assert "ahora_db" not in turno
    assert "atencion_inicio" not in turno
    assert "atencion_fin" not in turno
    consulta = fake_cursor.executed[0][0]
    assert "tg.atencion_inicio" in consulta
    assert "tg.atencion_fin" in consulta
    assert "NOW() AS ahora_db" in consulta


def test_listar_turnos_grupales_estado_atencion_sin_clave_es_grupal(client, monkeypatch):
    login_as(client, MockUser(user_id=2, rol="administrativo"))
    ahora = datetime(2026, 11, 16, 10, 40)

    def fila(id_, inicio, fin, atencion_inicio):
        # sin clave "es_grupal": el estado no puede depender del SQL
        return {
            "id": id_, "grupo_id": 4, "grupo_nombre": "Rehab", "color": "#00936B", "es_rehabilitacion": 1,
            "paciente_id": id_, "paciente": "Ana Perez", "dni": "1", "cobertura": None, "nro_certificado": None,
            "fecha_inicio": inicio, "fecha_fin": fin, "motivo": "Rehab", "creado_por": 2, "observaciones": None,
            "ausencia": None, "estado_asistencia": "presente", "atencion_inicio": atencion_inicio,
            "atencion_fin": None, "ahora_db": ahora, "creado_por_nombre": "Admin",
            "creado_en": datetime(2026, 11, 15, 9, 0),
        }

    cursor = FakeCursor(fetchall_results=[[
        # termino a las 10:30, llamado 10:05, ya son las 10:40: se cerro solo
        fila(1, datetime(2026, 11, 16, 10, 0), datetime(2026, 11, 16, 10, 30), datetime(2026, 11, 16, 10, 5)),
        # llamado 10:35, sigue dentro de su ventana (cierra 11:05)
        fila(2, datetime(2026, 11, 16, 10, 30), datetime(2026, 11, 16, 11, 0), datetime(2026, 11, 16, 10, 35)),
        # presente sin llamar
        fila(3, datetime(2026, 11, 16, 11, 0), datetime(2026, 11, 16, 11, 30), None),
    ]])
    monkeypatch.setattr(turnos_routes, "get_connection", lambda: FakeConnection(cursor))

    response = client.get("/api/turnos/grupales")

    assert response.status_code == 200
    estados = {t["id"]: t["estado_atencion"] for t in response.get_json()}
    assert estados == {1: "atendido", 2: "en_atencion", 3: "esperando"}


def test_agenda_turnos_incluye_estado_atencion(client, monkeypatch):
    login_as(client, MockUser(user_id=2, rol="administrativo"))

    base = {
        "paciente_id": 1,
        "motivo": "Control",
        "observaciones": None,
        "ausencia": None,
        "es_sobreturno": 0,
        "paciente": "Ana Gomez",
        "dni": "1",
        "cobertura": None,
        "nro_certificado": None,
        "profesional": "Dr. Perez",
        "ahora_db": datetime(2026, 11, 16, 10, 5),
    }
    fake_cursor = FakeCursor(fetchall_results=[[
        {**base, "id": 1, "fecha_inicio": datetime(2026, 11, 16, 10, 0), "fecha_fin": datetime(2026, 11, 16, 10, 30),
         "estado_asistencia": "presente", "atencion_inicio": None, "atencion_fin": None},
        {**base, "id": 2, "fecha_inicio": datetime(2026, 11, 16, 10, 30), "fecha_fin": datetime(2026, 11, 16, 11, 0),
         "estado_asistencia": "presente", "atencion_inicio": datetime(2026, 11, 16, 10, 1), "atencion_fin": None},
        {**base, "id": 3, "fecha_inicio": datetime(2026, 11, 16, 11, 0), "fecha_fin": datetime(2026, 11, 16, 11, 30),
         "estado_asistencia": "programado", "atencion_inicio": None, "atencion_fin": None},
        {**base, "id": 4, "fecha_inicio": datetime(2026, 11, 16, 9, 0), "fecha_fin": datetime(2026, 11, 16, 9, 30),
         "estado_asistencia": "presente", "atencion_inicio": datetime(2026, 11, 16, 9, 2),
         "atencion_fin": datetime(2026, 11, 16, 9, 20)},
    ]])
    monkeypatch.setattr(turnos_routes, "get_connection", lambda: FakeConnection(fake_cursor))

    response = client.get("/api/turnos")

    assert response.status_code == 200
    eventos = response.get_json()
    assert {e["id"]: e["estado_atencion"] for e in eventos} == {1: "esperando", 2: "en_atencion", 3: None, 4: "atendido"}
    assert all("ahora_db" not in e for e in eventos)
    consulta = fake_cursor.executed[0][0]
    assert "t.atencion_inicio" in consulta and "t.atencion_fin" in consulta
    assert "NOW() AS ahora_db" in consulta


def test_agenda_turnos_profesional_incluye_columnas_de_atencion(client, monkeypatch):
    login_as(client, MockUser(user_id=7, rol="profesional"))
    fake_cursor = FakeCursor(fetchall_results=[[]])
    monkeypatch.setattr(turnos_routes, "get_connection", lambda: FakeConnection(fake_cursor))

    response = client.get("/api/turnos")

    assert response.status_code == 200
    consulta = fake_cursor.executed[0][0]
    assert "t.atencion_inicio" in consulta and "t.atencion_fin" in consulta
    assert "NOW() AS ahora_db" in consulta


def test_generar_fechas_tanda_quincenal():
    from app.routes.turnos_routes import _generar_fechas_tanda

    fecha_base, fechas, err = _generar_fechas_tanda(
        fecha_inicio_raw="2026-07-06T10:00:00",
        raw_weekdays=["Monday", "Wednesday"],
        cantidad_raw=4,
        raw_hora="10:00",
        frecuencia_semanas=2
    )

    assert err is None
    assert len(fechas) == 4
    assert fechas[0].strftime("%Y-%m-%d") == "2026-07-06"
    assert fechas[1].strftime("%Y-%m-%d") == "2026-07-08"
    assert fechas[2].strftime("%Y-%m-%d") == "2026-07-20"
    assert fechas[3].strftime("%Y-%m-%d") == "2026-07-22"


def test_generar_fechas_tanda_mensual():
    from app.routes.turnos_routes import _generar_fechas_tanda

    fecha_base, fechas, err = _generar_fechas_tanda(
        fecha_inicio_raw="2026-07-06T10:00:00",
        raw_weekdays=["Monday"],
        cantidad_raw=3,
        raw_hora="10:00",
        frecuencia_semanas=4
    )

    assert err is None
    assert len(fechas) == 3
    assert fechas[0].strftime("%Y-%m-%d") == "2026-07-06"
    assert fechas[1].strftime("%Y-%m-%d") == "2026-08-03"
    assert fechas[2].strftime("%Y-%m-%d") == "2026-08-31"


def test_crear_turnos_tanda_individual_endpoint_works(client, monkeypatch):
    login_as(client, MockUser(user_id=7, rol="profesional"))

    from app.routes import turnos_routes

    fake_cursor = FakeCursor(fetchone_results=[{"duracion_turno": 20}])
    fake_connection = FakeConnection(fake_cursor)
    monkeypatch.setattr(turnos_routes, "get_connection", lambda: fake_connection)
    monkeypatch.setattr(turnos_routes, "medico_disponible", lambda *args, **kwargs: True)

    response = client.post(
        "/api/turnos/tanda",
        json={
            "paciente_id": 10,
            "usuario_id": 7,
            "fecha": "2026-07-06T10:00:00",
            "cantidad": 2,
            "dias_semana": ["Lunes"],
            "frecuencia_semanas": 2,
            "motivo": "Consulta"
        }
    )

    assert response.status_code == 201
    payload = response.get_json()
    assert "crearon 2 turnos" in payload["message"].lower()
    assert fake_connection.committed is True


def test_crear_y_editar_turno_con_observaciones(client, monkeypatch):
    login_as(client, MockUser(user_id=7, rol="profesional"))

    from app.routes import turnos_routes

    # 1. Test POST /api/turnos
    # Para POST, fetchone se usa para buscar email de paciente y nombre de profesional.
    # Así que mockeamos esas consultas.
    fake_cursor_post = FakeCursor(
        fetchone_results=[
            {"email": "test@paciente.com", "nombre": "P", "apellido": "P"},  # Paciente
            {"nombre": "Doc"},  # Profesional
        ]
    )
    fake_conn_post = FakeConnection(fake_cursor_post)
    monkeypatch.setattr(turnos_routes, "get_connection", lambda: fake_conn_post)
    monkeypatch.setattr(turnos_routes, "medico_disponible", lambda *args, **kwargs: True)

    response = client.post(
        "/api/turnos",
        json={
            "paciente_id": 10,
            "usuario_id": 7,
            "fecha_inicio": "2026-07-06T10:00:00",
            "motivo": "Consulta",
            "observaciones": "Paciente necesita silla de ruedas"
        }
    )

    assert response.status_code == 201
    # Verificar que el execute insertó observaciones
    inserted_queries = [item for item in fake_cursor_post.executed if "INSERT INTO turnos" in item[0]]
    assert len(inserted_queries) == 1
    assert "observaciones" in inserted_queries[0][0]

    # 2. Test PUT /api/turnos/15
    # Para PUT, fetchone busca el turno inicial. Mockeamos eso.
    fake_cursor_put = FakeCursor(
        fetchone_results=[
            {"usuario_id": 7, "fecha_inicio": datetime(2026, 7, 6, 10, 0), "fecha_fin": datetime(2026, 7, 6, 10, 20), "motivo": "Consulta", "observaciones": ""}
        ]
    )
    fake_conn_put = FakeConnection(fake_cursor_put)
    monkeypatch.setattr(turnos_routes, "get_connection", lambda: fake_conn_put)

    response = client.put(
        "/api/turnos/15",
        json={
            "fecha_inicio": "2026-07-06T10:00:00",
            "motivo": "Consulta Modificada",
            "observaciones": "Observaciones modificadas"
        }
    )

    assert response.status_code == 200
    update_queries = [item for item in fake_cursor_put.executed if "UPDATE turnos" in item[0]]
    assert len(update_queries) == 1
    assert "observaciones" in update_queries[0][0]


def test_actualizar_ausencia_y_conteo_ausencias(client, monkeypatch):
    login_as(client, MockUser(user_id=7, rol="profesional"))

    from app.routes import turnos_routes

    # 1. Test PATCH /api/turnos/15/ausencia
    fake_cursor_patch = FakeCursor(
        fetchone_results=[{"usuario_id": 7}]
    )
    fake_conn_patch = FakeConnection(fake_cursor_patch)
    monkeypatch.setattr(turnos_routes, "get_connection", lambda: fake_conn_patch)

    response = client.patch(
        "/api/turnos/15/ausencia",
        json={"ausencia": "sin_aviso"}
    )
    assert response.status_code == 200
    update_queries = [item for item in fake_cursor_patch.executed if "UPDATE turnos SET ausencia" in item[0]]
    assert len(update_queries) == 1
    assert "ausencia" in update_queries[0][0]
    assert "estado_asistencia" in update_queries[0][0]
    assert update_queries[0][1] == ("sin_aviso", "sin_aviso", 15)

    # 2. Test PATCH /api/turnos/grupales/20/ausencia
    login_as(client, MockUser(user_id=7, rol="administrativo")) # Administrativo tiene rol para grupales
    fake_cursor_patch_grup = FakeCursor(
        fetchone_results=[{"id": 20}]
    )
    fake_conn_patch_grup = FakeConnection(fake_cursor_patch_grup)
    monkeypatch.setattr(turnos_routes, "get_connection", lambda: fake_conn_patch_grup)

    response = client.patch(
        "/api/turnos/grupales/20/ausencia",
        json={"ausencia": "con_aviso"}
    )
    assert response.status_code == 200
    update_queries_grup = [item for item in fake_cursor_patch_grup.executed if "UPDATE turnos_grupales SET ausencia" in item[0]]
    assert len(update_queries_grup) == 1
    assert "ausencia" in update_queries_grup[0][0]
    assert "estado_asistencia" in update_queries_grup[0][0]
    assert update_queries_grup[0][1] == ("con_aviso", "con_aviso", 20)

    # 3. Test GET /api/pacientes/10/ausencias
    fake_cursor_count = FakeCursor(
        fetchone_results=[{"id": 10}],
        fetchall_results=[
            [{"ausencia": "sin_aviso", "cant": 2}, {"ausencia": "con_aviso", "cant": 1}], # indiv
            [{"ausencia": "sin_aviso", "cant": 1}] # grup
        ]
    )
    fake_conn_count = FakeConnection(fake_cursor_count)
    monkeypatch.setattr(turnos_routes, "get_connection", lambda: fake_conn_count)

    response = client.get("/api/pacientes/10/ausencias")
    assert response.status_code == 200
    data = response.get_json()
    assert data["total"] == 4
    assert data["sin_aviso"] == 3
    assert data["con_aviso"] == 1


def test_actualizar_ausencia_turno_ajeno_devuelve_403(client, monkeypatch):
    login_as(client, MockUser(user_id=7, rol="profesional"))

    from app.routes import turnos_routes

    # El turno 15 pertenece al profesional 99, no al usuario logueado (7)
    fake_cursor = FakeCursor(fetchone_results=[{"usuario_id": 99}])
    fake_connection = FakeConnection(fake_cursor)
    monkeypatch.setattr(turnos_routes, "get_connection", lambda: fake_connection)

    response = client.patch(
        "/api/turnos/15/ausencia",
        json={"ausencia": "sin_aviso"}
    )

    assert response.status_code == 403
    update_queries = [item for item in fake_cursor.executed if "UPDATE turnos SET" in item[0]]
    assert len(update_queries) == 0


def test_actualizar_ausencia_turno_propio_devuelve_200(client, monkeypatch):
    login_as(client, MockUser(user_id=7, rol="profesional"))

    from app.routes import turnos_routes

    fake_cursor = FakeCursor(fetchone_results=[{"usuario_id": 7}])
    fake_connection = FakeConnection(fake_cursor)
    monkeypatch.setattr(turnos_routes, "get_connection", lambda: fake_connection)

    response = client.patch(
        "/api/turnos/15/ausencia",
        json={"ausencia": "sin_aviso"}
    )

    assert response.status_code == 200


def test_conteo_ausencias_paciente_deniega_rol_no_reconocido(client):
    login_as(client, MockUser(user_id=1, rol="invitado"))

    response = client.get("/api/pacientes/10/ausencias")

    assert response.status_code == 403


def test_crear_turno_registra_quien_lo_cargo_y_cuando(client, monkeypatch):
    # El administrativo 42 carga un turno para el profesional 7: creado_por debe ser
    # 42 (quien lo cargo), NO 7 (el dueño de la agenda).
    login_as(client, MockUser(user_id=42, rol="administrativo"))

    fake_cursor = FakeCursor(fetchone_results=[None, None, None])
    fake_connection = FakeConnection(fake_cursor)
    monkeypatch.setattr(turnos_routes, "get_connection", lambda: fake_connection)
    monkeypatch.setattr(turnos_routes, "medico_disponible", lambda *args, **kwargs: True)

    response = client.post(
        "/api/turnos",
        json={
            "paciente_id": 10,
            "usuario_id": 7,
            "fecha_inicio": "2026-03-20T10:00:00",
            "fecha_fin": "2026-03-20T10:30:00",
            "motivo": "Control",
        },
    )

    assert response.status_code == 201
    inserts = [item for item in fake_cursor.executed if "INSERT INTO turnos" in item[0]]
    assert len(inserts) == 1
    query, params = inserts[0]
    assert "creado_por" in query
    assert "creado_en" in query
    assert "es_sobreturno" in query
    assert params[6] == 0  # es_sobreturno
    # creado_por = usuario logueado (42), distinto del profesional del turno (7)
    assert params[7] == 42
    assert params[1] == 7
    assert isinstance(params[8], datetime)


def test_crear_ausencia_registra_quien_la_cargo_y_cuando(client, monkeypatch):
    # El administrativo 42 bloquea la agenda del profesional 7.
    login_as(client, MockUser(user_id=42, rol="administrativo"))

    fake_cursor = FakeCursor(fetchone_results=[None], lastrowid=5)
    fake_connection = FakeConnection(fake_cursor)
    monkeypatch.setattr(ausencias_routes, "get_connection", lambda: fake_connection)

    response = client.post(
        "/api/ausencias",
        json={
            "usuario_id": 7,
            "fecha_inicio": "2026-03-26T09:00:00",
            "fecha_fin": "2026-03-26T12:00:00",
            "motivo": "Capacitacion",
        },
    )

    assert response.status_code == 201
    inserts = [item for item in fake_cursor.executed if "INSERT INTO ausencias" in item[0]]
    assert len(inserts) == 1
    query, params = inserts[0]
    assert "creado_en" in query
    # usuario_id = dueño de la agenda (7); creado_por = quien la bloqueo (42)
    assert params[0] == 7
    assert params[4] == 42
    assert isinstance(params[5], datetime)


def test_editar_turno_error_en_update_hace_rollback_cierra_y_retorna_500(client, monkeypatch):
    login_as(client, MockUser(user_id=7, rol="profesional"))

    fake_cursor = FakeCursor(
        fetchone_results=[{"usuario_id": 7}],
        execute_side_effects=[None, RuntimeError("update turno failed")],
    )
    fake_connection = FakeConnection(fake_cursor)
    monkeypatch.setattr(turnos_routes, "get_connection", lambda: fake_connection)
    monkeypatch.setattr(turnos_routes, "medico_disponible", lambda *args, **kwargs: True)
    monkeypatch.setitem(client.application.config, "PROPAGATE_EXCEPTIONS", False)

    response = client.put(
        "/api/turnos/15",
        json={
            "fecha_inicio": "2026-03-20T10:00:00",
            "fecha_fin": "2026-03-20T10:30:00",
            "motivo": "Control",
        },
    )

    assert response.status_code == 500
    assert fake_connection.rolled_back is True, "debe hacer rollback si falla el UPDATE"
    assert fake_cursor.closed is True
    assert fake_connection.closed is True, "la conexion debe cerrarse siempre, incluso con error"


def test_editar_turno_error_en_update_propaga_y_cierra_conexion(client, monkeypatch):
    login_as(client, MockUser(user_id=7, rol="profesional"))

    fake_cursor = FakeCursor(
        fetchone_results=[{"usuario_id": 7}],
        execute_side_effects=[None, RuntimeError("update turno failed")],
    )
    fake_connection = FakeConnection(fake_cursor)
    monkeypatch.setattr(turnos_routes, "get_connection", lambda: fake_connection)
    monkeypatch.setattr(turnos_routes, "medico_disponible", lambda *args, **kwargs: True)
    monkeypatch.setitem(client.application.config, "PROPAGATE_EXCEPTIONS", True)

    with pytest.raises(RuntimeError, match="update turno failed"):
        client.put(
            "/api/turnos/15",
            json={
                "fecha_inicio": "2026-03-20T10:00:00",
                "fecha_fin": "2026-03-20T10:30:00",
                "motivo": "Control",
            },
        )

    assert fake_connection.rolled_back is True
    assert fake_cursor.closed is True
    assert fake_connection.closed is True, "la conexion debe cerrarse siempre, incluso con error"


def test_historial_turnos_paciente_devuelve_lista_unificada(client, monkeypatch):
    login_as(client, MockUser(user_id=1, rol="administrativo"))

    now = datetime(2026, 8, 21, 10, 0, 0)
    fake_cursor = FakeCursor(
        fetchone_results=[{"id": 10}],  # paciente existe
        fetchall_results=[
            [
                {
                    "id": 1,
                    "tipo": "individual",
                    "start": now,
                    "end": now,
                    "description": "Control",
                    "observaciones": "Ninguna",
                    "ausencia": None,
                    "profesional": "Dr. Perez",
                    "creado_por_nombre": "Admin",
                    "creado_en": now,
                }
            ],
            [
                {
                    "id": 2,
                    "tipo": "grupal",
                    "start": now,
                    "end": now,
                    "description": "Rehab",
                    "observaciones": "Grupo 1",
                    "ausencia": "con_aviso",
                    "profesional": "Grupo: Kinesiologia",
                    "creado_por_nombre": "Admin",
                    "creado_en": now,
                }
            ],
        ],
    )
    fake_connection = FakeConnection(fake_cursor)
    monkeypatch.setattr(turnos_routes, "get_connection", lambda: fake_connection)

    response = client.get("/api/pacientes/10/turnos")

    assert response.status_code == 200
    data = response.get_json()
    assert len(data) == 2
    types = [t["tipo"] for t in data]
    assert "individual" in types
    assert "grupal" in types


def test_actualizar_asistencia_presente_y_presentes_hoy(client, monkeypatch):
    from app.routes import turnos_routes
    import datetime

    login_as(client, MockUser(user_id=7, rol="profesional"))

    # 1. Test PATCH /api/turnos/15/asistencia con estado_asistencia = presente
    fake_cursor_patch = FakeCursor(
        fetchone_results=[{"usuario_id": 7}]
    )
    fake_conn_patch = FakeConnection(fake_cursor_patch)
    monkeypatch.setattr(turnos_routes, "get_connection", lambda: fake_conn_patch)

    response = client.patch(
        "/api/turnos/15/asistencia",
        json={"estado_asistencia": "presente"}
    )
    assert response.status_code == 200
    res_data = response.get_json()
    assert res_data["estado_asistencia"] == "presente"
    assert res_data["ausencia"] is None

    update_queries = [item for item in fake_cursor_patch.executed if "UPDATE turnos SET" in item[0]]
    assert len(update_queries) == 1
    assert update_queries[0][1] == (None, "presente", 15)

    # 2. Test GET /api/turnos/presentes-hoy
    now = datetime.datetime.now()
    fake_cursor_presentes = FakeCursor(
        fetchall_results=[
            [
                {
                    "id": 15,
                    "paciente_id": 10,
                    "fecha_inicio": now,
                    "fecha_fin": now,
                    "motivo": "Control",
                    "observaciones": "Paciente en sala",
                    "estado_asistencia": "presente",
                    "ausencia": None,
                    "usuario_id": 7,
                    "paciente": "Carlos Gomez",
                    "dni": "12345678",
                    "profesional": "Dr. Perez"
                }
            ]
        ]
    )
    fake_conn_presentes = FakeConnection(fake_cursor_presentes)
    monkeypatch.setattr(turnos_routes, "get_connection", lambda: fake_conn_presentes)

    response = client.get("/api/turnos/presentes-hoy")
    assert response.status_code == 200
    presentes = response.get_json()
    assert len(presentes) == 1
    assert presentes[0]["id"] == 15
    assert presentes[0]["estado_asistencia"] == "presente"
    assert presentes[0]["paciente"] == "Carlos Gomez"


def _fila_presente(id_, inicio, fin, atencion_inicio, es_grupal=0, paciente="Ana Gomez", ahora=None):
    return {
        "id": id_, "paciente_id": id_, "fecha_inicio": inicio, "fecha_fin": fin,
        "motivo": "Control", "observaciones": None, "estado_asistencia": "presente", "ausencia": None,
        "es_sobreturno": 0, "usuario_id": 7, "paciente": paciente, "dni": "1", "cobertura": None,
        "nro_certificado": None, "profesional": "Dr. Perez", "es_grupal": es_grupal,
        "grupo_id": 4 if es_grupal else None, "grupo_nombre": "Rehab" if es_grupal else None,
        "atencion_inicio": atencion_inicio, "atencion_fin": None,
        "ahora_db": ahora or datetime(2026, 11, 16, 10, 5),
    }


def test_presentes_hoy_marca_estado_atencion(client, monkeypatch):
    login_as(client, MockUser(user_id=7, rol="profesional"))
    filas = [
        _fila_presente(1, datetime(2026, 11, 16, 10, 0), datetime(2026, 11, 16, 10, 30), None, paciente="Ana Gomez"),
        _fila_presente(2, datetime(2026, 11, 16, 10, 30), datetime(2026, 11, 16, 11, 0),
                       datetime(2026, 11, 16, 10, 1), paciente="Luis Perez"),
    ]
    cursor = FakeCursor(fetchall_results=[filas])
    monkeypatch.setattr(turnos_routes, "get_connection", lambda: FakeConnection(cursor))

    r = client.get("/api/turnos/presentes-hoy")

    assert r.status_code == 200
    estados = {t["turnoId"]: t["estado_atencion"] for t in r.get_json()}
    assert estados == {1: "esperando", 2: "en_atencion"}
    for t in r.get_json():
        for interna in ("ahora_db", "atencion_inicio", "atencion_fin"):
            assert interna not in t


def test_presentes_hoy_estado_atencion_en_turnos_grupales(client, monkeypatch):
    login_as(client, MockUser(user_id=2, rol="administrativo"))
    ahora = datetime(2026, 11, 16, 10, 40)
    filas = [
        # grupal llamado a las 10:05, el grupo termina 10:30 y ya son las 10:40: se cerro solo
        _fila_presente(5, datetime(2026, 11, 16, 10, 0), datetime(2026, 11, 16, 10, 30),
                       datetime(2026, 11, 16, 10, 5), es_grupal=1, ahora=ahora),
        # grupal llamado a las 10:35, todavia dentro de su ventana
        _fila_presente(6, datetime(2026, 11, 16, 10, 30), datetime(2026, 11, 16, 11, 0),
                       datetime(2026, 11, 16, 10, 35), es_grupal=1, ahora=ahora),
        # grupal sin llamar
        _fila_presente(7, datetime(2026, 11, 16, 11, 0), datetime(2026, 11, 16, 11, 30),
                       None, es_grupal=1, ahora=ahora),
        # individual en atencion
        _fila_presente(5, datetime(2026, 11, 16, 10, 0), datetime(2026, 11, 16, 10, 30),
                       datetime(2026, 11, 16, 10, 5), es_grupal=0, ahora=ahora),
    ]
    cursor = FakeCursor(fetchall_results=[filas])
    monkeypatch.setattr(turnos_routes, "get_connection", lambda: FakeConnection(cursor))

    r = client.get("/api/turnos/presentes-hoy")

    assert r.status_code == 200
    estados = {t["id"]: t["estado_atencion"] for t in r.get_json()}
    assert estados == {"grupal-5": "atendido", "grupal-6": "en_atencion", "grupal-7": "esperando", 5: "en_atencion"}


def test_presentes_hoy_selecciona_columnas_de_atencion_en_las_cuatro_mitades(client, monkeypatch):
    for rol in ("profesional", "administrativo"):
        login_as(client, MockUser(user_id=7, rol=rol))
        cursor = FakeCursor(fetchall_results=[[]])
        monkeypatch.setattr(turnos_routes, "get_connection", lambda c=cursor: FakeConnection(c))

        assert client.get("/api/turnos/presentes-hoy").status_code == 200

        consulta = cursor.executed[0][0]
        columnas = [linea.strip() for linea in consulta.splitlines()]
        assert columnas.count("NOW() AS ahora_db") == 2
        for prefijo in ("t", "tg"):
            i = columnas.index(f"{prefijo}.atencion_inicio,")
            assert columnas[i:i + 3] == [f"{prefijo}.atencion_inicio,", f"{prefijo}.atencion_fin,", "NOW() AS ahora_db"]


def test_profesional_no_puede_crear_sobreturno(client, monkeypatch):
    login_as(client, MockUser(user_id=7, rol="profesional"))

    fake_cursor = FakeCursor()
    fake_connection = FakeConnection(fake_cursor)
    monkeypatch.setattr(turnos_routes, "get_connection", lambda: fake_connection)

    response = client.post(
        "/api/turnos",
        json={
            "paciente_id": 10,
            "usuario_id": 7,
            "fecha_inicio": "2026-03-20T10:00:00",
            "motivo": "Consulta de urgencia",
            "es_sobreturno": True,
        },
    )

    assert response.status_code == 403
    assert "no pueden crear sobreturnos" in response.get_json()["error"].lower()


def test_administrativo_puede_crear_sobreturno_explicito(client, monkeypatch):
    login_as(client, MockUser(user_id=42, rol="administrativo"))

    fake_cursor = FakeCursor(fetchone_results=[{"duracion_turno": 20}, None, None])
    fake_connection = FakeConnection(fake_cursor)
    monkeypatch.setattr(turnos_routes, "get_connection", lambda: fake_connection)
    monkeypatch.setattr(turnos_routes, "medico_disponible", lambda *args, **kwargs: True)

    response = client.post(
        "/api/turnos",
        json={
            "paciente_id": 10,
            "usuario_id": 7,
            "fecha_inicio": "2026-03-20T10:00:00",
            "motivo": "Sobreturno urgente",
            "es_sobreturno": True,
        },
    )

    assert response.status_code == 201
    inserts = [item for item in fake_cursor.executed if "INSERT INTO turnos" in item[0]]
    assert len(inserts) == 1
    _, params = inserts[0]
    assert params[6] == 1  # es_sobreturno


def test_administrativo_solape_se_marca_como_sobreturno(client, monkeypatch):
    login_as(client, MockUser(user_id=42, rol="administrativo"))

    # 1. duracion_turno, 2. solape {"ok": 1}, 3. paciente email, 4. profesional nombre
    fake_cursor = FakeCursor(fetchone_results=[{"duracion_turno": 20}, {"ok": 1}, None, None])
    fake_connection = FakeConnection(fake_cursor)
    monkeypatch.setattr(turnos_routes, "get_connection", lambda: fake_connection)
    monkeypatch.setattr(turnos_routes, "medico_disponible", lambda *args, **kwargs: True)

    response = client.post(
        "/api/turnos",
        json={
            "paciente_id": 10,
            "usuario_id": 7,
            "fecha_inicio": "2026-03-20T10:00:00",
            "motivo": "Turno en horario ocupado",
            "es_sobreturno": False,
        },
    )

    assert response.status_code == 201
    inserts = [item for item in fake_cursor.executed if "INSERT INTO turnos" in item[0]]
    assert len(inserts) == 1
    _, params = inserts[0]
    assert params[6] == 1  # Detectado automáticamente como sobreturno


def test_actualizar_asistencia_turno_fallback_grupal(client, monkeypatch):
    login_as(client, MockUser(user_id=1, rol="director"))

    # fetchone 1: SELECT from turnos -> None (not an individual appointment)
    # fetchone 2: SELECT from turnos_grupales -> found {"id": 99}
    fake_cursor = FakeCursor(fetchone_results=[None, {"id": 99}])
    fake_connection = FakeConnection(fake_cursor)
    monkeypatch.setattr(turnos_routes, "get_connection", lambda: fake_connection)

    response = client.patch(
        "/api/turnos/99/asistencia",
        json={"estado_asistencia": "presente"},
    )
    assert response.status_code == 200
    res_data = response.get_json()
    assert res_data["estado_asistencia"] == "presente"
    assert "turno grupal" in res_data["mensaje"].lower()

    updates = [item for item in fake_cursor.executed if "UPDATE turnos_grupales SET" in item[0]]
    assert len(updates) == 1
    _, params = updates[0]
    assert params == (None, "presente", 99)


def test_turnos_profesional_completo_director_incluye_grupales(client, monkeypatch):
    login_as(client, MockUser(user_id=1, rol="director"))

    now = datetime.now()
    individual = {
        "id": 1,
        "paciente_id": 10,
        "start": now,
        "end": now + timedelta(minutes=20),
        "paciente": "Ana Gomez",
        "dni": "123",
        "cobertura": "OSDE",
        "nro_certificado": "999",
        "profesional": "Dr Perez",
        "description": "Consulta",
        "observaciones": None,
        "ausencia": None,
        "estado_asistencia": "programado",
        "es_sobreturno": 0,
        "creado_por_nombre": "Admin",
        "creado_en": now,
        "color": "#1976D2",
        "tipo": "individual",
        "grupo_id": None,
        "grupo_nombre": None,
        "editable": 1,
    }
    grupal = {
        "id": 2,
        "paciente_id": 20,
        "start": now + timedelta(hours=1),
        "end": now + timedelta(hours=1, minutes=45),
        "paciente": "Beto Diaz",
        "dni": "456",
        "cobertura": "PAMI",
        "nro_certificado": "888",
        "profesional": "Grupo: Taller",
        "description": "Taller",
        "observaciones": None,
        "ausencia": None,
        "estado_asistencia": "programado",
        "es_sobreturno": 0,
        "creado_por_nombre": "Admin",
        "creado_en": now,
        "color": "#00936B",
        "tipo": "grupal",
        "grupo_id": 5,
        "grupo_nombre": "Taller",
        "editable": 0,
    }

    fake_cursor = FakeCursor(fetchall_results=[[individual], [grupal]])
    fake_connection = FakeConnection(fake_cursor)
    monkeypatch.setattr(turnos_routes, "get_connection", lambda: fake_connection)

    response = client.get("/api/turnos/profesional/completo")
    assert response.status_code == 200
    data = response.get_json()
    assert len(data) == 2
    ids = [item["id"] for item in data]
    assert 1 in ids
    assert "grupal-2" in ids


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
        ],
        fetchall_results=[[
            {"id": 8, "fecha_inicio": datetime(2027, 3, 3, 8, 0)},
            {"id": 10, "fecha_inicio": datetime(2027, 3, 3, 9, 0)},
            {"id": 11, "fecha_inicio": datetime(2027, 3, 3, 10, 0)},
        ]],
    )
    fake_connection = FakeConnection(fake_cursor)
    monkeypatch.setattr(turnos_routes, "get_connection", lambda: fake_connection)

    response = client.get("/api/turnos/grupales/10/baja")

    assert response.status_code == 200
    assert response.get_json() == {
        "cantidad": 2,
        "ids": [10, 11],
        "alcance": "posteriores_del_grupo",
        "grupo_id": 3,
        "grupo_nombre": "Kinesiología",
        "paciente_id": 9,
        "paciente_nombre": "Pérez María",
    }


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
    assert body["ids"] == [4]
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
        fetchall_results=[[
            {"id": 8, "fecha_inicio": datetime(2027, 3, 3, 8, 0)},
            {"id": 10, "fecha_inicio": datetime(2027, 3, 3, 9, 0)},
            {"id": 11, "fecha_inicio": datetime(2027, 3, 3, 10, 0)},
            {"id": 12, "fecha_inicio": datetime(2027, 4, 1, 9, 0)},
        ]],
        rowcount=2,
    )
    fake_connection = FakeConnection(fake_cursor)
    monkeypatch.setattr(turnos_routes, "get_connection", lambda: fake_connection)

    response = client.delete("/api/turnos/grupales/10", json={"ids": [10, 11, 99]})

    assert response.status_code == 200
    assert response.get_json()["cantidad_eliminada"] == 2
    deletes = [(query, params) for query, params in fake_cursor.executed if query.strip().upper().startswith("DELETE")]
    assert len(deletes) == 1
    assert "turnos_grupales" in deletes[0][0]
    assert deletes[0][1] == (10, 11, 9, 3)
    assert fake_connection.committed is True


def test_delete_de_rehabilitacion_informa_las_filas_que_la_base_borro(client, monkeypatch):
    login_as(client, MockUser(user_id=2, rol="administrativo"))
    fake_cursor = FakeCursor(
        fetchone_results=[{
            "id": 10,
            "grupo_id": 3,
            "paciente_id": 9,
            "fecha_inicio": datetime(2027, 3, 3, 9, 0),
            "es_rehabilitacion": 1,
        }],
        fetchall_results=[[
            {"id": 10, "fecha_inicio": datetime(2027, 3, 3, 9, 0)},
            {"id": 11, "fecha_inicio": datetime(2027, 3, 3, 10, 0)},
        ]],
        rowcount=0,
    )
    monkeypatch.setattr(turnos_routes, "get_connection", lambda: FakeConnection(fake_cursor))

    response = client.delete("/api/turnos/grupales/10", json={"ids": [10, 11]})

    assert response.status_code == 200
    assert response.get_json()["cantidad_eliminada"] == 0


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


def test_tanda_anual_rechaza_hora_ausente_y_frecuencia_fraccionaria(client, monkeypatch):
    login_as(client, MockUser(user_id=2, rol="administrativo"))

    def _no_db():
        raise AssertionError("No deberia abrir conexion")

    monkeypatch.setattr(turnos_routes, "get_connection", _no_db)
    sin_hora = client.post("/api/turnos/grupales", json={
        "modo": "tanda_anual",
        "paciente_id": 9,
        "fecha_inicio": "2026-11-24",
        "lineas": [{"grupo_id": 3, "dias_semana": [1], "frecuencia_semanas": 1, "duracion_minutos": 30}],
    })
    fraccion = client.post("/api/turnos/grupales", json={
        "modo": "tanda_anual",
        "paciente_id": 9,
        "fecha_inicio": "2026-11-24",
        "lineas": [{"grupo_id": 3, "dias_semana": [1], "hora": "09:00", "frecuencia_semanas": 1.9, "duracion_minutos": 30}],
    })

    assert sin_hora.status_code == 400
    assert fraccion.status_code == 400
    assert "hora" in sin_hora.get_json()["error"].lower()
    assert "frecuencia" in fraccion.get_json()["error"].lower()


def test_tanda_anual_no_crea_el_dia_del_aniversario_si_la_grilla_lo_empuja(client, monkeypatch):
    login_as(client, MockUser(user_id=2, rol="administrativo"))
    fake_cursor = _cursor_que_numera_inserts(
        fetchone_results=[{"id": 9}, {"id": 3, "es_rehabilitacion": 1}],
        fetchall_results=[[]],
    )
    monkeypatch.setattr(turnos_routes, "get_connection", lambda: FakeConnection(fake_cursor))

    response = client.post("/api/turnos/grupales", json={
        "modo": "tanda_anual",
        "paciente_id": 9,
        "fecha_inicio": "2026-11-24",
        "lineas": [{
            "grupo_id": 3,
            "dias_semana": [1],
            "hora": "23:45",
            "frecuencia_semanas": 1,
            "duracion_minutos": 30,
        }],
    })

    assert response.status_code == 201
    inicios = [params[2] for query, params in fake_cursor.executed if "INSERT INTO turnos_grupales" in query]
    assert inicios
    assert all(not inicio.startswith("2027-11-24") for inicio in inicios)
    assert any(inicio.startswith("2026-11-25T00:00:00") for inicio in inicios)


def test_tanda_anual_hace_rollback_si_falla_un_insert(client, monkeypatch):
    login_as(client, MockUser(user_id=2, rol="administrativo"))

    class FallaEnSegundoInsert(FakeCursor):
        def __init__(self):
            super().__init__(
                fetchone_results=[{"id": 9}, {"id": 3, "es_rehabilitacion": 1}],
                fetchall_results=[[]],
            )
            self._inserts = 0

        def execute(self, query, params=None):
            super().execute(query, params)
            if "INSERT INTO turnos_grupales" in query:
                self._inserts += 1
                if self._inserts == 2:
                    raise RuntimeError("fallo de escritura")

    fake_connection = FakeConnection(FallaEnSegundoInsert())
    monkeypatch.setattr(turnos_routes, "get_connection", lambda: fake_connection)

    response = client.post("/api/turnos/grupales", json={
        "modo": "tanda_anual",
        "paciente_id": 9,
        "fecha_inicio": "2026-11-24",
        "lineas": [{
            "grupo_id": 3,
            "dias_semana": [2],
            "hora": "09:00",
            "frecuencia_semanas": 1,
            "duracion_minutos": 30,
        }],
    })

    assert response.status_code == 500
    assert fake_connection.rolled_back is True
    assert fake_connection.committed is False


def test_alta_de_tanda_anual_bloquea_la_fila_del_paciente(client, monkeypatch):
    login_as(client, MockUser(user_id=2, rol="administrativo"))
    fake_cursor = _cursor_que_numera_inserts(
        fetchone_results=[{"id": 9}, {"id": 3, "es_rehabilitacion": 1}],
        fetchall_results=[[]],
    )
    monkeypatch.setattr(turnos_routes, "get_connection", lambda: FakeConnection(fake_cursor))
    client.post("/api/turnos/grupales", json={
        "modo": "tanda_anual",
        "paciente_id": 9,
        "fecha_inicio": "2026-11-24",
        "lineas": [{"grupo_id": 3, "dias_semana": [2], "hora": "09:00", "frecuencia_semanas": 1, "duracion_minutos": 30}],
    })
    consultas = [query for query, _params in fake_cursor.executed if "FROM pacientes" in query]
    assert consultas
    assert "FOR UPDATE" in consultas[0]






@pytest.mark.parametrize("permiso", [1, 0, None], ids=["habilitado", "revocado", "sin-membresia"])
@pytest.mark.parametrize("operacion", ["simple", "tanda", "anual", "editar", "borrar", "asistencia", "asistencia_legacy"])
def test_escritura_grupal_usa_el_permiso_del_grupo(client, monkeypatch, permiso, operacion):
    login_as(client, MockUser(user_id=22, rol="profesional"))
    turno = {
        "id": 5, "grupo_id": 7, "paciente_id": 9, "fecha_inicio": datetime(2026, 11, 24, 9),
        "fecha_fin": datetime(2026, 11, 24, 9, 30), "motivo": "", "observaciones": None,
        "es_rehabilitacion": 0,
    }
    grupales = "/api/turnos/grupales"
    turno_url = f"{grupales}/5"
    cita = {"grupo_id": 7, "paciente_id": 9, "fecha_inicio": "2026-11-24T09:00:00"}
    linea = {"grupo_id": 7, "dias_semana": [1], "hora": "09:00", "duracion_minutos": 30, "frecuencia_semanas": 4}
    asistencia = {"estado_asistencia": "presente"}
    casos = {
        "simple": ("POST", grupales, cita, [], [{"id": 7}, {"id": 9}]),
        "tanda": ("POST", grupales, {**cita, "en_tanda": True, "dias_semana": [1], "cantidad": 2}, [], [{"id": 7}, {"id": 9}]),
        "anual": ("POST", grupales, {**cita, "modo": "tanda_anual", "lineas": [linea]}, [], [{"id": 9}, {"id": 7, "es_rehabilitacion": 1}]),
        "editar": ("PUT", turno_url, {"motivo": "Nuevo motivo"}, [turno], [{"id": 7}]),
        "borrar": ("DELETE", turno_url, {}, [turno], []),
        "asistencia": ("PATCH", f"{turno_url}/asistencia", asistencia, [turno], []),
        "asistencia_legacy": ("PATCH", "/api/turnos/5/asistencia", asistencia, [None, turno], []),
    }
    metodo, ruta, datos, antes_del_permiso, despues_del_permiso = casos[operacion]
    permiso_db = None if permiso is None else {"puede_gestionar_turnos": permiso}
    cursor = FakeCursor(fetchone_results=[*antes_del_permiso, permiso_db, *despues_del_permiso])
    conn = FakeConnection(cursor)
    monkeypatch.setattr(turnos_routes, "get_connection", lambda: conn)

    respuesta = client.open(ruta, method=metodo, json=datos)

    sql_permiso, params = next((sql, params) for sql, params in cursor.executed if "FROM grupo_miembros" in sql)
    assert params == (7, 22)
    assert "FOR UPDATE" in sql_permiso.upper()
    escrituras = [sql for sql, _ in cursor.executed if sql.lstrip().startswith(("INSERT ", "UPDATE ", "DELETE "))]
    if permiso:
        assert respuesta.status_code == (201 if metodo == "POST" else 200)
        assert conn.committed and escrituras
    else:
        assert respuesta.status_code == 403
        assert conn.rolled_back and not conn.committed
        assert escrituras == []
    assert conn.closed


def test_profesional_rechaza_tanda_anual_de_varios_grupos_antes_de_escribir(client, monkeypatch):
    login_as(client, MockUser(user_id=22, rol="profesional"))
    monkeypatch.setattr(turnos_routes, "get_connection", lambda: pytest.fail("Una tanda multigrupo no debe consultar la base"))
    linea = {"dias_semana": [1], "hora": "09:00", "duracion_minutos": 30}

    respuesta = client.post("/api/turnos/grupales", json={
        "modo": "tanda_anual", "paciente_id": 9, "fecha_inicio": "2026-11-24",
        "lineas": [{**linea, "grupo_id": 7}, {**linea, "grupo_id": 8}],
    })

    assert respuesta.status_code == 403


def test_baja_rechaza_al_profesional_si_perdio_permiso_tras_la_previsualizacion(client, monkeypatch):
    login_as(client, MockUser(user_id=22, rol="profesional"))
    turno = {"id": 5, "grupo_id": 7, "paciente_id": 9, "es_rehabilitacion": 0, "grupo_nombre": "Prueba", "paciente_nombre": "Paciente"}
    previa = FakeConnection(FakeCursor(fetchone_results=[turno, {"puede_gestionar_turnos": 1}]))
    cursor_baja = FakeCursor(fetchone_results=[turno, {"puede_gestionar_turnos": 0}])
    baja = FakeConnection(cursor_baja)
    conexiones = iter([previa, baja])
    monkeypatch.setattr(turnos_routes, "get_connection", lambda: next(conexiones))

    preview = client.get("/api/turnos/grupales/5/baja")
    assert preview.status_code == 200
    respuesta = client.delete("/api/turnos/grupales/5", json={"ids": preview.get_json()["ids"]})

    assert respuesta.status_code == 403
    assert not any(sql.lstrip().startswith("DELETE ") for sql, _ in cursor_baja.executed)
    assert baja.rolled_back and not baja.committed
