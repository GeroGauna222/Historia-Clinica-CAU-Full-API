from datetime import datetime
from pathlib import Path

from conftest import FakeConnection, FakeCursor, MockUser, login_as

from app.migrate import split_statements
from app.routes import grupos_routes, turnos_routes


ROOT = Path(__file__).resolve().parents[2]


class QueryAwareTurnosGrupalesCursor(FakeCursor):
    def __init__(self, rows):
        super().__init__()
        self._rows = rows
        self._filtered = []

    def execute(self, query, params=None):
        super().execute(query, params)
        sql = " ".join(query.split())
        result = list(self._rows)
        param_idx = 0
        if "tg.grupo_id = %s" in sql and params:
            target_id = int(params[param_idx])
            param_idx += 1
            result = [r for r in result if int(r["grupo_id"]) == target_id]
        if "gp.es_rehabilitacion = 1" in sql:
            result = [r for r in result if bool(r["es_rehabilitacion"])]
        self._filtered = result

    def fetchall(self):
        return list(self._filtered)


def test_get_grupo_fkt_devuelve_existente(client, monkeypatch):
    login_as(client, MockUser(user_id=2, rol="administrativo"))

    fake_cursor = FakeCursor(
        fetchone_results=[
            {
                "id": 7,
                "nombre": "FKT",
                "descripcion": "Fisio-Kinesioterapia",
                "color": "#0891B2",
                "es_rehabilitacion": 0,
                "consultorio": "Gimnasio",
                "mostrar_en_pantalla": 0,
            }
        ],
        fetchall_results=[[{"id": 11, "nombre": "Lic. Kinesio", "rol": "profesional"}]],
    )
    fake_connection = FakeConnection(fake_cursor)
    monkeypatch.setattr(grupos_routes, "get_connection", lambda: fake_connection)

    response = client.get("/api/grupos/fkt")

    assert response.status_code == 200
    payload = response.get_json()
    assert payload["id"] == 7
    assert payload["nombre"] == "FKT"
    assert payload["es_rehabilitacion"] is False
    assert payload["mostrar_en_pantalla"] is False
    assert payload["miembros"] == [{"id": 11, "nombre": "Lic. Kinesio", "rol": "profesional"}]
    assert payload["puede_gestionar_turnos_grupales"] is True
    assert "UPPER(TRIM(nombre)) = 'FKT' LIMIT 1" in " ".join(fake_cursor.executed[0][0].split())
    assert not any("INSERT INTO grupos_profesionales" in q for q, _ in fake_cursor.executed)
    assert fake_connection.committed is False
    assert fake_cursor.closed is True
    assert fake_connection.closed is True


def test_get_grupo_rpg_crea_si_no_existe(client, monkeypatch):
    login_as(client, MockUser(user_id=2, rol="administrativo"))

    fake_cursor = FakeCursor(fetchone_results=[None], lastrowid=21)
    fake_connection = FakeConnection(fake_cursor)
    monkeypatch.setattr(grupos_routes, "get_connection", lambda: fake_connection)

    response = client.get("/api/grupos/rpg")

    assert response.status_code == 200
    payload = response.get_json()
    assert payload["nombre"] == "RPG"
    assert payload["descripcion"] == "Reeducación postural global"
    assert payload["es_rehabilitacion"] is False
    assert payload["id"] == 21
    assert fake_connection.committed is True
    assert "RPG" in fake_cursor.executed[1][1]


def test_get_grupo_fkt_crea_si_no_existe(client, monkeypatch):
    login_as(client, MockUser(user_id=2, rol="administrativo"))

    fake_cursor = FakeCursor(fetchone_results=[None], lastrowid=15)
    fake_connection = FakeConnection(fake_cursor)
    monkeypatch.setattr(grupos_routes, "get_connection", lambda: fake_connection)

    response = client.get("/api/grupos/fkt")

    assert response.status_code == 200
    payload = response.get_json()
    assert payload == {
        "id": 15,
        "nombre": "FKT",
        "descripcion": "Fisio-Kinesioterapia",
        "color": "#0891B2",
        "es_rehabilitacion": False,
        "consultorio": None,
        "mostrar_en_pantalla": False,
        "miembros": [],
        "puede_gestionar_turnos_grupales": True,
    }
    inserts = [q for q, _ in fake_cursor.executed if "INSERT INTO grupos_profesionales" in q]
    assert len(inserts) == 1
    assert "'FKT'" in inserts[0] or (fake_cursor.executed[1][1] and "FKT" in fake_cursor.executed[1][1])
    assert fake_connection.committed is True
    assert fake_cursor.closed is True
    assert fake_connection.closed is True


def test_turnos_grupales_separa_rehabilitacion_de_fkt(client, monkeypatch):
    login_as(client, MockUser(user_id=2, rol="administrativo"))
    ahora = datetime(2026, 11, 18, 8, 30)
    rows = [
        {
            "id": 101,
            "grupo_id": 1,
            "grupo_nombre": "Módulo 1 · Rehab",
            "color": "#059669",
            "es_rehabilitacion": 1,
            "paciente_id": 50,
            "paciente": "Marcos Pereyra",
            "dni": "31402881",
            "cobertura": "Medicus",
            "nro_certificado": "M-1",
            "fecha_inicio": datetime(2026, 11, 18, 8, 30),
            "fecha_fin": datetime(2026, 11, 18, 9, 0),
            "motivo": "Kinesiología motora",
            "creado_por": 2,
            "observaciones": None,
            "ausencia": None,
            "estado_asistencia": "programado",
            "atencion_inicio": None,
            "atencion_fin": None,
            "ahora_db": ahora,
            "creado_por_nombre": "Admin",
            "creado_en": datetime(2026, 11, 17, 10, 0),
        },
        {
            "id": 102,
            "grupo_id": 7,
            "grupo_nombre": "FKT",
            "color": "#0891B2",
            "es_rehabilitacion": 0,
            "paciente_id": 51,
            "paciente": "Martín Domínguez",
            "dni": "35221908",
            "cobertura": "OSPOCE",
            "nro_certificado": "O-2",
            "fecha_inicio": datetime(2026, 11, 18, 9, 0),
            "fecha_fin": datetime(2026, 11, 18, 9, 30),
            "motivo": "Post-operatorio LCA",
            "creado_por": 2,
            "observaciones": None,
            "ausencia": None,
            "estado_asistencia": "programado",
            "atencion_inicio": None,
            "atencion_fin": None,
            "ahora_db": ahora,
            "creado_por_nombre": "Admin",
            "creado_en": datetime(2026, 11, 17, 10, 0),
        },
    ]

    cursor_rehab = QueryAwareTurnosGrupalesCursor(rows)
    monkeypatch.setattr(turnos_routes, "get_connection", lambda: FakeConnection(cursor_rehab))
    resp_rehab = client.get("/api/turnos/grupales?solo_rehabilitacion=1")
    assert resp_rehab.status_code == 200
    data_rehab = resp_rehab.get_json()
    assert [t["id"] for t in data_rehab] == [101]
    assert "gp.es_rehabilitacion = 1" in cursor_rehab.executed[0][0]

    cursor_fkt = QueryAwareTurnosGrupalesCursor(rows)
    monkeypatch.setattr(turnos_routes, "get_connection", lambda: FakeConnection(cursor_fkt))
    resp_fkt = client.get("/api/turnos/grupales?grupo_id=7")
    assert resp_fkt.status_code == 200
    data_fkt = resp_fkt.get_json()
    assert [t["id"] for t in data_fkt] == [102]
    assert data_fkt[0]["grupo_nombre"] == "FKT"
    assert data_fkt[0]["es_rehabilitacion"] is False


def test_semilla_sql_fkt_en_init_y_migracion():
    init_sql = (ROOT / "db" / "init.sql").read_text(encoding="utf-8")
    migration_sql = (ROOT / "db" / "migrations" / "20261118_grupo_fkt.sql").read_text(encoding="utf-8")

    for sql in (init_sql, migration_sql):
        assert "INSERT INTO grupos_profesionales" in sql
        assert "'FKT'" in sql
        assert "'Fisio-Kinesioterapia'" in sql
        assert "'#0891B2'" in sql
        assert "UPPER(TRIM(nombre)) = 'FKT'" in sql

    statements = split_statements(migration_sql)
    assert len(statements) == 1


def test_argentina_json_provider_serializa_datetime_con_offset_y_date_iso():
    from datetime import date
    from app import app

    payload = app.json.loads(
        app.json.dumps(
            {
                "fecha_hora_naive": datetime(2026, 11, 19, 9, 30, 0),
                "solo_fecha": date(2026, 11, 19),
            }
        )
    )
    assert payload["fecha_hora_naive"] == "2026-11-19T09:30:00-03:00"
    assert payload["solo_fecha"] == "2026-11-19"

