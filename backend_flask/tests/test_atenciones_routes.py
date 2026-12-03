from mysql.connector import IntegrityError

from conftest import FakeConnection, FakeCursor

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
    assert data["faltantes"] == ["celular"]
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
            "celular": "11 5555 0199",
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
        fetchall_results=[[]],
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
        fetchall_results=[[]],
    )
    fake_connection = FakeConnection(fake_cursor)
    monkeypatch.setattr(atenciones_routes, "get_connection", lambda: fake_connection)
    monkeypatch.setattr(atenciones_routes, "medico_disponible", lambda *_a, **_k: False)

    response = client.post(
        "/api/atenciones/solicitudes/8",
        data={
            "especialidad_codigo": "traumatologia",
            "respuestas": '{"motivo":"control","horario_inicio":"2026-12-04T09:00:00"}',
        },
        headers={"X-Atencion-Visita": "token-plano"},
    )
    assert response.status_code == 409