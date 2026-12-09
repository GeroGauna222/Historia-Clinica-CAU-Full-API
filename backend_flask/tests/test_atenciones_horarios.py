from datetime import datetime, time
from app.atenciones.horarios import bloques_comunes, huecos_en_grilla, huecos_libres, limite_horario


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


def test_grilla_profesional_sigue_el_ancla_de_la_agenda():
    ahora = datetime(2026, 12, 3, 8, 0)
    bloques = [(datetime(2026, 12, 3, 8, 30), datetime(2026, 12, 3, 12, 0))]
    huecos = huecos_en_grilla(bloques, [], ahora, 40, time(7, 0))
    assert datetime(2026, 12, 3, 8, 30) not in huecos
    assert huecos[0] == datetime(2026, 12, 3, 9, 0)
    assert datetime(2026, 12, 3, 11, 40) not in huecos


def test_bloques_comunes_deja_solo_el_horario_del_equipo():
    manana = [(datetime(2026, 12, 3, 9, 0), datetime(2026, 12, 3, 13, 0))]
    tarde = [(datetime(2026, 12, 3, 11, 0), datetime(2026, 12, 3, 17, 0))]
    assert bloques_comunes([manana, tarde]) == [
        (datetime(2026, 12, 3, 11, 0), datetime(2026, 12, 3, 13, 0))
    ]
    assert bloques_comunes([]) == []
    assert bloques_comunes([manana, []]) == []