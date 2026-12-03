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
    assert huecos == [
        datetime(2026, 12, 3, 9, 30),
        datetime(2026, 12, 3, 10, 30),
    ]