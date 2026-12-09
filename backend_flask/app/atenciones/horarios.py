from datetime import date, datetime, time, timedelta

# La agenda interna arranca a las 07:00 y avanza de a la duración del turno.
ANCLA_PROFESIONAL = time(7, 0)
# Los turnos de grupo se alinean a bloques de 30 minutos desde la medianoche.
ANCLA_GRUPO = time(0, 0)
PASO_GRUPO_MINUTOS = 30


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


def bloques_comunes(
    por_persona: list[list[tuple[datetime, datetime]]],
) -> list[tuple[datetime, datetime]]:
    if not por_persona:
        return []
    comun = list(por_persona[0])
    for otros in por_persona[1:]:
        comun = _intersecar(comun, otros)
    return comun


def huecos_en_grilla(
    bloques: list[tuple[datetime, datetime]],
    ocupados: list[tuple[datetime, datetime]],
    ahora: datetime,
    paso_minutos: int,
    ancla: time,
) -> list[datetime]:
    if paso_minutos <= 0 or not bloques:
        return []
    limite = limite_horario(ahora)
    paso = timedelta(minutes=paso_minutos)
    huecos: list[datetime] = []
    for dia in sorted({inicio.date() for inicio, _fin in bloques}):
        cursor = datetime.combine(dia, ancla)
        while cursor.date() == dia:
            fin = cursor + paso
            if fin.date() != dia:
                break
            if (
                cursor >= ahora
                and fin <= limite
                and _cabe_en_bloque(cursor, fin, bloques)
                and not any(_se_superponen(cursor, fin, occ_i, occ_f) for occ_i, occ_f in ocupados)
            ):
                huecos.append(cursor)
            cursor += paso
    return huecos


def _intersecar(
    unos: list[tuple[datetime, datetime]], otros: list[tuple[datetime, datetime]]
) -> list[tuple[datetime, datetime]]:
    cruce: list[tuple[datetime, datetime]] = []
    for inicio_a, fin_a in unos:
        for inicio_b, fin_b in otros:
            inicio = max(inicio_a, inicio_b)
            fin = min(fin_a, fin_b)
            if inicio < fin:
                cruce.append((inicio, fin))
    return cruce


def _cabe_en_bloque(
    inicio: datetime, fin: datetime, bloques: list[tuple[datetime, datetime]]
) -> bool:
    return any(bloque_inicio <= inicio and fin <= bloque_fin for bloque_inicio, bloque_fin in bloques)