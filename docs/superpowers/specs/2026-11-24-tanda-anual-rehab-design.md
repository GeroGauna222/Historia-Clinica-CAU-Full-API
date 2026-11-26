# Tanda anual del Módulo de Rehabilitación — Diseño

Fecha: 2026-11-24 · Estado: aprobado para implementación

Vocabulario canónico en [`GLOSSARY.md`](../../../GLOSSARY.md) y [`CONTEXT.md`](../../../CONTEXT.md) (*Turno grupal*, *Módulo de Rehabilitación*, *FKT*).

Este diseño reemplaza, solo para la tanda del **Módulo de Rehabilitación**, la carga de tanda descrita en [`2026-11-18-agenda-bloques-rehab-fkt-design.md`](2026-11-18-agenda-bloques-rehab-fkt-design.md). El turno simple y la tanda de **FKT** siguen como en ese documento.

## Objetivo

En un solo guardado, anotar para un paciente el año de **Turnos grupales** de varios grupos de rehabilitación. Cada grupo lleva sus días, su hora, su frecuencia, su duración, su motivo y sus observaciones. Al eliminar un turno de un grupo de rehabilitación, se van también los posteriores de ese paciente en ese grupo.

## Comportamiento

1. **Alcance.** El cambio aplica al modo Tanda del diálogo de nuevo turno del **Módulo de Rehabilitación**. Un turno simple sigue siendo un solo **Turno grupal**. La tanda de **FKT** sigue pidiendo una cantidad de sesiones, una hora y un solo grupo.
2. **Campos comunes.** El paciente y la fecha de inicio son únicos para toda la carga.
3. **Cada línea.** Grupo, días de la semana, hora, frecuencia (cada 1, 2, 3 o 4 semanas), duración en minutos, motivo y observaciones. El mismo grupo puede repetirse en otra línea cuando cambian los días o la hora. Motivo y observaciones pueden ir vacíos.
4. **Generación del año.** Se usa la regla de semanas de la tanda actual. La semana de la fecha de inicio es la semana 0: entra un día elegido cuando la diferencia de semanas, contada de lunes a lunes, es divisible por la frecuencia. El primer día posible es la fecha de inicio. Si ese día está elegido y cae en una semana incluida, entra. El día en que se cumple un año calendario queda afuera. Si la fecha de inicio es 29 de febrero, el límite es el 28 de febrero del año siguiente.
   - Ejemplo: inicio el martes 24/11/2026, lunes y miércoles a las 9, todas las semanas. El primero es el miércoles 25/11/2026 a las 9. El último es el lunes 22/11/2027 a las 9. El miércoles 24/11/2027 queda afuera.
   - Cada 2 semanas toma la semana de la fecha de inicio y después una sí y una no.
5. **Grilla.** La hora de inicio se acomoda a la grilla de 30 minutos que ya usan los **Turnos grupales**. La duración de la línea se conserva a partir de esa hora ajustada.
6. **Editar** cambia solo el turno abierto. Los posteriores conservan su hora, motivo y duración.
7. **Eliminar** un **Turno grupal** de un grupo con `es_rehabilitacion = 1` borra ese turno y todos los del mismo paciente en ese grupo cuya hora de inicio es igual o posterior a la de ese turno, hayan nacido de una tanda o de un turno simple. Un turno más temprano del mismo día queda. Antes de borrar, el diálogo muestra cuántos entran en la baja, el paciente y el grupo, y espera confirmación. Cancelar no borra nada.
8. **Agenda de un profesional.** Un turno cargado en la agenda de un profesional permanece. La baja solo toca filas de `turnos_grupales`.
9. **Otro grupo.** Eliminar un **Turno grupal** cuyo grupo no es de rehabilitación, incluido **FKT**, borra solo ese turno, sin diálogo de conteo.

## Datos y operación

No hay tabla nueva ni cambio de `db/init.sql`. Cada cita es una fila de `turnos_grupales`.

Pueden crear, editar y eliminar los roles `director`, `administrativo` y `area`.

### Alta

`POST /api/turnos/grupales` sigue aceptando `modo: "simple"` y `modo: "tanda"`. La tanda anual usa `modo: "tanda_anual"`:

```json
{
  "modo": "tanda_anual",
  "paciente_id": 10,
  "fecha_inicio": "2026-11-24",
  "lineas": [
    {
      "grupo_id": 3,
      "dias_semana": [0, 2],
      "hora": "09:00",
      "frecuencia_semanas": 1,
      "duracion_minutos": 45,
      "motivo": "Kinesiología",
      "observaciones": ""
    }
  ]
}
```

`dias_semana` usa 0 = lunes … 6 = domingo. `fecha_inicio` es una fecha `AAAA-MM-DD`. `hora` es `HH:MM`.

El servidor exige al menos una línea. Cada `grupo_id` tiene que existir y tener `es_rehabilitacion = 1`. El paciente tiene que existir. Cada línea tiene al menos un día, una hora, frecuencia 1, 2, 3 o 4, y duración entera de 5 minutos o más.

Las inserciones van en una sola transacción. Si algo falla, no queda ninguna fila de esa carga.

Respuesta `201`:

```json
{
  "message": "Tanda anual creada correctamente",
  "modo": "tanda_anual",
  "cantidad_creada": 120,
  "lineas": [
    { "grupo_id": 3, "cantidad_creada": 80 },
    { "grupo_id": 5, "cantidad_creada": 40 }
  ]
}
```

Si alguna hora se acomodó a la grilla, la respuesta incluye `ajustes_horario` con el mismo criterio que la tanda actual.

### Superposición

Dos intervalos `[inicio, fin)` del mismo paciente y el mismo grupo se superponen cuando cada uno empieza antes de que el otro termine. Si uno termina en el instante en que el otro empieza, no hay superposición. La comparación se hace después de acomodar la hora a la grilla. Entran los turnos ya guardados y los que salen de otras líneas de la misma carga. Dos grupos distintos pueden compartir la hora.

Si hay superposición, la respuesta es `400`, no se guarda nada, e indica la línea (índice desde 1) y el primer horario en conflicto. Un error de paciente, fecha o cuerpo inválido también es `400` y puede omitir el número de línea.

### Baja

`GET /api/turnos/grupales/<id>/baja` responde `200`:

```json
{
  "cantidad": 87,
  "alcance": "posteriores_del_grupo",
  "grupo_id": 3,
  "grupo_nombre": "Kinesiología",
  "paciente_id": 10,
  "paciente_nombre": "Pérez María"
}
```

`paciente_nombre` es el apellido seguido del nombre.

Si el grupo no es de rehabilitación, `cantidad` es 1 y `alcance` es `"este_turno"`. Si el turno no existe, `404`.

`DELETE /api/turnos/grupales/<id>`:

- Grupo de rehabilitación: borra las filas de `turnos_grupales` con ese `paciente_id`, ese `grupo_id` y `fecha_inicio` mayor o igual que la del turno elegido. Incluye el turno elegido.
- Cualquier otro grupo: borra solo esa fila.
- La operación es una transacción. Si el turno ya no existe, responde `404` y no borra otras filas.
- La respuesta agrega `cantidad_eliminada` al mensaje actual.

`PUT /api/turnos/grupales/<id>` sigue actualizando una sola fila.

## Pantalla

El diálogo de nuevo turno de `AgendaBloquesGrupales.vue`, cuando el modo es Rehabilitación y se elige Tanda:

- Arriba, el paciente y la fecha de inicio. `+ Nuevo turno` y `+ Sumar a las HH:MM` siguen precargando la fecha activa. `+ Sumar a las HH:MM` precarga la hora en la primera línea.
- El aviso de 3 o más ausencias sin aviso permanece y no impide guardar.
- Debajo, una línea por grupo, con control para sumar líneas. El diálogo siempre deja al menos una línea.
- Cada línea muestra grupo, días, hora, frecuencia, duración, motivo y observaciones.
- Antes de guardar, el diálogo muestra cuántos turnos va a crear en total y cuántos por línea, contando las fechas de la regla del año ya acomodadas a la grilla. Si dos de esas citas del mismo paciente y grupo se superponen entre sí, el diálogo muestra el error y no envía la carga. Las superposiciones con turnos ya guardados las resuelve el servidor.
- Guardar envía `modo: "tanda_anual"`. Si el servidor rechaza la carga, el diálogo sigue abierto con los datos y muestra el error. Si la crea, muestra `cantidad_creada` y recarga el día que estaba abierto.

En **FKT**, el formulario de tanda sigue con cantidad de sesiones.

En el detalle, Editar abre solo ese turno. Eliminar, si el grupo es de rehabilitación, llama a `GET .../baja` y pide confirmación con la cantidad, el paciente y el grupo. Confirmar llama a `DELETE` y el aviso muestra `cantidad_eliminada`. La agenda se recarga. En un grupo que no es de rehabilitación, Eliminar sigue sacando solo el turno abierto, sin ese diálogo.

Los textos nuevos del diálogo usan los tokens semánticos que ya exige `npm run check:tokens`.

## Errores

| Situación | Resultado |
| --- | --- |
| Falta paciente, fecha, línea, día, hora, o la frecuencia o la duración son inválidas | `400`, nada guardado, diálogo abierto |
| El grupo no existe o no es de rehabilitación | `400`, nada guardado, diálogo abierto |
| Superposición del mismo paciente en el mismo grupo | `400` con línea y horario, nada guardado |
| Error de servidor durante el alta | rollback, nada guardado, diálogo abierto |
| Confirmación de baja cancelada | no se llama a `DELETE` |
| El turno de la baja ya no existe | `404`, ninguna otra fila borrada |
| La cantidad previa y la borrada difieren | el aviso final usa `cantidad_eliminada` |

## Pruebas

Backend, en `backend_flask/tests/test_turnos_routes.py`, con la conexión falsa ya usada por los turnos grupales:

- Tanda anual con inicio 24/11/2026, lunes y miércoles a las 9: la primera cita es el 25/11/2026 y la última el 22/11/2027.
- Una segunda línea guarda su propia frecuencia, hora, duración y motivo.
- Si una línea se superpone con un turno ya existente del mismo paciente y grupo, no se inserta ninguna línea.
- Un grupo con `es_rehabilitacion = 0` rechaza `tanda_anual`.
- `modo: "tanda"` con cantidad y `modo: "simple"` siguen creando como hasta ahora.
- `DELETE` de un turno de rehabilitación elimina ese turno y los posteriores del paciente en ese grupo, y deja los anteriores y los de otro grupo.
- `DELETE` de un turno que no es de rehabilitación elimina solo esa fila.
- `GET .../baja` devuelve la cantidad que después informa `DELETE`.

Frontend, en `frontend/src/components/turnos/AgendaBloquesGrupales.test.js`:

- En Rehabilitación, Tanda muestra líneas, permite sumar y quitar, y el resumen acompaña al guardado con el cuerpo `tanda_anual`.
- En FKT, Tanda sigue mostrando la cantidad de sesiones.
- Eliminar en rehabilitación muestra cantidad, paciente y grupo, y solo llama a `DELETE` después de confirmar.

## Archivos

- `backend_flask/app/routes/turnos_routes.py` — `tanda_anual`, generación por año, superposición, `GET .../baja` y `DELETE` por grupo.
- `backend_flask/tests/test_turnos_routes.py` — casos de arriba.
- `frontend/src/service/turnosService.js` — alta `tanda_anual` y consulta de baja.
- `frontend/src/components/turnos/AgendaBloquesGrupales.vue` — formulario de líneas y confirmación de baja.
- `frontend/src/components/turnos/AgendaBloquesGrupales.test.js` — casos de pantalla.

`db/init.sql` no cambia.
