# Historia Clínica CAU — Glosario del Dominio

Vocabulario canónico del dominio de Historia Clínica CAU. Código, documentación y conversaciones usan estos términos con estas definiciones.

## Agenda y atención

**Consultorio**:
Etiqueta del lugar físico donde atiende un profesional o un grupo, en texto libre (admite números y nombres, por ejemplo "3" o "Gimnasio").
_Avoid_: Sala, box, lugar de atención

**Turno grupal**:
Turno de un único paciente en la agenda compartida de un grupo; no es una sesión donde varios pacientes se atienden juntos.
_Avoid_: Sesión de grupo, sesión grupal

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
Carga, en un solo guardado, del año de **Turnos grupales** de un paciente en el **Módulo de Rehabilitación**. El paciente y la fecha de inicio son comunes. Cada línea es un grupo con sus días, su hora, su frecuencia (cada 1, 2, 3 o 4 semanas), su duración, su motivo y sus observaciones. El día en que se cumple el año queda afuera. La serie no se renueva sola.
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
