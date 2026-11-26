"""Semilla local de áreas, grupos, pacientes y turnos. No usar en producción.

Marca todo con [SEED-DEMO] y, al volver a correr, reemplaza solo esos turnos.
Los usuarios, grupos y pacientes se crean si todavía no están (por username, nombre
de grupo o DNI). Las cuentas nuevas copian el hash del usuario admin, así entran
con la misma contraseña.

Uso, con los contenedores arriba:
    Get-Content -Raw db/seeds/seed_areas_demo.py | docker exec -i historia_web python -
"""
import os
import sys
from datetime import date, datetime, timedelta

import mysql.connector

MARCA = "[SEED-DEMO]"

PROFESIONALES = [
    ("seed.cardio", "Geronimo Gauna", "Cardiología", "12", 20),
    ("seed.trauma", "Valeria Rossi", "Traumatología", "3", 30),
    ("seed.neuro", "Florencia Benitez", "Neurología", "4", 30),
    ("seed.kine", "Martin Gomez", "Kinesiología", "23", 40),
    ("seed.fono", "Camila Morales", "Fonoaudiología", "1", 40),
]

AREAS = [
    ("seed.area.kine", "Área Kinesiología", "Kinesiología", "Kinesiología", "Gimnasio"),
    ("seed.area.fono", "Área Fonoaudiología", "Fonoaudiología", "Fonoaudiología", "Fono"),
    ("seed.area.to", "Área Terapia Ocupacional", "Terapia ocupacional", "Terapia Ocupacional", "Taller TO"),
    ("seed.area.psico", "Área Psicología", "Psicología", "Psicología", "Sala Psicología"),
    ("seed.area.psicoped", "Área Psicopedagogía", "Psicopedagogía", "Psicopedagogía", "Sala Psicopedagogía"),
    ("seed.area.estim", "Área Estimulación", "Estimulación temprana", "Estimulación", "Sala Estimulación"),
    ("seed.area.fisiatria", "Área Fisiatría", "Fisiatría", "Fisiatría", "Consultorio Fisiatría"),
]

PACIENTES = [
    ("HC-SEED-01", "30111001", "María", "Pérez"),
    ("HC-SEED-02", "30111002", "Juan", "Gómez"),
    ("HC-SEED-03", "30111003", "Lucía", "Fernández"),
    ("HC-SEED-04", "30111004", "Pedro", "Martínez"),
    ("HC-SEED-05", "30111005", "Ana", "Sosa"),
    ("HC-SEED-06", "30111006", "Mateo", "Ruiz"),
    ("HC-SEED-07", "30111007", "Sofía", "Herrera"),
    ("HC-SEED-08", "30111008", "Benjamín", "Ríos"),
    ("HC-SEED-09", "30111009", "Camila", "Acosta"),
    ("HC-SEED-10", "30111010", "Tomás", "López"),
    ("HC-SEED-11", "30111011", "Valentina", "Díaz"),
    ("HC-SEED-12", "30111012", "Nicolás", "Castro"),
]

ESTADOS = ["presente", "presente", "presente", "programado", "con_aviso", "sin_aviso"]
COBERTURAS = ["IOMA", "OSDE", "PAMI", "Swiss Medical"]


def conectar():
    return mysql.connector.connect(
        host=os.getenv("DB_HOST", "db"),
        user=os.getenv("DB_USER"),
        password=os.getenv("DB_PASSWORD"),
        database=os.getenv("DB_NAME"),
    )


def asegurar_usuario(cur, username, nombre, rol, especialidad, consultorio, duracion, hash_admin):
    cur.execute("SELECT id FROM usuarios WHERE username = %s", (username,))
    fila = cur.fetchone()
    if fila:
        cur.execute(
            """
            UPDATE usuarios
            SET activo = 1, consultorio = %s, mostrar_en_pantalla = 1, especialidad = %s, duracion_turno = %s
            WHERE id = %s
            """,
            (consultorio, especialidad, duracion, fila["id"]),
        )
        return fila["id"]
    cur.execute(
        """
        INSERT INTO usuarios
            (nombre, username, email, password_hash, rol, especialidad, duracion_turno,
             consultorio, mostrar_en_pantalla, activo)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, 1, 1)
        """,
        (nombre, username, f"{username}@demo.local", hash_admin, rol, especialidad, duracion, consultorio),
    )
    return cur.lastrowid


def asegurar_grupo(cur, nombre, consultorio, rehab):
    cur.execute("SELECT id FROM grupos_profesionales WHERE nombre = %s", (nombre,))
    fila = cur.fetchone()
    if fila:
        cur.execute(
            """
            UPDATE grupos_profesionales
            SET es_rehabilitacion = %s, consultorio = %s, mostrar_en_pantalla = 1
            WHERE id = %s
            """,
            (1 if rehab else 0, consultorio, fila["id"]),
        )
        return fila["id"]
    cur.execute(
        """
        INSERT INTO grupos_profesionales (nombre, descripcion, color, es_rehabilitacion, consultorio, mostrar_en_pantalla)
        VALUES (%s, %s, %s, %s, %s, 1)
        """,
        (nombre, f"{MARCA} {nombre}", "#0F766E" if rehab else "#0891B2", 1 if rehab else 0, consultorio),
    )
    return cur.lastrowid


def asegurar_miembro(cur, grupo_id, usuario_id):
    cur.execute(
        "SELECT id FROM grupo_miembros WHERE grupo_id = %s AND usuario_id = %s",
        (grupo_id, usuario_id),
    )
    if cur.fetchone():
        return
    cur.execute(
        "INSERT INTO grupo_miembros (grupo_id, usuario_id) VALUES (%s, %s)",
        (grupo_id, usuario_id),
    )


def asegurar_paciente(cur, nro_hc, dni, nombre, apellido, cobertura, creador):
    cur.execute("SELECT id FROM pacientes WHERE dni = %s", (dni,))
    fila = cur.fetchone()
    if fila:
        return fila["id"]
    cur.execute(
        """
        INSERT INTO pacientes (nro_hc, dni, nombre, apellido, cobertura, registrado_por)
        VALUES (%s, %s, %s, %s, %s, %s)
        """,
        (nro_hc, dni, nombre, apellido, cobertura, creador),
    )
    return cur.lastrowid


def asegurar_historia(cur, paciente_id, usuario_id):
    cur.execute("SELECT id FROM historias WHERE paciente_id = %s", (paciente_id,))
    if cur.fetchone():
        return
    cur.execute(
        "INSERT INTO historias (paciente_id, usuario_id, resumen) VALUES (%s, %s, %s)",
        (paciente_id, usuario_id, f"{MARCA} historia de demostración"),
    )


def dia_habil(base, offset):
    dia = base
    pasos = 0
    while pasos < offset:
        dia += timedelta(days=1)
        if dia.weekday() < 5:
            pasos += 1
    while dia.weekday() >= 5:
        dia += timedelta(days=1)
    return dia


def insertar_individual(cur, paciente_id, usuario_id, inicio, fin, estado, creador, motivo):
    ausencia = estado if estado in ("con_aviso", "sin_aviso") else None
    atencion_inicio = atencion_fin = None
    if estado == "presente" and inicio.hour < 11:
        atencion_inicio = inicio + timedelta(minutes=3)
        if inicio.hour < 10:
            atencion_fin = atencion_inicio + timedelta(minutes=15)
    cur.execute(
        """
        INSERT INTO turnos
            (paciente_id, usuario_id, fecha_inicio, fecha_fin, motivo, observaciones,
             ausencia, estado_asistencia, creado_por, creado_en, atencion_inicio, atencion_fin)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, NOW(), %s, %s)
        """,
        (paciente_id, usuario_id, inicio, fin, motivo, f"{MARCA} agenda individual",
         ausencia, estado, creador, atencion_inicio, atencion_fin),
    )


def insertar_grupal(cur, grupo_id, paciente_id, inicio, fin, estado, creador, motivo):
    ausencia = estado if estado in ("con_aviso", "sin_aviso") else None
    atencion_inicio = atencion_fin = None
    if estado == "presente" and inicio.hour < 11:
        atencion_inicio = inicio + timedelta(minutes=2)
        if inicio.minute == 0 and inicio.hour < 10:
            atencion_fin = atencion_inicio + timedelta(minutes=20)
    cur.execute(
        """
        INSERT INTO turnos_grupales
            (grupo_id, paciente_id, fecha_inicio, fecha_fin, motivo, observaciones,
             ausencia, estado_asistencia, creado_por, atencion_inicio, atencion_fin)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        """,
        (grupo_id, paciente_id, inicio, fin, motivo, f"{MARCA} agenda grupal",
         ausencia, estado, creador, atencion_inicio, atencion_fin),
    )


def main():
    conn = conectar()
    cur = conn.cursor(dictionary=True)
    try:
        cur.execute("DELETE FROM turnos WHERE observaciones LIKE %s", (f"{MARCA}%",))
        ind_viejos = cur.rowcount
        cur.execute("DELETE FROM turnos_grupales WHERE observaciones LIKE %s", (f"{MARCA}%",))
        grp_viejos = cur.rowcount

        cur.execute(
            "SELECT id, password_hash FROM usuarios WHERE rol = 'director' AND activo = 1 ORDER BY id LIMIT 1"
        )
        director = cur.fetchone()
        if not director:
            raise SystemExit("No hay un director activo. Entrá una vez con el usuario admin o crealo.")
        creador = director["id"]
        hash_admin = director["password_hash"]

        profesionales = []
        for username, nombre, especialidad, consultorio, duracion in PROFESIONALES:
            profesionales.append((
                asegurar_usuario(cur, username, nombre, "profesional", especialidad, consultorio, duracion, hash_admin),
                duracion,
                especialidad,
            ))

        areas = []
        for username, nombre, especialidad, grupo, consultorio in AREAS:
            usuario_id = asegurar_usuario(cur, username, nombre, "area", especialidad, consultorio, 30, hash_admin)
            grupo_id = asegurar_grupo(cur, grupo, consultorio, rehab=True)
            asegurar_miembro(cur, grupo_id, usuario_id)
            areas.append((usuario_id, grupo_id, grupo))

        cur.execute("SELECT id FROM grupos_profesionales WHERE UPPER(TRIM(nombre)) = 'FKT'")
        fkt = cur.fetchone()
        if not fkt:
            fkt_id = asegurar_grupo(cur, "FKT", "Gimnasio FKT", rehab=False)
        else:
            fkt_id = fkt["id"]
            cur.execute(
                "UPDATE grupos_profesionales SET es_rehabilitacion = 0, consultorio = COALESCE(consultorio, 'Gimnasio FKT'), mostrar_en_pantalla = 1 WHERE id = %s",
                (fkt_id,),
            )
        rpg_id = asegurar_grupo(cur, "RPG", "Sala RPG", rehab=False)

        pacientes = []
        for i, (nro_hc, dni, nombre, apellido) in enumerate(PACIENTES):
            pacientes.append(asegurar_paciente(
                cur, nro_hc, dni, nombre, apellido, COBERTURAS[i % len(COBERTURAS)], creador
            ))
        for paciente_id in pacientes:
            asegurar_historia(cur, paciente_id, creador)

        hoy = date.today()
        if hoy.weekday() >= 5:
            hoy = dia_habil(hoy, 1)

        for indice, (usuario_id, duracion, especialidad) in enumerate(profesionales + [(a[0], 30, a[2]) for a in areas]):
            for turno_n, estado in enumerate(ESTADOS):
                inicio = datetime.combine(hoy, datetime.min.time()).replace(hour=8, minute=30) + timedelta(minutes=duracion * turno_n)
                fin = inicio + timedelta(minutes=duracion)
                paciente_id = pacientes[(indice + turno_n) % len(pacientes)]
                insertar_individual(cur, paciente_id, usuario_id, inicio, fin, estado, creador, especialidad)

        for offset in range(0, 6):
            dia = dia_habil(hoy, offset) if offset else hoy
            for grupo_n, (_usuario_id, grupo_id, nombre) in enumerate(areas):
                for slot in (0, 1):
                    inicio = datetime.combine(dia, datetime.min.time()).replace(hour=9 + slot, minute=0)
                    fin = inicio + timedelta(minutes=45)
                    for extra in range(2):
                        paciente_id = pacientes[(grupo_n + offset + slot + extra) % len(pacientes)]
                        estado = "programado" if offset else ESTADOS[(grupo_n + slot + extra) % len(ESTADOS)]
                        insertar_grupal(cur, grupo_id, paciente_id, inicio, fin, estado, creador, nombre)
            inicio_fkt = datetime.combine(dia, datetime.min.time()).replace(hour=10, minute=0)
            for extra, estado in enumerate(("presente", "presente", "programado")):
                insertar_grupal(
                    cur, fkt_id, pacientes[extra], inicio_fkt, inicio_fkt + timedelta(minutes=30),
                    "programado" if offset else estado, creador, "FKT",
                )
            inicio_rpg = datetime.combine(dia, datetime.min.time()).replace(hour=11, minute=0)
            for extra, estado in enumerate(("presente", "programado", "programado")):
                insertar_grupal(
                    cur, rpg_id, pacientes[extra + 3], inicio_rpg, inicio_rpg + timedelta(minutes=45),
                    "programado" if offset else estado, creador, "RPG",
                )

        conn.commit()
        print(
            f"Seed de áreas listo para {hoy.isoformat()}. "
            f"Reemplacé {ind_viejos} turnos individuales y {grp_viejos} grupales anteriores. "
            f"Profesionales: {len(profesionales)}. Áreas y grupos de rehabilitación: {len(areas)}. "
            f"Pacientes: {len(pacientes)}. FKT id {fkt_id}. RPG id {rpg_id}."
        )
        print("Usuarios nuevos (misma contraseña que admin):")
        for username, *_resto in PROFESIONALES + [(a[0],) for a in AREAS]:
            print(f"  {username}")
    except Exception:
        conn.rollback()
        raise
    finally:
        cur.close()
        conn.close()


if __name__ == "__main__":
    sys.exit(main())
