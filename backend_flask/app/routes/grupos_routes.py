from flask import Blueprint, jsonify, request
from flask_login import login_required, current_user
from app.database import get_connection
from app.utils.permisos import requiere_rol
from app.utils.pantalla import normalizar_consultorio
import traceback
from datetime import datetime, timedelta, timezone

bp_grupos = Blueprint("grupos", __name__)
TZ_ARG = timezone(timedelta(hours=-3))

# 🛠️ Función auxiliar vital para evitar el Error 500
def extraer_ids_limpios(lista_miembros):
    ids_limpios = []
    for item in lista_miembros:
        try:
            if isinstance(item, dict):
                ids_limpios.append(int(item.get('id')))
            else:
                ids_limpios.append(int(item))
        except (ValueError, TypeError):
            continue
    return ids_limpios


def _to_iso_arg(dt):
    if isinstance(dt, datetime):
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=TZ_ARG)
        else:
            dt = dt.astimezone(TZ_ARG)
        return dt.isoformat()
    return dt


def _to_bool(value):
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return value != 0
    if isinstance(value, str):
        return value.strip().lower() in {"1", "true", "si", "sí", "yes", "on"}
    return False


def _capacidad_grupal(cursor, grupo_id):
    if current_user.rol in {"director", "administrativo", "area"}:
        return True
    if current_user.rol != "profesional":
        return False
    cursor.execute(
        "SELECT puede_gestionar_turnos FROM grupo_miembros WHERE grupo_id=%s AND usuario_id=%s",
        (grupo_id, current_user.id),
    )
    membership = cursor.fetchone()
    return bool(membership and membership.get("puede_gestionar_turnos"))

# =====================================================
# 📋 Obtener todos los grupos
# =====================================================
@bp_grupos.route("/api/grupos", methods=["GET"])
@login_required
def obtener_grupos():
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute("SELECT id, nombre, descripcion, color, es_rehabilitacion, consultorio, mostrar_en_pantalla FROM grupos_profesionales ORDER BY nombre ASC")
        grupos = cursor.fetchall()

        permisos = set()
        if current_user.rol == "profesional":
            cursor.execute("SELECT grupo_id FROM grupo_miembros WHERE usuario_id=%s AND puede_gestionar_turnos=1", (current_user.id,))
            permisos = {row["grupo_id"] for row in cursor.fetchall()}

        for g in grupos:
            g["mostrar_en_pantalla"] = bool(g.get("mostrar_en_pantalla"))
            g["puede_gestionar_turnos_grupales"] = current_user.rol in {"director", "administrativo", "area"} or g["id"] in permisos
            cursor.execute("""
                SELECT u.id, u.nombre, u.rol, gm.puede_gestionar_turnos
                FROM grupo_miembros gm
                JOIN usuarios u ON gm.usuario_id = u.id
                WHERE gm.grupo_id = %s
            """, (g["id"],))
            g["miembros"] = cursor.fetchall()
            if current_user.rol != "director":
                for member in g["miembros"]:
                    member.pop("puede_gestionar_turnos", None)
            
        return jsonify(grupos)
    except Exception as e:
        return jsonify({"error": str(e)}), 500
    finally:
        cursor.close(); conn.close()

# =====================================================
# 🔹 Grupos fijos con agenda propia (FKT y RPG)
# =====================================================
_GRUPOS_FIJOS = {
    "FKT": ("Fisio-Kinesioterapia", "#0891B2"),
    "RPG": ("Reeducación postural global", "#7C3AED"),
}


def _responder_grupo_fijo(codigo):
    descripcion, color = _GRUPOS_FIJOS[codigo]
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute(
            f"""
            SELECT id, nombre, descripcion, color, es_rehabilitacion, consultorio, mostrar_en_pantalla
            FROM grupos_profesionales
            WHERE UPPER(TRIM(nombre)) = '{codigo}'
            LIMIT 1
            """
        )
        grupo = cursor.fetchone()

        if not grupo:
            cursor.execute(
                """
                INSERT INTO grupos_profesionales (nombre, descripcion, color, es_rehabilitacion)
                VALUES (%s, %s, %s, 0)
                """,
                (codigo, descripcion, color),
            )
            conn.commit()
            grupo = {
                "id": cursor.lastrowid,
                "nombre": codigo,
                "descripcion": descripcion,
                "color": color,
                "es_rehabilitacion": False,
                "consultorio": None,
                "mostrar_en_pantalla": False,
                "miembros": [],
                "puede_gestionar_turnos_grupales": _capacidad_grupal(cursor, cursor.lastrowid),
            }
            return jsonify(grupo), 200

        grupo["es_rehabilitacion"] = bool(grupo.get("es_rehabilitacion"))
        grupo["mostrar_en_pantalla"] = bool(grupo.get("mostrar_en_pantalla"))
        grupo["puede_gestionar_turnos_grupales"] = _capacidad_grupal(cursor, grupo["id"])

        cursor.execute(
            """
            SELECT u.id, u.nombre, u.rol, gm.puede_gestionar_turnos
            FROM grupo_miembros gm
            JOIN usuarios u ON gm.usuario_id = u.id
            WHERE gm.grupo_id = %s
            """,
            (grupo["id"],),
        )
        grupo["miembros"] = cursor.fetchall()
        if current_user.rol != "director":
            for member in grupo["miembros"]:
                member.pop("puede_gestionar_turnos", None)
        return jsonify(grupo), 200
    except Exception as e:
        conn.rollback()
        return jsonify({"error": str(e)}), 500
    finally:
        cursor.close()
        conn.close()


@bp_grupos.route("/api/grupos/fkt", methods=["GET"])
@login_required
def obtener_grupo_fkt():
    return _responder_grupo_fijo("FKT")


@bp_grupos.route("/api/grupos/rpg", methods=["GET"])
@login_required
def obtener_grupo_rpg():
    return _responder_grupo_fijo("RPG")

# =====================================================
# 🔹 Obtener un grupo por ID
# =====================================================
@bp_grupos.route("/api/grupos/<int:grupo_id>", methods=["GET"])
@login_required
def obtener_grupo(grupo_id):
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute("SELECT id, nombre, descripcion, color, es_rehabilitacion, consultorio, mostrar_en_pantalla FROM grupos_profesionales WHERE id = %s", (grupo_id,))
        grupo = cursor.fetchone()

        if not grupo:
            return jsonify({"error": "Grupo no encontrado"}), 404
        grupo["mostrar_en_pantalla"] = bool(grupo.get("mostrar_en_pantalla"))
        grupo["puede_gestionar_turnos_grupales"] = _capacidad_grupal(cursor, grupo_id)
        cursor.execute("""
            SELECT u.id, u.nombre, u.rol, gm.puede_gestionar_turnos
            FROM grupo_miembros gm
            JOIN usuarios u ON gm.usuario_id = u.id
            WHERE gm.grupo_id = %s
        """, (grupo_id,))
        grupo["miembros"] = cursor.fetchall()
        if current_user.rol != "director":
            for member in grupo["miembros"]:
                member.pop("puede_gestionar_turnos", None)

        return jsonify(grupo)
    finally:
        cursor.close(); conn.close()

# =====================================================
# ➕ Crear un nuevo grupo
# =====================================================
@bp_grupos.route("/api/grupos", methods=["POST"])
@login_required
@requiere_rol("director")
def crear_grupo():
    data = request.get_json(silent=True) or {}
    if not data: return jsonify({"error": "JSON inválido"}), 400

    nombre = data.get("nombre")
    descripcion = data.get("descripcion", "")
    color = data.get("color", "#00936B")
    es_rehabilitacion = _to_bool(data.get("es_rehabilitacion", False))
    miembros_raw = data.get("miembros", []) 

    if not nombre: return jsonify({"error": "Nombre obligatorio"}), 400

    conn = get_connection()
    cursor = conn.cursor()

    try:
        cursor.execute(
            "INSERT INTO grupos_profesionales (nombre, descripcion, color, es_rehabilitacion) VALUES (%s, %s, %s, %s)",
            (nombre, descripcion, color, es_rehabilitacion),
        )
        grupo_id = cursor.lastrowid

        ids_limpios = extraer_ids_limpios(miembros_raw)
        if ids_limpios:
            # 🔓 SIN RESTRICCIONES DE ROL
            ids_str = ','.join(str(uid) for uid in ids_limpios)
            cursor.execute(f"SELECT id FROM usuarios WHERE id IN ({ids_str})")
            usuarios_db = cursor.fetchall()
            
            values = [(grupo_id, u[0]) for u in usuarios_db]
            if values:
                cursor.executemany("INSERT INTO grupo_miembros (grupo_id, usuario_id) VALUES (%s, %s)", values)

        conn.commit()
        return jsonify({"message": "Grupo creado", "id": grupo_id}), 201
    except Exception as e:
        conn.rollback()
        print(f"❌ Error CREAR: {traceback.format_exc()}")
        return jsonify({"error": str(e)}), 500
    finally:
        cursor.close(); conn.close()

# =====================================================
# 📝 Editar grupo
# =====================================================
@bp_grupos.route("/api/grupos/<int:grupo_id>", methods=["PUT"])
@login_required
@requiere_rol("director")
def editar_grupo(grupo_id):
    data = request.get_json(silent=True) or {}
    if not data: return jsonify({"error": "JSON inválido"}), 400

    nombre = data.get("nombre")
    descripcion = data.get("descripcion")
    color = data.get("color")
    es_rehabilitacion = data.get("es_rehabilitacion")
    miembros_raw = data.get("miembros") 

    conn = get_connection()
    cursor = conn.cursor()

    try:
        # Validaciones del consultorio ANTES de cualquier UPDATE: un 400 no deja cambios a medias.
        cambiar_consultorio = "consultorio" in data
        consultorio = None
        if cambiar_consultorio:
            consultorio, err = normalizar_consultorio(data["consultorio"])
            if err:
                return jsonify({"error": err}), 400
            if consultorio is None:
                cursor.execute(
                    "SELECT mostrar_en_pantalla FROM grupos_profesionales WHERE id = %s",
                    (grupo_id,),
                )
                actual = cursor.fetchone()
                # cursor sin dictionary=True: la fila es una tupla
                if actual and _to_bool(actual[0]):
                    return jsonify({
                        "error": "El grupo está visible en la pantalla de llamados: ocultalo antes de quitarle el consultorio"
                    }), 400

        if nombre: cursor.execute("UPDATE grupos_profesionales SET nombre=%s WHERE id=%s", (nombre, grupo_id))
        if descripcion is not None: cursor.execute("UPDATE grupos_profesionales SET descripcion=%s WHERE id=%s", (descripcion, grupo_id))
        if color: cursor.execute("UPDATE grupos_profesionales SET color=%s WHERE id=%s", (color, grupo_id))
        if es_rehabilitacion is not None:
            cursor.execute(
                "UPDATE grupos_profesionales SET es_rehabilitacion=%s WHERE id=%s",
                (_to_bool(es_rehabilitacion), grupo_id),
            )
        if cambiar_consultorio:
            cursor.execute(
                "UPDATE grupos_profesionales SET consultorio = %s WHERE id=%s",
                (consultorio, grupo_id),
            )

        if miembros_raw is not None:
            ids_limpios = extraer_ids_limpios(miembros_raw)
            ids_limpios = list(dict.fromkeys(ids_limpios))
            cursor.execute("SELECT usuario_id FROM grupo_miembros WHERE grupo_id=%s", (grupo_id,))
            existentes = {row[0] for row in cursor.fetchall()}
            remover = existentes - set(ids_limpios)
            if remover:
                placeholders = ",".join(["%s"] * len(remover))
                cursor.execute(f"DELETE FROM grupo_miembros WHERE grupo_id=%s AND usuario_id IN ({placeholders})", (grupo_id, *remover))
            
            if ids_limpios:
                # 🔓 SIN RESTRICCIONES DE ROL
                ids_str = ','.join(str(x) for x in ids_limpios)
                cursor.execute(f"SELECT id FROM usuarios WHERE id IN ({ids_str})")
                usuarios_db = cursor.fetchall()
                
                values = [(grupo_id, u[0]) for u in usuarios_db if u[0] not in existentes]
                if values:
                    cursor.executemany("INSERT INTO grupo_miembros (grupo_id, usuario_id) VALUES (%s, %s)", values)

        conn.commit()
        return jsonify({"message": "Grupo actualizado"})
    except Exception as e:
        conn.rollback()
        print(f"❌ Error EDITAR: {traceback.format_exc()}")
        return jsonify({"error": str(e)}), 500
    finally:
        cursor.close(); conn.close()

# =====================================================
# ❌ Eliminar grupo
# =====================================================
@bp_grupos.route("/api/grupos/<int:grupo_id>", methods=["DELETE"])
@login_required
@requiere_rol("director")
def eliminar_grupo(grupo_id):
    conn = get_connection()
    cursor = conn.cursor()
    try:
        cursor.execute("DELETE FROM grupo_miembros WHERE grupo_id = %s", (grupo_id,))
        cursor.execute("DELETE FROM grupos_profesionales WHERE id = %s", (grupo_id,))
        conn.commit()
        return jsonify({"message": "Eliminado"})
    except Exception as e:
        conn.rollback()
        return jsonify({"error": str(e)}), 500
    finally:
        cursor.close(); conn.close()

# =====================================================
# 👤 Agregar un miembro (Individual)
# =====================================================
@bp_grupos.route("/api/grupos/<int:grupo_id>/miembros", methods=["POST"])
@login_required
@requiere_rol("director")
def agregar_miembro(grupo_id):
    data = request.get_json(silent=True) or {}
    usuario_id = data.get("usuario_id")
    if not usuario_id: return jsonify({"error": "Falta usuario_id"}), 400

    conn = get_connection()
    cursor = conn.cursor()

    try:
        # 🔓 YA NO VERIFICAMOS EL ROL, SOLO QUE EXISTA
        cursor.execute("SELECT id FROM usuarios WHERE id = %s", (usuario_id,))
        if not cursor.fetchone():
            return jsonify({"error": "Usuario no encontrado"}), 404
            
        cursor.execute("""
            INSERT INTO grupo_miembros (grupo_id, usuario_id) VALUES (%s, %s)
            ON DUPLICATE KEY UPDATE usuario_id = usuario_id
        """, (grupo_id, usuario_id))
        
        conn.commit()
        return jsonify({"message": "Miembro agregado"}), 201
    except Exception as e:
        conn.rollback()
        print(f"❌ Error AGREGAR MIEMBRO: {traceback.format_exc()}")
        return jsonify({"error": str(e)}), 500
    finally:
        cursor.close(); conn.close()

# =====================================================
# ❌ Quitar un miembro
# =====================================================
@bp_grupos.route("/api/grupos/<int:grupo_id>/miembros/<int:usuario_id>", methods=["DELETE"])
@login_required
@requiere_rol("director")
def quitar_miembro(grupo_id, usuario_id):
    conn = get_connection()
    cursor = conn.cursor()
    try:
        cursor.execute("DELETE FROM grupo_miembros WHERE grupo_id = %s AND usuario_id = %s", (grupo_id, usuario_id))
        conn.commit()
        return jsonify({"message": "Miembro eliminado"})
    except Exception as e:
        conn.rollback()
        return jsonify({"error": str(e)}), 500
    finally:
        cursor.close(); conn.close()


@bp_grupos.route("/api/grupos/<int:grupo_id>/miembros/<int:usuario_id>", methods=["PATCH"])
@login_required
@requiere_rol("director")
def actualizar_permiso_miembro(grupo_id, usuario_id):
    data = request.get_json(silent=True)
    if not isinstance(data, dict) or not isinstance(data.get("puede_gestionar_turnos"), bool):
        return jsonify({"error": "puede_gestionar_turnos debe ser booleano"}), 400
    habilitar = data["puede_gestionar_turnos"]
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute("SELECT id, rol, activo FROM usuarios WHERE id=%s FOR UPDATE", (usuario_id,))
        usuario = cursor.fetchone()
        cursor.execute("SELECT id, puede_gestionar_turnos FROM grupo_miembros WHERE grupo_id=%s AND usuario_id=%s FOR UPDATE", (grupo_id, usuario_id))
        membresia = cursor.fetchone()
        if not membresia:
            return jsonify({"error": "Membresía no encontrada"}), 404
        if habilitar and (not usuario or usuario["rol"] != "profesional" or not usuario["activo"]):
            return jsonify({"error": "Solo se puede habilitar a un profesional activo"}), 400
        cursor.execute("UPDATE grupo_miembros SET puede_gestionar_turnos=%s WHERE id=%s", (habilitar, membresia["id"]))
        conn.commit()
        return jsonify({"puede_gestionar_turnos": habilitar})
    except Exception as e:
        conn.rollback()
        return jsonify({"error": str(e)}), 500
    finally:
        cursor.close(); conn.close()

@bp_grupos.route("/api/grupos/<int:grupo_id>/miembros", methods=["GET"])
@login_required
def obtener_miembros(grupo_id):
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("""
        SELECT u.id, u.nombre, u.rol, gm.puede_gestionar_turnos
        FROM grupo_miembros gm
        JOIN usuarios u ON gm.usuario_id = u.id
        WHERE gm.grupo_id = %s
    """, (grupo_id,))
    miembros = cursor.fetchall()
    if current_user.rol != "director":
        for member in miembros:
            member.pop("puede_gestionar_turnos", None)
    cursor.close(); conn.close()
    return jsonify(miembros)


@bp_grupos.route("/api/grupos/<int:grupo_id>/ausencias", methods=["GET"])
@login_required
def obtener_ausencias_grupo(grupo_id):
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)

    try:
        cursor.execute(
            """
            SELECT
                a.id,
                a.usuario_id,
                u.nombre AS nombre_usuario,
                a.fecha_inicio,
                a.fecha_fin,
                a.motivo
            FROM grupo_miembros gm
            JOIN ausencias a ON a.usuario_id = gm.usuario_id
            JOIN usuarios u ON u.id = a.usuario_id
            WHERE gm.grupo_id = %s
            ORDER BY a.fecha_inicio ASC
            """,
            (grupo_id,),
        )
        ausencias = cursor.fetchall()
    finally:
        cursor.close()
        conn.close()

    for a in ausencias:
        a["fecha_inicio"] = _to_iso_arg(a.get("fecha_inicio"))
        a["fecha_fin"] = _to_iso_arg(a.get("fecha_fin"))

    return jsonify(ausencias)
