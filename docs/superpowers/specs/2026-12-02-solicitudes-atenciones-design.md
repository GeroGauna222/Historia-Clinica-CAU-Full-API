# Solicitudes de atención — Diseño

Fecha: 2026-12-02 · Estado: aprobado para revisión del spec

## Objetivo

Una persona, sin sesión, pide un turno para una especialidad del centro en `/atenciones`. El envío no crea el turno. El equipo lo ve, puede contactarla y, desde esa solicitud, agenda el turno en el destino fijo de la especialidad.

## Recorrido público

La ruta `/atenciones` no pide sesión. El formulario va en este orden:

1. **DNI.** La persona lo escribe.
2. **Datos de ingreso, solo si faltan.** Si el DNI ya es un paciente, el formulario muestra nombre y apellido. Si a la ficha le falta algún dato de ingreso, pide solo esos. Si está completa, sigue. Si el DNI no existe, pide los datos de ingreso.
3. **Especialidad.** Una por envío. La lista es fija y está definida en el sistema.
4. **Datos de esa especialidad.** La persona puede indicar un hueco libre del destino fijo de la especialidad o enviar la solicitud sin preferencia de horario.

La elección del horario muestra primero los huecos libres que quedan en la semana en curso, desde hoy. Una flecha abre la semana siguiente y otra vuelve a la anterior. No se ofrece un horario posterior a cuatro semanas contadas desde hoy. El equipo usa la misma regla cuando elige otro horario.

Al confirmar la identidad se crea o se actualiza la ficha, y queda abierta una solicitud pendiente. Si la persona cierra ahí, el paciente ya existe y la solicitud queda a medias, sin especialidad.

Enviar la especialidad completa la solicitud sin crear el turno. Si se eligió un hueco, sigue disponible para el resto. La confirmación indica que el equipo se comunicará por correo electrónico o WhatsApp para continuar.

En esa misma página puede pedir otra especialidad sin volver a escribir el DNI. Eso abre otra solicitud. Si cierra o recarga, la próxima vez escribe el DNI de nuevo. Si ya es paciente y la ficha está completa, ve su nombre y sigue, sin cargar otra vez los datos de ingreso.

## Bandeja del equipo

La ven `director` y `administrativo`. Muestra las solicitudes completas y las que quedaron a medias.

Estados: pendiente, contactada, agendada, descartada.

- Sin especialidad, el equipo puede contactarla o descartarla. No puede agendarla: el destino depende de la especialidad.
- Contactar la pasa a contactada y no crea un turno. Vale desde pendiente.
- Descartar la cierra. Vale desde pendiente o contactada.
- Agendar vale desde pendiente o contactada, y solo si hay especialidad. El equipo puede confirmar el horario preferido si sigue libre o elegir un hueco libre del mismo destino cuando haga falta. Esa acción crea el turno en la agenda que corresponde, con el paciente ya elegido, deja la solicitud agendada y la liga a ese turno.
- Una solicitud agendada o descartada no se agenda, no se contacta y no se descarta de nuevo.

## Qué se guarda

Cada solicitud es un registro propio, ligado al paciente. Guarda la especialidad cuando la elige, las respuestas, el horario preferido y el estado. Al agendar, queda ligada al turno creado, sea de la agenda de un profesional o de un grupo.

Cada especialidad del catálogo fijo declara sus preguntas y un solo destino: un profesional o un grupo. El equipo no edita ese catálogo.

Al confirmar la identidad:

- Si el DNI es nuevo, el sistema crea la ficha y le asigna el siguiente número de historia, con el mismo criterio que `GET /api/pacientes/proximo-nro-hc`. La persona no lo elige.
- Si ya existía una solicitud abierta sin especialidad, la reutiliza. No abre otra vacía.
- Completar una especialidad llena esa solicitud. Pedir otra abre una solicitud nueva.

Consultar un DNI devuelve nombre, apellido y qué datos de ingreso faltan. No devuelve la historia clínica.

Al enviar con una preferencia, ese horario tiene que seguir libre. Si se ocupó mientras la persona completaba el formulario, puede elegir otro o enviar sin preferencia. Al agendar, el sistema vuelve a comprobar el hueco elegido con las reglas de disponibilidad y superposición de la agenda.

Si dos personas confirman a la vez un DNI nuevo, una ficha se crea y la otra pasa a ver el nombre de la ficha que quedó.

## Pruebas

- Un DNI nuevo pide los datos de ingreso, crea la ficha con el siguiente número de historia y abre una solicitud pendiente sin especialidad.
- Un DNI existente muestra nombre y apellido. Si falta un dato de ingreso, pide solo ese. Si la ficha está completa, sigue.
- Confirmar la identidad reutiliza la solicitud abierta que todavía no tiene especialidad.
- Completar la especialidad y sus datos permite enviar la solicitud con un hueco libre o sin preferencia. El envío no crea el turno.
- Pedir otra especialidad en la misma página abre otra solicitud. Cerrar o recargar obliga a escribir el DNI de nuevo.
- Si el hueco se ocupó antes de enviar, el formulario permite elegir otro o enviar sin preferencia. Elegirlo no lo reserva.
- Sin especialidad, el equipo puede contactar o descartar, y no puede agendar.
- Contactar no crea un turno. Agendar crea el turno en el destino fijo, liga la solicitud y la deja agendada. Si el horario preferido ya no está libre, hay que elegir otro hueco libre.
- Una solicitud agendada o descartada no se agenda, no se contacta y no se descarta de nuevo.
- Consultar un DNI no devuelve la historia clínica.
- Dos confirmaciones simultáneas del mismo DNI nuevo dejan una sola ficha.
- El selector de horario no muestra huecos anteriores a hoy ni posteriores a cuatro semanas desde hoy. La primera vista es el resto de la semana en curso.
- Kinesiología y Plantillas se envían sin motivo ni archivo cuando no hay orden médica. Si hay orden, el archivo es obligatorio.
- RPG sin orden médica pide el motivo. Con orden, el archivo es obligatorio.
- Biomecánica permite más de un estudio. Si elige otro, el texto es obligatorio. Los estudios complementarios pueden ir vacíos.

## Datos de ingreso

El número de historia lo asigna el sistema. El DNI ya fue escrito. Si la ficha existe, se piden solo los que falten de esta lista:

- nombre
- apellido
- fecha de nacimiento
- sexo
- celular
- mail
- domicilio, guardado en la dirección de la ficha
- código postal
- obra social, guardada en la cobertura de la ficha
- número de cobertura, guardado en el mismo campo que el alta interna llama «Nº de Cobertura» (`nro_certificado`)

Diagnóstico y antecedentes no se piden en este formulario.

## Catálogo de especialidades

El equipo no edita esta lista. Cada ítem tiene un solo destino.

| Especialidad | Destino | Tipo de turno |
| --- | --- | --- |
| Traumatología | Claudia Singal | Agenda de un profesional |
| Clínica médica | Claudio del Prete | Agenda de un profesional |
| Cardiología turno mañana | Claudio del Prete | Agenda de un profesional |
| Cardiología turno tarde | Gustavo Bernal | Agenda de un profesional |
| Fisiatría | JM Queirolo | Agenda de un profesional |
| Neuropediatría | Gorga | Agenda de un profesional |
| Ginecología | Natalia Gómez | Agenda de un profesional |
| Oftalmología | Verónica López | Agenda de un profesional |
| Plantillas | Laboratorio de Rendimiento Humano | Turno de grupo |
| Biomecánica | Laboratorio de Rendimiento Humano | Turno de grupo |
| Kinesiología | FKT | Turno de grupo |
| RPG | RPG | Turno de grupo |

## Preguntas de cada especialidad

Traumatología, Clínica médica, las dos de Cardiología, Fisiatría, Neuropediatría, Ginecología y Oftalmología piden solo el motivo.

Kinesiología y Plantillas preguntan si hay orden médica. Si la respuesta es sí, hay que adjuntar un PDF o una imagen. Si la respuesta es no, la solicitud se envía igual, sin motivo y sin archivo.

RPG pregunta si hay orden médica. Si la respuesta es sí, hay que adjuntar un PDF o una imagen. Si la respuesta es no, pide el motivo.

Biomecánica pide uno o más estudios: análisis de marcha con baropodometría y plantillas (Medicus OSUNSAM sin cargo), evaluación deportiva personalizada, u otro con un texto. Avisa que hay que asistir con ropa deportiva y con todos los calzados deportivos y de uso cotidiano para el día del estudio. Pregunta si hay orden de derivación: si la hay, hay que adjuntar el archivo. Los estudios complementarios, como radiografías o electros, se pueden adjuntar y pueden ir vacíos. Completa experiencia deportiva, lesiones pasadas, frecuencia de entrenamiento, actividad actual, el estado y un detalle libre. El estado es uno de estos: con dolor o molestia, compitiendo con dolor o molestia, en proceso de rehabilitación, condición óptima.

Los archivos de estas solicitudes aceptan PDF o imagen, con el mismo tope que el resto de los adjuntos del sistema.
