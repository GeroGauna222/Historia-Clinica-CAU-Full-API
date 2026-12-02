# Solicitudes de atención — Diseño

Fecha: 2026-12-02 · Estado: aprobado para revisión del spec

## Objetivo

Una persona, sin sesión, pide un turno para una especialidad del centro en `/atenciones`. El envío no crea el turno. El equipo lo ve, puede contactarla y, desde esa solicitud, agenda el turno en el destino fijo de la especialidad.

## Recorrido público

La ruta `/atenciones` no pide sesión. El formulario va en este orden:

1. **DNI.** La persona lo escribe.
2. **Datos de ingreso, solo si faltan.** Si el DNI ya es un paciente, el formulario muestra nombre y apellido. Si a la ficha le falta algún dato de ingreso, pide solo esos. Si está completa, sigue. Si el DNI no existe, pide los datos de ingreso.
3. **Especialidad.** Una por envío. La lista es fija y está definida en el sistema.
4. **Datos de esa especialidad.** Al final, la persona elige un hueco libre del profesional o del grupo fijo de esa especialidad, y lee que ese horario todavía no está tomado.

Al confirmar la identidad se crea o se actualiza la ficha, y queda abierta una solicitud pendiente. Si la persona cierra ahí, el paciente ya existe y la solicitud queda a medias, sin especialidad.

Enviar la especialidad completa la solicitud y no crea el turno. El hueco elegido no se reserva: sigue libre para el resto.

En esa misma página puede pedir otra especialidad sin volver a escribir el DNI. Eso abre otra solicitud. Si cierra o recarga, la próxima vez escribe el DNI de nuevo. Si ya es paciente y la ficha está completa, ve su nombre y sigue, sin cargar otra vez los datos de ingreso.

## Bandeja del equipo

La ven `director` y `administrativo`. Muestra las solicitudes completas y las que quedaron a medias.

Estados: pendiente, contactada, agendada, descartada.

- Sin especialidad, el equipo puede contactarla o descartarla. No puede agendarla: el destino depende de la especialidad.
- Contactar la pasa a contactada y no crea un turno. Vale desde pendiente.
- Descartar la cierra. Vale desde pendiente o contactada.
- Agendar vale desde pendiente o contactada, y solo si hay especialidad. Si el horario preferido sigue libre, el equipo puede confirmarlo. Si no, elige otro hueco libre del mismo destino. Esa acción crea el turno en la agenda que corresponde, con el paciente ya elegido, deja la solicitud agendada y la liga a ese turno.
- Una solicitud agendada o descartada no se agenda, no se contacta y no se descarta de nuevo.

## Qué se guarda

Cada solicitud es un registro propio, ligado al paciente. Guarda la especialidad cuando la elige, las respuestas, el horario preferido y el estado. Al agendar, queda ligada al turno creado, sea de la agenda de un profesional o de un grupo.

Cada especialidad del catálogo fijo declara sus preguntas y un solo destino: un profesional o un grupo. El equipo no edita ese catálogo.

Al confirmar la identidad:

- Si el DNI es nuevo, el sistema crea la ficha y le asigna el siguiente número de historia, con el mismo criterio que `GET /api/pacientes/proximo-nro-hc`. La persona no lo elige.
- Si ya existía una solicitud abierta sin especialidad, la reutiliza. No abre otra vacía.
- Completar una especialidad llena esa solicitud. Pedir otra abre una solicitud nueva.

Consultar un DNI devuelve nombre, apellido y qué datos de ingreso faltan. No devuelve la historia clínica.

Al enviar, el horario preferido tiene que seguir libre. Si se ocupó mientras la persona completaba el formulario, se le pide otro. Al agendar, el sistema lo vuelve a comprobar con las reglas de disponibilidad y superposición de la agenda. Si ya no está libre, el equipo elige otro hueco libre.

Si dos personas confirman a la vez un DNI nuevo, una ficha se crea y la otra pasa a ver el nombre de la ficha que quedó.

## Pruebas

- Un DNI nuevo pide los datos de ingreso, crea la ficha con el siguiente número de historia y abre una solicitud pendiente sin especialidad.
- Un DNI existente muestra nombre y apellido. Si falta un dato de ingreso, pide solo ese. Si la ficha está completa, sigue.
- Confirmar la identidad reutiliza la solicitud abierta que todavía no tiene especialidad.
- Completar la especialidad, sus datos y un hueco libre llena esa solicitud y no crea el turno.
- Pedir otra especialidad en la misma página abre otra solicitud. Cerrar o recargar obliga a escribir el DNI de nuevo.
- Si el hueco se ocupó antes de enviar, el formulario pide otro. Elegirlo no lo reserva.
- Sin especialidad, el equipo puede contactar o descartar, y no puede agendar.
- Contactar no crea un turno. Agendar crea el turno en el destino fijo, liga la solicitud y la deja agendada. Si el horario preferido ya no está libre, hay que elegir otro hueco libre.
- Una solicitud agendada o descartada no se agenda, no se contacta y no se descarta de nuevo.
- Consultar un DNI no devuelve la historia clínica.
- Dos confirmaciones simultáneas del mismo DNI nuevo dejan una sola ficha.

## Antes de implementar

Este diseño no fija la lista de datos de ingreso ni las preguntas de cada especialidad. Esas dos listas se cierran aparte, antes del plan de implementación. El mecanismo de arriba no cambia con su contenido.
