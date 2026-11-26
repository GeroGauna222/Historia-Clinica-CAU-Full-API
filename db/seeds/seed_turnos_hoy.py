"""Seed de turnos de HOY para desarrollo local (NO ejecutar en producción).

Qué hace
--------
Carga turnos individuales (profesionales con `mostrar_en_pantalla = 1`) y turnos
grupales (grupo "FKT"/Rehabilitación) con la fecha de hoy, en todos los estados que
distingue la Pantalla de llamados (TV):

  * atendido    -> presente, con atencion_inicio y atencion_fin
  * en atención -> presente, con atencion_inicio y sin atencion_fin
  * esperando   -> presente, sin atencion_inicio  (el TV lo muestra en "siguientes")
  * programado / con_aviso / sin_aviso -> no aparecen en el TV (no están presentes)

Es idempotente: todo lo que inserta lleva `[SEED-DEMO]` al inicio de `observaciones`
y, antes de insertar, borra lo que haya dejado una ejecución anterior (de cualquier
día). Nunca toca turnos reales.

Uso (desde la raíz del repo, con los contenedores levantados)
-------------------------------------------------------------
    Get-Content -Raw db/seeds/seed_turnos_hoy.py | docker exec -i historia_web python -

Para borrar solo lo sembrado:
    Get-Content -Raw db/seeds/seed_turnos_hoy.py | docker exec -i historia_web python - --borrar
"""
import os
import sys
from datetime import date, datetime, timedelta

import mysql.connector

MARCA = "[SEED-DEMO]"

# Las horas están fijas (mañana) para que la demo se vea igual cualquier día.
# Estado: A=atendido, E=en atención, W=esperando, P=programado, C=con aviso, S=sin aviso.
# (hora_inicio, paciente_id, estado, minutos_de_demora_al_llamar)
INDIVIDUALES = {
    2: [  # Geronimo Gauna - Cardiología - 20 min - consultorio 12
        ("08:40", 6, "A", 2),
        ("10:00", 7, "E", 5),
        ("10:20", 8, "W", 0),
        ("10:40", 9, "W", 0),
        ("11:00", 10, "P", 0),
        ("11:20", 11, "S", 0),
    ],
    3: [  # Dra. Valeria Rossi - Traumatología - 30 min - consultorio 3
        ("09:00", 3, "A", 3),
        ("10:00", 5, "E", 3),
        ("10:30", 12, "W", 0),
        ("11:00", 1, "P", 0),
        ("11:30", 4, "C", 0),
    ],
    4: [  # Lic. Martin Gomez - Kinesiología - 40 min - consultorio 23
        ("09:20", 2, "A", 4),
        ("10:40", 3, "W", 0),
        ("11:20", 6, "P", 0),
    ],
    5: [  # Dra. Florencia Benitez - Neurología - 30 min - consultorio 4
        ("10:00", 4, "W", 0),
        ("10:30", 1, "W", 0),
        ("11:30", 7, "P", 0),
    ],
    6: [  # Lic. Camila Morales - Fonoaudiología - 40 min - consultorio 1
        ("10:00", 10, "E", 2),
        ("10:40", 5, "W", 0),
        ("11:20", 12, "P", 0),
    ],
}

# Grupo FKT (id 1, consultorio 56). Turnos de 30 min.
GRUPALES = {
    1: [
        ("09:00", 10, "A", 2),
        ("10:00", 2, "E", 2),
        ("10:00", 9, "E", 3),
        ("10:00", 11, "W", 0),
        ("10:30", 6, "W", 0),
        ("10:30", 7, "W", 0),
        ("10:30", 4, "P", 0),
    ],
}

DURACION_INDIVIDUAL = {2: 20, 3: 30, 4: 40, 5: 30, 6: 40}
DURACION_GRUPAL = 30

MOTIVOS = ["Control", "Seguimiento", "Primera consulta", "Rehabilitación", "Evaluación"]
ESTADO_ASISTENCIA = {"A": "presente", "E": "presente", "W": "presente", "P": "programado", "C": "con_aviso", "S": "sin_aviso"}
AUSENCIA = {"C": "con_aviso", "S": "sin_aviso"}


def conectar():
    return mysql.connector.connect(
        host=os.getenv("DB_HOST", "db"),
        user=os.getenv("DB_USER"),
        password=os.getenv("DB_PASSWORD"),
        database=os.getenv("DB_NAME"),
    )


def armar_fila(hoy, hora, duracion_min, estado, demora_min, indice):
    h, m = (int(x) for x in hora.split(":"))
    inicio = datetime.combine(hoy, datetime.min.time()).replace(hour=h, minute=m)
    fin = inicio + timedelta(minutes=duracion_min)
    atencion_inicio = atencion_fin = None
    if estado in ("A", "E"):
        atencion_inicio = inicio + timedelta(minutes=demora_min)
    if estado == "A":
        atencion_fin = atencion_inicio + timedelta(minutes=max(duracion_min - demora_min - 2, 5))
    return {
        "inicio": inicio,
        "fin": fin,
        "motivo": MOTIVOS[indice % len(MOTIVOS)],
        "estado_asistencia": ESTADO_ASISTENCIA[estado],
        "ausencia": AUSENCIA.get(estado),
        "atencion_inicio": atencion_inicio,
        "atencion_fin": atencion_fin,
    }


def borrar_sembrado(cur):
    cur.execute("DELETE FROM turnos WHERE observaciones LIKE %s", (f"{MARCA}%",))
    borrados_ind = cur.rowcount
    cur.execute("DELETE FROM turnos_grupales WHERE observaciones LIKE %s", (f"{MARCA}%",))
    return borrados_ind, cur.rowcount


def main():
    conn = conectar()
    cur = conn.cursor(dictionary=True)
    try:
        ind_borrados, grp_borrados = borrar_sembrado(cur)

        if "--borrar" in sys.argv:
            conn.commit()
            print(f"Borrados: {ind_borrados} turnos individuales y {grp_borrados} grupales sembrados.")
            return

        hoy = date.today()
        cur.execute("SELECT id FROM usuarios WHERE rol = 'director' AND activo = 1 ORDER BY id LIMIT 1")
        creador = (cur.fetchone() or {}).get("id")
        if not creador:
            raise SystemExit("No hay un usuario director activo para usar como creador de los turnos.")

        # Solo siembra para profesionales, grupos y pacientes que existen en esta base.
        cur.execute("SELECT id FROM usuarios WHERE activo = 1")
        usuarios = {r["id"] for r in cur.fetchall()}
        cur.execute("SELECT id FROM pacientes")
        pacientes = {r["id"] for r in cur.fetchall()}
        cur.execute("SELECT id FROM grupos_profesionales")
        grupos = {r["id"] for r in cur.fetchall()}

        n_ind = n_grp = 0
        i = 0
        for usuario_id, turnos in INDIVIDUALES.items():
            if usuario_id not in usuarios:
                print(f"  (omito profesional {usuario_id}: no existe en esta base)")
                continue
            for hora, paciente_id, estado, demora in turnos:
                if paciente_id not in pacientes:
                    continue
                f = armar_fila(hoy, hora, DURACION_INDIVIDUAL[usuario_id], estado, demora, i)
                i += 1
                cur.execute(
                    """
                    INSERT INTO turnos (paciente_id, usuario_id, fecha_inicio, fecha_fin, motivo, observaciones,
                                        ausencia, estado_asistencia, creado_por, creado_en, atencion_inicio, atencion_fin)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, NOW(), %s, %s)
                    """,
                    (paciente_id, usuario_id, f["inicio"], f["fin"], f["motivo"], f"{MARCA} turno de demostración",
                     f["ausencia"], f["estado_asistencia"], creador, f["atencion_inicio"], f["atencion_fin"]),
                )
                n_ind += 1

        for grupo_id, turnos in GRUPALES.items():
            if grupo_id not in grupos:
                print(f"  (omito grupo {grupo_id}: no existe en esta base)")
                continue
            for hora, paciente_id, estado, demora in turnos:
                if paciente_id not in pacientes:
                    continue
                f = armar_fila(hoy, hora, DURACION_GRUPAL, estado, demora, i)
                i += 1
                cur.execute(
                    """
                    INSERT INTO turnos_grupales (grupo_id, paciente_id, fecha_inicio, fecha_fin, motivo, observaciones,
                                                 ausencia, estado_asistencia, creado_por, atencion_inicio, atencion_fin)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    """,
                    (grupo_id, paciente_id, f["inicio"], f["fin"], f["motivo"], f"{MARCA} turno de demostración",
                     f["ausencia"], f["estado_asistencia"], creador, f["atencion_inicio"], f["atencion_fin"]),
                )
                n_grp += 1

        conn.commit()
        print(f"Seed OK para {hoy.isoformat()}: {n_ind} turnos individuales y {n_grp} grupales "
              f"(se reemplazaron {ind_borrados} + {grp_borrados} de una corrida anterior).")
    except Exception:
        conn.rollback()
        raise
    finally:
        cur.close()
        conn.close()


if __name__ == "__main__":
    main()
