from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def test_migracion_crea_solicitudes_y_el_grupo_de_biomecanica():
    sql = (ROOT / "db/migrations/20261203_solicitudes_atencion.sql").read_text(encoding="utf-8")
    assert "CREATE TABLE IF NOT EXISTS solicitudes_atencion" in sql
    assert "visita_token_hash" in sql
    assert "solicitud_atencion_archivos" in sql
    assert "Laboratorio de Rendimiento Humano" in sql
    assert "es_rehabilitacion" in sql


def test_init_tiene_la_misma_tabla():
    sql = (ROOT / "db/init.sql").read_text(encoding="utf-8")
    assert "CREATE TABLE solicitudes_atencion" in sql
    assert "Laboratorio de Rendimiento Humano" in sql