import json
import os
from datetime import date, datetime, time, timedelta

from flask import Blueprint, current_app, jsonify, request, send_file
from flask_login import current_user, login_required
from mysql.connector import IntegrityError
from werkzeug.utils import secure_filename

from app.utils.permisos import requiere_rol

from app.atenciones.catalogo import (
    CAMPOS_INGRESO,
    ESPECIALIDADES,
    campos_formulario_nuevo,
    especialidad_por_codigo,
    faltantes_ingreso,
    validar_respuestas,
)
from app.atenciones.horarios import (
    ANCLA_GRUPO,
    ANCLA_PROFESIONAL,
    PASO_GRUPO_MINUTOS,
    bloques_comunes,
    huecos_en_grilla,
    semana_de,
)
from app.database import get_connection
from app.routes.turnos_routes import _alinear_turno_grupal
from app.utils.pantalla import generar_clave, hash_clave

bp_atenciones = Blueprint("atenciones", __name__)

_SEXOS_VALIDOS = frozenset({"Masculino", "Femenino", "Otro"})

_CAMPOS_PACIENTE_SELECT = ", ".join((*CAMPOS_INGRESO, "telefono"))

_HEADER_VISITA = "X-Atencion-Visita"

_DIAS_ES = (
    "Lunes",
    "Martes",
    "Miercoles",
    "Jueves",
    "Viernes",
    "Sabado",
    "Domingo",
)

_ARCHIVO_MAX_BYTES = 20 * 1024 * 1024
_ARCHIVO_EXTENSIONES = frozenset({".pdf", ".jpg", ".jpeg", ".png"})

_CAMPOS_ARCHIVO = frozenset({"orden", "orden_derivacion", "estudios_complementarios"})


def _texto_vacio(valor) -> bool:
    if valor is None:
        return True
    if isinstance(valor, str):
        return not valor.strip()
    return False


def _payload_ingreso(data: dict, campos=None) -> tuple[dict | None, str | None]:
    if not data or not str(data.get("dni") or "").strip():
        return None, "El DNI es obligatorio"
    pedidos = CAMPOS_INGRESO if campos is None else campos
    ingress = {}
    for campo in pedidos:
        valor = data.get(campo)
        if campo == "telefono_o_celular" and _texto_vacio(valor):
            valor = data.get("celular")
        if _texto_vacio(valor):
            return None, f"Falta el campo {campo}"
        ingress[campo] = valor
    sexo = ingress.get("sexo")
    if sexo is not None and sexo not in _SEXOS_VALIDOS:
        return None, "sexo debe ser Masculino, Femenino u Otro"
    return ingress, None


def _visita_token() -> str | None:
    return (request.headers.get(_HEADER_VISITA) or "").strip() or None


def _uploads_root() -> str:
    configured = current_app.config.get("UPLOAD_FOLDER")
    if current_app.testing and (not configured or configured == "/app/uploads"):
        return os.path.join(os.getcwd(), "uploads")
    return configured or os.path.join(os.getcwd(), "uploads")


def _atenciones_archivos_root(solicitud_id: int) -> str:
    return os.path.join(_uploads_root(), "atenciones", str(solicitud_id))


def _combinar_fecha_hora(dia: date, hora) -> datetime:
    if isinstance(hora, timedelta):
        total = int(hora.total_seconds())
        horas, resto = divmod(total, 3600)
        minutos, segundos = divmod(resto, 60)
        return datetime.combine(dia, time(horas, minutos, segundos))
    if isinstance(hora, str):
        partes = hora.split(":")
        return datetime.combine(
            dia,
            time(int(partes[0]), int(partes[1]), int(partes[2]) if len(partes) > 2 else 0),
        )
    return datetime.combine(dia, hora)


def _cargar_solicitud_por_visita(cursor, token_hash: str, solicitud_id: int | None = None):
    if solicitud_id is not None:
        cursor.execute(
            """
            SELECT id, paciente_id, especialidad_codigo, estado
            FROM solicitudes_atencion
            WHERE id = %s AND visita_token_hash = %s
            LIMIT 1
            """,
            (solicitud_id, token_hash),
        )
    else:
        cursor.execute(
            """
            SELECT id, paciente_id, especialidad_codigo, estado
            FROM solicitudes_atencion
            WHERE visita_token_hash = %s
            LIMIT 1
            """,
            (token_hash,),
        )
    return cursor.fetchone()


def _resolver_destino(cursor, esp: dict) -> dict | None:
    nombre = str(esp.get("destino_nombre") or "").strip().upper()
    if esp.get("destino_tipo") == "profesional":
        cursor.execute(
            """
            SELECT id, nombre, duracion_turno, rol
            FROM usuarios
            WHERE UPPER(TRIM(nombre)) = %s AND activo = 1
            LIMIT 1
            """,
            (nombre,),
        )
    else:
        cursor.execute(
            """
            SELECT id, nombre
            FROM grupos_profesionales
            WHERE UPPER(TRIM(nombre)) = %s
            LIMIT 1
            """,
            (nombre,),
        )
    return cursor.fetchone()


def _puede_completar_solicitud(solicitud: dict, codigo: str) -> bool:
    if solicitud.get("estado") not in ("pendiente", "contactada"):
        return False
    actual = solicitud.get("especialidad_codigo")
    if actual is None:
        return True
    return actual == codigo


def _intervalos(filas) -> list[tuple[datetime, datetime]]:
    return [
        (fila["fecha_inicio"], fila["fecha_fin"])
        for fila in filas
        if fila.get("fecha_inicio") and fila.get("fecha_fin")
    ]


def _bloques_de_disponibilidad(filas, semana: date) -> list[tuple[datetime, datetime]]:
    bloques: list[tuple[datetime, datetime]] = []
    for offset in range(7):
        dia = semana + timedelta(days=offset)
        dia_es = _DIAS_ES[dia.weekday()]
        for fila in filas:
            if fila.get("dia_semana") != dia_es:
                continue
            bloques.append(
                (
                    _combinar_fecha_hora(dia, fila["hora_inicio"]),
                    _combinar_fecha_hora(dia, fila["hora_fin"]),
                )
            )
    return bloques


def _rangos_de(cursor, tabla: str, usuario_ids: list[int], desde: datetime, hasta: datetime):
    if not usuario_ids or tabla not in ("ausencias", "turnos"):
        return []
    marcas = ",".join(["%s"] * len(usuario_ids))
    cursor.execute(
        f"""
        SELECT fecha_inicio, fecha_fin
        FROM {tabla}
        WHERE usuario_id IN ({marcas})
          AND fecha_inicio < %s
          AND fecha_fin > %s
        """,
        tuple(usuario_ids) + (hasta, desde),
    )
    return _intervalos(cursor.fetchall())


def _huecos_grupo(cursor, grupo_id: int, semana: date, ahora: datetime) -> list[datetime]:
    cursor.execute(
        """
        SELECT u.id AS usuario_id, u.rol
        FROM grupo_miembros gm
        JOIN usuarios u ON u.id = gm.usuario_id
        WHERE gm.grupo_id = %s AND u.activo = 1
        """,
        (grupo_id,),
    )
    miembros = cursor.fetchall()
    if not miembros:
        return []

    ids = [miembro["usuario_id"] for miembro in miembros]
    marcas = ",".join(["%s"] * len(ids))
    cursor.execute(
        f"""
        SELECT usuario_id, dia_semana, hora_inicio, hora_fin
        FROM disponibilidades
        WHERE activo = 1 AND usuario_id IN ({marcas})
        """,
        tuple(ids),
    )
    filas = cursor.fetchall()
    por_persona: list[list[tuple[datetime, datetime]]] = []
    for miembro in miembros:
        propias = [fila for fila in filas if fila["usuario_id"] == miembro["usuario_id"]]
        por_persona.append(_bloques_de_disponibilidad(propias, semana))
    bloques = bloques_comunes(por_persona)

    desde = datetime.combine(semana, time.min)
    hasta = desde + timedelta(days=7)
    con_agenda = [miembro["usuario_id"] for miembro in miembros if miembro.get("rol") != "area"]
    ocupados = _rangos_de(cursor, "ausencias", ids, desde, hasta)
    ocupados.extend(_rangos_de(cursor, "turnos", con_agenda, desde, hasta))
    cursor.execute(
        """
        SELECT fecha_inicio, fecha_fin
        FROM turnos_grupales
        WHERE grupo_id = %s
          AND fecha_inicio < %s
          AND fecha_fin > %s
        """,
        (grupo_id, hasta, desde),
    )
    ocupados.extend(_intervalos(cursor.fetchall()))
    return huecos_en_grilla(bloques, ocupados, ahora, PASO_GRUPO_MINUTOS, ANCLA_GRUPO)


def _huecos_profesional(
    cursor, usuario_id: int, duracion: int, semana: date, ahora: datetime, rol: str | None
) -> list[datetime]:
    cursor.execute(
        """
        SELECT dia_semana, hora_inicio, hora_fin
        FROM disponibilidades
        WHERE usuario_id = %s AND activo = 1
        """,
        (usuario_id,),
    )
    bloques = _bloques_de_disponibilidad(cursor.fetchall(), semana)
    desde = datetime.combine(semana, time.min)
    hasta = desde + timedelta(days=7)
    ocupados = _rangos_de(cursor, "ausencias", [usuario_id], desde, hasta)
    if rol != "area":
        ocupados.extend(_rangos_de(cursor, "turnos", [usuario_id], desde, hasta))
    return huecos_en_grilla(bloques, ocupados, ahora, int(duracion or 30), ANCLA_PROFESIONAL)


def _calcular_huecos(
    cursor, esp: dict, semana: date, ahora: datetime | None = None, *, destino: dict | None = None
) -> list[datetime]:
    ahora = ahora or datetime.now().replace(second=0, microsecond=0)
    if destino is None:
        destino = _resolver_destino(cursor, esp)
    if not destino:
        return []
    if esp.get("destino_tipo") == "grupo":
        return _huecos_grupo(cursor, destino["id"], semana, ahora)
    return _huecos_profesional(
        cursor,
        destino["id"],
        int(destino.get("duracion_turno") or 30),
        semana,
        ahora,
        destino.get("rol"),
    )


def _horario_en_huecos(huecos: list[datetime], inicio: datetime) -> bool:
    return any(abs((h - inicio).total_seconds()) < 1 for h in huecos)


def _duracion_turno_especialidad(cursor, esp: dict) -> int:
    if esp.get("destino_tipo") == "grupo":
        return 30
    destino = _resolver_destino(cursor, esp)
    if not destino:
        return 30
    return int(destino.get("duracion_turno") or 30)


def _guardar_archivos_solicitud(cursor, solicitud_id: int, archivos_subidos: dict) -> str | None:
    for campo, archivo in archivos_subidos.items():
        if not archivo or not archivo.filename:
            continue
        nombre_original = archivo.filename.strip()
        nombre_seguro = secure_filename(nombre_original)
        extension = os.path.splitext(nombre_seguro)[1].lower()
        if extension not in _ARCHIVO_EXTENSIONES:
            return f"Formato no permitido para {nombre_original}"
        contenido = archivo.read()
        if len(contenido) > _ARCHIVO_MAX_BYTES:
            return f"El archivo {nombre_original} supera el tamaño máximo"
        destino_dir = _atenciones_archivos_root(solicitud_id)
        os.makedirs(destino_dir, exist_ok=True)
        ruta = os.path.join(destino_dir, nombre_seguro)
        with open(ruta, "wb") as destino:
            destino.write(contenido)
        cursor.execute(
            """
            INSERT INTO solicitud_atencion_archivos (
                solicitud_id, campo, nombre_original, ruta
            ) VALUES (%s, %s, %s, %s)
            """,
            (solicitud_id, campo, nombre_original, ruta),
        )
    return None


def _respuesta_confirmar(paciente_id, solicitud_id, visita_token, nombre, apellido):
    return jsonify(
        {
            "paciente_id": paciente_id,
            "solicitud_id": solicitud_id,
            "visita_token": visita_token,
            "nombre": nombre,
            "apellido": apellido,
        }
    )


@bp_atenciones.route("/api/atenciones/identidad", methods=["POST"])
def consultar_identidad():
    data = request.get_json(silent=True) or {}
    dni = str(data.get("dni") or "").strip()
    if not dni:
        return jsonify({"error": "El DNI es obligatorio"}), 400

    conn = get_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute(
            f"""
            SELECT id, {_CAMPOS_PACIENTE_SELECT}
            FROM pacientes
            WHERE dni = %s
            LIMIT 1
            """,
            (dni,),
        )
        paciente = cursor.fetchone()
        if not paciente:
            return jsonify({"existe": False, "faltantes": list(campos_formulario_nuevo())})

        return jsonify(
            {
                "existe": True,
                "nombre": paciente.get("nombre"),
                "apellido": paciente.get("apellido"),
                "faltantes": faltantes_ingreso(paciente),
            }
        )
    finally:
        cursor.close()
        conn.close()


@bp_atenciones.route("/api/atenciones/especialidades", methods=["GET"])
def listar_especialidades():
    token = _visita_token()
    if not token:
        return jsonify({"error": "Visita no encontrada"}), 404

    conn = get_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        token_hash = hash_clave(token)
        if not _cargar_solicitud_por_visita(cursor, token_hash):
            return jsonify({"error": "Visita no encontrada"}), 404

        items = []
        for esp in ESPECIALIDADES:
            destino = _resolver_destino(cursor, esp)
            if not destino:
                continue
            items.append(
                {
                    "codigo": esp["codigo"],
                    "nombre": esp["nombre"],
                    "destino": destino.get("nombre"),
                }
            )
        return jsonify(items)
    finally:
        cursor.close()
        conn.close()


@bp_atenciones.route("/api/atenciones/especialidades/<codigo>/huecos", methods=["GET"])
def listar_huecos_especialidad(codigo: str):
    token = _visita_token()
    equipo = current_user.is_authenticated and current_user.rol in ("director", "administrativo")
    if not token and not equipo:
        return jsonify({"error": "Visita no encontrada"}), 404

    semana_raw = (request.args.get("semana") or "").strip()
    if not semana_raw:
        return jsonify({"error": "semana es obligatorio"}), 400
    try:
        semana = date.fromisoformat(semana_raw)
    except ValueError:
        return jsonify({"error": "semana inválida"}), 400
    if semana.weekday() != 0:
        return jsonify({"error": "semana debe ser un lunes"}), 400

    esp = especialidad_por_codigo(codigo)
    if not esp:
        return jsonify({"error": "Especialidad desconocida"}), 404

    conn = get_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        if token:
            token_hash = hash_clave(token)
            if not _cargar_solicitud_por_visita(cursor, token_hash):
                return jsonify({"error": "Visita no encontrada"}), 404

        huecos = _calcular_huecos(cursor, esp, semana)
        return jsonify([h.isoformat(sep="T") for h in huecos])
    finally:
        cursor.close()
        conn.close()


@bp_atenciones.route("/api/atenciones/solicitudes/<int:solicitud_id>", methods=["POST"])
def enviar_solicitud_especialidad(solicitud_id: int):
    token = _visita_token()
    if not token:
        return jsonify({"error": "Visita no encontrada"}), 404

    codigo = (request.form.get("especialidad_codigo") or "").strip()
    if not codigo:
        return jsonify({"error": "especialidad_codigo es obligatorio"}), 400

    esp = especialidad_por_codigo(codigo)
    if not esp:
        return jsonify({"error": "Especialidad desconocida"}), 404

    raw_respuestas = request.form.get("respuestas") or ""
    try:
        respuestas = json.loads(raw_respuestas) if raw_respuestas else {}
    except json.JSONDecodeError:
        return jsonify({"error": "respuestas debe ser JSON válido"}), 400
    if not isinstance(respuestas, dict):
        return jsonify({"error": "respuestas debe ser un objeto JSON"}), 400

    archivos_presentes = {
        campo for campo in _CAMPOS_ARCHIVO if request.files.get(campo) and request.files[campo].filename
    }

    conn = get_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        token_hash = hash_clave(token)
        solicitud = _cargar_solicitud_por_visita(cursor, token_hash, solicitud_id)
        if not solicitud:
            return jsonify({"error": "Visita no encontrada"}), 404
        if not _puede_completar_solicitud(solicitud, codigo):
            return jsonify({"error": "La solicitud no puede completarse"}), 409

        error_validacion = validar_respuestas(codigo, respuestas, archivos_presentes)
        if error_validacion:
            return jsonify({"error": error_validacion}), 400

        horario_preferido_inicio = None
        horario_preferido_fin = None
        horario_raw = respuestas.get("horario_inicio")
        if horario_raw not in (None, ""):
            try:
                horario_inicio = datetime.fromisoformat(str(horario_raw))
            except ValueError:
                return jsonify({"error": "horario_inicio inválido"}), 400

            semana = semana_de(horario_inicio.date())
            huecos = _calcular_huecos(cursor, esp, semana, horario_inicio)
            if not _horario_en_huecos(huecos, horario_inicio.replace(second=0, microsecond=0)):
                return jsonify({"error": "El horario elegido ya no está disponible"}), 409

            duracion = _duracion_turno_especialidad(cursor, esp)
            horario_fin = horario_inicio + timedelta(minutes=duracion)
            horario_preferido_inicio = horario_inicio.strftime("%Y-%m-%d %H:%M:%S")
            horario_preferido_fin = horario_fin.strftime("%Y-%m-%d %H:%M:%S")

        archivos_subidos = {
            campo: request.files.get(campo) for campo in _CAMPOS_ARCHIVO if campo in request.files
        }
        error_archivo = _guardar_archivos_solicitud(cursor, solicitud_id, archivos_subidos)
        if error_archivo:
            conn.rollback()
            return jsonify({"error": error_archivo}), 400

        cursor.execute(
            """
            UPDATE solicitudes_atencion
            SET especialidad_codigo = %s,
                respuestas_json = %s,
                horario_preferido_inicio = %s,
                horario_preferido_fin = %s
            WHERE id = %s
            """,
            (
                codigo,
                json.dumps(respuestas, ensure_ascii=False),
                horario_preferido_inicio,
                horario_preferido_fin,
                solicitud_id,
            ),
        )
        conn.commit()
        return jsonify({"ok": True, "solicitud_id": solicitud_id}), 200
    except Exception:
        conn.rollback()
        raise
    finally:
        cursor.close()
        conn.close()


@bp_atenciones.route("/api/atenciones/identidad/confirmar", methods=["POST"])
def confirmar_identidad():
    data = request.get_json(silent=True) or {}
    dni = str(data.get("dni") or "").strip()
    if not dni:
        return jsonify({"error": "El DNI es obligatorio"}), 400
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)
    visita_token = generar_clave()
    token_hash = hash_clave(visita_token)
    paciente_nuevo = False

    try:
        cursor.execute(
            f"""
            SELECT id, {_CAMPOS_PACIENTE_SELECT}
            FROM pacientes
            WHERE dni = %s
            LIMIT 1
            """,
            (dni,),
        )
        paciente = cursor.fetchone()
        if paciente and not faltantes_ingreso(paciente):
            ingress = {}
        else:
            ingress, error = _payload_ingreso(
                data,
                faltantes_ingreso(paciente) if paciente else campos_formulario_nuevo(),
            )
            if error:
                return jsonify({"error": error}), 400

        if not paciente:
            paciente_nuevo = True
            cursor.execute(
                """
                SELECT MAX(CAST(nro_hc AS UNSIGNED)) AS max_nro
                FROM pacientes
                """
            )
            row = cursor.fetchone()
            max_nro = int(row["max_nro"] or 0) if row and row.get("max_nro") is not None else 0
            siguiente_hc = str(max_nro + 1)
            nombre = str(ingress["nombre"]).strip().upper()
            apellido = str(ingress["apellido"]).strip().upper()
            try:
                cursor.execute(
                    """
                    INSERT INTO pacientes (
                        nro_hc, dni, nombre, apellido, fecha_nacimiento, sexo,
                        celular, email, direccion, codigo_postal, cobertura, nro_certificado,
                        registrado_por
                    ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, NULL)
                    """,
                    (
                        siguiente_hc,
                        dni,
                        nombre,
                        apellido,
                        ingress["fecha_nacimiento"],
                        ingress["sexo"],
                        ingress.get("telefono_o_celular") or ingress.get("celular"),
                        ingress["email"],
                        ingress["direccion"],
                        ingress["codigo_postal"],
                        ingress["cobertura"],
                        ingress["nro_certificado"],
                    ),
                )
                paciente_id = cursor.lastrowid
                paciente = {
                    "id": paciente_id,
                    "nombre": nombre,
                    "apellido": apellido,
                    **ingress,
                }
            except IntegrityError:
                conn.rollback()
                cursor.execute(
                    f"""
                    SELECT id, nombre, apellido, {_CAMPOS_PACIENTE_SELECT}
                    FROM pacientes
                    WHERE dni = %s
                    LIMIT 1
                    """,
                    (dni,),
                )
                paciente = cursor.fetchone()
                if not paciente:
                    return jsonify({"error": "No se pudo confirmar la identidad"}), 500
                paciente_id = paciente["id"]
                paciente_nuevo = False
                nombre = paciente.get("nombre")
                apellido = paciente.get("apellido")
        else:
            paciente_id = paciente["id"]
            nombre = paciente.get("nombre")
            apellido = paciente.get("apellido")
            actualizaciones = []
            valores = []
            for campo in faltantes_ingreso(paciente):
                valor = ingress[campo]
                columna = "celular" if campo == "telefono_o_celular" else campo
                if columna in ("nombre", "apellido") and isinstance(valor, str):
                    valor = valor.strip().upper()
                actualizaciones.append(f"{columna} = %s")
                valores.append(valor)
                paciente[columna] = valor
            if actualizaciones:
                valores.append(paciente_id)
                cursor.execute(
                    f"UPDATE pacientes SET {', '.join(actualizaciones)} WHERE id = %s",
                    tuple(valores),
                )
                nombre = paciente.get("nombre")
                apellido = paciente.get("apellido")

        cursor.execute(
            """
            SELECT id
            FROM solicitudes_atencion
            WHERE paciente_id = %s
              AND especialidad_codigo IS NULL
              AND estado IN ('pendiente', 'contactada')
            ORDER BY id DESC
            LIMIT 1
            """,
            (paciente_id,),
        )
        solicitud = cursor.fetchone()

        if solicitud:
            solicitud_id = solicitud["id"]
            cursor.execute(
                """
                UPDATE solicitudes_atencion
                SET visita_token_hash = %s
                WHERE id = %s
                """,
                (token_hash, solicitud_id),
            )
            status = 200
        else:
            cursor.execute(
                """
                INSERT INTO solicitudes_atencion (
                    paciente_id, especialidad_codigo, estado, visita_token_hash
                ) VALUES (%s, NULL, 'pendiente', %s)
                """,
                (paciente_id, token_hash),
            )
            solicitud_id = cursor.lastrowid
            status = 201 if paciente_nuevo else 200

        conn.commit()
        resp = _respuesta_confirmar(
            paciente_id,
            solicitud_id,
            visita_token,
            nombre,
            apellido,
        )
        return resp, status
    except Exception:
        conn.rollback()
        raise
    finally:
        cursor.close()
        conn.close()


_ROLES_BANDEJA = ("director", "administrativo")


def _bloquear_solicitud(cursor, solicitud_id: int):
    cursor.execute(
        """
        SELECT id, paciente_id, especialidad_codigo, estado, respuestas_json
        FROM solicitudes_atencion
        WHERE id = %s
        FOR UPDATE
        """,
        (solicitud_id,),
    )
    return cursor.fetchone()


def _iso(valor):
    if valor is None:
        return None
    if hasattr(valor, "isoformat"):
        return valor.isoformat(sep=" ")
    return str(valor)


def _respuestas_dict(raw) -> dict:
    if not raw:
        return {}
    if isinstance(raw, dict):
        return raw
    try:
        respuestas = json.loads(raw)
    except json.JSONDecodeError:
        return {}
    return respuestas if isinstance(respuestas, dict) else {}


def _motivo_guardado(solicitud: dict) -> str:
    raw = solicitud.get("respuestas_json")
    if not raw:
        return ""
    try:
        respuestas = json.loads(raw)
    except json.JSONDecodeError:
        return ""
    motivo = respuestas.get("motivo") if isinstance(respuestas, dict) else ""
    return "" if motivo is None else str(motivo)


@bp_atenciones.route("/api/atenciones/solicitudes", methods=["GET"])
@login_required
@requiere_rol(*_ROLES_BANDEJA)
def listar_solicitudes():
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute(
            """
            SELECT s.id, s.paciente_id, s.especialidad_codigo, s.estado,
                   s.horario_preferido_inicio, s.horario_preferido_fin,
                   s.turno_id, s.turno_grupal_id, s.respuestas_json,
                   p.nombre, p.apellido, p.dni, p.nro_hc, p.celular, p.telefono,
                   p.email, p.direccion, p.codigo_postal, p.cobertura, p.nro_certificado
            FROM solicitudes_atencion s
            JOIN pacientes p ON p.id = s.paciente_id
            ORDER BY s.id DESC
            """
        )
        filas = []
        for row in cursor.fetchall():
            esp = especialidad_por_codigo(row.get("especialidad_codigo") or "")
            respuestas = _respuestas_dict(row.get("respuestas_json"))
            filas.append(
                {
                    "id": row["id"],
                    "paciente_id": row["paciente_id"],
                    "nombre": row.get("nombre"),
                    "apellido": row.get("apellido"),
                    "dni": row.get("dni"),
                    "nro_hc": row.get("nro_hc"),
                    "celular": row.get("celular"),
                    "telefono": row.get("telefono"),
                    "email": row.get("email"),
                    "direccion": row.get("direccion"),
                    "codigo_postal": row.get("codigo_postal"),
                    "cobertura": row.get("cobertura"),
                    "nro_certificado": row.get("nro_certificado"),
                    "especialidad_codigo": row.get("especialidad_codigo"),
                    "especialidad": esp["nombre"] if esp else None,
                    "destino": esp["destino_nombre"] if esp else None,
                    "estado": row["estado"],
                    "horario_preferido_inicio": _iso(row.get("horario_preferido_inicio")),
                    "horario_preferido_fin": _iso(row.get("horario_preferido_fin")),
                    "turno_id": row.get("turno_id"),
                    "turno_grupal_id": row.get("turno_grupal_id"),
                    "respuestas": respuestas,
                    "archivos": [],
                }
            )
        if filas:
            cursor.execute(
                """
                SELECT id, solicitud_id, campo, nombre_original
                FROM solicitud_atencion_archivos
                WHERE solicitud_id IN ({})
                """.format(",".join(["%s"] * len(filas))),
                tuple(item["id"] for item in filas),
            )
            por_solicitud = {item["id"]: item for item in filas}
            for archivo in cursor.fetchall():
                por_solicitud[archivo["solicitud_id"]]["archivos"].append(
                    {
                        "id": archivo["id"],
                        "campo": archivo["campo"],
                        "nombre_original": archivo["nombre_original"],
                    }
                )
        return jsonify(filas)
    finally:
        cursor.close()
        conn.close()


@bp_atenciones.route("/api/atenciones/archivos/<int:archivo_id>", methods=["GET"])
@login_required
@requiere_rol(*_ROLES_BANDEJA)
def descargar_archivo_solicitud(archivo_id: int):
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute(
            """
            SELECT nombre_original, ruta
            FROM solicitud_atencion_archivos
            WHERE id = %s
            LIMIT 1
            """,
            (archivo_id,),
        )
        archivo = cursor.fetchone()
        if not archivo or not os.path.isfile(archivo["ruta"]):
            return jsonify({"error": "Archivo no encontrado"}), 404
        return send_file(archivo["ruta"], as_attachment=True, download_name=archivo["nombre_original"])
    finally:
        cursor.close()
        conn.close()


@bp_atenciones.route("/api/atenciones/solicitudes/<int:solicitud_id>/contacto", methods=["POST"])
@login_required
@requiere_rol(*_ROLES_BANDEJA)
def contactar_solicitud(solicitud_id: int):
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        solicitud = _bloquear_solicitud(cursor, solicitud_id)
        if not solicitud:
            return jsonify({"error": "Solicitud no encontrada"}), 404
        if solicitud["estado"] != "pendiente":
            return jsonify({"error": "La solicitud no se puede contactar"}), 409
        cursor.execute(
            """
            UPDATE solicitudes_atencion
            SET estado = 'contactada', contactada_por = %s
            WHERE id = %s
            """,
            (current_user.id, solicitud_id),
        )
        conn.commit()
        return jsonify({"estado": "contactada", "solicitud_id": solicitud_id})
    except Exception:
        conn.rollback()
        raise
    finally:
        cursor.close()
        conn.close()


@bp_atenciones.route("/api/atenciones/solicitudes/<int:solicitud_id>/descarte", methods=["POST"])
@login_required
@requiere_rol(*_ROLES_BANDEJA)
def descartar_solicitud(solicitud_id: int):
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        solicitud = _bloquear_solicitud(cursor, solicitud_id)
        if not solicitud:
            return jsonify({"error": "Solicitud no encontrada"}), 404
        if solicitud["estado"] not in ("pendiente", "contactada"):
            return jsonify({"error": "La solicitud no se puede descartar"}), 409
        cursor.execute(
            """
            UPDATE solicitudes_atencion
            SET estado = 'descartada'
            WHERE id = %s
            """,
            (solicitud_id,),
        )
        conn.commit()
        return jsonify({"estado": "descartada", "solicitud_id": solicitud_id})
    except Exception:
        conn.rollback()
        raise
    finally:
        cursor.close()
        conn.close()


@bp_atenciones.route("/api/atenciones/solicitudes/<int:solicitud_id>/agenda", methods=["POST"])
@login_required
@requiere_rol(*_ROLES_BANDEJA)
def agendar_solicitud(solicitud_id: int):
    data = request.get_json(silent=True) or {}
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        # Availability must see bookings committed while waiting for the agenda lock.
        conn.start_transaction(isolation_level="READ COMMITTED")
        solicitud = _bloquear_solicitud(cursor, solicitud_id)
        if not solicitud:
            return jsonify({"error": "Solicitud no encontrada"}), 404
        if not solicitud.get("especialidad_codigo"):
            return jsonify({"error": "La solicitud no tiene especialidad"}), 400
        if solicitud["estado"] not in ("pendiente", "contactada"):
            return jsonify({"error": "La solicitud no se puede agendar"}), 409

        esp = especialidad_por_codigo(solicitud["especialidad_codigo"])
        if not esp:
            return jsonify({"error": "Especialidad desconocida"}), 404
        destino = _resolver_destino(cursor, esp)
        if not destino:
            return jsonify({"error": "Destino no encontrado"}), 409

        horario_raw = data.get("horario_inicio")
        if not horario_raw:
            return jsonify({"error": "horario_inicio es obligatorio"}), 400
        try:
            horario_inicio = datetime.fromisoformat(str(horario_raw)).replace(second=0, microsecond=0)
        except ValueError:
            return jsonify({"error": "horario_inicio inválido"}), 400

        es_grupal = esp.get("destino_tipo") == "grupo"
        if es_grupal:
            cursor.execute("SELECT id FROM grupos_profesionales WHERE id = %s FOR UPDATE", (destino["id"],))
        else:
            cursor.execute(
                "SELECT id, duracion_turno, rol FROM usuarios WHERE id = %s AND activo = 1 FOR UPDATE",
                (destino["id"],),
            )
        destino = cursor.fetchone()
        if not destino:
            return jsonify({"error": "Destino no encontrado"}), 409

        huecos = _calcular_huecos(
            cursor, esp, semana_de(horario_inicio.date()), horario_inicio, destino=destino
        )
        if not _horario_en_huecos(huecos, horario_inicio):
            return jsonify({"error": "El horario elegido ya no está disponible"}), 409

        motivo = _motivo_guardado(solicitud)
        if es_grupal:
            _inicio, fin, _ajuste, err = _alinear_turno_grupal(horario_inicio, None)
            if err:
                return jsonify({"error": err}), 400
            cursor.execute(
                """
                INSERT INTO turnos_grupales (
                    grupo_id, paciente_id, fecha_inicio, fecha_fin, motivo, creado_por, observaciones
                ) VALUES (%s, %s, %s, %s, %s, %s, %s)
                """,
                (
                    destino["id"],
                    solicitud["paciente_id"],
                    horario_inicio.strftime("%Y-%m-%d %H:%M:%S"),
                    fin.strftime("%Y-%m-%d %H:%M:%S"),
                    motivo,
                    current_user.id,
                    None,
                ),
            )
            turno_grupal_id = cursor.lastrowid
            turno_id = None
        else:
            duracion = int(destino.get("duracion_turno") or 30)
            fin = horario_inicio + timedelta(minutes=duracion)
            cursor.execute(
                """
                INSERT INTO turnos (
                    paciente_id, usuario_id, fecha_inicio, fecha_fin, motivo, observaciones,
                    es_sobreturno, creado_por, creado_en
                ) VALUES (%s, %s, %s, %s, %s, %s, 0, %s, NOW())
                """,
                (
                    solicitud["paciente_id"],
                    destino["id"],
                    horario_inicio.strftime("%Y-%m-%d %H:%M:%S"),
                    fin.strftime("%Y-%m-%d %H:%M:%S"),
                    motivo,
                    None,
                    current_user.id,
                ),
            )
            turno_id = cursor.lastrowid
            turno_grupal_id = None

        cursor.execute(
            """
            UPDATE solicitudes_atencion
            SET estado = 'agendada',
                turno_id = %s,
                turno_grupal_id = %s,
                agendada_por = %s
            WHERE id = %s
            """,
            (turno_id, turno_grupal_id, current_user.id, solicitud_id),
        )
        conn.commit()
        return jsonify(
            {
                "estado": "agendada",
                "solicitud_id": solicitud_id,
                "turno_id": turno_id,
                "turno_grupal_id": turno_grupal_id,
            }
        ), 201
    except Exception:
        conn.rollback()
        raise
    finally:
        cursor.close()
        conn.close()
