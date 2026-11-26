---
status: accepted
---

# La tanda de rehabilitación se anota por un año y la baja se lleva la agenda posterior del grupo

En el Módulo de Rehabilitación un paciente entra a varios grupos a la vez, cada uno con sus días y su hora, y esa carga vale un año. No se guarda una serie infinita: al cumplirse el año hay que volver a anotarla. FKT y RPG no usan esa tanda anual; siguen por cantidad de sesiones, cada uno con su agenda propia.

Cuando el administrativo elimina un turno grupal de rehabilitación, la idea es dar de baja la agenda de ese paciente en ese grupo desde ese turno hacia adelante. Los turnos anteriores quedan, y un turno de la agenda propia de un profesional no se toca. No se resuelve cambiando el paciente del turno.

## Considered Options

- **Serie eterna o renovación automática.** Descartado: no se puede guardar una serie sin fin, y nadie pidió un proceso que siga creando turnos solo.
- **Borrar solo el turno elegido.** Descartado: el paciente deja el grupo y hay que sacar los posteriores juntos.
- **Reasignar el paciente del turno para mover la agenda.** Descartado: no es un caso de uso. Si hay que sacarlo, se elimina el turno.

## Consequences

- Una tanda anual es una transacción: si una línea falla, no queda ninguna cita de esa carga.
- La hora que la grilla de 30 minutos empuja al día del aniversario no se crea. Una línea sin hora, o con una frecuencia distinta de 1, 2, 3 o 4 semanas, no se guarda.
- Eliminar pide un solo clic. Mientras prepara la confirmación, el botón queda en carga y otro clic no dispara otra consulta. El aviso final dice cuántas filas borró la base.
- En FKT y en RPG, cada fila muestra el lugar de esa sesión en la serie del paciente. Si en las últimas 10 sesiones hay 2 o más faltas sin aviso, el paciente queda marcado como Falta seguido.
- RPG es un grupo fijo, no marcado como rehabilitación, con entrada propia en la barra lateral y el ícono de expandir.
