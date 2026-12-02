from datetime import datetime, timedelta, timezone, time
import math

from flask import Blueprint, jsonify, request
from flask_login import current_user, login_required
from flask_mail import Message

from app import mail
from app.database import get_connection
from app.utils.pantalla import anotar_estado_atencion
from app.utils.permisos import requiere_rol

bp_turnos = Blueprint("turnos", __name__)

TZ_ARG = timezone(timedelta(hours=-3))
ROLES_TURNOS = ("director", "profesional", "administrativo", "area")
ROLES_TURNOS_GRUPALES = ("director", "administrativo", "area")


def _puede_gestionar_grupo(cursor, grupo_id, bloquear=False):
    if current_user.rol in ROLES_TURNOS_GRUPALES:
        return True
    if current_user.rol != "profesional":
        return False
    cursor.execute(
        "SELECT puede_gestionar_turnos FROM grupo_miembros WHERE grupo_id=%s AND usuario_id=%s" + (" FOR UPDATE" if bloquear else ""),
        (grupo_id, current_user.id),
    )
    row = cursor.fetchone()
    return bool(row and row.get("puede_gestionar_turnos"))
GROUP_SLOT_MINUTES = 30
WEEKDAY_NAME_TO_INDEX = {
    "lunes": 0,
    "lun": 0,
    "monday": 0,
    "martes": 1,
    "mar": 1,
    "tuesday": 1,
    "miercoles": 2,
    "mie": 2,
    "wednesday": 2,
    "jueves": 3,
    "jue": 3,
    "thursday": 3,
    "viernes": 4,
    "vie": 4,
    "friday": 4,
    "sabado": 5,
    "sab": 5,
    "saturday": 5,
    "domingo": 6,
    "dom": 6,
    "sunday": 6,
}


def _parse_iso_datetime(value):
    if isinstance(value, datetime):
        return value
    if not isinstance(value, str) or not value.strip():
        return None

    raw = value.strip()
    if raw.endswith("Z"):
        raw = raw[:-1] + "+00:00"

    try:
        return datetime.fromisoformat(raw)
    except ValueError:
        pass

    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M", "%Y-%m-%d"):
        try:
            return datetime.strptime(raw, fmt)
        except ValueError:
            continue

    return None


def _normalize_datetime(dt):
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt
    return dt.astimezone(TZ_ARG).replace(tzinfo=None)


def _to_iso_arg(dt):
    if not isinstance(dt, datetime):
        return dt
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=TZ_ARG)
    else:
        dt = dt.astimezone(TZ_ARG)
    return dt.isoformat()


def _to_db_iso(dt):
    return dt.strftime("%Y-%m-%dT%H:%M:%S")


def _ceil_to_slot(inicio_dt, slot_minutes):
    midnight = inicio_dt.replace(hour=0, minute=0, second=0, microsecond=0)
    elapsed = (inicio_dt - midnight).total_seconds()
    slot_seconds = int(slot_minutes) * 60
    if slot_seconds <= 0:
        return inicio_dt.replace(second=0, microsecond=0)
    if elapsed % slot_seconds == 0:
        return inicio_dt

    next_slot = math.floor(elapsed / slot_seconds) + 1
    return midnight + timedelta(seconds=next_slot * slot_seconds)


def _build_ajuste_payload(aplicado, inicio_original, inicio_ajustado, fin_ajustado):
    if not aplicado:
        return None
    return {
        "aplicado": True,
        "inicio_original": _to_db_iso(inicio_original),
        "inicio_ajustado": _to_db_iso(inicio_ajustado),
        "fin_ajustado": _to_db_iso(fin_ajustado),
    }


def _obtener_duracion_turno(usuario_id):
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute("SELECT duracion_turno FROM usuarios WHERE id = %s", (usuario_id,))
        row = cursor.fetchone()
        if row and row.get("duracion_turno"):
            return int(row["duracion_turno"])
    finally:
        cursor.close()
        conn.close()
    return 20


def _alinear_turno_individual(usuario_id, fecha_inicio_raw):
    inicio_original = _normalize_datetime(_parse_iso_datetime(fecha_inicio_raw))
    if not inicio_original:
        return None, None, None, "Formato de fecha invalido"

    duracion = _obtener_duracion_turno(usuario_id)
    # Individual appointments keep the chosen start; only seconds are dropped.
    inicio_ajustado = inicio_original.replace(second=0, microsecond=0)
    fin_ajustado = inicio_ajustado + timedelta(minutes=duracion)
    ajuste = _build_ajuste_payload(inicio_ajustado != inicio_original, inicio_original, inicio_ajustado, fin_ajustado)
    return inicio_ajustado, fin_ajustado, ajuste, None


def _alinear_turno_grupal(fecha_inicio_raw, fecha_fin_raw=None, slot_minutes=GROUP_SLOT_MINUTES):
    inicio_original = _normalize_datetime(_parse_iso_datetime(fecha_inicio_raw))
    if not inicio_original:
        return None, None, None, "Formato de fecha invalido"

    fin_original = _normalize_datetime(_parse_iso_datetime(fecha_fin_raw)) if fecha_fin_raw else None
    if not fin_original or fin_original <= inicio_original:
        fin_original = inicio_original + timedelta(minutes=slot_minutes)

    inicio_ajustado = _ceil_to_slot(inicio_original, slot_minutes)
    duracion = fin_original - inicio_original
    if duracion.total_seconds() <= 0:
        duracion = timedelta(minutes=slot_minutes)
    fin_ajustado = inicio_ajustado + duracion
    ajuste = _build_ajuste_payload(inicio_ajustado != inicio_original, inicio_original, inicio_ajustado, fin_ajustado)
    return inicio_ajustado, fin_ajustado, ajuste, None


def _parse_weekdays(raw_days):
    if not isinstance(raw_days, list) or not raw_days:
        return None, "dias_semana debe ser una lista no vacia"

    days = set()
    for value in raw_days:
        idx = None
        if isinstance(value, int):
            idx = value
        elif isinstance(value, str):
            clean = value.strip().lower()
            if not clean:
                continue
            if clean in WEEKDAY_NAME_TO_INDEX:
                idx = WEEKDAY_NAME_TO_INDEX[clean]
            else:
                try:
                    parsed = int(clean)
                    if 1 <= parsed <= 7:
                        idx = 6 if parsed == 7 else parsed - 1
                    else:
                        idx = parsed
                except ValueError:
                    return None, f"Dia invalido en dias_semana: {value}"
        else:
            return None, f"Dia invalido en dias_semana: {value}"

        if idx is None or idx < 0 or idx > 6:
            return None, f"Dia invalido en dias_semana: {value}"
        days.add(idx)

    if not days:
        return None, "dias_semana debe tener al menos un dia valido"
    return sorted(days), None


def _parse_batch_time(raw_hora, fallback_dt):
    if raw_hora is None or str(raw_hora).strip() == "":
        return fallback_dt.hour, fallback_dt.minute, None

    if not isinstance(raw_hora, str):
        return None, None, "hora invalida"

    hora_txt = raw_hora.strip()
    for fmt in ("%H:%M", "%H:%M:%S"):
        try:
            parsed = datetime.strptime(hora_txt, fmt)
            return parsed.hour, parsed.minute, None
        except ValueError:
            continue
    return None, None, "hora invalida, use formato HH:MM"


def _resolver_duracion_grupal(fecha_inicio_raw, fecha_fin_raw=None, slot_minutes=GROUP_SLOT_MINUTES):
    inicio_dt = _normalize_datetime(_parse_iso_datetime(fecha_inicio_raw))
    if not inicio_dt:
        return None, "Formato de fecha invalido"

    fin_dt = _normalize_datetime(_parse_iso_datetime(fecha_fin_raw)) if fecha_fin_raw else None
    if not fin_dt or fin_dt <= inicio_dt:
        return timedelta(minutes=slot_minutes), None
    return fin_dt - inicio_dt, None


def _generar_fechas_tanda(fecha_inicio_raw, raw_weekdays, cantidad_raw, raw_hora, frecuencia_semanas=1):
    fecha_base = _normalize_datetime(_parse_iso_datetime(fecha_inicio_raw))
    if not fecha_base:
        return None, None, "Formato de fecha invalido"

    try:
        cantidad = int(cantidad_raw)
    except (TypeError, ValueError):
        return None, None, "cantidad invalida"
    if cantidad <= 0 or cantidad > 500:
        return None, None, "cantidad debe estar entre 1 y 500"

    try:
        frecuencia_semanas = int(frecuencia_semanas)
    except (TypeError, ValueError):
        frecuencia_semanas = 1
    if frecuencia_semanas <= 0 or frecuencia_semanas > 52:
        frecuencia_semanas = 1

    weekdays, err = _parse_weekdays(raw_weekdays)
    if err:
        return None, None, err

    hora, minuto, err = _parse_batch_time(raw_hora, fecha_base)
    if err:
        return None, None, err

    fechas = []
    cursor_day = fecha_base.date()
    max_iter = max(366, cantidad * 30 * frecuencia_semanas)
    loops = 0
    base_monday = fecha_base.date() - timedelta(days=fecha_base.date().weekday())
    while len(fechas) < cantidad and loops < max_iter:
        candidate = datetime.combine(cursor_day, time(hour=hora, minute=minuto))
        if candidate.weekday() in weekdays and candidate >= fecha_base:
            candidate_monday = cursor_day - timedelta(days=cursor_day.weekday())
            weeks_diff = (candidate_monday - base_monday).days // 7
            if weeks_diff % frecuencia_semanas == 0:
                fechas.append(candidate)
        cursor_day += timedelta(days=1)
        loops += 1

    if len(fechas) < cantidad:
        return None, None, "No se pudieron generar fechas para la tanda con los parametros indicados"

    return fecha_base, fechas, None


def _limite_anual(fecha):
    try:
        return fecha.replace(year=fecha.year + 1)
    except ValueError:
        return fecha.replace(year=fecha.year + 1, day=28)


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


def _leer_frecuencia_anual(raw):
    if isinstance(raw, bool):
        return None, "frecuencia_semanas debe ser 1, 2, 3 o 4"
    if isinstance(raw, float):
        if not raw.is_integer():
            return None, "frecuencia_semanas debe ser 1, 2, 3 o 4"
        raw = int(raw)
    elif isinstance(raw, str):
        texto = raw.strip()
        if not texto.isdigit():
            return None, "frecuencia_semanas debe ser 1, 2, 3 o 4"
        raw = int(texto)
    else:
        try:
            raw = int(raw)
        except (TypeError, ValueError):
            return None, "frecuencia_semanas invalida"
    if raw not in (1, 2, 3, 4):
        return None, "frecuencia_semanas debe ser 1, 2, 3 o 4"
    return raw, None


def _ids_desde(filas, fecha_inicio):
    momento = fecha_inicio if isinstance(fecha_inicio, datetime) else _parse_iso_datetime(fecha_inicio)
    return [fila["id"] for fila in filas if fila["fecha_inicio"] >= momento]


def _generar_fechas_tanda_anual(fecha_inicio_raw, raw_weekdays, raw_hora, frecuencia_semanas=1):
    fecha_base = _normalize_datetime(_parse_iso_datetime(fecha_inicio_raw))
    if not fecha_base:
        return None, None, "Formato de fecha invalido"

    if not isinstance(raw_hora, str) or not raw_hora.strip():
        return None, None, "hora es obligatoria"
    frecuencia_semanas, err_frecuencia = _leer_frecuencia_anual(frecuencia_semanas)
    if err_frecuencia:
        return None, None, err_frecuencia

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


def medico_disponible(usuario_id, fecha_inicio, fecha_fin, turno_excluir_id=None, permitir_solape=False):
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)

    cursor.execute("SELECT rol FROM usuarios WHERE id = %s", (usuario_id,))
    user_data = cursor.fetchone()
    es_area = user_data and user_data["rol"] == "area"

    inicio = datetime.fromisoformat(fecha_inicio)
    fin = datetime.fromisoformat(fecha_fin)
    hora_ini = inicio.strftime("%H:%M:%S")
    hora_fin = fin.strftime("%H:%M:%S")

    dia_semana = inicio.strftime("%A")
    dias = {
        "Monday": "Lunes",
        "Tuesday": "Martes",
        "Wednesday": "Miercoles",
        "Thursday": "Jueves",
        "Friday": "Viernes",
        "Saturday": "Sabado",
        "Sunday": "Domingo",
    }
    dia_es = dias.get(dia_semana, "Lunes")

    cursor.execute(
        """
        SELECT 1 FROM disponibilidades
        WHERE usuario_id = %s
        AND dia_semana = %s
        AND %s >= hora_inicio
        AND %s <= hora_fin
        AND activo = 1
    """,
        (usuario_id, dia_es, hora_ini, hora_fin),
    )
    disponible = cursor.fetchone()

    cursor.execute(
        """
        SELECT 1 FROM ausencias
        WHERE usuario_id = %s
        AND fecha_inicio < %s
        AND fecha_fin > %s
    """,
        (usuario_id, fecha_fin, fecha_inicio),
    )
    ausente = cursor.fetchone()

    ocupado = None
    if not es_area and not permitir_solape:
        params = [usuario_id, fecha_fin, fecha_inicio, fecha_inicio, fecha_fin]
        query = """
           SELECT 1 FROM turnos
            WHERE usuario_id = %s
            AND (
                (fecha_inicio < %s AND fecha_fin > %s)
                OR
                (fecha_inicio < %s AND fecha_fin > %s)
            )
        """
        if turno_excluir_id is not None:
            query += " AND id <> %s"
            params.append(turno_excluir_id)
        cursor.execute(query, tuple(params))
        ocupado = cursor.fetchone()

    cursor.close()
    conn.close()
    return bool(disponible) and not ausente and not ocupado


@bp_turnos.route("/api/agenda/sujetos", methods=["GET"])
@login_required
def agenda_sujetos():
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        if current_user.rol in ["director", "administrativo"]:
            cursor.execute(
                """
                SELECT id, nombre, username, rol, duracion_turno
                FROM usuarios
                WHERE activo = 1
                ORDER BY nombre ASC
            """
            )
            sujetos = cursor.fetchall()
        else:
            cursor.execute(
                """
                SELECT id, nombre, username, rol, duracion_turno
                FROM usuarios
                WHERE id = %s AND activo = 1
            """,
                (current_user.id,),
            )
            sujetos = cursor.fetchall()
        return jsonify(sujetos)
    finally:
        cursor.close()
        conn.close()


@bp_turnos.route("/api/turnos", methods=["GET", "POST"])
@login_required
@requiere_rol(*ROLES_TURNOS)
def api_turnos():
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)

    if request.method == "GET":
        if current_user.rol in ["profesional", "area"]:
            cursor.execute(
                """
                SELECT t.id, t.paciente_id, t.fecha_inicio, t.fecha_fin, t.motivo, t.observaciones, t.ausencia, t.estado_asistencia, t.es_sobreturno,
                       t.atencion_inicio, t.atencion_fin, NOW() AS ahora_db,
                       TRIM(CONCAT(COALESCE(p.nombre, ''), ' ', COALESCE(p.apellido, ''))) AS paciente, p.dni, p.cobertura, p.nro_certificado, u.nombre AS profesional
                FROM turnos t
                JOIN pacientes p ON t.paciente_id = p.id
                JOIN usuarios u ON t.usuario_id = u.id
                WHERE t.usuario_id = %s
                ORDER BY t.fecha_inicio ASC
            """,
                (current_user.id,),
            )
        else:
            cursor.execute(
                """
                SELECT t.id, t.paciente_id, t.fecha_inicio, t.fecha_fin, t.motivo, t.observaciones, t.ausencia, t.estado_asistencia, t.es_sobreturno,
                       t.atencion_inicio, t.atencion_fin, NOW() AS ahora_db,
                       TRIM(CONCAT(COALESCE(p.nombre, ''), ' ', COALESCE(p.apellido, ''))) AS paciente, p.dni, p.cobertura, p.nro_certificado, u.nombre AS profesional
                FROM turnos t
                JOIN pacientes p ON t.paciente_id = p.id
                JOIN usuarios u ON t.usuario_id = u.id
                ORDER BY t.fecha_inicio ASC
            """
            )

        turnos = cursor.fetchall()
        anotar_estado_atencion(turnos)
        cursor.close()
        conn.close()

        eventos = [
            {
                "id": t["id"],
                "paciente": t["paciente"],
                "dni": t["dni"],
                "cobertura": t.get("cobertura"),
                "nro_certificado": t.get("nro_certificado"),
                "nro_cobertura": t.get("nro_certificado"),
                "start": t["fecha_inicio"].replace(tzinfo=TZ_ARG).isoformat(),
                "end": t["fecha_fin"].replace(tzinfo=TZ_ARG).isoformat(),
                "description": t["motivo"],
                "observaciones": t["observaciones"],
                "ausencia": t["ausencia"],
                "estado_asistencia": t.get("estado_asistencia") or "programado",
                "es_sobreturno": bool(t.get("es_sobreturno", 0)),
                "estado_atencion": t.get("estado_atencion"),
                "paciente_id": t["paciente_id"],
                "profesional": t["profesional"],
            }
            for t in turnos
        ]
        return jsonify(eventos)

    data = request.get_json(silent=True) or {}
    if not data:
        return jsonify({"error": "Faltan datos"}), 400

    paciente_id = data.get("paciente_id")
    usuario_id = data.get("usuario_id")
    fecha_inicio_raw = data.get("fecha_inicio")
    motivo = data.get("motivo")
    observaciones = data.get("observaciones")
    es_sobreturno = bool(data.get("es_sobreturno", False))

    if not (paciente_id and usuario_id and fecha_inicio_raw):
        return jsonify({"error": "Campos obligatorios faltantes"}), 400

    try:
        usuario_id = int(usuario_id)
    except (TypeError, ValueError):
        return jsonify({"error": "usuario_id invalido"}), 400

    if current_user.rol == "profesional" and usuario_id != current_user.id:
        return jsonify({"error": "No puede asignar turnos a otros profesionales"}), 403

    if current_user.rol == "profesional" and es_sobreturno:
        return jsonify({"error": "Los profesionales no pueden crear sobreturnos"}), 403

    fecha_inicio_dt, fecha_fin_dt, ajuste, err = _alinear_turno_individual(usuario_id, fecha_inicio_raw)
    if err:
        return jsonify({"error": err}), 400

    fecha_inicio = _to_db_iso(fecha_inicio_dt)
    fecha_fin = _to_db_iso(fecha_fin_dt)

    try:
        if current_user.rol in ["administrativo", "area"] and not es_sobreturno:
            cursor.execute(
                """
                SELECT 1 FROM turnos
                WHERE usuario_id = %s
                  AND (fecha_inicio < %s AND fecha_fin > %s)
                LIMIT 1
                """,
                (usuario_id, fecha_fin, fecha_inicio),
            )
            if cursor.fetchone():
                es_sobreturno = True

        if not medico_disponible(
            usuario_id,
            fecha_inicio,
            fecha_fin,
            permitir_solape=es_sobreturno or current_user.rol in ["administrativo", "area"],
        ):
            return jsonify({"error": "El profesional no esta disponible en esa fecha u horario"}), 400

        cursor.execute(
            """
            INSERT INTO turnos (paciente_id, usuario_id, fecha_inicio, fecha_fin, motivo, observaciones, es_sobreturno, creado_por, creado_en)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
        """,
            (paciente_id, usuario_id, fecha_inicio, fecha_fin, motivo, observaciones, 1 if es_sobreturno else 0, current_user.id, datetime.now()),
        )
        conn.commit()

        cursor.execute("SELECT email, nombre, apellido FROM pacientes WHERE id = %s", (paciente_id,))
        paciente = cursor.fetchone()
        cursor.execute("SELECT nombre FROM usuarios WHERE id = %s", (usuario_id,))
        profesional = cursor.fetchone()

        if paciente and paciente.get("email"):
            try:
                fecha_legible = fecha_inicio_dt.strftime("%d/%m/%Y")
                hora_legible = fecha_inicio_dt.strftime("%H:%M")
                msg = Message(
                    subject="Confirmacion de turno medico",
                    recipients=[paciente["email"]],
                    body=(
                        f"Estimado {paciente['nombre']} {paciente['apellido']},\n\n"
                        "Le confirmamos que su turno ha sido agendado correctamente.\n\n"
                        f"Profesional: {profesional['nombre']}\n"
                        f"Fecha: {fecha_legible}\n"
                        f"Hora: {hora_legible} hs\n"
                        f"Motivo: {motivo or ''}\n"
                    ),
                )
                mail.send(msg)
            except Exception as mail_error:
                print("Error enviando mail:", mail_error)

        payload = {"message": "Turno creado correctamente."}
        if ajuste:
            payload["ajuste_horario"] = ajuste
        return jsonify(payload), 201
    except Exception as e:
        conn.rollback()
        return jsonify({"error": str(e)}), 500
    finally:
        cursor.close()
        conn.close()


@bp_turnos.route("/api/turnos/<int:id>", methods=["DELETE"])
@login_required
@requiere_rol(*ROLES_TURNOS)
def eliminar_turno(id):
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)

    cursor.execute(
        """
        SELECT t.usuario_id, t.paciente_id, t.fecha_inicio, t.fecha_fin, u.nombre AS profesional
        FROM turnos t
        JOIN usuarios u ON u.id = t.usuario_id
        WHERE t.id = %s
    """,
        (id,),
    )
    turno = cursor.fetchone()

    if not turno:
        cursor.close()
        conn.close()
        return jsonify({"error": "Turno no encontrado"}), 404

    if current_user.rol == "profesional" and turno["usuario_id"] != current_user.id:
        cursor.close()
        conn.close()
        return jsonify({"error": "No autorizado"}), 403

    cursor.execute("SELECT nombre, apellido, email FROM pacientes WHERE id=%s", (turno["paciente_id"],))
    paciente = cursor.fetchone()
    cursor.execute("DELETE FROM turnos WHERE id=%s", (id,))
    conn.commit()

    if paciente and paciente.get("email"):
        try:
            fecha_dt = turno["fecha_inicio"].replace(tzinfo=TZ_ARG)
            fecha_legible = fecha_dt.strftime("%d/%m/%Y")
            hora_legible = fecha_dt.strftime("%H:%M")
            msg = Message(
                subject="Cancelacion de turno medico",
                recipients=[paciente["email"]],
                body=(
                    f"Estimado {paciente['nombre']} {paciente['apellido']},\n\n"
                    "Le informamos que su turno ha sido cancelado.\n\n"
                    f"Profesional: {turno['profesional']}\n"
                    f"Fecha: {fecha_legible}\n"
                    f"Hora: {hora_legible} hs\n"
                ),
            )
            mail.send(msg)
        except Exception as e:
            print("Error enviando mail de cancelacion:", e)

    cursor.close()
    conn.close()
    return jsonify({"message": "Turno eliminado correctamente"})


@bp_turnos.route("/api/turnos/<int:id>", methods=["PUT"])
@login_required
@requiere_rol(*ROLES_TURNOS)
def editar_turno(id):
    data = request.get_json(silent=True) or {}
    if not data:
        return jsonify({"error": "Faltan datos"}), 400

    conn = get_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute("SELECT usuario_id, fecha_inicio, fecha_fin, motivo, observaciones, es_sobreturno FROM turnos WHERE id=%s", (id,))
        turno = cursor.fetchone()

        if not turno:
            return jsonify({"error": "Turno no encontrado"}), 404

        if current_user.rol == "profesional" and turno["usuario_id"] != current_user.id:
            return jsonify({"error": "No autorizado"}), 403

        if current_user.rol == "profesional" and data.get("es_sobreturno"):
            return jsonify({"error": "Los profesionales no pueden asignar sobreturnos"}), 403

        fecha_inicio_raw = data.get("fecha_inicio") or data.get("fecha")
        if not fecha_inicio_raw:
            fecha_inicio_raw = turno["fecha_inicio"].strftime("%Y-%m-%dT%H:%M:%S")

        inicio_dt, fin_dt, ajuste, err = _alinear_turno_individual(turno["usuario_id"], fecha_inicio_raw)
        if err:
            return jsonify({"error": err}), 400

        fecha_inicio = _to_db_iso(inicio_dt)
        fecha_fin = _to_db_iso(fin_dt)
        motivo = data.get("motivo", turno.get("motivo"))
        observaciones = data.get("observaciones", turno.get("observaciones"))

        cursor.execute(
            """
            SELECT 1 FROM turnos
            WHERE usuario_id = %s
              AND id <> %s
              AND (fecha_inicio < %s AND fecha_fin > %s)
            LIMIT 1
            """,
            (turno["usuario_id"], id, fecha_fin, fecha_inicio),
        )
        hay_solape = bool(cursor.fetchone())

        if hay_solape:
            if current_user.rol == "profesional":
                return jsonify({"error": "El profesional no esta disponible en esa fecha u horario"}), 400
            es_sobreturno = 1
        elif "es_sobreturno" in data:
            es_sobreturno = 1 if data.get("es_sobreturno") else 0
        else:
            es_sobreturno = turno.get("es_sobreturno", 0)

        if not medico_disponible(
            turno["usuario_id"],
            fecha_inicio,
            fecha_fin,
            turno_excluir_id=id,
            permitir_solape=bool(es_sobreturno) or current_user.rol in ["administrativo", "area"],
        ):
            return jsonify({"error": "El profesional no esta disponible en esa fecha u horario"}), 400

        cursor.execute(
            """
            UPDATE turnos
            SET fecha_inicio=%s, fecha_fin=%s, motivo=%s, observaciones=%s, es_sobreturno=%s
            WHERE id=%s
        """,
            (fecha_inicio, fecha_fin, motivo, observaciones, es_sobreturno, id),
        )
        # Solo se compara el inicio: fecha_fin se recalcula con la duracion actual del profesional,
        # asi que editar otro campo no debe borrar una atencion en curso si esa duracion cambio.
        if _to_db_iso(turno["fecha_inicio"]) != fecha_inicio:
            cambio_dia = turno["fecha_inicio"].date() != inicio_dt.date()
            _limpiar_atencion(cursor, "turnos", id, volver_a_programado=cambio_dia)
        conn.commit()

        payload = {"message": "Turno actualizado correctamente."}
        if ajuste:
            payload["ajuste_horario"] = ajuste
        return jsonify(payload)
    except Exception:
        conn.rollback()
        raise
    finally:
        cursor.close()
        conn.close()


@bp_turnos.route("/api/turnos/tanda", methods=["POST"])
@login_required
@requiere_rol(*ROLES_TURNOS)
def crear_turnos_tanda():
    conn = None
    cursor = None
    try:
        data = request.get_json(silent=True) or {}
        paciente_id = data.get("paciente_id")
        usuario_id = data.get("usuario_id")
        motivo = data.get("motivo", "")
        observaciones = data.get("observaciones")
        
        fecha_raw = data.get("fecha")
        if not fecha_raw:
            return jsonify({"error": "Falta fecha de inicio"}), 400
        fecha_inicial = datetime.fromisoformat(fecha_raw)
        
        cantidad = int(data.get("cantidad", 1))
        dias_semana = data.get("dias_semana", [])
        frecuencia_semanas = int(data.get("frecuencia_semanas", 1))
        if frecuencia_semanas <= 0:
            frecuencia_semanas = 1

        if not (paciente_id and usuario_id and fecha_inicial and dias_semana):
            return jsonify({"error": "Faltan datos requeridos"}), 400

        if current_user.rol == "profesional" and usuario_id != current_user.id:
            return jsonify({"error": "No puede asignar turnos a otros profesionales"}), 403

        conn = get_connection()
        cursor = conn.cursor(dictionary=True)

        cursor.execute("SELECT duracion_turno FROM usuarios WHERE id=%s", (usuario_id,))
        profesional = cursor.fetchone()
        if not profesional or not profesional["duracion_turno"]:
            return jsonify({"error": "El profesional no tiene duracion de turno configurada"}), 400

        dur = profesional["duracion_turno"]
        dias_map = {"Lunes": 0, "Martes": 1, "Miercoles": 2, "Jueves": 3, "Viernes": 4, "Sabado": 5, "Domingo": 6}
        dias_indices = [dias_map[d] for d in dias_semana if d in dias_map]
        if not dias_indices:
            return jsonify({"error": "dias_semana invalido o vacio"}), 400

        turnos_creados = 0
        fecha_actual = fecha_inicial
        base_monday = fecha_inicial.date() - timedelta(days=fecha_inicial.weekday())
        
        max_iter = max(366, cantidad * 30 * frecuencia_semanas)
        loops = 0

        while turnos_creados < cantidad and loops < max_iter:
            candidate_monday = fecha_actual.date() - timedelta(days=fecha_actual.weekday())
            weeks_diff = (candidate_monday - base_monday).days // 7
            
            if weeks_diff % frecuencia_semanas == 0 and fecha_actual.weekday() in dias_indices:
                fecha_fin = fecha_actual + timedelta(minutes=dur)
                if not medico_disponible(
                    usuario_id,
                    fecha_actual.isoformat(),
                    fecha_fin.isoformat(),
                    permitir_solape=current_user.rol in ["administrativo", "area"],
                ):
                    fecha_actual += timedelta(days=1)
                    loops += 1
                    continue
                cursor.execute(
                    """
                    INSERT INTO turnos (paciente_id, usuario_id, fecha_inicio, fecha_fin, motivo, observaciones, creado_por, creado_en)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                """,
                    (paciente_id, usuario_id, fecha_actual, fecha_fin, motivo, observaciones, current_user.id, datetime.now()),
                )
                turnos_creados += 1
            fecha_actual += timedelta(days=1)
            loops += 1

        conn.commit()
        return jsonify({"message": f"Se crearon {turnos_creados} turnos correctamente."}), 201
    except Exception as e:
        if conn:
            conn.rollback()
        print("Error al crear tanda de turnos:", e)
        return jsonify({"error": "Error al crear tanda de turnos"}), 500
    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()


@bp_turnos.route("/api/turnos/profesional/<int:usuario_id>", methods=["GET"])
@login_required
def turnos_profesional(usuario_id):
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)

    cursor.execute(
        """
        SELECT
            t.id,
            t.paciente_id AS paciente_id,
            t.fecha_inicio,
            t.fecha_fin,
            t.motivo,
            t.ausencia,
            t.estado_asistencia,
            t.es_sobreturno,
            TRIM(CONCAT(COALESCE(p.nombre, ''), ' ', COALESCE(p.apellido, ''))) AS paciente,
            p.dni,
            p.cobertura,
            p.nro_certificado,
            u.nombre AS profesional,
            '#007AFF' AS color
        FROM turnos t
        JOIN pacientes p ON t.paciente_id = p.id
        JOIN usuarios u ON t.usuario_id = u.id
        WHERE u.id = %s
    """,
        (usuario_id,),
    )
    individuales = cursor.fetchall()

    cursor.execute("SELECT grupo_id FROM grupo_miembros WHERE usuario_id = %s", (usuario_id,))
    grupos = [g["grupo_id"] for g in cursor.fetchall()]

    grupales = []
    if grupos:
        placeholders = ",".join(["%s"] * len(grupos))
        cursor.execute(
            f"""
            SELECT
                t.id,
                t.paciente_id AS paciente_id,
                t.fecha_inicio,
                t.fecha_fin,
                t.motivo,
                t.ausencia,
                t.estado_asistencia,
                0 AS es_sobreturno,
                TRIM(CONCAT(COALESCE(p.nombre, ''), ' ', COALESCE(p.apellido, ''))) AS paciente,
                p.dni,
                p.cobertura,
                p.nro_certificado,
                u.nombre AS profesional,
                gp.color
            FROM turnos t
            JOIN pacientes p ON t.paciente_id = p.id
            JOIN usuarios u ON t.usuario_id = u.id
            JOIN grupo_miembros gm ON gm.usuario_id = u.id
            JOIN grupos_profesionales gp ON gp.id = gm.grupo_id
            WHERE gm.grupo_id IN ({placeholders})
        """,
            tuple(grupos),
        )
        grupales = cursor.fetchall()

    cursor.close()
    conn.close()

    def to_event(t):
        return {
            "id": t["id"],
            "title": f"{t['paciente']} ({t['profesional']})",
            "start": t["fecha_inicio"].replace(tzinfo=TZ_ARG).isoformat(),
            "end": t["fecha_fin"].replace(tzinfo=TZ_ARG).isoformat(),
            "paciente": t["paciente"],
            "dni": t["dni"],
            "cobertura": t.get("cobertura"),
            "nro_certificado": t.get("nro_certificado"),
            "nro_cobertura": t.get("nro_certificado"),
            "profesional": t["profesional"],
            "description": t["motivo"],
            "ausencia": t["ausencia"],
            "estado_asistencia": t.get("estado_asistencia") or "programado",
            "es_sobreturno": bool(t.get("es_sobreturno", 0)),
            "paciente_id": t["paciente_id"],
            "backgroundColor": t["color"],
            "borderColor": t["color"],
        }

    return jsonify([to_event(t) for t in individuales] + [to_event(t) for t in grupales])


@bp_turnos.route("/api/turnos/profesional/completo", methods=["GET"])
@login_required
def turnos_profesional_completo():
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)
    requested_user_id = request.args.get("usuario_id")
    es_operador = current_user.rol in ["director", "administrativo", "area"]

    target_user_id = None
    if current_user.rol == "profesional":
        target_user_id = current_user.id
    elif es_operador and requested_user_id:
        try:
            target_user_id = int(requested_user_id)
        except (TypeError, ValueError):
            cursor.close()
            conn.close()
            return jsonify({"error": "usuario_id invalido"}), 400
    elif current_user.rol in ["administrativo", "area"] and not requested_user_id:
        target_user_id = current_user.id

    if target_user_id is None and current_user.rol == "director":
        cursor.execute(
            """
            SELECT
                t.id,
                t.paciente_id AS paciente_id,
                t.fecha_inicio AS start,
                t.fecha_fin AS end,
                TRIM(CONCAT(COALESCE(p.nombre, ''), ' ', COALESCE(p.apellido, ''))) AS paciente,
                p.dni,
                p.cobertura,
                p.nro_certificado,
                u.nombre AS profesional,
                t.motivo AS description,
                t.observaciones,
                t.ausencia,
                t.estado_asistencia,
                t.es_sobreturno,
                uc.nombre AS creado_por_nombre,
                t.creado_en,
                '#1976D2' AS color,
                'individual' AS tipo,
                NULL AS grupo_id,
                NULL AS grupo_nombre,
                1 AS editable
            FROM turnos t
            JOIN pacientes p ON p.id = t.paciente_id
            JOIN usuarios u ON u.id = t.usuario_id
            LEFT JOIN usuarios uc ON uc.id = t.creado_por
            ORDER BY t.fecha_inicio ASC
        """
        )
        individuales = cursor.fetchall()

        cursor.execute(
            """
            SELECT
                tg.id,
                tg.paciente_id AS paciente_id,
                tg.fecha_inicio AS start,
                tg.fecha_fin AS end,
                TRIM(CONCAT(COALESCE(p.nombre, ''), ' ', COALESCE(p.apellido, ''))) AS paciente,
                p.dni,
                p.cobertura,
                p.nro_certificado,
                CONCAT('Grupo: ', gp.nombre) AS profesional,
                tg.motivo AS description,
                tg.observaciones,
                tg.ausencia,
                tg.estado_asistencia,
                0 AS es_sobreturno,
                ucg.nombre AS creado_por_nombre,
                tg.creado_en,
                gp.color AS color,
                'grupal' AS tipo,
                gp.id AS grupo_id,
                gp.nombre AS grupo_nombre,
                0 AS editable
            FROM turnos_grupales tg
            JOIN grupos_profesionales gp ON gp.id = tg.grupo_id
            JOIN pacientes p ON p.id = tg.paciente_id
            LEFT JOIN usuarios ucg ON ucg.id = tg.creado_por
            ORDER BY tg.fecha_inicio ASC
        """
        )
        grupales = cursor.fetchall()
        capacidades = {
            grupo_id: _puede_gestionar_grupo(cursor, grupo_id)
            for grupo_id in {row.get("grupo_id") for row in grupales}
        }

        cursor.close()
        conn.close()

        eventos = []
        for t in individuales:
            t["start"] = _to_iso_arg(t["start"])
            t["end"] = _to_iso_arg(t["end"])
            t["creado_en"] = _to_iso_arg(t["creado_en"])
            t["turnoId"] = t["id"]
            t["es_sobreturno"] = bool(t.get("es_sobreturno", 0))
            eventos.append(t)

        for g in grupales:
            g["editable"] = capacidades.get(g["grupo_id"], False)
            g["puede_gestionar_turnos_grupales"] = g["editable"]
            g["start"] = _to_iso_arg(g["start"])
            g["end"] = _to_iso_arg(g["end"])
            g["creado_en"] = _to_iso_arg(g["creado_en"])
            g["turnoId"] = g["id"]
            g["id"] = f"grupal-{g['id']}"
            g["es_sobreturno"] = False
            eventos.append(g)

        eventos.sort(key=lambda x: x.get("start") or "")
        return jsonify(eventos)

    cursor.execute(
        """
        SELECT
            t.id,
            t.paciente_id AS paciente_id,
            t.fecha_inicio AS start,
            t.fecha_fin AS end,
            TRIM(CONCAT(COALESCE(p.nombre, ''), ' ', COALESCE(p.apellido, ''))) AS paciente,
            p.dni,
            p.cobertura,
            p.nro_certificado,
            u.nombre AS profesional,
            t.motivo AS description,
            t.observaciones,
            t.ausencia,
            t.estado_asistencia,
            t.es_sobreturno,
            uc.nombre AS creado_por_nombre,
            t.creado_en,
            '#1976D2' AS color,
            'individual' AS tipo,
            NULL AS grupo_id,
            NULL AS grupo_nombre,
            1 AS editable
        FROM turnos t
        JOIN pacientes p ON p.id = t.paciente_id
        JOIN usuarios u ON u.id = t.usuario_id
        LEFT JOIN usuarios uc ON uc.id = t.creado_por
        WHERE t.usuario_id = %s
        ORDER BY t.fecha_inicio ASC
    """,
        (target_user_id,),
    )
    individuales = cursor.fetchall()

    cursor.execute(
        """
        SELECT
            tg.id,
            tg.paciente_id AS paciente_id,
            tg.fecha_inicio AS start,
            tg.fecha_fin AS end,
            TRIM(CONCAT(COALESCE(p.nombre, ''), ' ', COALESCE(p.apellido, ''))) AS paciente,
            p.dni,
            p.cobertura,
            p.nro_certificado,
            CONCAT('Grupo: ', gp.nombre) AS profesional,
            tg.motivo AS description,
            tg.observaciones,
            tg.ausencia,
            tg.estado_asistencia,
            0 AS es_sobreturno,
            ucg.nombre AS creado_por_nombre,
            tg.creado_en,
            gp.color AS color,
            'grupal' AS tipo,
            gp.id AS grupo_id,
            gp.nombre AS grupo_nombre,
            0 AS editable
        FROM turnos_grupales tg
        JOIN grupos_profesionales gp ON gp.id = tg.grupo_id
        JOIN grupo_miembros gm ON gm.grupo_id = tg.grupo_id
        JOIN pacientes p ON p.id = tg.paciente_id
        LEFT JOIN usuarios ucg ON ucg.id = tg.creado_por
        WHERE gm.usuario_id = %s
        ORDER BY tg.fecha_inicio ASC
    """,
        (target_user_id,),
    )
    grupales_proyectados = cursor.fetchall()
    capacidades = {
        grupo_id: _puede_gestionar_grupo(cursor, grupo_id)
        for grupo_id in {row["grupo_id"] for row in grupales_proyectados}
    }

    cursor.close()
    conn.close()

    eventos = []
    for t in individuales:
        t["start"] = _to_iso_arg(t["start"])
        t["end"] = _to_iso_arg(t["end"])
        t["creado_en"] = _to_iso_arg(t["creado_en"])
        t["turnoId"] = t["id"]
        t["es_sobreturno"] = bool(t.get("es_sobreturno", 0))
        eventos.append(t)

    for g in grupales_proyectados:
        g["editable"] = capacidades.get(g["grupo_id"], False)
        g["puede_gestionar_turnos_grupales"] = g["editable"]
        g["start"] = _to_iso_arg(g["start"])
        g["end"] = _to_iso_arg(g["end"])
        g["creado_en"] = _to_iso_arg(g["creado_en"])
        g["turnoId"] = g["id"]
        g["id"] = f"grupal-{g['id']}"
        g["es_sobreturno"] = False
        eventos.append(g)
    return jsonify(eventos)


@bp_turnos.route("/api/turnos/grupo/<int:grupo_id>", methods=["GET"])
@login_required
def turnos_por_grupo(grupo_id):
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)

    cursor.execute(
        """
        SELECT
            t.id,
            t.paciente_id,
            t.fecha_inicio AS start,
            t.fecha_fin AS end,
            t.motivo AS description,
            t.observaciones,
            t.ausencia,
            t.estado_asistencia,
            uc.nombre AS creado_por_nombre,
            t.creado_en,
            TRIM(CONCAT(COALESCE(p.nombre, ''), ' ', COALESCE(p.apellido, ''))) AS paciente,
            p.dni,
            p.cobertura,
            p.nro_certificado,
            u.nombre AS profesional,
            gp.color
        FROM grupo_miembros gm
        JOIN turnos t ON gm.usuario_id = t.usuario_id
        JOIN pacientes p ON p.id = t.paciente_id
        JOIN usuarios u ON u.id = t.usuario_id
        JOIN grupos_profesionales gp ON gp.id = gm.grupo_id
        LEFT JOIN usuarios uc ON uc.id = t.creado_por
        WHERE gm.grupo_id = %s
        ORDER BY t.fecha_inicio ASC
    """,
        (grupo_id,),
    )
    turnos = cursor.fetchall()
    cursor.close()
    conn.close()

    return jsonify(
        [
            {
                "id": t["id"],
                "paciente": t["paciente"],
                "dni": t["dni"],
                "cobertura": t.get("cobertura"),
                "nro_certificado": t.get("nro_certificado"),
                "nro_cobertura": t.get("nro_certificado"),
                "profesional": t["profesional"],
                "description": t["description"],
                "observaciones": t["observaciones"],
                "ausencia": t["ausencia"],
                "estado_asistencia": t.get("estado_asistencia") or "programado",
                "creado_por_nombre": t["creado_por_nombre"],
                "creado_en": _to_iso_arg(t["creado_en"]),
                "paciente_id": t["paciente_id"],
                "start": _to_iso_arg(t["start"]),
                "end": _to_iso_arg(t["end"]),
                "color": t["color"],
            }
            for t in turnos
        ]
    )


@bp_turnos.route("/api/turnos/grupales", methods=["GET"])
@login_required
def listar_turnos_grupales():
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)
    grupo_id = request.args.get("grupo_id")
    solo_rehab = str(request.args.get("solo_rehabilitacion", "0")).lower() in {"1", "true", "yes", "on"}

    where = []
    params = []
    if grupo_id:
        where.append("tg.grupo_id = %s")
        params.append(grupo_id)
    if solo_rehab:
        where.append("gp.es_rehabilitacion = 1")

    where_sql = f"WHERE {' AND '.join(where)}" if where else ""
    cursor.execute(
        f"""
        SELECT
            tg.id,
            tg.grupo_id,
            gp.nombre AS grupo_nombre,
            gp.color,
            gp.es_rehabilitacion,
            tg.paciente_id,
            TRIM(CONCAT(COALESCE(p.nombre, ''), ' ', COALESCE(p.apellido, ''))) AS paciente,
            p.dni,
            p.cobertura,
            p.nro_certificado,
            tg.fecha_inicio,
            tg.fecha_fin,
            tg.motivo,
            tg.creado_por,
            tg.observaciones,
            tg.ausencia,
            tg.estado_asistencia,
            tg.atencion_inicio,
            tg.atencion_fin,
            NOW() AS ahora_db,
            ucg.nombre AS creado_por_nombre,
            tg.creado_en
        FROM turnos_grupales tg
        JOIN grupos_profesionales gp ON gp.id = tg.grupo_id
        JOIN pacientes p ON p.id = tg.paciente_id
        LEFT JOIN usuarios ucg ON ucg.id = tg.creado_por
        {where_sql}
        ORDER BY tg.fecha_inicio ASC
    """,
        tuple(params),
    )

    rows = cursor.fetchall()
    anotar_estado_atencion(rows, grupal=True)
    capacidades = {
        grupo_id: _puede_gestionar_grupo(cursor, grupo_id)
        for grupo_id in {row["grupo_id"] for row in rows}
    }
    cursor.close()
    conn.close()

    payload = []
    for row in rows:
        payload.append(
            {
                "id": row["id"],
                "grupo_id": row["grupo_id"],
                "grupo_nombre": row["grupo_nombre"],
                "color": row["color"],
                "es_rehabilitacion": bool(row["es_rehabilitacion"]),
                "paciente_id": row["paciente_id"],
                "paciente": row["paciente"],
                "dni": row["dni"],
                "cobertura": row.get("cobertura"),
                "nro_certificado": row.get("nro_certificado"),
                "nro_cobertura": row.get("nro_certificado"),
                "start": _to_iso_arg(row["fecha_inicio"]),
                "end": _to_iso_arg(row["fecha_fin"]),
                "description": row["motivo"],
                "observaciones": row["observaciones"],
                "ausencia": row["ausencia"],
                "estado_asistencia": row.get("estado_asistencia") or "programado",
                "estado_atencion": row.get("estado_atencion"),
                "creado_por_nombre": row["creado_por_nombre"],
                "creado_en": _to_iso_arg(row["creado_en"]),
                "tipo": "grupal",
                "editable": capacidades.get(row["grupo_id"], current_user.rol in ROLES_TURNOS_GRUPALES),
                "puede_gestionar_turnos_grupales": capacidades.get(row["grupo_id"], current_user.rol in ROLES_TURNOS_GRUPALES),
            }
        )
    return jsonify(payload)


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
            "limite": _limite_anual(_base.date()),
            "motivo": linea.get("motivo") or "",
            "observaciones": linea.get("observaciones"),
        })

    grupos_objetivo = {item["grupo_id"] for item in preparadas}
    if current_user.rol == "profesional" and len(grupos_objetivo) != 1:
        return jsonify({"error": "Un profesional debe crear la tanda anual para un solo grupo"}), 403

    conn = get_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        iniciar = getattr(conn, "start_transaction", None)
        if iniciar:
            iniciar()
        if current_user.rol == "profesional":
            if not _puede_gestionar_grupo(cursor, next(iter(grupos_objetivo)), bloquear=True):
                conn.rollback()
                return jsonify({"error": "No autorizado para gestionar turnos grupales en este grupo"}), 403
        cursor.execute("SELECT id FROM pacientes WHERE id = %s FOR UPDATE", (paciente_id,))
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
                if inicio.date() >= preparada["limite"]:
                    continue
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
            if not any(cita["linea"] == preparada["linea"] for cita in citas):
                conn.rollback()
                return jsonify({"error": "No se pudieron generar fechas para la tanda anual", "linea": preparada["linea"]}), 400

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


@bp_turnos.route("/api/turnos/grupales", methods=["POST"])
@login_required
@requiere_rol(*ROLES_TURNOS)
def crear_turno_grupal():
    data = request.get_json(silent=True) or {}
    modo = str(data.get("modo", "simple")).strip().lower()
    if modo == "tanda_anual":
        return _crear_tanda_anual(data)
    grupo_id = data.get("grupo_id")
    paciente_id = data.get("paciente_id")
    fecha_inicio = data.get("fecha_inicio")
    fecha_fin = data.get("fecha_fin")
    motivo = data.get("motivo", "")
    observaciones = data.get("observaciones")
    en_tanda_flag = str(data.get("en_tanda", "0")).strip().lower() in {"1", "true", "yes", "on"}
    es_tanda = modo == "tanda" or en_tanda_flag

    if not (grupo_id and paciente_id and fecha_inicio):
        return jsonify({"error": "grupo_id, paciente_id y fecha_inicio son obligatorios"}), 400

    try:
        grupo_id = int(grupo_id)
        paciente_id = int(paciente_id)
    except (TypeError, ValueError):
        return jsonify({"error": "grupo_id y paciente_id deben ser enteros"}), 400

    inicio_dt = None
    fin_dt = None
    ajuste = None
    fechas_tanda = []
    duracion_tanda = None
    if es_tanda:
        _, fechas_tanda, err = _generar_fechas_tanda(
            fecha_inicio,
            data.get("dias_semana"),
            data.get("cantidad"),
            data.get("hora"),
            data.get("frecuencia_semanas", 1),
        )
        if err:
            return jsonify({"error": err}), 400
        duracion_tanda, err = _resolver_duracion_grupal(fecha_inicio, fecha_fin)
        if err:
            return jsonify({"error": err}), 400
    else:
        inicio_dt, fin_dt, ajuste, err = _alinear_turno_grupal(fecha_inicio, fecha_fin)
        if err:
            return jsonify({"error": err}), 400

    conn = get_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        iniciar = getattr(conn, "start_transaction", None)
        if iniciar and current_user.rol == "profesional":
            iniciar()
        if current_user.rol == "profesional" and not _puede_gestionar_grupo(cursor, grupo_id, bloquear=True):
            conn.rollback()
            return jsonify({"error": "No autorizado para gestionar turnos grupales en este grupo"}), 403
        cursor.execute("SELECT id FROM grupos_profesionales WHERE id = %s", (grupo_id,))
        if not cursor.fetchone():
            return jsonify({"error": "Grupo no encontrado"}), 404

        cursor.execute("SELECT id FROM pacientes WHERE id = %s", (paciente_id,))
        if not cursor.fetchone():
            return jsonify({"error": "Paciente no encontrado"}), 404

        if es_tanda:
            created_ids = []
            ajustes = []
            for inicio_base in fechas_tanda:
                fin_base = inicio_base + duracion_tanda
                inicio_item, fin_item, ajuste_item, err = _alinear_turno_grupal(inicio_base, fin_base)
                if err:
                    raise ValueError(err)
                cursor.execute(
                    """
                    INSERT INTO turnos_grupales (grupo_id, paciente_id, fecha_inicio, fecha_fin, motivo, creado_por, observaciones)
                    VALUES (%s, %s, %s, %s, %s, %s, %s)
                """,
                    (grupo_id, paciente_id, _to_db_iso(inicio_item), _to_db_iso(fin_item), motivo, current_user.id, observaciones),
                )
                created_ids.append(cursor.lastrowid)
                if ajuste_item:
                    ajustes.append(ajuste_item)

            conn.commit()
            payload = {
                "message": "Tanda de turnos grupales creada correctamente",
                "modo": "tanda",
                "cantidad_solicitada": len(fechas_tanda),
                "cantidad_creada": len(created_ids),
                "ids": created_ids,
            }
            if ajustes:
                payload["ajustes_horario"] = ajustes
            return jsonify(payload), 201

        cursor.execute(
            """
            INSERT INTO turnos_grupales (grupo_id, paciente_id, fecha_inicio, fecha_fin, motivo, creado_por, observaciones)
            VALUES (%s, %s, %s, %s, %s, %s, %s)
        """,
            (grupo_id, paciente_id, _to_db_iso(inicio_dt), _to_db_iso(fin_dt), motivo, current_user.id, observaciones),
        )
        conn.commit()
        payload = {"message": "Turno grupal creado correctamente", "id": cursor.lastrowid}
        if ajuste:
            payload["ajuste_horario"] = ajuste
        return jsonify(payload), 201
    except ValueError as e:
        conn.rollback()
        return jsonify({"error": str(e)}), 400
    except Exception as e:
        conn.rollback()
        return jsonify({"error": str(e)}), 500
    finally:
        cursor.close()
        conn.close()


@bp_turnos.route("/api/turnos/grupales/<int:turno_grupal_id>", methods=["PUT"])
@login_required
@requiere_rol(*ROLES_TURNOS)
def editar_turno_grupal(turno_grupal_id):
    data = request.get_json(silent=True) or {}
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        if current_user.rol == "profesional":
            iniciar = getattr(conn, "start_transaction", None)
            if iniciar:
                iniciar()
        cursor.execute(
            """
            SELECT id, grupo_id, paciente_id, fecha_inicio, fecha_fin, motivo, observaciones
            FROM turnos_grupales
            WHERE id = %s
            FOR UPDATE
        """,
            (turno_grupal_id,),
        )
        actual = cursor.fetchone()
        if not actual:
            return jsonify({"error": "Turno grupal no encontrado"}), 404

        if current_user.rol == "profesional":
            if not _puede_gestionar_grupo(cursor, actual["grupo_id"], bloquear=True):
                conn.rollback()
                return jsonify({"error": "No autorizado para gestionar turnos grupales en este grupo"}), 403

        try:
            requested_group = int(data["grupo_id"]) if "grupo_id" in data else actual["grupo_id"]
            requested_patient = int(data["paciente_id"]) if "paciente_id" in data else actual["paciente_id"]
        except (TypeError, ValueError):
            return jsonify({"error": "grupo_id y paciente_id deben ser enteros"}), 400
        if current_user.rol == "profesional" and (requested_group != actual["grupo_id"] or requested_patient != actual["paciente_id"]):
            return jsonify({"error": "No se puede cambiar el grupo ni el paciente del turno"}), 400
        grupo_id = actual["grupo_id"] if current_user.rol == "profesional" else requested_group
        paciente_id = actual["paciente_id"] if current_user.rol == "profesional" else requested_patient
        fecha_inicio = data.get("fecha_inicio") or actual["fecha_inicio"].strftime("%Y-%m-%dT%H:%M:%S")
        fecha_fin = data.get("fecha_fin") or actual["fecha_fin"].strftime("%Y-%m-%dT%H:%M:%S")
        motivo = data.get("motivo", actual["motivo"])
        observaciones = data.get("observaciones", actual["observaciones"])

        inicio_dt, fin_dt, ajuste, err = _alinear_turno_grupal(fecha_inicio, fecha_fin)
        if err:
            return jsonify({"error": err}), 400

        cursor.execute("SELECT id FROM grupos_profesionales WHERE id = %s", (grupo_id,))
        if not cursor.fetchone():
            return jsonify({"error": "Grupo no encontrado"}), 404

        cursor.execute(
            """
            UPDATE turnos_grupales
            SET grupo_id=%s, paciente_id=%s, fecha_inicio=%s, fecha_fin=%s, motivo=%s, observaciones=%s
            WHERE id=%s
        """,
            (grupo_id, paciente_id, _to_db_iso(inicio_dt), _to_db_iso(fin_dt), motivo, observaciones, turno_grupal_id),
        )
        if _to_db_iso(actual["fecha_inicio"]) != _to_db_iso(inicio_dt) or _to_db_iso(actual["fecha_fin"]) != _to_db_iso(fin_dt):
            cambio_dia = actual["fecha_inicio"].date() != inicio_dt.date()
            _limpiar_atencion(cursor, "turnos_grupales", turno_grupal_id, volver_a_programado=cambio_dia)
        conn.commit()
        payload = {"message": "Turno grupal actualizado correctamente"}
        if ajuste:
            payload["ajuste_horario"] = ajuste
        return jsonify(payload)
    except Exception as e:
        conn.rollback()
        return jsonify({"error": str(e)}), 500
    finally:
        cursor.close()
        conn.close()


def _fila_para_baja(cursor, turno_grupal_id, bloquear=False):
    cursor.execute(
        f"""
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
        {"FOR UPDATE" if bloquear else ""}
        """,
        (turno_grupal_id,),
    )
    return cursor.fetchone()


@bp_turnos.route("/api/turnos/grupales/<int:turno_grupal_id>/baja", methods=["GET"])
@login_required
@requiere_rol(*ROLES_TURNOS)
def previsualizar_baja_turno_grupal(turno_grupal_id):
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        fila = _fila_para_baja(cursor, turno_grupal_id)
        if not fila:
            return jsonify({"error": "Turno grupal no encontrado"}), 404
        if not _puede_gestionar_grupo(cursor, fila["grupo_id"]):
            return jsonify({"error": "No autorizado para gestionar turnos grupales en este grupo"}), 403
        if fila["es_rehabilitacion"]:
            cursor.execute(
                """
                SELECT id, fecha_inicio
                FROM turnos_grupales
                WHERE paciente_id = %s AND grupo_id = %s
                ORDER BY fecha_inicio, id
                """,
                (fila["paciente_id"], fila["grupo_id"]),
            )
            ids = _ids_desde(cursor.fetchall(), fila["fecha_inicio"])
            cantidad = len(ids)
            alcance = "posteriores_del_grupo"
        else:
            ids = [fila["id"]]
            cantidad = 1
            alcance = "este_turno"
        return jsonify({
            "cantidad": cantidad,
            "ids": ids,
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
@requiere_rol(*ROLES_TURNOS)
def eliminar_turno_grupal(turno_grupal_id):
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        iniciar = getattr(conn, "start_transaction", None)
        if iniciar and current_user.rol == "profesional":
            iniciar()
        fila = _fila_para_baja(cursor, turno_grupal_id, bloquear=True)
        if not fila:
            return jsonify({"error": "Turno grupal no encontrado"}), 404
        if not _puede_gestionar_grupo(cursor, fila["grupo_id"], bloquear=True):
            conn.rollback()
            return jsonify({"error": "No autorizado para gestionar turnos grupales en este grupo"}), 403
        if fila["es_rehabilitacion"]:
            cursor.execute(
                """
                SELECT id, fecha_inicio
                FROM turnos_grupales
                WHERE paciente_id = %s AND grupo_id = %s
                ORDER BY fecha_inicio, id
                FOR UPDATE
                """,
                (fila["paciente_id"], fila["grupo_id"]),
            )
            posteriores = _ids_desde(cursor.fetchall(), fila["fecha_inicio"])
            cuerpo = request.get_json(silent=True) or {}
            ids_confirmados = cuerpo.get("ids")
            if ids_confirmados is not None:
                try:
                    pedidos = {int(item) for item in ids_confirmados}
                except (TypeError, ValueError):
                    return jsonify({"error": "ids invalidos"}), 400
                if turno_grupal_id not in pedidos:
                    return jsonify({"error": "La confirmacion no incluye el turno elegido"}), 400
                borrar = [item for item in posteriores if item in pedidos]
            else:
                borrar = posteriores
            if turno_grupal_id not in borrar:
                return jsonify({"error": "Turno grupal no encontrado"}), 404
            marcas = ", ".join(["%s"] * len(borrar))
            cursor.execute(
                f"DELETE FROM turnos_grupales WHERE id IN ({marcas}) AND paciente_id=%s AND grupo_id=%s",
                tuple(borrar) + (fila["paciente_id"], fila["grupo_id"]),
            )
            cantidad = cursor.rowcount if cursor.rowcount is not None and cursor.rowcount >= 0 else 0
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


_TABLAS_ATENCION = {"turnos", "turnos_grupales"}


def _limpiar_atencion(cursor, tabla, turno_id, volver_a_programado=False):
    if tabla not in _TABLAS_ATENCION:  # el nombre de tabla nunca viene del usuario; defensa en profundidad
        raise ValueError("tabla invalida")
    extra = ", estado_asistencia = 'programado', ausencia = NULL" if volver_a_programado else ""
    cursor.execute(
        f"UPDATE {tabla} SET atencion_inicio = NULL, atencion_fin = NULL{extra} WHERE id = %s",
        (turno_id,),
    )


def _resolver_asistencia(data):
    if "estado_asistencia" in data:
        estado = data.get("estado_asistencia")
        if estado not in ["programado", "presente", "con_aviso", "sin_aviso"]:
            return None, None, "estado_asistencia debe ser 'programado', 'presente', 'con_aviso' o 'sin_aviso'"
        ausencia = estado if estado in ["con_aviso", "sin_aviso"] else None
        return estado, ausencia, None

    if "ausencia" in data:
        aus = data.get("ausencia")
        if aus not in [None, "con_aviso", "sin_aviso", "presente", "programado"]:
            return None, None, "ausencia debe ser 'con_aviso', 'sin_aviso', 'presente', 'programado' o null"
        if aus == "con_aviso":
            return "con_aviso", "con_aviso", None
        elif aus == "sin_aviso":
            return "sin_aviso", "sin_aviso", None
        elif aus == "programado":
            return "programado", None, None
        else:
            return "presente", None, None

    return None, None, "Falta 'estado_asistencia' o 'ausencia' en el cuerpo de la solicitud"


@bp_turnos.route("/api/turnos/<int:id>/ausencia", methods=["PATCH"])
@bp_turnos.route("/api/turnos/<int:id>/asistencia", methods=["PATCH"])
@login_required
@requiere_rol(*ROLES_TURNOS)
def api_actualizar_ausencia_turno(id):
    data = request.get_json(silent=True) or {}
    estado_asistencia, ausencia, error_msg = _resolver_asistencia(data)
    if error_msg:
        return jsonify({"error": error_msg}), 400

    conn = get_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        if current_user.rol == "profesional":
            iniciar = getattr(conn, "start_transaction", None)
            if iniciar:
                iniciar()
        cursor.execute("SELECT usuario_id FROM turnos WHERE id = %s", (id,))
        turno = cursor.fetchone()
        if not turno:
            cursor.execute("SELECT id, grupo_id FROM turnos_grupales WHERE id = %s FOR UPDATE", (id,))
            turno_grupal = cursor.fetchone()
            if not turno_grupal:
                return jsonify({"error": "Turno no encontrado"}), 404

            if not _puede_gestionar_grupo(cursor, turno_grupal.get("grupo_id"), bloquear=True):
                conn.rollback()
                return jsonify({"error": "No autorizado para gestionar turnos grupales en este grupo"}), 403

            cursor.execute(
                "UPDATE turnos_grupales SET ausencia = %s, estado_asistencia = %s WHERE id = %s",
                (ausencia, estado_asistencia, id)
            )
            if estado_asistencia != "presente":
                _limpiar_atencion(cursor, "turnos_grupales", id)
            conn.commit()
            return jsonify({
                "mensaje": "Asistencia de turno grupal actualizada correctamente",
                "estado_asistencia": estado_asistencia,
                "ausencia": ausencia
            })

        if current_user.rol not in ROLES_TURNOS:
            return jsonify({"error": "No autorizado"}), 403
        if current_user.rol == "profesional" and turno["usuario_id"] != current_user.id:
            return jsonify({"error": "No autorizado"}), 403

        cursor.execute(
            "UPDATE turnos SET ausencia = %s, estado_asistencia = %s WHERE id = %s",
            (ausencia, estado_asistencia, id)
        )
        if estado_asistencia != "presente":
            _limpiar_atencion(cursor, "turnos", id)
        conn.commit()
        return jsonify({
            "mensaje": "Asistencia de turno actualizada correctamente",
            "estado_asistencia": estado_asistencia,
            "ausencia": ausencia
        })
    except Exception as e:
        conn.rollback()
        return jsonify({"error": str(e)}), 500
    finally:
        cursor.close()
        conn.close()


@bp_turnos.route("/api/turnos/grupales/<int:turno_grupal_id>/ausencia", methods=["PATCH"])
@bp_turnos.route("/api/turnos/grupales/<int:turno_grupal_id>/asistencia", methods=["PATCH"])
@login_required
@requiere_rol(*ROLES_TURNOS)
def api_actualizar_ausencia_turno_grupal(turno_grupal_id):
    data = request.get_json(silent=True) or {}
    estado_asistencia, ausencia, error_msg = _resolver_asistencia(data)
    if error_msg:
        return jsonify({"error": error_msg}), 400

    conn = get_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        if current_user.rol == "profesional":
            iniciar = getattr(conn, "start_transaction", None)
            if iniciar:
                iniciar()
        cursor.execute("SELECT id, grupo_id FROM turnos_grupales WHERE id = %s FOR UPDATE", (turno_grupal_id,))
        turno = cursor.fetchone()
        if not turno:
            return jsonify({"error": "Turno grupal no encontrado"}), 404

        # Resolve the stored group before authorization; membership is checked in the write transaction.
        grupo_id = turno.get("grupo_id")
        if not _puede_gestionar_grupo(cursor, grupo_id, bloquear=True):
            conn.rollback()
            return jsonify({"error": "No autorizado para gestionar turnos grupales en este grupo"}), 403

        cursor.execute(
            "UPDATE turnos_grupales SET ausencia = %s, estado_asistencia = %s WHERE id = %s",
            (ausencia, estado_asistencia, turno_grupal_id)
        )
        if estado_asistencia != "presente":
            _limpiar_atencion(cursor, "turnos_grupales", turno_grupal_id)
        conn.commit()
        return jsonify({
            "mensaje": "Asistencia de turno grupal actualizada correctamente",
            "estado_asistencia": estado_asistencia,
            "ausencia": ausencia
        })
    except Exception as e:
        conn.rollback()
        return jsonify({"error": str(e)}), 500
    finally:
        cursor.close()
        conn.close()


ESTADOS_AUSENTE = ("con_aviso", "sin_aviso")


def _motivo_no_llamable(estado_asistencia, es_hoy):
    if estado_asistencia in ESTADOS_AUSENTE:
        return "El paciente figura como ausente"
    if not es_hoy:
        return "Solo se pueden llamar turnos de hoy"
    return None


@bp_turnos.route("/api/turnos/<int:id>/llamar", methods=["POST"])
@login_required
def llamar_turno(id):
    # Permiso propio: solo el profesional dueno del turno, sin depender de ROLES_TURNOS.
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute(
            """
            SELECT id, usuario_id, estado_asistencia, DATE(fecha_inicio) = CURDATE() AS es_hoy
            FROM turnos WHERE id = %s
            """,
            (id,),
        )
        turno = cursor.fetchone()
        if not turno:
            return jsonify({"error": "Turno no encontrado"}), 404
        if turno["usuario_id"] != current_user.id:
            return jsonify({"error": "Solo el profesional del turno puede llamar al paciente"}), 403

        motivo = _motivo_no_llamable(turno["estado_asistencia"], turno["es_hoy"])
        if motivo:
            return jsonify({"error": motivo}), 409

        # Un profesional tiene una sola atencion abierta: llamar al siguiente cierra la anterior.
        cursor.execute(
            """
            UPDATE turnos SET atencion_fin = NOW()
            WHERE usuario_id = %s AND id <> %s
              AND atencion_inicio IS NOT NULL AND atencion_fin IS NULL
            """,
            (current_user.id, id),
        )
        # Siempre refresca atencion_inicio: asi "Volver a llamar" cambia el valor y el televisor suena.
        cursor.execute(
            """
            UPDATE turnos
            SET atencion_inicio = NOW(), atencion_fin = NULL,
                estado_asistencia = 'presente', ausencia = NULL
            WHERE id = %s
            """,
            (id,),
        )
        conn.commit()
        return jsonify({"message": "Paciente llamado", "estado_atencion": "en_atencion"})
    except Exception:
        conn.rollback()
        raise
    finally:
        cursor.close()
        conn.close()


@bp_turnos.route("/api/turnos/<int:id>/finalizar", methods=["POST"])
@login_required
def finalizar_turno(id):
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute(
            "SELECT id, usuario_id, atencion_inicio, atencion_fin FROM turnos WHERE id = %s",
            (id,),
        )
        turno = cursor.fetchone()
        if not turno:
            return jsonify({"error": "Turno no encontrado"}), 404
        if turno["usuario_id"] != current_user.id:
            return jsonify({"error": "Solo el profesional del turno puede finalizar la atención"}), 403
        if turno["atencion_inicio"] is None or turno["atencion_fin"] is not None:
            return jsonify({"error": "El turno no está en atención"}), 409

        cursor.execute("UPDATE turnos SET atencion_fin = NOW() WHERE id = %s", (id,))
        conn.commit()
        return jsonify({"message": "Atención finalizada", "estado_atencion": "atendido"})
    except Exception:
        conn.rollback()
        raise
    finally:
        cursor.close()
        conn.close()


@bp_turnos.route("/api/turnos/grupales/<int:turno_grupal_id>/llamar", methods=["POST"])
@login_required
def llamar_turno_grupal(turno_grupal_id):
    # Permiso propio: cualquier miembro del grupo, sin depender de ROLES_TURNOS_GRUPALES.
    # No cierra otras atenciones: en un grupo puede haber varios turnos grupales en atencion a la vez.
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute(
            """
            SELECT id, grupo_id, estado_asistencia, DATE(fecha_inicio) = CURDATE() AS es_hoy
            FROM turnos_grupales WHERE id = %s
            """,
            (turno_grupal_id,),
        )
        turno = cursor.fetchone()
        if not turno:
            return jsonify({"error": "Turno grupal no encontrado"}), 404

        cursor.execute(
            "SELECT 1 FROM grupo_miembros WHERE grupo_id = %s AND usuario_id = %s LIMIT 1",
            (turno["grupo_id"], current_user.id),
        )
        if not cursor.fetchone():
            return jsonify({"error": "Solo los miembros del grupo pueden llamar al paciente"}), 403

        motivo = _motivo_no_llamable(turno["estado_asistencia"], turno["es_hoy"])
        if motivo:
            return jsonify({"error": motivo}), 409

        cursor.execute(
            """
            UPDATE turnos_grupales
            SET atencion_inicio = NOW(), atencion_fin = NULL,
                estado_asistencia = 'presente', ausencia = NULL
            WHERE id = %s
            """,
            (turno_grupal_id,),
        )
        conn.commit()
        return jsonify({"message": "Paciente llamado", "estado_atencion": "en_atencion"})
    except Exception:
        conn.rollback()
        raise
    finally:
        cursor.close()
        conn.close()


@bp_turnos.route("/api/turnos/presentes-hoy", methods=["GET"])
@login_required
@requiere_rol(*ROLES_TURNOS)
def api_turnos_presentes_hoy():
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        if current_user.rol == "profesional":
            cursor.execute(
                """
                SELECT
                    t.id,
                    t.paciente_id,
                    t.fecha_inicio,
                    t.fecha_fin,
                    t.motivo,
                    t.observaciones,
                    t.estado_asistencia,
                    t.ausencia,
                    t.es_sobreturno,
                    t.usuario_id,
                    TRIM(CONCAT(COALESCE(p.nombre, ''), ' ', COALESCE(p.apellido, ''))) AS paciente,
                    p.dni,
                    p.cobertura,
                    p.nro_certificado,
                    u.nombre AS profesional,
                    0 AS es_grupal,
                    NULL AS grupo_id,
                    NULL AS grupo_nombre,
                    t.atencion_inicio,
                    t.atencion_fin,
                    NOW() AS ahora_db
                FROM turnos t
                JOIN pacientes p ON t.paciente_id = p.id
                JOIN usuarios u ON t.usuario_id = u.id
                WHERE t.usuario_id = %s
                  AND t.estado_asistencia = 'presente'
                  AND DATE(t.fecha_inicio) = CURDATE()
                UNION ALL
                SELECT
                    tg.id,
                    tg.paciente_id,
                    tg.fecha_inicio,
                    tg.fecha_fin,
                    tg.motivo,
                    tg.observaciones,
                    tg.estado_asistencia,
                    tg.ausencia,
                    0 AS es_sobreturno,
                    gm.usuario_id AS usuario_id,
                    TRIM(CONCAT(COALESCE(p.nombre, ''), ' ', COALESCE(p.apellido, ''))) AS paciente,
                    p.dni,
                    p.cobertura,
                    p.nro_certificado,
                    CONCAT('Grupo: ', gp.nombre) AS profesional,
                    1 AS es_grupal,
                    gp.id AS grupo_id,
                    gp.nombre AS grupo_nombre,
                    tg.atencion_inicio,
                    tg.atencion_fin,
                    NOW() AS ahora_db
                FROM turnos_grupales tg
                JOIN grupos_profesionales gp ON gp.id = tg.grupo_id
                JOIN grupo_miembros gm ON gm.grupo_id = tg.grupo_id
                JOIN pacientes p ON tg.paciente_id = p.id
                WHERE gm.usuario_id = %s
                  AND tg.estado_asistencia = 'presente'
                  AND DATE(tg.fecha_inicio) = CURDATE()
                ORDER BY fecha_inicio ASC
                """,
                (current_user.id, current_user.id),
            )
        else:
            cursor.execute(
                """
                SELECT
                    t.id,
                    t.paciente_id,
                    t.fecha_inicio,
                    t.fecha_fin,
                    t.motivo,
                    t.observaciones,
                    t.estado_asistencia,
                    t.ausencia,
                    t.es_sobreturno,
                    t.usuario_id,
                    TRIM(CONCAT(COALESCE(p.nombre, ''), ' ', COALESCE(p.apellido, ''))) AS paciente,
                    p.dni,
                    p.cobertura,
                    p.nro_certificado,
                    u.nombre AS profesional,
                    0 AS es_grupal,
                    NULL AS grupo_id,
                    NULL AS grupo_nombre,
                    t.atencion_inicio,
                    t.atencion_fin,
                    NOW() AS ahora_db
                FROM turnos t
                JOIN pacientes p ON t.paciente_id = p.id
                JOIN usuarios u ON t.usuario_id = u.id
                WHERE t.estado_asistencia = 'presente'
                  AND DATE(t.fecha_inicio) = CURDATE()
                UNION ALL
                SELECT
                    tg.id,
                    tg.paciente_id,
                    tg.fecha_inicio,
                    tg.fecha_fin,
                    tg.motivo,
                    tg.observaciones,
                    tg.estado_asistencia,
                    tg.ausencia,
                    0 AS es_sobreturno,
                    NULL AS usuario_id,
                    TRIM(CONCAT(COALESCE(p.nombre, ''), ' ', COALESCE(p.apellido, ''))) AS paciente,
                    p.dni,
                    p.cobertura,
                    p.nro_certificado,
                    CONCAT('Grupo: ', gp.nombre) AS profesional,
                    1 AS es_grupal,
                    gp.id AS grupo_id,
                    gp.nombre AS grupo_nombre,
                    tg.atencion_inicio,
                    tg.atencion_fin,
                    NOW() AS ahora_db
                FROM turnos_grupales tg
                JOIN grupos_profesionales gp ON gp.id = tg.grupo_id
                JOIN pacientes p ON tg.paciente_id = p.id
                WHERE tg.estado_asistencia = 'presente'
                  AND DATE(tg.fecha_inicio) = CURDATE()
                ORDER BY fecha_inicio ASC
                """
            )
        turnos = cursor.fetchall()
        anotar_estado_atencion(turnos, quitar_tiempos=True)
        capacidades = {
            grupo_id: _puede_gestionar_grupo(cursor, grupo_id)
            for grupo_id in {row.get("grupo_id") for row in turnos if row.get("es_grupal")}
        }
        for t in turnos:
            t["start"] = _to_iso_arg(t["fecha_inicio"])
            t["end"] = _to_iso_arg(t["fecha_fin"])
            t["turnoId"] = t["id"]
            if t.get("es_grupal"):
                t["editable"] = capacidades.get(t.get("grupo_id"), False)
                t["puede_gestionar_turnos_grupales"] = t["editable"]
                t["id"] = f"grupal-{t['id']}"
                t["es_sobreturno"] = False
            else:
                t["es_sobreturno"] = bool(t.get("es_sobreturno", 0))
        return jsonify(turnos)
    finally:
        cursor.close()
        conn.close()


@bp_turnos.route("/api/pacientes/<int:paciente_id>/ausencias", methods=["GET"])
@login_required
@requiere_rol(*ROLES_TURNOS)
def api_conteo_ausencias_paciente(paciente_id):
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        # Verificar que el paciente exista
        cursor.execute("SELECT id FROM pacientes WHERE id = %s", (paciente_id,))
        if not cursor.fetchone():
            return jsonify({"error": "Paciente no encontrado"}), 404

        # Contar ausencias individuales
        cursor.execute(
            "SELECT ausencia, COUNT(*) as cant FROM turnos WHERE paciente_id = %s AND ausencia IS NOT NULL GROUP BY ausencia",
            (paciente_id,)
        )
        indiv_res = cursor.fetchall()

        # Contar ausencias grupales
        cursor.execute(
            "SELECT ausencia, COUNT(*) as cant FROM turnos_grupales WHERE paciente_id = %s AND ausencia IS NOT NULL GROUP BY ausencia",
            (paciente_id,)
        )
        grup_res = cursor.fetchall()

        con_aviso = 0
        sin_aviso = 0

        for r in indiv_res:
            if r["ausencia"] == "con_aviso":
                con_aviso += r["cant"]
            elif r["ausencia"] == "sin_aviso":
                sin_aviso += r["cant"]

        for r in grup_res:
            if r["ausencia"] == "con_aviso":
                con_aviso += r["cant"]
            elif r["ausencia"] == "sin_aviso":
                sin_aviso += r["cant"]

        return jsonify({
            "total": con_aviso + sin_aviso,
            "con_aviso": con_aviso,
            "sin_aviso": sin_aviso
        })
    finally:
        cursor.close()
        conn.close()


@bp_turnos.route("/api/pacientes/<int:paciente_id>/turnos", methods=["GET"])
@login_required
@requiere_rol(*ROLES_TURNOS)
def api_historial_turnos_paciente(paciente_id):
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute("SELECT id FROM pacientes WHERE id = %s", (paciente_id,))
        if not cursor.fetchone():
            return jsonify({"error": "Paciente no encontrado"}), 404

        # Query turnos individuales
        cursor.execute(
            """
            SELECT
                t.id,
                'individual' AS tipo,
                t.fecha_inicio AS start,
                t.fecha_fin AS end,
                t.motivo AS description,
                t.observaciones,
                t.ausencia,
                t.estado_asistencia,
                t.es_sobreturno,
                u.nombre AS profesional,
                uc.nombre AS creado_por_nombre,
                t.creado_en
            FROM turnos t
            JOIN usuarios u ON u.id = t.usuario_id
            LEFT JOIN usuarios uc ON uc.id = t.creado_por
            WHERE t.paciente_id = %s
            """,
            (paciente_id,),
        )
        individuales = cursor.fetchall()

        # Query turnos grupales
        cursor.execute(
            """
            SELECT
                tg.id,
                tg.grupo_id,
                'grupal' AS tipo,
                tg.fecha_inicio AS start,
                tg.fecha_fin AS end,
                tg.motivo AS description,
                tg.observaciones,
                tg.ausencia,
                tg.estado_asistencia,
                CONCAT('Grupo: ', gp.nombre) AS profesional,
                ucg.nombre AS creado_por_nombre,
                tg.creado_en
            FROM turnos_grupales tg
            JOIN grupos_profesionales gp ON gp.id = tg.grupo_id
            LEFT JOIN usuarios ucg ON ucg.id = tg.creado_por
            WHERE tg.paciente_id = %s
            """,
            (paciente_id,),
        )
        grupales = cursor.fetchall()
        capacidades = {
            grupo_id: _puede_gestionar_grupo(cursor, grupo_id)
            for grupo_id in {row.get("grupo_id") for row in grupales}
        }

        todos = []
        for t in individuales:
            todos.append({
                "id": t["id"],
                "turnoId": t["id"],
                "tipo": "individual",
                "start": _to_iso_arg(t["start"]),
                "end": _to_iso_arg(t["end"]),
                "description": t["description"],
                "observaciones": t["observaciones"],
                "ausencia": t["ausencia"],
                "estado_asistencia": t.get("estado_asistencia") or "programado",
                "es_sobreturno": bool(t.get("es_sobreturno", 0)),
                "profesional": t["profesional"],
                "creado_por_nombre": t["creado_por_nombre"],
                "creado_en": _to_iso_arg(t["creado_en"]),
            })

        for g in grupales:
            todos.append({
                "id": f"grupal-{g['id']}",
                "turnoId": g["id"],
                "tipo": "grupal",
                "grupo_id": g.get("grupo_id"),
                "editable": capacidades.get(g.get("grupo_id"), current_user.rol in ROLES_TURNOS_GRUPALES),
                "start": _to_iso_arg(g["start"]),
                "end": _to_iso_arg(g["end"]),
                "description": g["description"],
                "observaciones": g["observaciones"],
                "ausencia": g["ausencia"],
                "estado_asistencia": g.get("estado_asistencia") or "programado",
                "es_sobreturno": False,
                "profesional": g["profesional"],
                "creado_por_nombre": g["creado_por_nombre"],
                "creado_en": _to_iso_arg(g["creado_en"]),
            })

        todos.sort(key=lambda x: x["start"] or "", reverse=True)
        return jsonify(todos)
    finally:
        cursor.close()
        conn.close()


