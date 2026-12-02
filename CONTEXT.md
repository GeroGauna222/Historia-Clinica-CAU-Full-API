# Historia Clínica CAU

Sistema de historia clínica unificada y agenda de turnos del CAU. Este documento fija el lenguaje del dominio para que código, documentación y conversaciones usen los mismos términos.

## Language

### Agenda y atención

**Consultorio**:
Etiqueta del lugar físico donde atiende un profesional o un grupo, en texto libre (admite números y nombres, por ejemplo "3" o "Gimnasio").
_Avoid_: Sala, box, lugar de atención

**Turno grupal**:
Turno de un único paciente en la agenda compartida de un grupo; no es una sesión donde varios pacientes se atienden juntos.
_Avoid_: Sesión de grupo, sesión grupal

**Permiso para gestionar turnos grupales**:
Autorización que concede un directivo a un miembro con rol `profesional` para crear, editar, dar de baja y registrar la asistencia de **Turnos grupales** en la agenda de ese grupo.

**Franja horaria**:
Bloque de tiempo dentro de un día (definido por su hora de inicio) que agrupa visualmente todos los **Turnos grupales** citados a esa misma hora en las vistas de **Módulo de Rehabilitación**, **FKT** y **RPG**.
_Avoid_: Slot, hueco, turno colectivo

**Módulo de Rehabilitación**:
Agenda compartida por bloques que reúne exclusivamente los **Turnos grupales** de los equipos marcados como de rehabilitación (excluyendo a **FKT**, a **RPG** y a los grupos generales).

**FKT (Fisio-Kinesioterapia)**:
Grupo único en la base de datos (`nombre = 'FKT'`, no marcado como de rehabilitación) con entrada propia en la barra lateral y agenda por bloques dedicada para gestionar sus **Turnos grupales** sin mezclarse con el **Módulo de Rehabilitación**.

**RPG (Reeducación postural global)**:
Grupo único en la base de datos (`nombre = 'RPG'`, no marcado como de rehabilitación) con entrada propia en la barra lateral y agenda por bloques dedicada, del mismo tipo que **FKT** y sin mezclarse con el **Módulo de Rehabilitación**. En el menú se identifica con el ícono de expandir.

**Tanda anual**:
Carga, en un solo guardado, del año de **Turnos grupales** de un paciente en el **Módulo de Rehabilitación**. El paciente y la fecha de inicio son comunes. Cada línea define los días, la hora, la frecuencia (cada 1, 2, 3 o 4 semanas), la duración, el motivo y las observaciones de un grupo. El día en que se cumple el año queda afuera. La serie no se renueva sola.
_Avoid_: Tanda eterna, sesiones infinitas

**Sesión**:
Cada **Turno grupal** de un paciente dentro de **FKT** o de **RPG**, contado en la serie de ese grupo. En la fila se muestra como "X/N sesiones de FKT" o "X/N sesiones de RPG": X es el lugar de ese turno en la serie, ordenada por fecha, y N es el total de turnos de ese paciente en ese grupo.
_Avoid_: Sesión de grupo, sesión grupal

**Falta seguido**:
Marca visible en **FKT** y en **RPG** cuando el paciente tiene 2 o más faltas sin aviso entre sus últimas 10 **Sesiones** de ese grupo. Una sola falta no alcanza. Si esas faltas quedaron fuera de las últimas 10, la marca no aparece. Se muestra en todas las filas del paciente, aunque el turno de hoy esté **Presente**.

**Presente**:
Asistencia registrada de un paciente que llegó a la sala. Un presente que todavía no fue llamado está esperando; **Llamar** lo pasa a **En atención**.
_Avoid_: En curso

**Llamar**:
Acción con la que el profesional hace pasar a un paciente que está esperando.
_Avoid_: Marcar que pase, dar paso

**En atención**:
Estado de un turno desde que el paciente fue llamado hasta que termina su atención.
_Avoid_: En curso, turno actual

**Pantalla de llamados**:
Vista pública que se muestra en un televisor de la sala de espera con los turnos **En atención** y los que siguen en cada **Consultorio**.
_Avoid_: Gestor de turnos, TV, cartelera

**Nombre abreviado**:
Forma en que la **Pantalla de llamados** identifica al paciente: nombre de pila e inicial del apellido ("Juan P."), con una letra más del apellido si dos coinciden.

**Vincular**:
Acción con la que el director autoriza a un televisor a mostrar la **Pantalla de llamados**, cargando en el sistema el código que ese televisor muestra.
_Avoid_: Emparejar, parear, dar de alta la pantalla

## Relationships

- La **Pantalla de llamados** identifica al paciente solo por su **Nombre abreviado**, junto al **Consultorio** y el nombre del profesional; nunca muestra la especialidad ni el motivo del turno
- Un televisor muestra la **Pantalla de llamados** solo después de que el director lo **vincula**, y deja de mostrarla cuando el director lo desvincula
- En cada **Consultorio**, la **Pantalla de llamados** muestra como siguientes solo a los pacientes presentes que esperan, hasta tres, ordenados por horario de turno
- Director y administrativo eligen qué profesionales y grupos son visibles en la **Pantalla de llamados**; de los visibles, cada día aparecen solo los que tienen turnos ese día
- Un profesional o grupo nuevo no es visible en la **Pantalla de llamados** hasta que director o administrativo lo habilitan
- Un grupo sin **Consultorio** no puede ser visible en la **Pantalla de llamados**; un profesional sin **Consultorio** sí, identificado por su nombre
- Un profesional tiene asignado como máximo un **Consultorio**
- Un grupo tiene asignado como máximo un **Consultorio**
- Los profesionales usan **Consultorios** numerados; los grupos usan espacios con nombre
- Un profesional tiene como máximo un turno **En atención** a la vez: **Llamar** al siguiente termina la atención del anterior
- Un grupo puede tener varios **Turnos grupales** **En atención** a la vez: **Llamar** a un paciente no termina la atención de los demás, y cada atención termina sola al llegar la hora de fin de su turno o, si lo llamaron después de esa hora, cuando pasa la duración del turno contada desde el llamado
- **Llamar** a un paciente de la agenda propia lo hace el dueño de esa agenda; **Llamar** a un paciente de un **Turno grupal** lo hace cualquier miembro del grupo
- Un turno ya atendido se puede volver a **Llamar** solo desde la lista de turnos del día, no desde el aviso de llegada ni desde el menú de presentes
- Volver a **Llamar** un turno que ya está **En atención** solo repite el tono en la **Pantalla de llamados**; no cambia nada más
- No se puede **Llamar** a un paciente ausente ni a un turno que no es de hoy; **Llamar** a un paciente que figura como programado lo pasa a presente
- Marcar ausente o volver a "programado" un turno borra su atención; reprogramarlo también, y si cambia de día su asistencia vuelve a "programado"
- "Profesional" en las reglas de llamados es cualquier usuario con agenda propia, sea de rol `profesional` o `area`
- El **Permiso para gestionar turnos grupales** corresponde a una única membresía, y solo un directivo lo concede o revoca. Los roles `director`, `administrativo` y `area` gestionan turnos por sus permisos de rol.
- El **Permiso para gestionar turnos grupales** permite editar, dar de baja o actualizar la asistencia de cualquier turno del grupo habilitado, independientemente de quién lo cargó. Cada tanda creada con este permiso pertenece a un solo grupo.
- Al desactivar una cuenta, sus permisos para gestionar turnos grupales se revocan. Si la cuenta se reactiva, un directivo debe habilitarla de nuevo en cada grupo.
- Una **Tanda anual** del **Módulo de Rehabilitación** anota un año de **Turnos grupales**. **FKT** y **RPG** siguen cargando la tanda por cantidad de **Sesiones**, y un turno simple sigue siendo un solo **Turno grupal**
- Eliminar un **Turno grupal** de un grupo de rehabilitación borra ese turno y todos los posteriores del mismo paciente en ese grupo: es la agenda del grupo junta. Un turno anterior, incluso uno más temprano del mismo día, queda. Un turno de la agenda propia de un profesional no se toca
- Eliminar acepta un solo clic. Mientras prepara la confirmación, el botón queda en carga y otro clic no dispara otra consulta. El aviso final dice cuántas filas borró la base
- No se cambia el paciente de un turno para mover su agenda. Si hay que sacarlo, se elimina el turno
- La hora de una **Tanda anual** que la grilla de 30 minutos empuja al día del aniversario no se crea. Una línea sin hora, o con una frecuencia que no es 1, 2, 3 o 4, no se guarda

## Example dialogue

> **Dev:** "Si la Dra. Gómez atiende hoy en otro lado, ¿cambio el **Consultorio** del turno?"
> **Domain expert:** "No, el **Consultorio** es del profesional, no del turno. Se cambia en el profesional y aplica a todos sus turnos."

> **Dev:** "Si un miembro está habilitado en dos grupos, ¿puede usar una misma **Tanda anual** para ambos?"
> **Domain expert:** "Carga una tanda por grupo, usando el permiso correspondiente."

## Flagged ambiguities

- "en curso" se usaba en el Dashboard para el último turno marcado presente (el paciente llegó). Resuelto: el Dashboard pasa a mostrar los turnos **En atención** (el paciente fue llamado) y deja de derivarlo de la asistencia.
- "lugar de atención" ya existe en el sistema (`lugar_atencion_*` en usuarios) y significa el domicilio del establecimiento que figura en las recetas; no es el **Consultorio**.
- "cambiar el paciente del turno mientras se confirma la baja" no es un caso del dominio. Resuelto: no se reasigna el paciente; se elimina el turno.
- "borrar los posteriores o solo el turno confirmado" quedó resuelto: se borra toda la agenda posterior del grupo.
