from datetime import datetime
from io import BytesIO

import pytest

from mysql.connector import IntegrityError

from conftest import FakeConnection, FakeCursor, MockUser, login_as

from app.atenciones.catalogo import ESPECIALIDADES
from app.routes import atenciones_routes


def _paciente_ana_completo_excepto_celular():
    return {
        "id": 1,
        "dni": "30111001",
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
        "diagnostico": "Secreto clínico",
    }


def test_consultar_dni_no_devuelve_la_historia(client, monkeypatch):
    fake_cursor = FakeCursor(
        fetchone_results=[_paciente_ana_completo_excepto_celular()],
    )
    fake_connection = FakeConnection(fake_cursor)
    monkeypatch.setattr(atenciones_routes, "get_connection", lambda: fake_connection)

    response = client.post("/api/atenciones/identidad", json={"dni": "30111001"})
    data = response.get_json()
    assert response.status_code == 200
    assert data["existe"] is True
    assert data["nombre"] == "ANA"
    assert data["faltantes"] == ["telefono_o_celular"]
    assert "email" not in data
    assert "direccion" not in data
    assert "diagnostico" not in data


def test_confirmar_dni_nuevo_crea_ficha_y_solicitud(client, monkeypatch):
    fake_cursor = FakeCursor(
        fetchone_results=[
            None,
            {"max_nro": 2402},
            None,
        ],
        lastrowid=88,
    )
    fake_connection = FakeConnection(fake_cursor)
    monkeypatch.setattr(atenciones_routes, "get_connection", lambda: fake_connection)

    response = client.post(
        "/api/atenciones/identidad/confirmar",
        json={
            "dni": "30111999",
            "nombre": "Nora",
            "apellido": "Diaz",
            "fecha_nacimiento": "1992-01-02",
            "sexo": "Femenino",
            "telefono_o_celular": "11 5555 0199",
            "email": "nora@example.com",
            "direccion": "Calle 10",
            "codigo_postal": "1870",
            "cobertura": "IOMA",
            "nro_certificado": "555",
        },
    )
    assert response.status_code == 201
    assert response.get_json()["visita_token"]
    inserts = [
        query
        for query, _params in fake_cursor.executed
        if query.strip().upper().startswith("INSERT INTO PACIENTES")
    ]
    assert inserts
    _query, params = next(
        (q, p) for q, p in fake_cursor.executed if q.strip().upper().startswith("INSERT INTO PACIENTES")
    )
    assert params is not None
    assert "2403" in params


def test_confirmar_paciente_existente_acepta_solo_el_celular(client, monkeypatch):
    fake_cursor = FakeCursor(
        fetchone_results=[
            _paciente_ana_completo_excepto_celular(),
            None,
        ],
        lastrowid=7,
    )
    fake_connection = FakeConnection(fake_cursor)
    monkeypatch.setattr(atenciones_routes, "get_connection", lambda: fake_connection)

    response = client.post(
        "/api/atenciones/identidad/confirmar",
        json={"dni": "30111001", "telefono_o_celular": "11 4444 5555"},
    )
    updates = [
        params
        for query, params in fake_cursor.executed
        if "UPDATE pacientes" in query
    ]
    assert response.status_code == 200
    assert updates
    assert "11 4444 5555" in updates[0]


def test_confirmar_reutiliza_solicitud_sin_especialidad(client, monkeypatch):
    paciente = _paciente_ana_completo_excepto_celular()
    paciente["celular"] = "11 5555 0101"
    fake_cursor = FakeCursor(
        fetchone_results=[
            paciente,
            {"id": 4, "paciente_id": 1, "especialidad_codigo": None, "estado": "pendiente"},
        ],
    )
    fake_connection = FakeConnection(fake_cursor)
    monkeypatch.setattr(atenciones_routes, "get_connection", lambda: fake_connection)

    response = client.post(
        "/api/atenciones/identidad/confirmar",
        json={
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
        },
    )
    assert response.status_code == 200
    assert not any(
        query.strip().upper().startswith("INSERT INTO SOLICITUDES_ATENCION")
        for query, _params in fake_cursor.executed
    )


def test_confirmar_insert_paciente_duplicado_devuelve_ficha_existente(client, monkeypatch):
    existente = {
        "id": 1,
        "dni": "30111001",
        "nombre": "ANA",
        "apellido": "GOMEZ",
        "fecha_nacimiento": "1990-04-12",
        "sexo": "Femenino",
        "celular": "11 5555 0101",
        "email": "ana@example.com",
        "direccion": "Calle 1",
        "codigo_postal": "1870",
        "cobertura": "IOMA",
        "nro_certificado": "123",
    }
    fake_cursor = FakeCursor(
        fetchone_results=[
            None,
            {"max_nro": 2402},
            existente,
            None,
        ],
        lastrowid=12,
        execute_side_effects=[None, None, IntegrityError("Duplicate entry for dni")],
    )
    fake_connection = FakeConnection(fake_cursor)
    monkeypatch.setattr(atenciones_routes, "get_connection", lambda: fake_connection)

    response = client.post(
        "/api/atenciones/identidad/confirmar",
        json={
            "dni": "30111001",
            "nombre": "Otro",
            "apellido": "Nombre",
            "fecha_nacimiento": "1990-04-12",
            "sexo": "Femenino",
            "celular": "11 5555 0101",
            "email": "ana@example.com",
            "direccion": "Calle 1",
            "codigo_postal": "1870",
            "cobertura": "IOMA",
            "nro_certificado": "123",
        },
    )
    data = response.get_json()
    assert response.status_code == 200
    assert data["nombre"] == "ANA"
    assert data["apellido"] == "GOMEZ"
    inserts_pacientes = [
        query
        for query, _params in fake_cursor.executed
        if query.strip().upper().startswith("INSERT INTO PACIENTES")
    ]
    assert len(inserts_pacientes) == 1


def _patch_visita_token(monkeypatch):
    monkeypatch.setattr(atenciones_routes, "hash_clave", lambda _token: "hash-visita-test")


def _fetchone_destinos_especialidades():
    """Un resultado por ítem del catálogo: solo traumatología tiene destino en BD."""
    resultados = [{"id": 1}]
    for esp in ESPECIALIDADES:
        if esp["codigo"] == "traumatologia":
            resultados.append({"id": 10, "nombre": "CLAUDIA SINGAL", "duracion_turno": 30})
        else:
            resultados.append(None)
    return resultados


def test_listar_especialidades_oculta_destino_inexistente(client, monkeypatch):
    _patch_visita_token(monkeypatch)
    fake_cursor = FakeCursor(fetchone_results=_fetchone_destinos_especialidades())
    fake_connection = FakeConnection(fake_cursor)
    monkeypatch.setattr(atenciones_routes, "get_connection", lambda: fake_connection)

    response = client.get(
        "/api/atenciones/especialidades",
        headers={"X-Atencion-Visita": "token-plano"},
    )
    codigos = {item["codigo"] for item in response.get_json()}
    assert "traumatologia" in codigos
    assert "kinesiologia" not in codigos


def test_enviar_kinesiologia_sin_orden_no_crea_turno(client, monkeypatch):
    _patch_visita_token(monkeypatch)
    fake_cursor = FakeCursor(
        fetchone_results=[
            {
                "id": 8,
                "paciente_id": 1,
                "especialidad_codigo": None,
                "estado": "pendiente",
            },
            {"id": 3, "nombre": "FKT"},
        ],
        fetchall_results=_agenda_grupo_viernes(),
    )
    fake_connection = FakeConnection(fake_cursor)
    monkeypatch.setattr(atenciones_routes, "get_connection", lambda: fake_connection)

    response = client.post(
        "/api/atenciones/solicitudes/8",
        data={
            "especialidad_codigo": "kinesiologia",
            "respuestas": '{"orden_medica":"no","horario_inicio":"2026-12-04T09:00:00"}',
        },
        headers={"X-Atencion-Visita": "token-plano"},
    )
    assert response.status_code == 200
    queries = [query for query, _params in fake_cursor.executed]
    assert not any("INSERT INTO turnos" in q.lower() for q in queries)
    assert any(
        "especialidad_codigo" in q.lower() and "update solicitudes_atencion" in q.lower()
        for q in queries
    )


def test_enviar_sin_preferencia_guarda_horario_nulo(client, monkeypatch):
    _patch_visita_token(monkeypatch)
    fake_cursor = FakeCursor(
        fetchone_results=[
            {
                "id": 8,
                "paciente_id": 1,
                "especialidad_codigo": None,
                "estado": "pendiente",
            },
        ],
    )
    fake_connection = FakeConnection(fake_cursor)
    monkeypatch.setattr(atenciones_routes, "get_connection", lambda: fake_connection)

    response = client.post(
        "/api/atenciones/solicitudes/8",
        data={"especialidad_codigo": "kinesiologia", "respuestas": '{"orden_medica":"no"}'},
        headers={"X-Atencion-Visita": "token-plano"},
    )

    assert response.status_code == 200
    update, = [params for query, params in fake_cursor.executed if "update solicitudes_atencion" in query.lower()]
    assert update == ("kinesiologia", '{"orden_medica": "no"}', None, None, 8)
    assert not any("insert into turnos" in query.lower() for query, _ in fake_cursor.executed)


def _agenda_grupo_viernes():
    return [
        [{"usuario_id": 1, "rol": "director"}],
        [{"usuario_id": 1, "dia_semana": "Viernes", "hora_inicio": "08:00:00", "hora_fin": "12:00:00"}],
        [],
        [],
        [],
    ]


def _disponibilidad_viernes_9():
    return [
        [{"dia_semana": "Viernes", "hora_inicio": "09:00:00", "hora_fin": "10:00:00"}],
        [],
        [{"fecha_inicio": datetime(2026, 12, 4, 9, 0), "fecha_fin": datetime(2026, 12, 4, 9, 30)}],
    ]


def test_enviar_rechaza_hueco_que_ya_no_esta_libre(client, monkeypatch):
    _patch_visita_token(monkeypatch)
    fake_cursor = FakeCursor(
        fetchone_results=[
            {
                "id": 8,
                "paciente_id": 1,
                "especialidad_codigo": None,
                "estado": "pendiente",
            },
            {"id": 10, "nombre": "CLAUDIA SINGAL", "duracion_turno": 30},
        ],
        fetchall_results=_disponibilidad_viernes_9(),
    )
    fake_connection = FakeConnection(fake_cursor)
    monkeypatch.setattr(atenciones_routes, "get_connection", lambda: fake_connection)

    response = client.post(
        "/api/atenciones/solicitudes/8",
        data={
            "especialidad_codigo": "traumatologia",
            "respuestas": '{"motivo":"control","horario_inicio":"2026-12-04T09:00:00"}',
        },
        headers={"X-Atencion-Visita": "token-plano"},
    )
    queries = [query for query, _params in fake_cursor.executed]
    assert response.status_code == 409
    assert not any("update solicitudes_atencion" in query.lower() for query in queries)


def test_visita_sin_token_responde_404(client):
    response = client.get("/api/atenciones/especialidades")
    assert response.status_code == 404


def test_archivo_que_no_es_pdf_ni_imagen_responde_400(client, monkeypatch):
    _patch_visita_token(monkeypatch)
    fake_cursor = FakeCursor(
        fetchone_results=[
            {
                "id": 8,
                "paciente_id": 1,
                "especialidad_codigo": None,
                "estado": "pendiente",
            },
            {"id": 3, "nombre": "FKT"},
        ],
        fetchall_results=_agenda_grupo_viernes(),
    )
    fake_connection = FakeConnection(fake_cursor)
    monkeypatch.setattr(atenciones_routes, "get_connection", lambda: fake_connection)

    response = client.post(
        "/api/atenciones/solicitudes/8",
        data={
            "especialidad_codigo": "kinesiologia",
            "respuestas": '{"orden_medica":"si","horario_inicio":"2026-12-04T09:00:00"}',
            "orden": (BytesIO(b"<html></html>"), "orden.html"),
        },
        content_type="multipart/form-data",
        headers={"X-Atencion-Visita": "token-plano"},
    )
    queries = [query for query, _params in fake_cursor.executed]
    assert response.status_code == 400
    assert not any("update solicitudes_atencion" in query.lower() for query in queries)


def test_hueco_grupal_ocupado_no_se_ofrece(client, monkeypatch):
    from datetime import datetime

    _patch_visita_token(monkeypatch)

    class Reloj(datetime):
        @classmethod
        def now(cls, tz=None):
            return datetime(2026, 11, 30, 8, 0)

    monkeypatch.setattr(atenciones_routes, "datetime", Reloj)
    fake_cursor = FakeCursor(
        fetchone_results=[
            {"id": 8, "paciente_id": 1, "especialidad_codigo": None, "estado": "pendiente"},
            {"id": 3, "nombre": "FKT"},
        ],
        fetchall_results=[
            [{"usuario_id": 1, "rol": "director"}],
            [{"usuario_id": 1, "dia_semana": "Lunes", "hora_inicio": "09:00:00", "hora_fin": "10:00:00"}],
            [],
            [],
            [
                {
                    "fecha_inicio": datetime(2026, 11, 30, 9, 0),
                    "fecha_fin": datetime(2026, 11, 30, 9, 30),
                }
            ],
        ],
    )
    fake_connection = FakeConnection(fake_cursor)
    monkeypatch.setattr(atenciones_routes, "get_connection", lambda: fake_connection)

    response = client.get(
        "/api/atenciones/especialidades/kinesiologia/huecos?semana=2026-11-30",
        headers={"X-Atencion-Visita": "token-plano"},
    )
    huecos = response.get_json()
    assert response.status_code == 200
    assert "2026-11-30T08:00:00" not in huecos
    assert "2026-11-30T09:00:00" not in huecos
    assert "2026-11-30T09:30:00" in huecos


def _login_administrativo(client):
    login_as(client, MockUser(user_id=2, rol="administrativo"))


def test_sin_especialidad_no_se_agenda(client, monkeypatch):
    _login_administrativo(client)
    fake_cursor = FakeCursor(
        fetchone_results=[
            {
                "id": 2,
                "paciente_id": 1,
                "especialidad_codigo": None,
                "estado": "pendiente",
                "respuestas_json": None,
            }
        ]
    )
    monkeypatch.setattr(atenciones_routes, "get_connection", lambda: FakeConnection(fake_cursor))

    response = client.post(
        "/api/atenciones/solicitudes/2/agenda",
        json={"horario_inicio": "2026-12-04T09:00:00"},
    )
    assert response.status_code == 400


def test_contactar_no_crea_turno(client, monkeypatch):
    _login_administrativo(client)
    fake_cursor = FakeCursor(
        fetchone_results=[{"id": 1, "estado": "pendiente", "especialidad_codigo": "traumatologia"}]
    )
    monkeypatch.setattr(atenciones_routes, "get_connection", lambda: FakeConnection(fake_cursor))

    response = client.post("/api/atenciones/solicitudes/1/contacto")
    queries = [query for query, _params in fake_cursor.executed]
    assert response.status_code == 200
    assert response.get_json()["estado"] == "contactada"
    assert "FOR UPDATE" in queries[0]
    assert not any("insert into turnos" in query.lower() for query in queries)


@pytest.mark.parametrize(("especialidad", "tabla_agenda", "tabla_turno", "campo_turno"), [
    ("traumatologia", "usuarios", "turnos", "turno_id"),
    ("kinesiologia", "grupos_profesionales", "turnos_grupales", "turno_grupal_id"),
])
def test_agendar_bloquea_solicitud_y_agenda_antes_de_validar(client, monkeypatch, especialidad, tabla_agenda, tabla_turno, campo_turno):
    _login_administrativo(client)
    fake_cursor = FakeCursor(
        fetchone_results=[
            {
                "id": 1,
                "paciente_id": 4,
                "especialidad_codigo": especialidad,
                "estado": "pendiente",
                "respuestas_json": '{"motivo":"control"}',
            },
            {"id": 10, "nombre": "CLAUDIA SINGAL", "duracion_turno": 30},
            {"id": 10},
        ],
        lastrowid=55,
    )
    conn = FakeConnection(fake_cursor)
    monkeypatch.setattr(atenciones_routes, "get_connection", lambda: conn)

    def calcular_huecos(*_args, **_kwargs):
        assert conn.isolation_level == "READ COMMITTED"
        assert "FOR UPDATE" in fake_cursor.executed[0][0]
        consulta, params = fake_cursor.executed[-1]
        assert f"FROM {tabla_agenda} WHERE id = %s" in consulta
        assert consulta.endswith("FOR UPDATE")
        assert params == (10,)
        return [datetime(2026, 12, 4, 9, 0)]

    monkeypatch.setattr(atenciones_routes, "_calcular_huecos", calcular_huecos)

    response = client.post(
        "/api/atenciones/solicitudes/1/agenda",
        json={"horario_inicio": "2026-12-04T09:00:00"},
    )
    queries = [query for query, _params in fake_cursor.executed]
    body = response.get_json()
    assert response.status_code == 201
    assert body["estado"] == "agendada"
    assert body[campo_turno] == 55
    assert any(query.strip().lower().startswith(f"insert into {tabla_turno} ") for query in queries)
    assert conn.committed


def test_agendada_no_se_vuelve_a_contactar(client, monkeypatch):
    _login_administrativo(client)
    fake_cursor = FakeCursor(
        fetchone_results=[{"id": 9, "estado": "agendada", "especialidad_codigo": "traumatologia"}]
    )
    monkeypatch.setattr(atenciones_routes, "get_connection", lambda: FakeConnection(fake_cursor))

    response = client.post("/api/atenciones/solicitudes/9/contacto")
    assert response.status_code == 409
