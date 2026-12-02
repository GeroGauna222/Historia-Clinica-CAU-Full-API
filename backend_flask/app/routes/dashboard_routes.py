from datetime import date, datetime, timedelta

from flask import Blueprint, jsonify
from flask_login import current_user, login_required

from app.database import get_connection
from app.utils.pantalla import anotar_estado_atencion

bp_dashboard = Blueprint("dashboard", __name__)

ROLES_ADMIN = ("director", "administrativo")
ROLES_PERSONALES = ("profesional", "area")

DIAS_ES = {
    0: "Lunes",
    1: "Martes",
    2: "Miercoles",
    3: "Jueves",
    4: "Viernes",
    5: "Sabado",
    6: "Domingo",
}


def _to_json_value(value):
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    if isinstance(value, timedelta):
        total_seconds = int(value.total_seconds())
        hours = total_seconds // 3600
        minutes = (total_seconds % 3600) // 60
        return f"{hours:02d}:{minutes:02d}"
    return value


def _normalizar_row(row):
    if not row:
        return row
    result = {}
    for key, value in row.items():
        if key in ("es_sobreturno", "es_grupal"):
            result[key] = bool(value)
        else:
            result[key] = _to_json_value(value)
    return result


def _normalizar_rows(rows):
    return [_normalizar_row(row) for row in rows or []]


def _formatear_turnos(rows):
    formateados = []
    for r in _normalizar_rows(rows):
        r["turnoId"] = r["id"]
        if r.get("es_grupal"):
            r["id"] = f"grupal-{r['id']}"
            r["es_sobreturno"] = False
        formateados.append(r)
    return formateados


def _atenciones_en_curso(turnos):
    # Recibe turnos ya formateados (atencion_inicio en ISO): por eso se ordena por string.
    en_atencion = [t for t in turnos if t.get("estado_atencion") == "en_atencion"]
    return sorted(en_atencion, key=lambda t: str(t.get("atencion_inicio") or ""))


def _tipo_evento_ausencia(motivo):
    texto = (motivo or "").strip()
    if texto.startswith("[") and "]" in texto:
        tipo, detalle = texto[1:].split("]", 1)
        return (tipo.strip() or "Bloqueo"), detalle.strip()
    return "Bloqueo", texto


def _enriquecer_ausencias(rows):
    enriquecidas = []
    for row in rows or []:
        item = dict(row)
        tipo, detalle = _tipo_evento_ausencia(item.get("motivo"))
        item["tipo_evento"] = tipo
        item["detalle"] = detalle
        enriquecidas.append(_normalizar_row(item))
    return enriquecidas


def _primer_evento(turno, ausencia):
    eventos = []
    if turno:
        t = _normalizar_row(turno)
        titulo = f"{t.get('paciente', '')} {t.get('apellido', '')}".strip()
        if t.get("es_grupal") and t.get("grupo_nombre"):
            titulo = f"[{t.get('grupo_nombre')}] {titulo}"
        eventos.append({
            **t,
            "tipo": "Turno",
            "titulo": titulo,
            "detalle": t.get("motivo") or "",
        })
    if ausencia:
        a = _normalizar_row(ausencia)
        tipo, detalle = _tipo_evento_ausencia(a.get("motivo"))
        eventos.append({
            **a,
            "tipo": tipo,
            "titulo": tipo,
            "detalle": detalle,
            "paciente_id": None,
        })
    if not eventos:
        return None
    eventos.sort(key=lambda evento: str(evento.get("fecha_inicio") or ""))
    return eventos[0]


def _payload_base(rol):
    return {
        "rol": rol,
        "resumen": {},
        "turnos_hoy": 0,
        "turnos": [],
        "proximo_turno": None,
        "proximo_evento": None,
        "turno_en_curso": None,
        "atenciones_en_curso": [],
        "disponibilidad_hoy": [],
        "ausencias": [],
        "ausencias_bloqueos": [],
        "alertas": {
            "turnos_superpuestos": [],
            "disponibilidad_hoy": [],
            "agenda_vacia": [],
        },
        "comunicados": [],
        "estadisticas": {},
    }


def _agregar_comunicados(cursor, data, rol, user_id):
    cursor.execute("""
        SELECT
            c.id,
            'institucional' AS origen,
            c.titulo,
            c.contenido,
            c.creado_en,
            u.nombre AS autor_nombre,
            NULL AS grupo_id,
            NULL AS grupo_nombre
        FROM comunicados c
        JOIN usuarios u ON u.id = c.autor_id
        ORDER BY c.creado_en DESC
        LIMIT 5
    """)
    comunicados = _normalizar_rows(cursor.fetchall())

    if rol in ROLES_ADMIN:
        cursor.execute("""
            SELECT
                gp.id,
                'grupo' AS origen,
                COALESCE(NULLIF(gp.titulo, ''), gp.contenido) AS titulo,
                gp.contenido,
                gp.creado_en,
                u.nombre AS autor_nombre,
                g.id AS grupo_id,
                g.nombre AS grupo_nombre
            FROM grupo_posteos gp
            JOIN grupos_profesionales g ON g.id = gp.grupo_id
            JOIN usuarios u ON u.id = gp.autor_id
            ORDER BY gp.creado_en DESC
            LIMIT 5
        """)
    else:
        cursor.execute("""
            SELECT
                gp.id,
                'grupo' AS origen,
                COALESCE(NULLIF(gp.titulo, ''), gp.contenido) AS titulo,
                gp.contenido,
                gp.creado_en,
                u.nombre AS autor_nombre,
                g.id AS grupo_id,
                g.nombre AS grupo_nombre
            FROM grupo_posteos gp
            JOIN grupos_profesionales g ON g.id = gp.grupo_id
            JOIN grupo_miembros gm ON gm.grupo_id = g.id
            JOIN usuarios u ON u.id = gp.autor_id
            WHERE gm.usuario_id = %s
            ORDER BY gp.creado_en DESC
            LIMIT 5
        """, (user_id,))

    comunicados.extend(_normalizar_rows(cursor.fetchall()))
    comunicados.sort(key=lambda item: str(item.get("creado_en") or ""), reverse=True)
    data["comunicados"] = comunicados[:8]


@bp_dashboard.route("/api/dashboard", methods=["GET"])
@login_required
def get_dashboard():
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)

    rol = current_user.rol
    user_id = current_user.id
    hoy = date.today()
    dia_hoy = DIAS_ES[hoy.weekday()]
    data = _payload_base(rol)

    try:
        if rol in ROLES_PERSONALES:
            cursor.execute("""
                SELECT t.id, t.fecha_inicio, t.fecha_fin, t.motivo, t.observaciones,
                       t.estado_asistencia, t.ausencia, t.es_sobreturno,
                       p.id AS paciente_id,
                       p.nombre AS paciente, p.apellido, p.dni, p.nro_hc, p.cobertura,
                       p.nro_certificado AS nro_afiliado, p.nro_certificado, p.fecha_nacimiento,
                       p.telefono, p.celular,
                       u.id AS usuario_id,
                       u.nombre AS profesional,
                       0 AS es_grupal,
                       NULL AS grupo_id,
                       NULL AS grupo_nombre,
                       0 AS permiso_grupal,
                       t.atencion_inicio, t.atencion_fin, NOW() AS ahora_db
                FROM turnos t
                JOIN pacientes p ON p.id = t.paciente_id
                JOIN usuarios u ON u.id = t.usuario_id
                WHERE DATE(t.fecha_inicio) = %s
                  AND t.usuario_id = %s
                UNION ALL
                SELECT tg.id, tg.fecha_inicio, tg.fecha_fin, tg.motivo, tg.observaciones,
                       tg.estado_asistencia, tg.ausencia, 0 AS es_sobreturno,
                       p.id AS paciente_id,
                       p.nombre AS paciente, p.apellido, p.dni, p.nro_hc, p.cobertura,
                       p.nro_certificado AS nro_afiliado, p.nro_certificado, p.fecha_nacimiento,
                       p.telefono, p.celular,
                       gm.usuario_id AS usuario_id,
                       CONCAT('Grupo: ', gp.nombre) AS profesional,
                       1 AS es_grupal,
                       gp.id AS grupo_id,
                       gp.nombre AS grupo_nombre,
                       gm.puede_gestionar_turnos AS permiso_grupal,
                       tg.atencion_inicio, tg.atencion_fin, NOW() AS ahora_db
                FROM turnos_grupales tg
                JOIN grupos_profesionales gp ON gp.id = tg.grupo_id
                JOIN grupo_miembros gm ON gm.grupo_id = tg.grupo_id
                JOIN pacientes p ON p.id = tg.paciente_id
                WHERE DATE(tg.fecha_inicio) = %s
                  AND gm.usuario_id = %s
                ORDER BY fecha_inicio ASC
            """, (hoy, user_id, hoy, user_id))
            filas = cursor.fetchall()
            for fila in filas:
                permiso_grupal = fila.pop("permiso_grupal", False)
                if fila.get("es_grupal"):
                    fila["editable"] = rol != "profesional" or bool(permiso_grupal)
            anotar_estado_atencion(filas)  # antes de _formatear_turnos: necesita los datetime crudos
            data["turnos"] = _formatear_turnos(filas)
            data["turnos_hoy"] = len(data["turnos"])

            data["atenciones_en_curso"] = _atenciones_en_curso(data["turnos"])
            data["turno_en_curso"] = data["atenciones_en_curso"][-1] if data["atenciones_en_curso"] else None

            cursor.execute("""
                SELECT * FROM (
                    SELECT t.id, t.fecha_inicio, t.fecha_fin, t.motivo, t.observaciones,
                           t.estado_asistencia, t.ausencia, t.es_sobreturno,
                           p.id AS paciente_id,
                           p.nombre AS paciente, p.apellido, p.dni, p.nro_hc, p.cobertura,
                           p.nro_certificado AS nro_afiliado, p.nro_certificado, p.fecha_nacimiento,
                           p.telefono, p.celular,
                           u.id AS usuario_id,
                           u.nombre AS profesional,
                           0 AS es_grupal,
                           NULL AS grupo_id,
                           NULL AS grupo_nombre,
                       0 AS permiso_grupal
                    FROM turnos t
                    JOIN pacientes p ON p.id = t.paciente_id
                    JOIN usuarios u ON u.id = t.usuario_id
                    WHERE t.usuario_id = %s
                      AND t.fecha_inicio > NOW()
                    UNION ALL
                    SELECT tg.id, tg.fecha_inicio, tg.fecha_fin, tg.motivo, tg.observaciones,
                           tg.estado_asistencia, tg.ausencia, 0 AS es_sobreturno,
                           p.id AS paciente_id,
                           p.nombre AS paciente, p.apellido, p.dni, p.nro_hc, p.cobertura,
                           p.nro_certificado AS nro_afiliado, p.nro_certificado, p.fecha_nacimiento,
                           p.telefono, p.celular,
                           gm.usuario_id AS usuario_id,
                           CONCAT('Grupo: ', gp.nombre) AS profesional,
                           1 AS es_grupal,
                           gp.id AS grupo_id,
                           gp.nombre AS grupo_nombre,
                       gm.puede_gestionar_turnos AS permiso_grupal
                    FROM turnos_grupales tg
                    JOIN grupos_profesionales gp ON gp.id = tg.grupo_id
                    JOIN grupo_miembros gm ON gm.grupo_id = tg.grupo_id
                    JOIN pacientes p ON p.id = tg.paciente_id
                    WHERE gm.usuario_id = %s
                      AND tg.fecha_inicio > NOW()
                ) sub
                ORDER BY fecha_inicio ASC
                LIMIT 1
            """, (user_id, user_id))
            proximo_turno = cursor.fetchone()
            if proximo_turno:
                proximo_turno = _normalizar_row(proximo_turno)
                proximo_turno["turnoId"] = proximo_turno["id"]
                permiso_grupal = proximo_turno.pop("permiso_grupal", False)
                if proximo_turno.get("es_grupal"):
                    proximo_turno["editable"] = rol != "profesional" or bool(permiso_grupal)
                    proximo_turno["id"] = f"grupal-{proximo_turno['id']}"
                    proximo_turno["es_sobreturno"] = False

            cursor.execute("""
                SELECT a.id, a.usuario_id, a.fecha_inicio, a.fecha_fin, a.motivo,
                       u.nombre AS profesional
                FROM ausencias a
                JOIN usuarios u ON u.id = a.usuario_id
                WHERE a.usuario_id = %s
                  AND a.fecha_inicio > NOW()
                ORDER BY a.fecha_inicio ASC
                LIMIT 1
            """, (user_id,))
            proxima_ausencia = cursor.fetchone()

            data["proximo_turno"] = proximo_turno
            data["proximo_evento"] = _primer_evento(proximo_turno, proxima_ausencia)

            cursor.execute("""
                SELECT id, usuario_id, dia_semana, hora_inicio, hora_fin, activo
                FROM disponibilidades
                WHERE usuario_id = %s
                  AND dia_semana = %s
                  AND activo = 1
                ORDER BY hora_inicio ASC
            """, (user_id, dia_hoy))
            data["disponibilidad_hoy"] = _normalizar_rows(cursor.fetchall())

            cursor.execute("""
                SELECT a.id, a.usuario_id, a.fecha_inicio, a.fecha_fin, a.motivo,
                       u.nombre AS profesional
                FROM ausencias a
                JOIN usuarios u ON u.id = a.usuario_id
                WHERE a.usuario_id = %s
                  AND a.fecha_fin >= %s
                ORDER BY a.fecha_inicio ASC
                LIMIT 5
            """, (user_id, hoy))
            data["ausencias"] = _enriquecer_ausencias(cursor.fetchall())

            superpuestos = []
            turnos_list = data["turnos"]
            for i in range(len(turnos_list)):
                for j in range(i + 1, len(turnos_list)):
                    t1 = turnos_list[i]
                    t2 = turnos_list[j]
                    if t1.get("fecha_inicio") < t2.get("fecha_fin") and t1.get("fecha_fin") > t2.get("fecha_inicio"):
                        superpuestos.append({
                            "turno_id": t1.get("id"),
                            "turno_solapado_id": t2.get("id"),
                            "fecha_inicio": t1.get("fecha_inicio"),
                            "fecha_fin": t1.get("fecha_fin"),
                            "fecha_inicio_solapada": t2.get("fecha_inicio"),
                            "fecha_fin_solapada": t2.get("fecha_fin"),
                            "usuario_id": user_id,
                            "profesional": t1.get("profesional"),
                            "paciente": f"{t1.get('paciente', '')} {t1.get('apellido', '')}".strip(),
                            "paciente_solapado": f"{t2.get('paciente', '')} {t2.get('apellido', '')}".strip(),
                        })
            data["alertas"]["turnos_superpuestos"] = superpuestos

            data["resumen"] = {
                "turnos_hoy": len(data["turnos"]),
                "disponibilidad_hoy": len(data["disponibilidad_hoy"]),
                "turnos_superpuestos": len(superpuestos),
            }

        elif rol in ROLES_ADMIN:
            cursor.execute("""
                SELECT t.id, t.fecha_inicio, t.fecha_fin, t.motivo, t.observaciones,
                       t.estado_asistencia, t.ausencia, t.es_sobreturno,
                       p.id AS paciente_id,
                       p.nombre AS paciente, p.apellido, p.dni, p.nro_hc, p.cobertura,
                       p.nro_certificado AS nro_afiliado, p.nro_certificado, p.fecha_nacimiento,
                       p.telefono, p.celular,
                       u.id AS usuario_id,
                       u.nombre AS profesional,
                       0 AS es_grupal,
                       NULL AS grupo_id,
                       NULL AS grupo_nombre,
                       t.atencion_inicio, t.atencion_fin, NOW() AS ahora_db
                FROM turnos t
                JOIN pacientes p ON p.id = t.paciente_id
                JOIN usuarios u ON u.id = t.usuario_id
                WHERE DATE(t.fecha_inicio) = %s
                UNION ALL
                SELECT tg.id, tg.fecha_inicio, tg.fecha_fin, tg.motivo, tg.observaciones,
                       tg.estado_asistencia, tg.ausencia, 0 AS es_sobreturno,
                       p.id AS paciente_id,
                       p.nombre AS paciente, p.apellido, p.dni, p.nro_hc, p.cobertura,
                       p.nro_certificado AS nro_afiliado, p.nro_certificado, p.fecha_nacimiento,
                       p.telefono, p.celular,
                       NULL AS usuario_id,
                       CONCAT('Grupo: ', gp.nombre) AS profesional,
                       1 AS es_grupal,
                       gp.id AS grupo_id,
                       gp.nombre AS grupo_nombre,
                       tg.atencion_inicio, tg.atencion_fin, NOW() AS ahora_db
                FROM turnos_grupales tg
                JOIN grupos_profesionales gp ON gp.id = tg.grupo_id
                JOIN pacientes p ON p.id = tg.paciente_id
                WHERE DATE(tg.fecha_inicio) = %s
                ORDER BY fecha_inicio ASC
            """, (hoy, hoy))
            filas = cursor.fetchall()
            for fila in filas:
                permiso_grupal = fila.pop("permiso_grupal", False)
                if fila.get("es_grupal"):
                    fila["editable"] = rol != "profesional" or bool(permiso_grupal)
            anotar_estado_atencion(filas)  # antes de _formatear_turnos: necesita los datetime crudos
            data["turnos"] = _formatear_turnos(filas)
            data["turnos_hoy"] = len(data["turnos"])

            data["atenciones_en_curso"] = _atenciones_en_curso(data["turnos"])
            data["turno_en_curso"] = data["atenciones_en_curso"][-1] if data["atenciones_en_curso"] else None

            cursor.execute("""
                SELECT * FROM (
                    SELECT t.id, t.fecha_inicio, t.fecha_fin, t.motivo, t.observaciones,
                           t.estado_asistencia, t.ausencia, t.es_sobreturno,
                           p.id AS paciente_id,
                           p.nombre AS paciente, p.apellido, p.dni, p.nro_hc, p.cobertura,
                           p.nro_certificado AS nro_afiliado, p.nro_certificado, p.fecha_nacimiento,
                           p.telefono, p.celular,
                           u.id AS usuario_id,
                           u.nombre AS profesional,
                           0 AS es_grupal,
                           NULL AS grupo_id,
                           NULL AS grupo_nombre
                    FROM turnos t
                    JOIN pacientes p ON p.id = t.paciente_id
                    JOIN usuarios u ON u.id = t.usuario_id
                    WHERE t.fecha_inicio > NOW()
                    UNION ALL
                    SELECT tg.id, tg.fecha_inicio, tg.fecha_fin, tg.motivo, tg.observaciones,
                           tg.estado_asistencia, tg.ausencia, 0 AS es_sobreturno,
                           p.id AS paciente_id,
                           p.nombre AS paciente, p.apellido, p.dni, p.nro_hc, p.cobertura,
                           p.nro_certificado AS nro_afiliado, p.nro_certificado, p.fecha_nacimiento,
                           p.telefono, p.celular,
                           NULL AS usuario_id,
                           CONCAT('Grupo: ', gp.nombre) AS profesional,
                           1 AS es_grupal,
                           gp.id AS grupo_id,
                           gp.nombre AS grupo_nombre
                    FROM turnos_grupales tg
                    JOIN grupos_profesionales gp ON gp.id = tg.grupo_id
                    JOIN pacientes p ON p.id = tg.paciente_id
                    WHERE tg.fecha_inicio > NOW()
                ) sub
                ORDER BY fecha_inicio ASC
                LIMIT 1
            """)
            proximo_turno = cursor.fetchone()
            if proximo_turno:
                proximo_turno = _normalizar_row(proximo_turno)
                proximo_turno["turnoId"] = proximo_turno["id"]
                permiso_grupal = proximo_turno.pop("permiso_grupal", False)
                if proximo_turno.get("es_grupal"):
                    proximo_turno["editable"] = rol != "profesional" or bool(permiso_grupal)
                    proximo_turno["id"] = f"grupal-{proximo_turno['id']}"
                    proximo_turno["es_sobreturno"] = False

            cursor.execute("""
                SELECT a.id, a.usuario_id, a.fecha_inicio, a.fecha_fin, a.motivo,
                       u.nombre AS profesional
                FROM ausencias a
                JOIN usuarios u ON u.id = a.usuario_id
                WHERE a.fecha_inicio > NOW()
                ORDER BY a.fecha_inicio ASC
                LIMIT 1
            """)
            proxima_ausencia = cursor.fetchone()

            data["proximo_turno"] = proximo_turno
            data["proximo_evento"] = _primer_evento(proximo_turno, proxima_ausencia)

            cursor.execute("""
                SELECT d.id, d.usuario_id, u.nombre AS profesional,
                       d.dia_semana, d.hora_inicio, d.hora_fin, d.activo
                FROM disponibilidades d
                JOIN usuarios u ON u.id = d.usuario_id
                WHERE d.dia_semana = %s
                  AND d.activo = 1
                  AND u.activo = 1
                ORDER BY u.nombre ASC, d.hora_inicio ASC
            """, (dia_hoy,))
            disponibilidad_hoy = _normalizar_rows(cursor.fetchall())
            data["disponibilidad_hoy"] = disponibilidad_hoy
            data["alertas"]["disponibilidad_hoy"] = disponibilidad_hoy

            cursor.execute("""
                SELECT a.id, a.usuario_id, a.fecha_inicio, a.fecha_fin, a.motivo,
                       u.nombre AS profesional
                FROM ausencias a
                JOIN usuarios u ON u.id = a.usuario_id
                WHERE a.fecha_inicio < DATE_ADD(%s, INTERVAL 1 DAY)
                  AND a.fecha_fin >= %s
                ORDER BY a.fecha_inicio ASC
                LIMIT 8
            """, (hoy, hoy))
            data["ausencias"] = _enriquecer_ausencias(cursor.fetchall())
            data["ausencias_bloqueos"] = data["ausencias"]

            cursor.execute("""
                SELECT
                    t1.id AS turno_id,
                    t2.id AS turno_solapado_id,
                    t1.fecha_inicio,
                    t1.fecha_fin,
                    t2.fecha_inicio AS fecha_inicio_solapada,
                    t2.fecha_fin AS fecha_fin_solapada,
                    u.id AS usuario_id,
                    u.nombre AS profesional,
                    CONCAT(p1.nombre, ' ', p1.apellido) AS paciente,
                    CONCAT(p2.nombre, ' ', p2.apellido) AS paciente_solapado
                FROM turnos t1
                JOIN turnos t2
                  ON t1.usuario_id = t2.usuario_id
                 AND t1.id < t2.id
                 AND t1.fecha_inicio < t2.fecha_fin
                 AND t1.fecha_fin > t2.fecha_inicio
                JOIN usuarios u ON u.id = t1.usuario_id
                JOIN pacientes p1 ON p1.id = t1.paciente_id
                JOIN pacientes p2 ON p2.id = t2.paciente_id
                WHERE DATE(t1.fecha_inicio) = %s
                  AND DATE(t2.fecha_inicio) = %s
                ORDER BY u.nombre ASC, t1.fecha_inicio ASC
            """, (hoy, hoy))
            data["alertas"]["turnos_superpuestos"] = _normalizar_rows(cursor.fetchall())

            cursor.execute("""
                SELECT u.id AS usuario_id, u.nombre AS profesional,
                       d.hora_inicio, d.hora_fin
                FROM usuarios u
                JOIN disponibilidades d ON d.usuario_id = u.id
                LEFT JOIN turnos t
                  ON t.usuario_id = u.id
                 AND DATE(t.fecha_inicio) = %s
                WHERE u.activo = 1
                  AND u.rol IN ('profesional', 'area')
                  AND d.dia_semana = %s
                  AND d.activo = 1
                  AND t.id IS NULL
                ORDER BY u.nombre ASC
            """, (hoy, dia_hoy))
            data["alertas"]["agenda_vacia"] = _normalizar_rows(cursor.fetchall())

            data["resumen"] = {
                "turnos_hoy": len(data["turnos"]),
                "disponibilidad_hoy": len(data["disponibilidad_hoy"]),
                "turnos_superpuestos": len(data["alertas"]["turnos_superpuestos"]),
            }

        else:
            return jsonify({"error": "Rol no reconocido"}), 403

        _agregar_comunicados(cursor, data, rol, user_id)
        data["estadisticas"] = data["resumen"]
        return jsonify(data)

    except Exception as e:
        print("Error en /api/dashboard:", e)
        return jsonify({"error": str(e)}), 500

    finally:
        cursor.close()
        conn.close()


@bp_dashboard.route("/api/dashboard/semanal", methods=["GET"])
@login_required
def get_dashboard_semanal():
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)

    rol = current_user.rol
    user_id = current_user.id

    hoy = date.today()
    hasta_7_dias = hoy + timedelta(days=6)

    try:
        if rol in ["profesional", "area"]:
            cursor.execute("""
                SELECT DATE(fecha_inicio) AS dia, COUNT(*) AS total
                FROM (
                    SELECT fecha_inicio FROM turnos
                    WHERE usuario_id = %s
                      AND DATE(fecha_inicio) BETWEEN %s AND %s
                    UNION ALL
                    SELECT tg.fecha_inicio FROM turnos_grupales tg
                    JOIN grupo_miembros gm ON gm.grupo_id = tg.grupo_id
                    WHERE gm.usuario_id = %s
                      AND DATE(tg.fecha_inicio) BETWEEN %s AND %s
                ) sub
                GROUP BY DATE(fecha_inicio)
                ORDER BY dia ASC
            """, (user_id, hoy, hasta_7_dias, user_id, hoy, hasta_7_dias))
        else:
            cursor.execute("""
                SELECT DATE(fecha_inicio) AS dia, COUNT(*) AS total
                FROM (
                    SELECT fecha_inicio FROM turnos
                    WHERE DATE(fecha_inicio) BETWEEN %s AND %s
                    UNION ALL
                    SELECT fecha_inicio FROM turnos_grupales
                    WHERE DATE(fecha_inicio) BETWEEN %s AND %s
                ) sub
                GROUP BY DATE(fecha_inicio)
                ORDER BY dia ASC
            """, (hoy, hasta_7_dias, hoy, hasta_7_dias))

        turnos = cursor.fetchall()

        if rol in ["profesional", "area"]:
            cursor.execute("""
                SELECT DATE(fecha_inicio) AS dia, COUNT(*) AS total
                FROM ausencias
                WHERE usuario_id = %s
                AND DATE(fecha_inicio) BETWEEN %s AND %s
                GROUP BY DATE(fecha_inicio)
                ORDER BY dia ASC
            """, (user_id, hoy, hasta_7_dias))
        else:
            cursor.execute("""
                SELECT DATE(fecha_inicio) AS dia, COUNT(*) AS total
                FROM ausencias
                WHERE DATE(fecha_inicio) BETWEEN %s AND %s
                GROUP BY DATE(fecha_inicio)
                ORDER BY dia ASC
            """, (hoy, hasta_7_dias))

        ausencias = cursor.fetchall()

        labels = []
        valores_turnos = []
        valores_ausencias = []

        for i in range(7):
            dia = hoy + timedelta(days=i)
            labels.append(dia.strftime("%d/%m"))

            turno = next((t["total"] for t in turnos if t["dia"] == dia), 0)
            ausencia = next((a["total"] for a in ausencias if a["dia"] == dia), 0)

            valores_turnos.append(turno)
            valores_ausencias.append(ausencia)

        return jsonify({
            "labels": labels,
            "turnos": valores_turnos,
            "ausencias": valores_ausencias
        })

    except Exception as e:
        print("Error en /api/dashboard/semanal:", e)
        return jsonify({"error": str(e)}), 500

    finally:
        cursor.close()
        conn.close()
