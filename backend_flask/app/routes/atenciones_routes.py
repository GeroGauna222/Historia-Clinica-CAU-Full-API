from flask import Blueprint, jsonify, request
from mysql.connector import IntegrityError

from app.atenciones.catalogo import CAMPOS_INGRESO, faltantes_ingreso
from app.database import get_connection
from app.utils.pantalla import generar_clave, hash_clave

bp_atenciones = Blueprint("atenciones", __name__)

_SEXOS_VALIDOS = frozenset({"Masculino", "Femenino", "Otro"})

_CAMPOS_PACIENTE_SELECT = ", ".join(CAMPOS_INGRESO)


def _texto_vacio(valor) -> bool:
    if valor is None:
        return True
    if isinstance(valor, str):
        return not valor.strip()
    return False


def _payload_ingreso(data: dict) -> tuple[dict | None, str | None]:
    if not data or not str(data.get("dni") or "").strip():
        return None, "El DNI es obligatorio"
    ingress = {}
    for campo in CAMPOS_INGRESO:
        if campo not in data:
            return None, f"Falta el campo {campo}"
        ingress[campo] = data[campo]
    sexo = ingress.get("sexo")
    if sexo not in _SEXOS_VALIDOS:
        return None, "sexo debe ser Masculino, Femenino u Otro"
    return ingress, None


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
            return jsonify({"existe": False, "faltantes": list(CAMPOS_INGRESO)})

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


@bp_atenciones.route("/api/atenciones/identidad/confirmar", methods=["POST"])
def confirmar_identidad():
    data = request.get_json(silent=True) or {}
    ingress, error = _payload_ingreso(data)
    if error:
        return jsonify({"error": error}), 400

    dni = str(data.get("dni") or "").strip()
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
                        ingress["celular"],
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
            for campo in CAMPOS_INGRESO:
                if _texto_vacio(paciente.get(campo)):
                    valor = ingress[campo]
                    if campo in ("nombre", "apellido") and isinstance(valor, str):
                        valor = valor.strip().upper()
                    actualizaciones.append(f"{campo} = %s")
                    valores.append(valor)
                    paciente[campo] = valor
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