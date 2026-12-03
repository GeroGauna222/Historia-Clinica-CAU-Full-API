from datetime import date, datetime, timedelta


def limite_horario(ahora: datetime) -> datetime:
    return ahora + timedelta(days=28)


def semana_de(dia: date) -> date:
    return dia - timedelta(days=dia.weekday())


def _se_superponen(
    inicio_a: datetime, fin_a: datetime, inicio_b: datetime, fin_b: datetime
) -> bool:
    return inicio_a < fin_b and inicio_b < fin_a


def huecos_libres(
    bloques: list[tuple[datetime, datetime]],
    ocupados: list[tuple[datetime, datetime]],
    ahora: datetime,
    paso_minutos: int,
) -> list[datetime]:
    limite = limite_horario(ahora)
    paso = timedelta(minutes=paso_minutos)
    huecos: list[datetime] = []

    for bloque_inicio, bloque_fin in bloques:
        inicio = bloque_inicio
        while inicio + paso <= bloque_fin:
            fin_turno = inicio + paso
            if (
                inicio >= ahora
                and fin_turno <= limite
                and not any(
                    _se_superponen(inicio, fin_turno, occ_i, occ_f)
                    for occ_i, occ_f in ocupados
                )
            ):
                huecos.append(inicio)
            inicio += paso

    return huecos