<script setup>
import { ref, onMounted, onUnmounted, reactive, computed, watch } from 'vue';
import FullCalendar from '@fullcalendar/vue3';
import api from '@/api/axios';
import { fechaBonitaCompleta } from '@/utils/formatDate';
import AgendaEvent from '@/components/agenda/AgendaEvent.vue';
import { useAgendaCalendar } from '@/composables/useAgendaCalendar';

import Dialog from 'primevue/dialog';
import Button from 'primevue/button';
import InputText from 'primevue/inputtext';
import Select from 'primevue/select';
import Checkbox from 'primevue/checkbox';
import Textarea from 'primevue/textarea';
import Tag from 'primevue/tag';
import Toast from 'primevue/toast';
import { useToast } from 'primevue/usetoast';

const toast = useToast();

const DIAS_INDEX = { Lunes: 1, Martes: 2, Miercoles: 3, Jueves: 4, Viernes: 5, Sabado: 6, Domingo: 0 };
const TIPOS_EVENTO_AGENDA = [
    { label: 'Reunion', value: 'Reunion' },
    { label: 'Turno', value: 'Turno' },
    { label: 'Bloqueo', value: 'Bloqueo' },
    { label: 'Ausencia', value: 'Ausencia' }
];

const eventos = ref([]);
const turnoSeleccionado = ref(null);
const modalVisible = ref(false);
const editando = ref(false);

const ausenciasConteoNuevoTurno = ref(null);
const ausenciasConteoDetalle = ref(null);
const guardandoAusencia = ref(false);

async function fetchAusenciasConteo(pacienteId) {
    ausenciasConteoNuevoTurno.value = null;
    try {
        const res = await api.get(`/pacientes/${pacienteId}/ausencias`, { withCredentials: true });
        ausenciasConteoNuevoTurno.value = res.data;
        if (res.data && res.data.sin_aviso >= 3) {
            toast.add({
                severity: 'warn',
                summary: 'Alerta de Ausencias',
                detail: `El paciente seleccionado tiene ${res.data.sin_aviso} ausencias sin aviso.`,
                life: 6000
            });
        }
    } catch (e) {
        console.error(e);
    }
}

async function guardarAsistenciaTurno(estado) {
    if (!turnoSeleccionado.value) return;
    guardandoAusencia.value = true;
    try {
        const esGrupal = turnoSeleccionado.value.tipo === 'grupal';
        const idReal = turnoSeleccionado.value.turnoId || (String(turnoSeleccionado.value.id).startsWith('grupal-') ? String(turnoSeleccionado.value.id).replace('grupal-', '') : turnoSeleccionado.value.id);
        const url = esGrupal ? `/turnos/grupales/${idReal}/asistencia` : `/turnos/${idReal}/asistencia`;
        await api.patch(url, { estado_asistencia: estado }, { withCredentials: true });
        turnoSeleccionado.value.estado_asistencia = estado;
        turnoSeleccionado.value.ausencia = estado === 'con_aviso' || estado === 'sin_aviso' ? estado : null;

        // Recargar agenda para refrescar color
        await cargarAgenda();

        // Volver a buscar conteo para actualizar el detalle
        if (turnoSeleccionado.value.paciente_id) {
            const res = await api.get(`/pacientes/${turnoSeleccionado.value.paciente_id}/ausencias`, { withCredentials: true });
            ausenciasConteoDetalle.value = res.data;
        }
        toast.add({ severity: 'success', summary: 'Estado de asistencia', detail: 'Se actualizó el estado de asistencia correctamente.', life: 3000 });
    } catch (e) {
        console.error(e);
        toast.add({ severity: 'error', summary: 'Error', detail: 'No se pudo actualizar el estado de asistencia.', life: 3500 });
    } finally {
        guardandoAusencia.value = false;
    }
}

const fechaEdit = ref('');
const horaEdit = ref('');
const duracionTurno = ref(20);

const rolUsuario = ref('');
const usuarioLogueadoId = ref(null);
const nombreUsuarioLogueado = ref('');

const sujetos = ref([]);
const sujetoSeleccionadoId = ref(null);

const bloqueoModalVisible = ref(false);
const bloqueoGuardando = ref(false);
const bloqueoForm = reactive({
    fecha: '',
    todoDia: false,
    horaInicio: '08:00',
    horaFin: '09:00',
    tipo_evento: 'Bloqueo',
    motivo: '',
    usuario_id: '',
    es_sobreturno: false
});

const nuevoTurnoModalVisible = ref(false);
const pacienteBusqueda = ref('');
const pacientes = ref([]);
const pacienteSeleccionado = ref(null);
const nuevoTurnoTipoEvento = ref('Turno');
const nuevoTurnoMotivo = ref('');
const nuevoTurnoObservaciones = ref('');
const nuevoTurnoFecha = ref('');
const nuevoTurnoEsSobreturno = ref(false);
const horarioOcupadoDetectado = ref(false);
const nuevoTurnoGuardando = ref(false);

const canSelectSubject = computed(() => ['director', 'administrativo'].includes((rolUsuario.value || '').toLowerCase().trim()));
const canCreateSobreturno = computed(() => ['director', 'administrativo', 'area'].includes((rolUsuario.value || '').toLowerCase().trim()));
const canDeleteAusencia = computed(() => {
    if (!turnoSeleccionado.value || turnoSeleccionado.value.tipo !== 'ausencia') return false;
    if (['director', 'administrativo'].includes((rolUsuario.value || '').toLowerCase().trim())) return true;
    return Number(turnoSeleccionado.value.usuarioId) === Number(usuarioLogueadoId.value);
});
const sujetoActualNombre = computed(() => sujetos.value.find((s) => Number(s.id) === Number(sujetoSeleccionadoId.value))?.nombre || nombreUsuarioLogueado.value || 'Cargando...');

function pad(n) {
    return String(n).padStart(2, '0');
}

function toDateInput(date) {
    return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}`;
}

function toTimeInput(date) {
    return `${pad(date.getHours())}:${pad(date.getMinutes())}`;
}

function toLocalDateTimeString(date, withSeconds = true) {
    const base = `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}T${pad(date.getHours())}:${pad(date.getMinutes())}`;
    return withSeconds ? `${base}:${pad(date.getSeconds())}` : base;
}

function parseDateSafe(value) {
    const d = new Date(value);
    if (Number.isNaN(d.getTime())) return null;
    return d;
}

function esDiaCompletoAusencia(ausencia, inicio, fin) {
    if (typeof ausencia?.es_dia_completo === 'boolean') return ausencia.es_dia_completo;
    if (!inicio || !fin) return false;
    return inicio.getHours() === 0 && inicio.getMinutes() === 0 && fin.getHours() === 23 && fin.getMinutes() === 59 && inicio.toDateString() === fin.toDateString();
}

function normalizarHHMM(v, fallback = '00:00') {
    if (!v || typeof v !== 'string') return fallback;
    const clean = v.trim().slice(0, 5);
    return /^\d{2}:\d{2}$/.test(clean) ? clean : fallback;
}
function minutosDesdeHHMM(hhmm) {
    const val = normalizarHHMM(hhmm, '00:00');
    const [h, m] = val.split(':').map(Number);
    return h * 60 + m;
}
function minutosATiempo(minutos, forEnd = false) {
    if (forEnd && minutos >= 24 * 60) return '23:59:59';
    const total = Math.max(0, Math.min(minutos, 24 * 60 - 1));
    const h = Math.floor(total / 60);
    const m = total % 60;
    return `${pad(h)}:${pad(m)}:00`;
}

function normalizarTipoEvento(tipo) {
    const limpio = String(tipo || '')
        .trim()
        .toLowerCase();
    const match = TIPOS_EVENTO_AGENDA.find((opt) => opt.value.toLowerCase() === limpio);
    return match ? match.value : 'Bloqueo';
}

function extraerTipoEventoYMotivo(motivo) {
    const texto = String(motivo || '').trim();
    const match = texto.match(/^\[(Reunion|Turno|Bloqueo|Ausencia)\]\s*(.*)$/i);
    if (!match) {
        return {
            tipoEvento: 'Bloqueo',
            motivoLimpio: texto
        };
    }
    return {
        tipoEvento: normalizarTipoEvento(match[1]),
        motivoLimpio: match[2] || ''
    };
}

function construirMotivoEvento(tipoEvento, motivoLibre) {
    const tipo = normalizarTipoEvento(tipoEvento);
    const detalle = String(motivoLibre || '').trim();
    return detalle ? `[${tipo}] ${detalle}` : `[${tipo}]`;
}

function esTurnoAgenda(tipoEvento) {
    return normalizarTipoEvento(tipoEvento) === 'Turno';
}

function limpiarPacienteSeleccionado() {
    pacienteBusqueda.value = '';
    pacientes.value = [];
    pacienteSeleccionado.value = null;
}

function crearEventosNoDisponibilidad(disponibilidades) {
    const disponiblesPorDia = {};
    const eventos = [];
    const inicioDia = 0;
    const finDia = 24 * 60;

    for (const d of disponibilidades || []) {
        if (!d.activo) continue;
        const idx = DIAS_INDEX[d.dia_semana];
        if (idx === undefined) continue;
        const inicio = minutosDesdeHHMM(d.hora_inicio);
        const fin = minutosDesdeHHMM(d.hora_fin);
        if (fin <= inicio) continue;
        if (!disponiblesPorDia[idx]) disponiblesPorDia[idx] = [];
        disponiblesPorDia[idx].push({ inicio, fin });
    }

    for (const idx of [0, 1, 2, 3, 4, 5, 6]) {
        const rangos = (disponiblesPorDia[idx] || []).slice().sort((a, b) => a.inicio - b.inicio);

        if (!rangos.length) {
            eventos.push({
                daysOfWeek: [idx],
                startTime: '00:00:00',
                endTime: '23:59:59',
                display: 'background',
                extendedProps: { tipo: 'indisponible_bg' }
            });
            continue;
        }

        const merged = [];
        for (const r of rangos) {
            if (!merged.length || r.inicio > merged[merged.length - 1].fin) {
                merged.push({ ...r });
            } else {
                merged[merged.length - 1].fin = Math.max(merged[merged.length - 1].fin, r.fin);
            }
        }

        let cursor = inicioDia;
        for (const r of merged) {
            if (r.inicio > cursor) {
                eventos.push({
                    daysOfWeek: [idx],
                    startTime: minutosATiempo(cursor),
                    endTime: minutosATiempo(r.inicio, true),
                    display: 'background',
                    extendedProps: { tipo: 'indisponible_bg' }
                });
            }
            cursor = Math.max(cursor, r.fin);
        }

        if (cursor < finDia) {
            eventos.push({
                daysOfWeek: [idx],
                startTime: minutosATiempo(cursor),
                endTime: minutosATiempo(finDia, true),
                display: 'background',
                extendedProps: { tipo: 'indisponible_bg' }
            });
        }
    }

    return eventos;
}

const calendarOptions = useAgendaCalendar({
    slotDuration: '00:20:00',
    snapDuration: '00:20:00',
    slotLabelInterval: '00:20:00',
    events: eventos,
    dateClick(info) {
        abrirModalNuevoTurno(info.date);
    },
    eventClick(info) {
        const e = info.event;
        const tipo = e.extendedProps.tipo;
        if (tipo === 'ausencia_bg' || tipo === 'indisponible_bg') return;

        turnoSeleccionado.value = {
            id: e.id,
            turnoId: e.extendedProps.turnoId || e.id,
            tipo,
            editable: Boolean(e.extendedProps.editable),
            gestionaGrupo: Boolean(e.extendedProps.gestionaGrupo),
            paciente: e.extendedProps.paciente,
            dni: e.extendedProps.dni,
            cobertura: e.extendedProps.cobertura,
            nro_certificado: e.extendedProps.nro_certificado,
            profesional: e.extendedProps.profesional,
            description: e.extendedProps.description,
            observaciones: e.extendedProps.observaciones,
            ausencia: e.extendedProps.ausencia,
            estado_asistencia: e.extendedProps.estado_asistencia || (e.extendedProps.ausencia ? e.extendedProps.ausencia : 'programado'),
            es_sobreturno: Boolean(e.extendedProps.es_sobreturno),
            paciente_id: e.extendedProps.paciente_id,
            tipoEvento: e.extendedProps.tipoEvento || 'Bloqueo',
            ausenciaId: e.extendedProps.ausenciaId,
            usuarioId: e.extendedProps.usuarioId,
            grupoId: e.extendedProps.grupoId,
            creadoPorNombre: e.extendedProps.creadoPorNombre,
            creadoEn: e.extendedProps.creadoEn,
            start: e.start,
            end: e.end
        };

        // Fetch absence counts for the detail view
        ausenciasConteoDetalle.value = null;
        if (e.extendedProps.paciente_id) {
            api.get(`/pacientes/${e.extendedProps.paciente_id}/ausencias`, { withCredentials: true })
                .then((res) => {
                    ausenciasConteoDetalle.value = res.data;
                })
                .catch((err) => console.error(err));
        }

        editando.value = false;
        modalVisible.value = true;
    }
});

watch(duracionTurno, (d) => {
    const dur = Number(d) > 0 ? Number(d) : 20;
    const hh = `00:${pad(dur)}:00`;
    calendarOptions.slotDuration = hh;
    calendarOptions.snapDuration = hh;
    calendarOptions.slotLabelInterval = hh;
});

async function cargarDatosUsuario() {
    const resp = await api.get('/usuarios/me', { withCredentials: true });
    const data = resp.data || {};
    nombreUsuarioLogueado.value = data.nombre || data.email || '';
    rolUsuario.value = (data.rol || '').toLowerCase().trim();
    usuarioLogueadoId.value = data.id;
    duracionTurno.value = data.duracion_turno || 20;
    bloqueoForm.usuario_id = data.id;
}

async function cargarSujetos() {
    if (canSelectSubject.value) {
        const resp = await api.get('/agenda/sujetos', { withCredentials: true });
        sujetos.value = resp.data || [];

        const sujetoActualExiste = sujetos.value.some((s) => Number(s.id) === Number(sujetoSeleccionadoId.value));
        const propio = sujetos.value.find((s) => Number(s.id) === Number(usuarioLogueadoId.value));

        if (!sujetoActualExiste) {
            // Por defecto mostramos la agenda propia; si no aparece en lista, usamos el primer sujeto disponible.
            sujetoSeleccionadoId.value = propio?.id ?? sujetos.value[0]?.id ?? null;
        }
    } else {
        sujetos.value = [{ id: usuarioLogueadoId.value, nombre: nombreUsuarioLogueado.value, rol: rolUsuario.value, duracion_turno: duracionTurno.value }];
        sujetoSeleccionadoId.value = usuarioLogueadoId.value;
    }
}

function crearEventosAusencia(ausencia) {
    const inicio = parseDateSafe(ausencia.fecha_inicio);
    const fin = parseDateSafe(ausencia.fecha_fin);
    if (!inicio || !fin) return [];
    const { tipoEvento, motivoLimpio } = extraerTipoEventoYMotivo(ausencia.motivo);

    const rows = [
        {
            id: `ausencia-${ausencia.id}`,
            title: `${tipoEvento}: ${ausencia.nombre_usuario || 'Profesional'}`,
            start: ausencia.fecha_inicio,
            end: ausencia.fecha_fin,
            extendedProps: {
                tipo: 'ausencia',
                tipoEvento,
                ausenciaId: ausencia.id,
                usuarioId: ausencia.usuario_id,
                profesional: ausencia.nombre_usuario,
                description: motivoLimpio,
                creadoPorNombre: ausencia.creado_por_nombre,
                creadoEn: ausencia.creado_en
            }
        }
    ];

    if (esDiaCompletoAusencia(ausencia, inicio, fin)) {
        const inicioDia = new Date(inicio);
        inicioDia.setHours(0, 0, 0, 0);
        const finDia = new Date(inicioDia);
        finDia.setDate(finDia.getDate() + 1);
        rows.push({
            id: `ausencia-bg-${ausencia.id}`,
            display: 'background',
            start: toLocalDateTimeString(inicioDia),
            end: toLocalDateTimeString(finDia),
            extendedProps: { tipo: 'ausencia_bg' }
        });
    }
    return rows;
}

function adaptarEventoTurno(t) {
    const tipo = t.tipo || 'individual';
    const esGrupal = tipo === 'grupal';
    const estadoAsistencia = t.estado_asistencia || (t.ausencia ? t.ausencia : 'programado');
    const title = esGrupal ? `${t.grupo_nombre || t.profesional} (${t.paciente})` : t.paciente;
    return {
        id: t.id,
        title,
        start: t.start,
        end: t.end,
        extendedProps: {
            tipo,
            turnoId: t.turnoId || t.id,
            paciente: t.paciente,
            dni: t.dni,
            cobertura: t.cobertura,
            nro_certificado: t.nro_certificado ?? t.nro_cobertura,
            profesional: t.profesional,
            description: t.description,
            observaciones: t.observaciones,
            ausencia: t.ausencia,
            estado_asistencia: estadoAsistencia,
            es_sobreturno: Boolean(t.es_sobreturno),
            paciente_id: t.paciente_id,
            creadoPorNombre: t.creado_por_nombre,
            creadoEn: t.creado_en,
            editable: Boolean(t.editable) && !esGrupal,
            gestionaGrupo: esGrupal && Boolean(t.editable),
            grupoId: t.grupo_id,
            grupoNombre: t.grupo_nombre
        }
    };
}

async function cargarAgenda() {
    if (!sujetoSeleccionadoId.value) return;
    const params = { usuario_id: sujetoSeleccionadoId.value };
    const [resTurnos, resAusencias, resDisponibilidades] = await Promise.all([
        api.get('/turnos/profesional/completo', { params, withCredentials: true }),
        api.get('/ausencias', { params, withCredentials: true }),
        api.get('/disponibilidades', { params, withCredentials: true })
    ]);

    const turnos = (resTurnos.data || []).map(adaptarEventoTurno);
    const ausencias = (resAusencias.data || []).flatMap(crearEventosAusencia);
    const disponibilidadBg = crearEventosNoDisponibilidad(resDisponibilidades.data || []);
    eventos.value = [...disponibilidadBg, ...turnos, ...ausencias];
    calendarOptions.events = eventos.value;

    const sujeto = sujetos.value.find((s) => Number(s.id) === Number(sujetoSeleccionadoId.value));
    if (sujeto?.duracion_turno) duracionTurno.value = sujeto.duracion_turno;
}

function abrirModalBloqueo(fechaBase = new Date()) {
    const inicio = new Date(fechaBase);
    const fin = new Date(fechaBase);
    fin.setMinutes(fin.getMinutes() + (duracionTurno.value || 20));
    bloqueoForm.fecha = toDateInput(inicio);
    bloqueoForm.horaInicio = toTimeInput(inicio);
    bloqueoForm.horaFin = toTimeInput(fin);
    bloqueoForm.todoDia = false;
    bloqueoForm.tipo_evento = 'Bloqueo';
    bloqueoForm.motivo = '';
    bloqueoForm.usuario_id = sujetoSeleccionadoId.value;
    bloqueoForm.es_sobreturno = false;
    limpiarPacienteSeleccionado();
    bloqueoModalVisible.value = true;
}

async function guardarBloqueo() {
    if (!bloqueoForm.fecha) return;
    const tipoEvento = normalizarTipoEvento(bloqueoForm.tipo_evento);
    if (tipoEvento !== 'Turno' && !bloqueoForm.todoDia) {
        const inicioMin = minutosDesdeHHMM(bloqueoForm.horaInicio);
        const finMin = minutosDesdeHHMM(bloqueoForm.horaFin);
        if (finMin <= inicioMin) {
            toast.add({ severity: 'warn', summary: 'Rango invalido', detail: 'La hora de fin debe ser mayor a la hora de inicio.', life: 4000 });
            return;
        }
    }
    const fechaInicio = bloqueoForm.todoDia ? `${bloqueoForm.fecha}T00:00:00` : `${bloqueoForm.fecha}T${bloqueoForm.horaInicio}:00`;
    const fechaFin = bloqueoForm.todoDia ? `${bloqueoForm.fecha}T23:59:59` : `${bloqueoForm.fecha}T${bloqueoForm.horaFin}:00`;
    const motivo = construirMotivoEvento(bloqueoForm.tipo_evento, bloqueoForm.motivo);
    bloqueoGuardando.value = true;
    try {
        if (tipoEvento === 'Turno') {
            if (!pacienteSeleccionado.value) {
                toast.add({ severity: 'warn', summary: 'Paciente requerido', detail: 'Selecciona un paciente para crear un turno.', life: 3500 });
                return;
            }
            const payload = {
                paciente_id: pacienteSeleccionado.value.id,
                usuario_id: Number(bloqueoForm.usuario_id),
                fecha_inicio: fechaInicio,
                motivo: bloqueoForm.motivo
            };
            if (canCreateSobreturno.value && bloqueoForm.es_sobreturno) {
                payload.es_sobreturno = true;
            }
            const resp = await api.post('/turnos', payload, { withCredentials: true });
            if (resp.data?.ajuste_horario?.aplicado) {
                toast.add({ severity: 'info', summary: 'Horario ajustado', detail: `Inicio ajustado a ${resp.data.ajuste_horario.inicio_ajustado}`, life: 4500 });
            }
        } else {
            await api.post('/ausencias', { fecha_inicio: fechaInicio, fecha_fin: fechaFin, motivo, usuario_id: Number(bloqueoForm.usuario_id) }, { withCredentials: true });
        }
        bloqueoModalVisible.value = false;
        await cargarAgenda();
    } finally {
        bloqueoGuardando.value = false;
    }
}

function abrirModalNuevoTurno(date) {
    nuevoTurnoFecha.value = toLocalDateTimeString(date);
    nuevoTurnoTipoEvento.value = 'Turno';
    limpiarPacienteSeleccionado();
    nuevoTurnoMotivo.value = '';
    nuevoTurnoObservaciones.value = '';

    const clickedTime = Math.floor(date.getTime() / 60000) * 60000;
    const durMin = Number(duracionTurno.value) > 0 ? Number(duracionTurno.value) : 20;
    const slotEndTime = clickedTime + durMin * 60 * 1000;

    const haySolape = (eventos.value || []).some((ev) => {
        const tipo = ev.extendedProps?.tipo;
        if (tipo === 'indisponible_bg' || tipo === 'ausencia_bg') return false;
        const evStart = Math.floor(new Date(ev.start).getTime() / 60000) * 60000;
        const evEnd = Math.floor((ev.end ? new Date(ev.end).getTime() : evStart + durMin * 60 * 1000) / 60000) * 60000;
        return evStart < slotEndTime && evEnd > clickedTime;
    });

    horarioOcupadoDetectado.value = haySolape;
    nuevoTurnoEsSobreturno.value = haySolape && canCreateSobreturno.value;
    nuevoTurnoModalVisible.value = true;
}

async function buscarPacientes() {
    if (!pacienteBusqueda.value || pacienteBusqueda.value.length < 2) {
        pacientes.value = [];
        return;
    }
    const resp = await api.get(`/pacientes/buscar?q=${encodeURIComponent(pacienteBusqueda.value)}`, { withCredentials: true });
    pacientes.value = resp.data?.pacientes || [];
}

function seleccionarPaciente(p) {
    pacienteSeleccionado.value = p;
    pacienteBusqueda.value = `${p.apellido} ${p.nombre} (DNI: ${p.dni})`;
    pacientes.value = [];
    fetchAusenciasConteo(p.id);
}

async function guardarNuevoTurno() {
    if (!sujetoSeleccionadoId.value || !nuevoTurnoFecha.value) return;
    const tipoEvento = normalizarTipoEvento(nuevoTurnoTipoEvento.value);
    nuevoTurnoGuardando.value = true;
    try {
        if (tipoEvento === 'Turno') {
            if (!pacienteSeleccionado.value) {
                toast.add({ severity: 'warn', summary: 'Paciente requerido', detail: 'Selecciona un paciente para crear un turno.', life: 3500 });
                return;
            }
            const payload = {
                paciente_id: pacienteSeleccionado.value.id,
                usuario_id: Number(sujetoSeleccionadoId.value),
                fecha_inicio: nuevoTurnoFecha.value,
                motivo: nuevoTurnoMotivo.value,
                observaciones: nuevoTurnoObservaciones.value
            };
            if (canCreateSobreturno.value && nuevoTurnoEsSobreturno.value) {
                payload.es_sobreturno = true;
            }
            const resp = await api.post('/turnos', payload, { withCredentials: true });
            if (resp.data?.ajuste_horario?.aplicado) {
                toast.add({ severity: 'info', summary: 'Horario ajustado', detail: `Inicio ajustado a ${resp.data.ajuste_horario.inicio_ajustado}`, life: 4500 });
            }
        } else {
            const inicio = parseDateSafe(nuevoTurnoFecha.value);
            if (!inicio) {
                toast.add({ severity: 'warn', summary: 'Fecha invalida', detail: 'No se pudo interpretar la fecha del evento.', life: 3500 });
                return;
            }
            const fin = new Date(inicio);
            fin.setMinutes(fin.getMinutes() + (duracionTurno.value || 20));
            const motivo = construirMotivoEvento(tipoEvento, nuevoTurnoMotivo.value);
            await api.post(
                '/ausencias',
                {
                    fecha_inicio: toLocalDateTimeString(inicio),
                    fecha_fin: toLocalDateTimeString(fin),
                    motivo,
                    usuario_id: Number(sujetoSeleccionadoId.value)
                },
                { withCredentials: true }
            );
        }
        nuevoTurnoModalVisible.value = false;
        await cargarAgenda();
    } finally {
        nuevoTurnoGuardando.value = false;
    }
}

async function eliminarAusencia() {
    if (!turnoSeleccionado.value?.ausenciaId) return;
    await api.delete(`/ausencias/${turnoSeleccionado.value.ausenciaId}`, { withCredentials: true });
    modalVisible.value = false;
    await cargarAgenda();
}

function iniciarEdicion() {
    const f = new Date(turnoSeleccionado.value.start);
    fechaEdit.value = toDateInput(f);
    horaEdit.value = toTimeInput(f);
    editando.value = true;
}

async function guardarEdicion() {
    const payload = {
        fecha_inicio: `${fechaEdit.value}T${horaEdit.value}:00`,
        motivo: turnoSeleccionado.value.description,
        observaciones: turnoSeleccionado.value.observaciones
    };
    if (canCreateSobreturno.value && turnoSeleccionado.value.es_sobreturno !== undefined) {
        payload.es_sobreturno = Boolean(turnoSeleccionado.value.es_sobreturno);
    }
    const resp = await api.put(`/turnos/${turnoSeleccionado.value.turnoId}`, payload, { withCredentials: true });
    if (resp.data?.ajuste_horario?.aplicado) {
        toast.add({ severity: 'info', summary: 'Horario ajustado', detail: `Inicio ajustado a ${resp.data.ajuste_horario.inicio_ajustado}`, life: 4500 });
    }
    modalVisible.value = false;
    await cargarAgenda();
}

async function eliminarTurno() {
    await api.delete(`/turnos/${turnoSeleccionado.value.turnoId}`, { withCredentials: true });
    modalVisible.value = false;
    await cargarAgenda();
}

let intervalo = null;
watch(sujetoSeleccionadoId, async () => {
    bloqueoForm.usuario_id = sujetoSeleccionadoId.value;
    await cargarAgenda();
});

watch(
    () => bloqueoForm.tipo_evento,
    (tipoEvento) => {
        if (esTurnoAgenda(tipoEvento)) {
            bloqueoForm.todoDia = false;
        } else {
            limpiarPacienteSeleccionado();
        }
    }
);

onMounted(async () => {
    await cargarDatosUsuario();
    await cargarSujetos();
    await cargarAgenda();
    intervalo = setInterval(cargarAgenda, 60000);
});

onUnmounted(() => {
    clearInterval(intervalo);
});
</script>

<template>
    <div class="p-6 h-screen flex flex-col">
        <Toast />

        <!-- Header -->
        <div class="flex flex-col md:flex-row md:items-center md:justify-between gap-4 mb-5">
            <div>
                <h1 class="text-2xl font-heading font-bold text-[#134E4A] dark:text-teal-100 tracking-tight">Agenda</h1>
                <p class="text-xs text-slate-400 dark:text-slate-500 mt-1 font-sans">Click en una celda para crear un evento. Las zonas grises indican horarios no disponibles.</p>
            </div>

            <div class="flex items-center gap-3">
                <Select v-if="canSelectSubject" v-model="sujetoSeleccionadoId" :options="sujetos" optionValue="id" optionLabel="nombre" filter class="min-w-56">
                    <template #option="slotProps">
                        {{ slotProps.option.nombre }} <span class="text-muted-color text-xs">({{ slotProps.option.rol }})</span>
                    </template>
                </Select>
                <span v-else class="text-sm font-heading font-semibold text-[#134E4A] dark:text-teal-200">{{ sujetoActualNombre }}</span>
                <Button label="Agregar evento" icon="pi pi-calendar-plus" severity="secondary" class="!rounded-lg !text-sm !font-sans" @click="abrirModalBloqueo(new Date())" />
            </div>
        </div>

        <!-- Leyenda -->
        <div class="flex items-center gap-4 mb-4 flex-wrap">
            <span class="evt evt-programado inline-flex items-center gap-2 px-3 py-1.5 rounded-full text-xs font-medium" style="color: var(--evt-fg); background: var(--evt-bg)">
                <span class="w-2.5 h-2.5 rounded-full inline-block" style="background: var(--evt-bar)"></span> Individual
            </span>
            <span class="evt evt-programado inline-flex items-center gap-2 px-3 py-1.5 rounded-full text-xs font-medium" style="color: var(--evt-fg); background: var(--evt-bg)">
                <i class="pi pi-users" style="color: var(--evt-fg); font-size: 0.6875rem" aria-hidden="true"></i> Grupal
            </span>
            <span class="evt evt-ausencia inline-flex items-center gap-2 px-3 py-1.5 rounded-full text-xs font-medium" style="color: var(--evt-fg); background: var(--evt-bg)">
                <span class="w-2.5 h-2.5 rounded-full inline-block" style="background: var(--evt-bar)"></span> Ausencia
            </span>
            <span class="inline-flex items-center gap-2 px-3 py-1.5 rounded-full text-xs font-medium" style="color: var(--p-text-muted-color); background: var(--p-content-hover-background)">
                <span class="w-2.5 h-2.5 rounded-full inline-block agenda-swatch-unavailable"></span> No disponible
            </span>
        </div>

        <!-- Calendar container -->
        <div class="flex-1 bg-[var(--p-content-background)] rounded-2xl shadow-sm border border-[var(--p-content-border-color)] p-4 overflow-hidden transition-colors">
            <FullCalendar :options="calendarOptions" class="h-full">
                <template #eventContent="arg">
                    <AgendaEvent :arg="arg" />
                </template>
            </FullCalendar>
        </div>

        <!-- Modal: Nuevo turno -->
        <Dialog v-model:visible="nuevoTurnoModalVisible" modal :header="nuevoTurnoTipoEvento === 'Turno' ? 'Nuevo turno' : 'Nuevo evento de agenda'" :style="{ width: '520px' }" :pt="{ header: { class: 'font-heading' } }">
            <div class="space-y-4">
                <div class="flex items-center gap-2 px-3 py-2 rounded-lg bg-[#F0FDFA] dark:bg-teal-900/20 text-[#0891B2] dark:text-cyan-300 text-sm font-medium">
                    <i class="pi pi-calendar"></i>
                    <span>{{ nuevoTurnoFecha }}</span>
                </div>
                <div>
                    <label class="font-heading font-semibold text-sm block mb-1.5 text-[#134E4A] dark:text-slate-200"><i class="pi pi-tag mr-1.5 text-[#0891B2]"></i>Tipo de evento</label>
                    <Select v-model="nuevoTurnoTipoEvento" :options="TIPOS_EVENTO_AGENDA" optionLabel="label" optionValue="value" class="w-full" />
                </div>
                <div v-if="nuevoTurnoTipoEvento === 'Turno'">
                    <label class="font-heading font-semibold text-sm block mb-1.5 text-[#134E4A] dark:text-slate-200"><i class="pi pi-user mr-1.5 text-[#0891B2]"></i>Paciente</label>
                    <InputText v-model="pacienteBusqueda" @input="buscarPacientes" class="w-full" placeholder="Buscar por DNI o nombre..." />
                    <ul v-if="pacientes.length" class="border border-[#E0F2FE] dark:border-slate-600 rounded-lg mt-1.5 max-h-40 overflow-y-auto bg-white dark:bg-slate-800 shadow-lg">
                        <li
                            v-for="p in pacientes"
                            :key="p.id"
                            class="px-3 py-2.5 hover:bg-[#F0FDFA] dark:hover:bg-teal-900/20 cursor-pointer transition-colors text-sm border-b border-[#E0F2FE] dark:border-slate-700 last:border-0"
                            @click="seleccionarPaciente(p)"
                        >
                            <span class="font-medium text-[#134E4A] dark:text-slate-200">{{ p.apellido }} {{ p.nombre }}</span> <span class="text-slate-400 ml-1">DNI: {{ p.dni }}</span>
                        </li>
                    </ul>
                    <div v-if="pacienteSeleccionado" class="flex items-center gap-2 mt-2 px-3 py-1.5 rounded-lg bg-emerald-50 dark:bg-emerald-900/20 text-emerald-700 dark:text-emerald-300 text-xs font-medium">
                        <i class="pi pi-check-circle"></i>
                        {{ pacienteSeleccionado.apellido }} {{ pacienteSeleccionado.nombre }}
                    </div>
                    <div v-if="pacienteSeleccionado && ausenciasConteoNuevoTurno" class="flex flex-col gap-1.5 mt-2">
                        <div
                            v-if="ausenciasConteoNuevoTurno.sin_aviso >= 3"
                            class="flex items-center gap-2 px-3 py-2 rounded-lg bg-red-50 dark:bg-red-950/40 text-red-700 dark:text-red-300 text-xs font-semibold border border-red-200 dark:border-red-900"
                        >
                            <i class="pi pi-exclamation-triangle text-sm"></i>
                            <span>¡Alerta! El paciente tiene {{ ausenciasConteoNuevoTurno.sin_aviso }} ausencias sin aviso.</span>
                        </div>
                        <div class="text-[11px] text-slate-500 px-1">
                            Historial de ausencias: <strong class="text-slate-700 dark:text-slate-300">{{ ausenciasConteoNuevoTurno.total }}</strong> total (<span class="text-orange-600 font-semibold"
                                >{{ ausenciasConteoNuevoTurno.con_aviso }} con aviso</span
                            >, <span class="text-red-600 font-semibold">{{ ausenciasConteoNuevoTurno.sin_aviso }} sin aviso</span>)
                        </div>
                    </div>
                    <div v-if="horarioOcupadoDetectado" class="flex items-start gap-2 mt-2 px-3 py-2 rounded-lg bg-amber-50 dark:bg-amber-950/40 text-amber-800 dark:text-amber-200 text-xs border border-amber-200 dark:border-amber-800">
                        <i class="pi pi-exclamation-triangle text-sm mt-0.5 shrink-0 text-amber-600 dark:text-amber-400"></i>
                        <div>
                            <strong class="font-semibold">Horario ocupado:</strong> Ya existe un turno o evento en este horario.
                            <span v-if="canCreateSobreturno"> Se registrará como sobreturno oficial.</span>
                            <span v-else> Los profesionales no tienen permitido agendar sobreturnos.</span>
                        </div>
                    </div>
                    <div v-if="canCreateSobreturno" class="mt-2">
                        <label class="flex items-center gap-2.5 cursor-pointer px-3 py-2 rounded-lg bg-amber-50/50 dark:bg-amber-950/20 border border-amber-200 dark:border-amber-800/40 hover:bg-amber-100/50 transition-colors">
                            <Checkbox v-model="nuevoTurnoEsSobreturno" :binary="true" />
                            <span class="text-sm font-medium text-amber-900 dark:text-amber-200 flex items-center gap-1.5"> <i class="pi pi-bolt text-amber-600 dark:text-amber-400"></i> Es sobreturno oficial </span>
                        </label>
                    </div>
                </div>
                <div>
                    <label class="font-heading font-semibold text-sm block mb-1.5 text-[#134E4A] dark:text-slate-200"> <i class="pi pi-comment mr-1.5 text-[#0891B2]"></i>{{ nuevoTurnoTipoEvento === 'Turno' ? 'Motivo' : 'Detalle' }} </label>
                    <InputText v-model="nuevoTurnoMotivo" class="w-full" :placeholder="nuevoTurnoTipoEvento === 'Turno' ? 'Motivo de la consulta' : 'Detalle opcional del evento'" />
                </div>
                <div v-if="nuevoTurnoTipoEvento === 'Turno'">
                    <label class="font-heading font-semibold text-sm block mb-1.5 text-[#134E4A] dark:text-slate-200"> <i class="pi pi-align-left mr-1.5 text-[#0891B2]"></i>Observaciones </label>
                    <Textarea v-model="nuevoTurnoObservaciones" rows="3" autoResize class="w-full" placeholder="Observaciones adicionales" />
                </div>
            </div>
            <template #footer>
                <Button label="Cancelar" text severity="secondary" class="!rounded-lg" @click="nuevoTurnoModalVisible = false" />
                <Button :label="nuevoTurnoTipoEvento === 'Turno' ? 'Guardar turno' : 'Guardar evento'" icon="pi pi-check" :loading="nuevoTurnoGuardando" class="!rounded-lg !bg-[#0891B2] !border-[#0891B2]" @click="guardarNuevoTurno" />
            </template>
        </Dialog>

        <!-- Modal: Evento de agenda -->
        <Dialog v-model:visible="bloqueoModalVisible" modal header="Evento de agenda" :style="{ width: '480px' }" :pt="{ header: { class: 'font-heading' } }">
            <div class="space-y-4">
                <div>
                    <label class="font-heading font-semibold text-sm block mb-1.5 text-[#134E4A] dark:text-slate-200"><i class="pi pi-tag mr-1.5 text-red-500"></i>Tipo de evento</label>
                    <Select v-model="bloqueoForm.tipo_evento" :options="TIPOS_EVENTO_AGENDA" optionLabel="label" optionValue="value" class="w-full" />
                </div>
                <div v-if="esTurnoAgenda(bloqueoForm.tipo_evento)">
                    <label class="font-heading font-semibold text-sm block mb-1.5 text-[#134E4A] dark:text-slate-200"><i class="pi pi-user mr-1.5 text-[#0891B2]"></i>Paciente</label>
                    <InputText v-model="pacienteBusqueda" @input="buscarPacientes" class="w-full" placeholder="Buscar por DNI o nombre..." />
                    <ul v-if="pacientes.length" class="border border-[#E0F2FE] dark:border-slate-600 rounded-lg mt-1.5 max-h-40 overflow-y-auto bg-white dark:bg-slate-800 shadow-lg">
                        <li
                            v-for="p in pacientes"
                            :key="p.id"
                            class="px-3 py-2.5 hover:bg-[#F0FDFA] dark:hover:bg-teal-900/20 cursor-pointer transition-colors text-sm border-b border-[#E0F2FE] dark:border-slate-700 last:border-0"
                            @click="seleccionarPaciente(p)"
                        >
                            <span class="font-medium text-[#134E4A] dark:text-slate-200">{{ p.apellido }} {{ p.nombre }}</span> <span class="text-slate-400 ml-1">DNI: {{ p.dni }}</span>
                        </li>
                    </ul>
                    <div v-if="pacienteSeleccionado" class="flex items-center gap-2 mt-2 px-3 py-1.5 rounded-lg bg-emerald-50 dark:bg-emerald-900/20 text-emerald-700 dark:text-emerald-300 text-xs font-medium">
                        <i class="pi pi-check-circle"></i>
                        {{ pacienteSeleccionado.apellido }} {{ pacienteSeleccionado.nombre }}
                    </div>
                    <div v-if="pacienteSeleccionado && ausenciasConteoNuevoTurno" class="flex flex-col gap-1.5 mt-2">
                        <div
                            v-if="ausenciasConteoNuevoTurno.sin_aviso >= 3"
                            class="flex items-center gap-2 px-3 py-2 rounded-lg bg-red-50 dark:bg-red-950/40 text-red-700 dark:text-red-300 text-xs font-semibold border border-red-200 dark:border-red-900"
                        >
                            <i class="pi pi-exclamation-triangle text-sm"></i>
                            <span>¡Alerta! El paciente tiene {{ ausenciasConteoNuevoTurno.sin_aviso }} ausencias sin aviso.</span>
                        </div>
                        <div class="text-[11px] text-slate-500 px-1">
                            Historial de ausencias: <strong class="text-slate-700 dark:text-slate-300">{{ ausenciasConteoNuevoTurno.total }}</strong> total (<span class="text-orange-600 font-semibold"
                                >{{ ausenciasConteoNuevoTurno.con_aviso }} con aviso</span
                            >, <span class="text-red-600 font-semibold">{{ ausenciasConteoNuevoTurno.sin_aviso }} sin aviso</span>)
                        </div>
                    </div>
                    <div v-if="canCreateSobreturno" class="mt-2">
                        <label class="flex items-center gap-2.5 cursor-pointer px-3 py-2 rounded-lg bg-amber-50/50 dark:bg-amber-950/20 border border-amber-200 dark:border-amber-800/40 hover:bg-amber-100/50 transition-colors">
                            <Checkbox v-model="bloqueoForm.es_sobreturno" :binary="true" />
                            <span class="text-sm font-medium text-amber-900 dark:text-amber-200 flex items-center gap-1.5"> <i class="pi pi-bolt text-amber-600 dark:text-amber-400"></i> Es sobreturno oficial </span>
                        </label>
                    </div>
                </div>
                <div>
                    <label class="font-heading font-semibold text-sm block mb-1.5 text-[#134E4A] dark:text-slate-200"><i class="pi pi-calendar mr-1.5 text-red-500"></i>Fecha</label>
                    <InputText type="date" v-model="bloqueoForm.fecha" class="w-full" />
                </div>
                <label v-if="!esTurnoAgenda(bloqueoForm.tipo_evento)" class="flex items-center gap-2.5 cursor-pointer px-3 py-2 rounded-lg hover:bg-slate-50 dark:hover:bg-slate-800 transition-colors">
                    <Checkbox v-model="bloqueoForm.todoDia" :binary="true" />
                    <span class="text-sm font-medium text-[#134E4A] dark:text-slate-200">Todo el dia</span>
                </label>
                <div :class="esTurnoAgenda(bloqueoForm.tipo_evento) ? 'grid grid-cols-1 gap-3' : 'grid grid-cols-2 gap-3'">
                    <div>
                        <label class="font-heading font-semibold text-sm block mb-1.5 text-[#134E4A] dark:text-slate-200">Hora inicio</label>
                        <InputText type="time" v-model="bloqueoForm.horaInicio" class="w-full" :disabled="bloqueoForm.todoDia" />
                    </div>
                    <div v-if="!esTurnoAgenda(bloqueoForm.tipo_evento)">
                        <label class="font-heading font-semibold text-sm block mb-1.5 text-[#134E4A] dark:text-slate-200">Hora fin</label>
                        <InputText type="time" v-model="bloqueoForm.horaFin" class="w-full" :disabled="bloqueoForm.todoDia" />
                    </div>
                </div>
                <div>
                    <label class="font-heading font-semibold text-sm block mb-1.5 text-[#134E4A] dark:text-slate-200"> <i class="pi pi-comment mr-1.5 text-red-500"></i>{{ esTurnoAgenda(bloqueoForm.tipo_evento) ? 'Motivo' : 'Detalle' }} </label>
                    <InputText v-model="bloqueoForm.motivo" class="w-full" :placeholder="esTurnoAgenda(bloqueoForm.tipo_evento) ? 'Motivo de la consulta' : 'Detalle opcional del evento'" />
                </div>
            </div>
            <template #footer>
                <Button label="Cancelar" text severity="secondary" class="!rounded-lg" @click="bloqueoModalVisible = false" />
                <Button :label="esTurnoAgenda(bloqueoForm.tipo_evento) ? 'Guardar turno' : 'Guardar evento'" icon="pi pi-check" :loading="bloqueoGuardando" severity="danger" class="!rounded-lg" @click="guardarBloqueo" />
            </template>
        </Dialog>

        <!-- Modal: Detalle / Editar turno -->
        <Dialog v-model:visible="modalVisible" modal :header="editando ? 'Editar turno' : 'Detalle del turno'" :style="{ width: '480px' }" :pt="{ header: { class: 'font-heading' } }">
            <div v-if="turnoSeleccionado" class="space-y-4">
                <!-- Ausencia -->
                <div v-if="turnoSeleccionado.tipo === 'ausencia'">
                    <div class="flex items-center gap-2 mb-3 px-3 py-2 rounded-lg bg-red-50 dark:bg-red-900/20 text-red-700 dark:text-red-300 text-sm font-medium">
                        <i class="pi pi-calendar-times"></i> {{ turnoSeleccionado.tipoEvento || 'Bloqueo' }}
                    </div>
                    <div class="space-y-2 text-sm">
                        <p class="flex items-center gap-2">
                            <i class="pi pi-user text-slate-400"></i> <strong class="text-[#134E4A] dark:text-slate-200">Profesional:</strong> <span class="text-slate-600 dark:text-slate-300">{{ turnoSeleccionado.profesional }}</span>
                        </p>
                        <p class="flex items-center gap-2">
                            <i class="pi pi-comment text-slate-400"></i> <strong class="text-[#134E4A] dark:text-slate-200">Detalle:</strong> <span class="text-slate-600 dark:text-slate-300">{{ turnoSeleccionado.description || 'Sin detalle' }}</span>
                        </p>
                    </div>
                    <div class="mt-3 pt-3 border-t border-slate-100 dark:border-slate-700 text-xs text-slate-400 dark:text-slate-500">
                        <i class="pi pi-user-edit mr-1"></i>
                        <template v-if="turnoSeleccionado.creadoPorNombre">
                            Cargado por <span class="font-medium text-slate-500 dark:text-slate-400">{{ turnoSeleccionado.creadoPorNombre }}</span>
                            <template v-if="turnoSeleccionado.creadoEn"> el {{ fechaBonitaCompleta(turnoSeleccionado.creadoEn) }}</template>
                        </template>
                        <template v-else>Sin registro de carga</template>
                    </div>
                    <div class="flex justify-end gap-2 mt-5">
                        <Button label="Cerrar" text severity="secondary" class="!rounded-lg" @click="modalVisible = false" />
                        <Button v-if="canDeleteAusencia" label="Eliminar evento" severity="danger" icon="pi pi-trash" class="!rounded-lg" @click="eliminarAusencia" />
                    </div>
                </div>
                <!-- Editando -->
                <div v-else-if="editando">
                    <div class="grid grid-cols-2 gap-3 mb-3">
                        <div>
                            <label class="font-heading font-semibold text-sm block mb-1.5 text-[#134E4A] dark:text-slate-200">Fecha</label>
                            <InputText type="date" v-model="fechaEdit" class="w-full" />
                        </div>
                        <div>
                            <label class="font-heading font-semibold text-sm block mb-1.5 text-[#134E4A] dark:text-slate-200">Hora</label>
                            <InputText type="time" v-model="horaEdit" class="w-full" />
                        </div>
                    </div>
                    <div>
                        <label class="font-heading font-semibold text-sm block mb-1.5 text-[#134E4A] dark:text-slate-200">Motivo</label>
                        <InputText v-model="turnoSeleccionado.description" class="w-full" />
                    </div>
                    <div>
                        <label class="font-heading font-semibold text-sm block mb-1.5 text-[#134E4A] dark:text-slate-200">Observaciones</label>
                        <Textarea v-model="turnoSeleccionado.observaciones" rows="3" autoResize class="w-full" placeholder="Observaciones adicionales" />
                    </div>
                    <div v-if="canCreateSobreturno" class="mt-2">
                        <label class="flex items-center gap-2.5 cursor-pointer px-3 py-2 rounded-lg bg-amber-50/50 dark:bg-amber-950/20 border border-amber-200 dark:border-amber-800/40 hover:bg-amber-100/50 transition-colors">
                            <Checkbox v-model="turnoSeleccionado.es_sobreturno" :binary="true" />
                            <span class="text-sm font-medium text-amber-900 dark:text-amber-200 flex items-center gap-1.5"> <i class="pi pi-bolt text-amber-600 dark:text-amber-400"></i> Es sobreturno oficial </span>
                        </label>
                    </div>
                    <div class="flex justify-end gap-2 mt-5">
                        <Button label="Cancelar" text severity="secondary" class="!rounded-lg" @click="editando = false" />
                        <Button label="Guardar cambios" icon="pi pi-check" class="!rounded-lg !bg-[#0891B2] !border-[#0891B2]" @click="guardarEdicion" />
                    </div>
                </div>
                <!-- Vista detalle -->
                <div v-else>
                    <div class="mb-4 flex items-center gap-2">
                        <Tag :value="turnoSeleccionado.tipo === 'grupal' ? 'Grupal' : 'Individual'" :severity="turnoSeleccionado.tipo === 'grupal' ? 'info' : 'primary'" rounded class="!font-heading" />
                        <Tag v-if="turnoSeleccionado.es_sobreturno" value="Sobreturno" severity="warn" icon="pi pi-bolt" rounded class="!font-heading" />
                    </div>
                    <div class="space-y-3 text-sm">
                        <div class="flex items-center gap-3 p-3 rounded-lg bg-[#F0FDFA] dark:bg-teal-900/15">
                            <div class="w-9 h-9 rounded-full bg-[#0891B2] flex items-center justify-center text-white text-sm font-heading font-bold shrink-0">
                                {{ (turnoSeleccionado.paciente || '?')[0].toUpperCase() }}
                            </div>
                            <div>
                                <p class="font-semibold text-[#134E4A] dark:text-slate-200">{{ turnoSeleccionado.paciente }}</p>
                                <div class="flex flex-wrap items-center gap-x-2 text-xs text-slate-400">
                                    <span>DNI: {{ turnoSeleccionado.dni || '-' }}</span>
                                    <span v-if="turnoSeleccionado.cobertura">· Cobertura: {{ turnoSeleccionado.cobertura }}</span>
                                    <span v-if="turnoSeleccionado.nro_certificado">· Nº Cobertura: {{ turnoSeleccionado.nro_certificado }}</span>
                                </div>
                            </div>
                        </div>
                        <p class="flex items-center gap-2">
                            <i class="pi pi-briefcase text-[#0891B2]"></i> <span class="text-slate-600 dark:text-slate-300">{{ turnoSeleccionado.profesional }}</span>
                        </p>
                        <p class="flex items-center gap-2">
                            <i class="pi pi-comment text-[#0891B2]"></i> <span class="text-slate-600 dark:text-slate-300">{{ turnoSeleccionado.description || 'Sin motivo' }}</span>
                        </p>
                        <div v-if="turnoSeleccionado.observaciones" class="mt-3 p-3 rounded-lg bg-slate-50 dark:bg-slate-800/40 text-xs border border-slate-100 dark:border-slate-700">
                            <span class="font-semibold text-slate-500 block mb-1"><i class="pi pi-align-left mr-1 text-[#0891B2]"></i>Observaciones:</span>
                            <p class="text-slate-600 dark:text-slate-300 whitespace-pre-wrap">{{ turnoSeleccionado.observaciones }}</p>
                        </div>
                        <div class="mt-3 p-3 rounded-lg bg-slate-50 dark:bg-slate-800/40 border border-slate-100 dark:border-slate-700 space-y-2">
                            <span class="font-semibold text-slate-500 text-xs block"><i class="pi pi-check-square mr-1 text-[#0891B2]"></i>Asistencia del Paciente:</span>
                            <div v-if="turnoSeleccionado.tipo !== 'grupal' || turnoSeleccionado.gestionaGrupo" class="flex flex-wrap gap-2 pt-1">
                                <Button
                                    label="Programado"
                                    icon="pi pi-calendar"
                                    :severity="turnoSeleccionado.estado_asistencia === 'programado' ? 'info' : 'secondary'"
                                    :outlined="turnoSeleccionado.estado_asistencia !== 'programado'"
                                    size="small"
                                    class="!text-xs !py-1 !px-2.5 !rounded-lg"
                                    :loading="guardandoAusencia"
                                    @click="guardarAsistenciaTurno('programado')"
                                />
                                <Button
                                    label="Presente"
                                    icon="pi pi-check"
                                    :severity="turnoSeleccionado.estado_asistencia === 'presente' ? 'success' : 'secondary'"
                                    :outlined="turnoSeleccionado.estado_asistencia !== 'presente'"
                                    size="small"
                                    class="!text-xs !py-1 !px-2.5 !rounded-lg"
                                    :loading="guardandoAusencia"
                                    @click="guardarAsistenciaTurno('presente')"
                                />
                                <Button
                                    label="Faltó con aviso"
                                    icon="pi pi-envelope"
                                    :severity="turnoSeleccionado.estado_asistencia === 'con_aviso' ? 'warning' : 'secondary'"
                                    :outlined="turnoSeleccionado.estado_asistencia !== 'con_aviso'"
                                    size="small"
                                    class="!text-xs !py-1 !px-2.5 !rounded-lg"
                                    :loading="guardandoAusencia"
                                    @click="guardarAsistenciaTurno('con_aviso')"
                                />
                                <Button
                                    label="Faltó sin aviso"
                                    icon="pi pi-times"
                                    :severity="turnoSeleccionado.estado_asistencia === 'sin_aviso' ? 'danger' : 'secondary'"
                                    :outlined="turnoSeleccionado.estado_asistencia !== 'sin_aviso'"
                                    size="small"
                                    class="!text-xs !py-1 !px-2.5 !rounded-lg"
                                    :loading="guardandoAusencia"
                                    @click="guardarAsistenciaTurno('sin_aviso')"
                                />
                            </div>
                            <div v-if="ausenciasConteoDetalle" class="text-[11px] text-slate-400 pt-1">
                                Historial: {{ ausenciasConteoDetalle.total }} ausencias ({{ ausenciasConteoDetalle.con_aviso }} con aviso, {{ ausenciasConteoDetalle.sin_aviso }} sin aviso)
                            </div>
                        </div>
                        <div class="pt-3 border-t border-slate-100 dark:border-slate-700 text-xs text-slate-400 dark:text-slate-500">
                            <i class="pi pi-user-edit mr-1"></i>
                            <template v-if="turnoSeleccionado.creadoPorNombre">
                                Cargado por <span class="font-medium text-slate-500 dark:text-slate-400">{{ turnoSeleccionado.creadoPorNombre }}</span>
                                <template v-if="turnoSeleccionado.creadoEn"> el {{ fechaBonitaCompleta(turnoSeleccionado.creadoEn) }}</template>
                            </template>
                            <template v-else>Sin registro de carga</template>
                        </div>
                    </div>
                    <div class="flex justify-between pt-4 border-t border-[#E0F2FE] dark:border-slate-700 mt-4">
                        <div class="flex gap-2">
                            <Button v-if="turnoSeleccionado.editable" icon="pi pi-pencil" label="Editar" text severity="warning" size="small" class="!rounded-lg" @click="iniciarEdicion" />
                            <Button v-if="turnoSeleccionado.editable" icon="pi pi-trash" label="Eliminar" text severity="danger" size="small" class="!rounded-lg" @click="eliminarTurno" />
                            <span v-if="!turnoSeleccionado.editable" class="text-xs text-slate-400 italic flex items-center gap-1"><i class="pi pi-eye text-xs"></i>Solo lectura</span>
                        </div>
                        <Button label="Cerrar" text severity="secondary" class="!rounded-lg" @click="modalVisible = false" />
                    </div>
                </div>
            </div>
        </Dialog>
    </div>
</template>
