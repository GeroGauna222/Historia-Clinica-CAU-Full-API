<script setup>
import { computed, onMounted, reactive, ref, watch } from 'vue';
import turnosService from '@/service/turnosService';
import { fechaBonitaCompleta } from '@/utils/formatDate';
import { previewTandaAnual } from '@/utils/tandaAnual';
import EmptyState from '@/components/ui/EmptyState.vue';

import Button from 'primevue/button';
import Dialog from 'primevue/dialog';
import Dropdown from 'primevue/dropdown';
import InputText from 'primevue/inputtext';
import Textarea from 'primevue/textarea';
import Toast from 'primevue/toast';
import { useToast } from 'primevue/usetoast';

const props = defineProps({
    modo: {
        type: String,
        default: 'rehab',
        validator: (v) => ['rehab', 'fkt', 'rpg'].includes(v)
    }
});

const toast = useToast();

const REHAB_COLOR_DEFAULT = '#059669';
const GRUPOS_DEDICADOS = {
    fkt: {
        titulo: 'Grupo FKT',
        subtitulo: 'Fisio-Kinesioterapia · Turnos grupales por franja horaria',
        color: '#0891B2',
        icon: 'pi pi-bolt',
        etiqueta: 'FKT',
        headerNuevo: 'Nuevo turno de FKT'
    },
    rpg: {
        titulo: 'Grupo RPG',
        subtitulo: 'Reeducación postural global · Turnos grupales por franja horaria',
        color: '#7C3AED',
        icon: 'pi pi-expand',
        etiqueta: 'RPG',
        headerNuevo: 'Nuevo turno de RPG'
    }
};
const DURACION_GRUPAL_DEFAULT = 30;

const DIAS_TANDA = [
    { value: 0, label: 'Lun' },
    { value: 1, label: 'Mar' },
    { value: 2, label: 'Mie' },
    { value: 3, label: 'Jue' },
    { value: 4, label: 'Vie' },
    { value: 5, label: 'Sab' },
    { value: 6, label: 'Dom' }
];

const opcionesFrecuencia = [
    { label: 'Semanal (Cada 1 semana)', value: 1 },
    { label: 'Quincenal (Cada 2 semanas)', value: 2 },
    { label: 'Cada 3 semanas', value: 3 },
    { label: 'Mensual (Cada 4 semanas)', value: 4 }
];

const ACCIONES_ASISTENCIA = [
    { key: 'programado', label: 'Prog.', title: 'Programado' },
    { key: 'presente', label: '✓ Presente', title: 'Marcar Presente' },
    { key: 'con_aviso', label: 'C/Aviso', title: 'Ausente con aviso' },
    { key: 'sin_aviso', label: 'S/Aviso', title: 'Ausente sin aviso' }
];

const NOMBRES_DIAS_HABILES = ['Lun', 'Mar', 'Mié', 'Jue', 'Vie'];

const rolUsuario = ref('');
const gruposRehab = ref([]);
const grupoDedicado = ref(null);
const grupoAnualProfesional = ref('');
const gruposDisponiblesCreacion = computed(() => rolUsuario.value === 'profesional'
    ? gruposRehab.value.filter((grupo) => grupo.puede_gestionar_turnos_grupales)
    : gruposRehab.value);
const filtroGrupoId = ref('');
const turnos = ref([]);
const cargando = ref(false);

const fechaActiva = ref(toLocalDateString(new Date()));
const agrupamiento = ref('horario');
const estadoFiltro = ref('all');
const busqueda = ref('');
const actualizandoAsistenciaId = ref(null);

const modalNuevoVisible = ref(false);
const detalleVisible = ref(false);
const modalEditarVisible = ref(false);
const seleccionado = ref(null);

const ausenciasConteoNuevoTurno = ref(null);
const ausenciasConteoDetalle = ref(null);
const guardandoAusencia = ref(false);
const guardandoNuevo = ref(false);
const guardandoEdit = ref(false);
const eliminando = ref(false);
const preparandoBaja = ref(false);
const pacientes = ref([]);

const nuevo = reactive({
    modo_creacion: 'simple',
    grupo_id: '',
    fecha_inicio: '',
    fecha_base: '',
    hora_tanda: '',
    dias_tanda: [],
    cantidad_tanda: 4,
    frecuencia_semanas: 1,
    motivo: '',
    observaciones: '',
    pacienteBusqueda: '',
    paciente: null,
    duracion_minutos: DURACION_GRUPAL_DEFAULT
});

const edit = reactive({
    fecha_inicio: '',
    motivo: '',
    observaciones: '',
    duracion_minutos: DURACION_GRUPAL_DEFAULT
});

function lineaTandaVacia(hora = '') {
    return {
        grupo_id: '',
        dias: [],
        hora,
        frecuencia_semanas: 1,
        duracion_minutos: DURACION_GRUPAL_DEFAULT,
        motivo: '',
        observaciones: ''
    };
}
const lineasTanda = ref([lineaTandaVacia()]);
const errorTandaAnual = ref('');
const confirmacionBaja = ref(null);
const confirmacionBajaVisible = computed({
    get: () => confirmacionBaja.value !== null,
    set: (valor) => {
        if (!valor) confirmacionBaja.value = null;
    }
});

function pad(n) {
    return String(n).padStart(2, '0');
}

function toLocalDateString(date) {
    return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}`;
}

function toLocalTimeString(date) {
    return `${pad(date.getHours())}:${pad(date.getMinutes())}`;
}

function toLocalDateTimeString(date) {
    return `${toLocalDateString(date)}T${toLocalTimeString(date)}:${pad(date.getSeconds())}`;
}

function parseLocalDate(ymd) {
    if (!ymd) return new Date();
    const [y, m, d] = String(ymd).split('-').map(Number);
    if (!y || !m || !d) return new Date();
    return new Date(y, m - 1, d, 12, 0, 0);
}

function addDaysYmd(ymd, delta) {
    const d = parseLocalDate(ymd);
    d.setDate(d.getDate() + delta);
    return toLocalDateString(d);
}

function formatShortDate(ymd) {
    const [, m, d] = String(ymd).split('-');
    return m && d ? `${d}/${m}` : ymd;
}

function jsDayToMondayIndex(jsDay) {
    return jsDay === 0 ? 6 : jsDay - 1;
}

function toPositiveMinutes(value, fallback = DURACION_GRUPAL_DEFAULT) {
    const parsed = Number(value);
    if (!Number.isFinite(parsed) || parsed <= 0) return fallback;
    return Math.round(parsed);
}

function sumarMinutosISO(fechaISO, minutos) {
    const inicio = new Date(fechaISO);
    if (Number.isNaN(inicio.getTime())) return null;
    const fin = new Date(inicio.getTime() + toPositiveMinutes(minutos) * 60 * 1000);
    return toLocalDateTimeString(fin);
}

function minutosEntreFechas(inicio, fin) {
    const inicioDate = new Date(inicio);
    const finDate = new Date(fin);
    if (Number.isNaN(inicioDate.getTime()) || Number.isNaN(finDate.getTime())) return DURACION_GRUPAL_DEFAULT;
    const minutos = Math.round((finDate.getTime() - inicioDate.getTime()) / (60 * 1000));
    return toPositiveMinutes(minutos);
}

function extractFechaYHora(isoStr) {
    if (!isoStr) return { fecha: '', hora: '' };
    const s = String(isoStr).trim();
    const match = s.match(/^(\d{4}-\d{2}-\d{2})[T ](\d{2}:\d{2})/);
    if (match && !s.endsWith('Z')) {
        return { fecha: match[1], hora: match[2] };
    }
    const d = new Date(s);
    if (Number.isNaN(d.getTime())) return { fecha: '', hora: '' };
    return { fecha: toLocalDateString(d), hora: toLocalTimeString(d) };
}

function obtenerIniciales(nombre) {
    const palabras = String(nombre || '')
        .trim()
        .split(/\s+/)
        .filter(Boolean);
    if (!palabras.length) return '?';
    return palabras
        .slice(0, 2)
        .map((w) => w[0].toUpperCase())
        .join('');
}

function canEdit() {
    if (['director', 'administrativo', 'area'].includes((rolUsuario.value || '').toLowerCase().trim())) return true;
    if (esModoDedicado.value) return Boolean(grupoDedicado.value?.puede_gestionar_turnos_grupales);
    return gruposRehab.value.some((grupo) => grupo.puede_gestionar_turnos_grupales);
}

const configDedicado = computed(() => GRUPOS_DEDICADOS[props.modo] || null);
const esModoDedicado = computed(() => Boolean(configDedicado.value));

const defaultGroupColor = computed(() => configDedicado.value?.color || REHAB_COLOR_DEFAULT);

const accentColor = computed(() => (esModoDedicado.value ? grupoDedicado.value?.color || configDedicado.value.color : REHAB_COLOR_DEFAULT));

const tituloModulo = computed(() => configDedicado.value?.titulo || 'Rehabilitación');

const subtituloModulo = computed(() => configDedicado.value?.subtitulo || 'Turnos grupales de los equipos de rehabilitación');

function serieDelPaciente(turno) {
    return turnos.value
        .filter((item) => item.paciente_id === turno.paciente_id)
        .slice()
        .sort((a, b) => String(a.start).localeCompare(String(b.start)) || Number(a.id) - Number(b.id));
}

function contadorSesiones(turno) {
    const serie = serieDelPaciente(turno);
    const posicion = serie.findIndex((item) => item.id === turno.id) + 1;
    return { posicion: Math.max(posicion, 1), total: serie.length || 1 };
}

function faltasSinAvisoRecientes(turno) {
    const ventana = serieDelPaciente(turno).slice(-10);
    return ventana.filter((item) => item.estado_asistencia === 'sin_aviso').length;
}

function normalizarTurno(t) {
    const { fecha, hora } = extractFechaYHora(t.start);
    const { hora: horaFin } = extractFechaYHora(t.end);
    const estado = t.estado_asistencia || (t.ausencia ? t.ausencia : 'programado');
    return {
        ...t,
        fecha,
        hora,
        horaFin: horaFin || hora,
        estado_asistencia: estado,
        color: t.color || defaultGroupColor.value,
        nro_certificado: t.nro_certificado ?? t.nro_cobertura,
        iniciales: obtenerIniciales(t.paciente),
        editable: Boolean(t.editable)
    };
}

const conteoPorDia = computed(() => {
    const map = {};
    for (const t of turnos.value) {
        if (!t.fecha) continue;
        map[t.fecha] = (map[t.fecha] || 0) + 1;
    }
    return map;
});

const lunesSemanaActiva = computed(() => {
    const refDate = parseLocalDate(fechaActiva.value);
    const diffToMonday = jsDayToMondayIndex(refDate.getDay());
    return addDaysYmd(fechaActiva.value, -diffToMonday);
});

const diasSemana = computed(() => {
    const lunes = lunesSemanaActiva.value;
    return NOMBRES_DIAS_HABILES.map((nombreCorto, idx) => {
        const fecha = addDaysYmd(lunes, idx);
        return {
            fecha,
            nombreCorto,
            fechaCorta: formatShortDate(fecha),
            cantidad: conteoPorDia.value[fecha] || 0
        };
    });
});

const diaFinDeSemana = computed(() => {
    const d = parseLocalDate(fechaActiva.value);
    const day = d.getDay();
    if (day !== 0 && day !== 6) return null;
    return {
        fecha: fechaActiva.value,
        nombreCorto: day === 6 ? 'Sáb' : 'Dom',
        fechaCorta: formatShortDate(fechaActiva.value),
        cantidad: conteoPorDia.value[fechaActiva.value] || 0
    };
});

const turnosDelDia = computed(() => turnos.value.filter((t) => t.fecha === fechaActiva.value));

const kpis = computed(() => {
    const lista = turnosDelDia.value;
    return {
        all: lista.length,
        presente: lista.filter((t) => t.estado_asistencia === 'presente').length,
        programado: lista.filter((t) => t.estado_asistencia === 'programado').length,
        ausente: lista.filter((t) => t.estado_asistencia === 'con_aviso' || t.estado_asistencia === 'sin_aviso').length
    };
});

const turnosFiltrados = computed(() => {
    const q = (busqueda.value || '').toLowerCase().trim();
    return turnosDelDia.value.filter((t) => {
        if (!esModoDedicado.value && filtroGrupoId.value && Number(t.grupo_id) !== Number(filtroGrupoId.value)) {
            return false;
        }
        if (estadoFiltro.value === 'presente' && t.estado_asistencia !== 'presente') return false;
        if (estadoFiltro.value === 'programado' && t.estado_asistencia !== 'programado') return false;
        if (estadoFiltro.value === 'ausente' && !(t.estado_asistencia === 'con_aviso' || t.estado_asistencia === 'sin_aviso')) return false;

        if (q) {
            const campos = [t.paciente, t.dni, t.cobertura, t.description, t.grupo_nombre].map((v) => String(v || '').toLowerCase());
            if (!campos.some((c) => c.includes(q))) return false;
        }
        return true;
    });
});

const franjasHorarias = computed(() => {
    const mapa = new Map();
    for (const t of turnosFiltrados.value) {
        if (!t.hora) continue;
        if (!mapa.has(t.hora)) mapa.set(t.hora, []);
        mapa.get(t.hora).push(t);
    }
    return Array.from(mapa.keys())
        .sort((a, b) => a.localeCompare(b))
        .map((hora) => {
            const items = mapa.get(hora);
            const presentesCount = items.filter((item) => item.estado_asistencia === 'presente').length;
            return {
                hora,
                horaFin: items[0]?.horaFin || hora,
                items,
                presentesCount
            };
        });
});

const bloquesEquipos = computed(() => {
    const equipos = gruposRehab.value.filter((g) => !filtroGrupoId.value || Number(g.id) === Number(filtroGrupoId.value));
    return equipos.map((g) => {
        const items = turnosFiltrados.value.filter((t) => Number(t.grupo_id) === Number(g.id)).sort((a, b) => a.hora.localeCompare(b.hora));
        return {
            id: g.id,
            nombre: g.nombre,
            color: g.color || REHAB_COLOR_DEFAULT,
            items
        };
    });
});

function claseBotonAsistencia(turno, estado) {
    if (turno.estado_asistencia !== estado) {
        return 'bg-card text-muted-color border-surface hover:bg-subtle';
    }
    const map = {
        programado: 'bg-status-programado-bg text-status-programado-fg border-status-programado-border',
        presente: 'bg-status-presente-bg text-status-presente-fg border-status-presente-border',
        con_aviso: 'bg-status-con-aviso-bg text-status-con-aviso-fg border-status-con-aviso-border',
        sin_aviso: 'bg-status-sin-aviso-bg text-status-sin-aviso-fg border-status-sin-aviso-border'
    };
    return map[estado] || 'bg-card text-muted-color border-surface';
}

function cambiarSemana(deltaDias) {
    fechaActiva.value = addDaysYmd(fechaActiva.value, deltaDias);
}

function irAHoy() {
    fechaActiva.value = toLocalDateString(new Date());
}

function seleccionarFiltroEstado(st) {
    if (st === 'all') {
        estadoFiltro.value = 'all';
        return;
    }
    estadoFiltro.value = estadoFiltro.value === st ? 'all' : st;
}

async function cargarContexto() {
    if (esModoDedicado.value) {
        const obtenerGrupo = props.modo === 'rpg' ? turnosService.obtenerGrupoRpg : turnosService.obtenerGrupoFkt;
        const [resMe, resFkt] = await Promise.all([turnosService.obtenerUsuarioActual(), obtenerGrupo()]);
        rolUsuario.value = (resMe.data?.rol || '').toLowerCase().trim();
        grupoDedicado.value = resFkt.data || null;
        nuevo.grupo_id = grupoDedicado.value?.id || '';
    } else {
        const [resMe, resGrupos] = await Promise.all([turnosService.obtenerUsuarioActual(), turnosService.listarGrupos()]);
        rolUsuario.value = (resMe.data?.rol || '').toLowerCase().trim();
        gruposRehab.value = (resGrupos.data || []).filter((g) => Boolean(g.es_rehabilitacion));
        grupoAnualProfesional.value = gruposDisponiblesCreacion.value[0]?.id || '';
    }
}

async function cargarTurnos() {
    cargando.value = true;
    try {
        if (esModoDedicado.value) {
            if (!grupoDedicado.value?.id) {
                turnos.value = [];
                return;
            }
            const resp = await turnosService.listarGrupales({ grupo_id: grupoDedicado.value.id });
            turnos.value = (resp.data || []).map(normalizarTurno);
            return;
        }
        const params = { solo_rehabilitacion: 1 };
        if (filtroGrupoId.value) {
            params.grupo_id = Number(filtroGrupoId.value);
        }
        const resp = await turnosService.listarGrupales(params);
        turnos.value = (resp.data || []).map(normalizarTurno);
    } finally {
        cargando.value = false;
    }
}

async function fetchAusenciasConteo(pacienteId) {
    ausenciasConteoNuevoTurno.value = null;
    try {
        const res = await turnosService.obtenerAusenciasPaciente(pacienteId);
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

async function buscarPacientes() {
    if (!nuevo.pacienteBusqueda || nuevo.pacienteBusqueda.length < 2) {
        pacientes.value = [];
        return;
    }
    const resp = await turnosService.buscarPacientes(nuevo.pacienteBusqueda);
    pacientes.value = resp.data?.pacientes || [];
}

function seleccionarPaciente(p) {
    nuevo.paciente = p;
    nuevo.pacienteBusqueda = `${p.apellido} ${p.nombre} (DNI: ${p.dni})`;
    pacientes.value = [];
    fetchAusenciasConteo(p.id);
}

function toggleDiaTanda(day) {
    const pos = nuevo.dias_tanda.indexOf(day);
    if (pos >= 0) {
        nuevo.dias_tanda.splice(pos, 1);
    } else {
        nuevo.dias_tanda.push(day);
        nuevo.dias_tanda.sort((a, b) => a - b);
    }
}

function abrirModalNuevo(horaPrefill = '08:30') {
    if (!canEdit()) return;
    const hora = horaPrefill || '08:30';
    nuevo.modo_creacion = 'simple';
    nuevo.fecha_inicio = `${fechaActiva.value}T${hora}:00`;
    nuevo.fecha_base = fechaActiva.value;
    nuevo.hora_tanda = hora;
    lineasTanda.value = [lineaTandaVacia(hora)];
    errorTandaAnual.value = '';
    nuevo.dias_tanda = [jsDayToMondayIndex(parseLocalDate(fechaActiva.value).getDay())];
    nuevo.cantidad_tanda = 4;
    nuevo.frecuencia_semanas = 1;
    nuevo.paciente = null;
    nuevo.pacienteBusqueda = '';
    nuevo.motivo = '';
    nuevo.observaciones = '';
    nuevo.duracion_minutos = DURACION_GRUPAL_DEFAULT;
    ausenciasConteoNuevoTurno.value = null;
    pacientes.value = [];
    if (esModoDedicado.value) {
        nuevo.grupo_id = grupoDedicado.value?.id || '';
    } else if (gruposDisponiblesCreacion.value.some((grupo) => Number(grupo.id) === Number(filtroGrupoId.value))) {
        nuevo.grupo_id = filtroGrupoId.value;
    } else if (gruposDisponiblesCreacion.value.length === 1) {
        nuevo.grupo_id = gruposDisponiblesCreacion.value[0].id;
    } else {
        nuevo.grupo_id = '';
    }
    grupoAnualProfesional.value = nuevo.grupo_id || gruposDisponiblesCreacion.value[0]?.id || '';
    modalNuevoVisible.value = true;
}

async function refrescarPermisoDenegado(error) {
    if (error?.response?.status !== 403) return;
    modalNuevoVisible.value = false;
    modalEditarVisible.value = false;
    detalleVisible.value = false;
    await Promise.allSettled([cargarContexto(), cargarTurnos()]);
}

async function cambiarAsistenciaRapida(turno, estado) {
    if (!turno || actualizandoAsistenciaId.value === turno.id) return;
    actualizandoAsistenciaId.value = turno.id;
    try {
        await turnosService.actualizarAsistenciaGrupal(turno.id, estado);
        turno.estado_asistencia = estado;
        turno.ausencia = estado === 'con_aviso' || estado === 'sin_aviso' ? estado : null;
        if (seleccionado.value && seleccionado.value.id === turno.id) {
            seleccionado.value.estado_asistencia = estado;
            seleccionado.value.ausencia = turno.ausencia;
        }
        toast.add({ severity: 'success', summary: 'Estado de asistencia', detail: 'Asistencia actualizada.', life: 2500 });
    } catch (e) {
        await refrescarPermisoDenegado(e);
        console.error(e);
        toast.add({ severity: 'error', summary: 'Error', detail: 'No se pudo actualizar el estado de asistencia.', life: 3500 });
    } finally {
        actualizandoAsistenciaId.value = null;
    }
}

async function abrirDetalle(turno) {
    seleccionado.value = { ...turno };
    ausenciasConteoDetalle.value = null;
    detalleVisible.value = true;
    if (turno.paciente_id) {
        try {
            const res = await turnosService.obtenerAusenciasPaciente(turno.paciente_id);
            ausenciasConteoDetalle.value = res.data;
        } catch (e) {
            console.error(e);
        }
    }
}

async function guardarAsistenciaDetalle(estado) {
    if (!seleccionado.value) return;
    guardandoAusencia.value = true;
    try {
        await turnosService.actualizarAsistenciaGrupal(seleccionado.value.id, estado);
        const ausencia = estado === 'con_aviso' || estado === 'sin_aviso' ? estado : null;
        seleccionado.value.estado_asistencia = estado;
        seleccionado.value.ausencia = ausencia;

        const target = turnos.value.find((t) => t.id === seleccionado.value.id);
        if (target) {
            target.estado_asistencia = estado;
            target.ausencia = ausencia;
        }

        if (seleccionado.value.paciente_id) {
            const res = await turnosService.obtenerAusenciasPaciente(seleccionado.value.paciente_id);
            ausenciasConteoDetalle.value = res.data;
        }
        toast.add({ severity: 'success', summary: 'Estado de asistencia', detail: 'Se actualizó el estado de asistencia correctamente.', life: 3000 });
    } catch (e) {
        await refrescarPermisoDenegado(e);
        console.error(e);
        toast.add({ severity: 'error', summary: 'Error', detail: 'No se pudo actualizar el estado de asistencia.', life: 3500 });
    } finally {
        guardandoAusencia.value = false;
    }
}

function toggleDiaLinea(indice, day) {
    const dias = lineasTanda.value[indice].dias;
    const pos = dias.indexOf(day);
    if (pos >= 0) dias.splice(pos, 1);
    else dias.push(day);
    dias.sort((a, b) => a - b);
}

const previewAnual = computed(() => {
    if (esModoDedicado.value || nuevo.modo_creacion !== 'tanda' || !nuevo.fecha_base) {
        return { total: 0, porLinea: [], error: null };
    }
    const completas = lineasTanda.value.filter((linea) => (rolUsuario.value === 'profesional' ? grupoAnualProfesional.value : linea.grupo_id) && linea.dias.length && linea.hora && Number(linea.duracion_minutos) >= 5);
    if (!completas.length) return { total: 0, porLinea: [], error: null };
    return previewTandaAnual({
        fechaInicio: nuevo.fecha_base,
        lineas: completas.map((linea) => ({
            grupo_id: rolUsuario.value === 'profesional' ? grupoAnualProfesional.value : linea.grupo_id,
            dias: linea.dias,
            hora: linea.hora,
            frecuencia: linea.frecuencia_semanas,
            duracion_minutos: linea.duracion_minutos
        }))
    });
});

const textoResumenTandaAnual = computed(() => {
    if (!previewAnual.value.porLinea.length) return 'Completá cada línea para ver cuántos turnos se van a crear.';
    const detalle = previewAnual.value.porLinea.map((n, i) => `Línea ${i + 1}: ${n}`).join(' · ');
    return `${previewAnual.value.total} turnos en total. ${detalle}`;
});

async function crearTandaAnual() {
    if (!nuevo.fecha_base || !nuevo.paciente || !canEdit()) return;
    if (lineasTanda.value.some((linea) => !(rolUsuario.value === 'profesional' ? grupoAnualProfesional.value : linea.grupo_id) || !linea.dias.length || !linea.hora || Number(linea.duracion_minutos) < 5)) {
        errorTandaAnual.value = 'Cada línea necesita grupo, día, hora y duración de 5 minutos o más.';
        return;
    }
    const preview = previewTandaAnual({
        fechaInicio: nuevo.fecha_base,
        lineas: lineasTanda.value.map((linea) => ({
            grupo_id: rolUsuario.value === 'profesional' ? grupoAnualProfesional.value : linea.grupo_id,
            dias: linea.dias,
            hora: linea.hora,
            frecuencia: linea.frecuencia_semanas,
            duracion_minutos: linea.duracion_minutos
        }))
    });
    if (preview.error) {
        errorTandaAnual.value = `La línea ${preview.error.linea} se superpone a las ${preview.error.horario.slice(11, 16)}.`;
        return;
    }
    errorTandaAnual.value = '';
    guardandoNuevo.value = true;
    try {
        const resp = await turnosService.crearGrupal({
            modo: 'tanda_anual',
            paciente_id: nuevo.paciente.id,
            fecha_inicio: nuevo.fecha_base,
            lineas: lineasTanda.value.map((linea) => ({
                grupo_id: Number(rolUsuario.value === 'profesional' ? grupoAnualProfesional.value : linea.grupo_id),
                dias_semana: [...linea.dias],
                hora: linea.hora,
                frecuencia_semanas: Number(linea.frecuencia_semanas),
                duracion_minutos: Number(linea.duracion_minutos),
                motivo: linea.motivo,
                observaciones: linea.observaciones
            }))
        });
        toast.add({ severity: 'success', summary: 'Tanda creada', detail: `Se crearon ${resp.data.cantidad_creada} turnos grupales.`, life: 4200 });
        modalNuevoVisible.value = false;
        await cargarTurnos();
    } catch (e) {
        const detalle = e?.response?.data?.error || 'No se pudo crear la tanda.';
        if (e?.response?.status === 403) {
            toast.add({ severity: 'error', summary: 'Error', detail: detalle, life: 4000 });
            await refrescarPermisoDenegado(e);
        } else {
            errorTandaAnual.value = detalle;
        }
    } finally {
        guardandoNuevo.value = false;
    }
}

async function crearTurno() {
    if (nuevo.modo_creacion === 'tanda' && !esModoDedicado.value) {
        await crearTandaAnual();
        return;
    }
    const esTanda = nuevo.modo_creacion === 'tanda';
    const fechaInicioRef = esTanda ? `${nuevo.fecha_base}T${nuevo.hora_tanda}:00` : nuevo.fecha_inicio;
    const grupoIdFinal = esModoDedicado.value ? grupoDedicado.value?.id : nuevo.grupo_id;
    if (!grupoIdFinal || !fechaInicioRef || !nuevo.paciente || !canEdit()) return;

    const fechaFin = sumarMinutosISO(fechaInicioRef, nuevo.duracion_minutos);
    if (!fechaFin) {
        toast.add({ severity: 'error', summary: 'Fecha inválida', detail: 'No se pudo calcular la fecha de fin del turno.', life: 4500 });
        return;
    }
    if (esTanda && (!nuevo.fecha_base || !nuevo.hora_tanda || !nuevo.dias_tanda.length || Number(nuevo.cantidad_tanda) <= 0)) {
        toast.add({
            severity: 'warn',
            summary: 'Datos incompletos',
            detail: 'Para la tanda debe indicar fecha base, hora, días y cantidad.',
            life: 4500
        });
        return;
    }

    guardandoNuevo.value = true;
    try {
        const resp = await turnosService.crearGrupal({
            grupo_id: Number(grupoIdFinal),
            paciente_id: nuevo.paciente.id,
            fecha_inicio: fechaInicioRef,
            fecha_fin: fechaFin,
            motivo: nuevo.motivo,
            observaciones: nuevo.observaciones,
            modo: esTanda ? 'tanda' : 'simple',
            dias_semana: esTanda ? nuevo.dias_tanda : undefined,
            cantidad: esTanda ? Number(nuevo.cantidad_tanda) : undefined,
            hora: esTanda ? nuevo.hora_tanda : undefined,
            frecuencia_semanas: esTanda ? Number(nuevo.frecuencia_semanas) : undefined
        });

        if (resp.data?.ajuste_horario?.aplicado) {
            toast.add({ severity: 'info', summary: 'Horario ajustado', detail: `Inicio ajustado a ${resp.data.ajuste_horario.inicio_ajustado}`, life: 4500 });
        } else if (esTanda && Number(resp.data?.cantidad_creada || 0) > 0) {
            toast.add({
                severity: 'success',
                summary: 'Tanda creada',
                detail: `Se crearon ${resp.data.cantidad_creada} turnos grupales.`,
                life: 4200
            });
        } else {
            toast.add({ severity: 'success', summary: 'Turno creado', detail: 'El turno grupal se guardó correctamente.', life: 3000 });
        }

        modalNuevoVisible.value = false;
        await cargarTurnos();
    } catch (e) {
        await refrescarPermisoDenegado(e);
        console.error(e);
        toast.add({ severity: 'error', summary: 'Error', detail: e?.response?.data?.error || 'No se pudo crear el turno.', life: 4000 });
    } finally {
        guardandoNuevo.value = false;
    }
}

function abrirEditar() {
    if (!seleccionado.value) return;
    const { fecha, hora } = extractFechaYHora(seleccionado.value.start);
    edit.fecha_inicio = fecha && hora ? `${fecha}T${hora}:00` : toLocalDateTimeString(new Date(seleccionado.value.start));
    edit.motivo = seleccionado.value.description || '';
    edit.observaciones = seleccionado.value.observaciones || '';
    edit.duracion_minutos = minutosEntreFechas(seleccionado.value.start, seleccionado.value.end);
    modalEditarVisible.value = true;
}

async function guardarEdicion() {
    if (!seleccionado.value) return;
    const fechaFin = sumarMinutosISO(edit.fecha_inicio, edit.duracion_minutos);
    if (!fechaFin) {
        toast.add({ severity: 'error', summary: 'Fecha inválida', detail: 'No se pudo calcular la fecha de fin del turno.', life: 4500 });
        return;
    }
    guardandoEdit.value = true;
    try {
        const resp = await turnosService.actualizarGrupal(seleccionado.value.id, {
            fecha_inicio: edit.fecha_inicio,
            fecha_fin: fechaFin,
            motivo: edit.motivo,
            observaciones: edit.observaciones
        });
        if (resp.data?.ajuste_horario?.aplicado) {
            toast.add({ severity: 'info', summary: 'Horario ajustado', detail: `Inicio ajustado a ${resp.data.ajuste_horario.inicio_ajustado}`, life: 4500 });
        }
        modalEditarVisible.value = false;
        detalleVisible.value = false;
        await cargarTurnos();
    } catch (e) {
        await refrescarPermisoDenegado(e);
        console.error(e);
        toast.add({ severity: 'error', summary: 'Error', detail: e?.response?.data?.error || 'No se pudo actualizar el turno.', life: 4000 });
    } finally {
        guardandoEdit.value = false;
    }
}

async function eliminarTurno() {
    if (!seleccionado.value) return;
    eliminando.value = true;
    try {
        await turnosService.eliminarGrupal(seleccionado.value.id);
        detalleVisible.value = false;
        await cargarTurnos();
        toast.add({ severity: 'success', summary: 'Turno eliminado', detail: 'El turno grupal fue eliminado.', life: 3000 });
    } catch (e) {
        await refrescarPermisoDenegado(e);
        console.error(e);
        toast.add({ severity: 'error', summary: 'Error', detail: e?.response?.data?.error || 'No se pudo eliminar el turno.', life: 4000 });
    } finally {
        eliminando.value = false;
    }
}

async function pedirBaja() {
    if (!seleccionado.value || preparandoBaja.value || eliminando.value) return;
    if (!seleccionado.value.es_rehabilitacion) {
        await eliminarTurno();
        return;
    }
    const turnoId = seleccionado.value.id;
    preparandoBaja.value = true;
    try {
        const res = await turnosService.consultarBajaGrupal(turnoId);
        if (!seleccionado.value || seleccionado.value.id !== turnoId) return;
        confirmacionBaja.value = {
            turnoId,
            ids: res.data.ids,
            cantidad: res.data.cantidad,
            paciente: res.data.paciente_nombre,
            grupo: res.data.grupo_nombre
        };
    } catch (e) {
        await refrescarPermisoDenegado(e);
        toast.add({ severity: 'error', summary: 'Error', detail: e?.response?.data?.error || 'No se pudo preparar la baja.', life: 4000 });
    } finally {
        preparandoBaja.value = false;
    }
}

async function confirmarBaja() {
    const baja = confirmacionBaja.value;
    if (!baja) return;
    eliminando.value = true;
    try {
        const resp = await turnosService.eliminarGrupal(baja.turnoId, { ids: baja.ids });
        const cantidad = resp.data?.cantidad_eliminada;
        detalleVisible.value = false;
        confirmacionBaja.value = null;
        await cargarTurnos();
        toast.add({
            severity: 'success',
            summary: 'Turnos eliminados',
            detail: `Se eliminaron ${cantidad} turnos.`,
            life: 3000
        });
    } catch (e) {
        await refrescarPermisoDenegado(e);
        toast.add({ severity: 'error', summary: 'Error', detail: e?.response?.data?.error || 'No se pudo eliminar el turno.', life: 4000 });
    } finally {
        eliminando.value = false;
    }
}

watch(
    () => props.modo,
    async () => {
        agrupamiento.value = 'horario';
        estadoFiltro.value = 'all';
        filtroGrupoId.value = '';
        await cargarContexto();
        await cargarTurnos();
    }
);

onMounted(async () => {
    await cargarContexto();
    await cargarTurnos();
});
</script>

<template>
    <div class="p-4 md:p-6 flex flex-col gap-4">
        <Toast />

        <!-- Header -->
        <div class="flex flex-col md:flex-row md:items-center md:justify-between gap-4 bg-card border border-surface rounded-2xl p-4 shadow-sm">
            <div class="flex items-center gap-3">
                <div class="w-10 h-10 rounded-xl flex items-center justify-center shadow-sm text-primary-contrast shrink-0" :style="{ backgroundColor: accentColor }">
                    <i :class="configDedicado?.icon || 'pi pi-heart'" class="text-lg" aria-hidden="true"></i>
                </div>
                <div>
                    <h1 class="m-0 text-2xl font-heading font-bold text-color tracking-tight">{{ tituloModulo }}</h1>
                    <p class="m-0 text-xs text-muted-color mt-0.5 font-sans">{{ subtituloModulo }}</p>
                </div>
            </div>

            <div class="flex flex-wrap items-center gap-3">
                <div v-if="!esModoDedicado" class="inline-flex items-center gap-1 bg-subtle p-1 rounded-lg border border-surface">
                    <button
                        type="button"
                        data-testid="btn-vista-horario"
                        class="px-3 py-1.5 rounded-md text-xs font-semibold transition-colors cursor-pointer border-0"
                        :class="agrupamiento === 'horario' ? 'bg-card text-color shadow-sm' : 'bg-transparent text-muted-color hover:text-color'"
                        @click="agrupamiento = 'horario'"
                    >
                        Por Franja Horaria
                    </button>
                    <button
                        type="button"
                        data-testid="btn-vista-equipo"
                        class="px-3 py-1.5 rounded-md text-xs font-semibold transition-colors cursor-pointer border-0"
                        :class="agrupamiento === 'equipo' ? 'bg-card text-color shadow-sm' : 'bg-transparent text-muted-color hover:text-color'"
                        @click="agrupamiento = 'equipo'"
                    >
                        Por Equipo
                    </button>
                </div>

                <Button
                    v-if="canEdit()"
                    data-testid="btn-nuevo-turno"
                    label="Nuevo turno"
                    icon="pi pi-plus"
                    class="!rounded-lg !text-sm !font-sans !border-0 !text-primary-contrast"
                    :style="{ backgroundColor: accentColor }"
                    @click="abrirModalNuevo('08:30')"
                />
            </div>
        </div>

        <!-- Barra de navegación semanal y filtros -->
        <div class="bg-card border border-surface rounded-2xl p-4 shadow-sm flex flex-col gap-3">
            <!-- Navegación semanal -->
            <div class="flex flex-wrap items-center justify-between gap-3">
                <div class="flex flex-wrap items-center gap-2">
                    <button
                        v-for="dia in diasSemana"
                        :key="dia.fecha"
                        type="button"
                        :data-testid="`day-pill-${dia.fecha}`"
                        class="flex flex-col items-center px-3.5 py-2 rounded-xl border transition-all cursor-pointer min-w-[70px]"
                        :class="fechaActiva === dia.fecha ? 'bg-highlight border-primary text-primary' : 'bg-subtle border-surface text-color hover:bg-emphasis'"
                        @click="fechaActiva = dia.fecha"
                    >
                        <span class="text-[10px] uppercase font-bold" :class="fechaActiva === dia.fecha ? 'text-primary' : 'text-muted-color'">{{ dia.nombreCorto }}</span>
                        <span class="text-sm font-bold leading-tight">{{ dia.fechaCorta }}</span>
                        <span class="text-[11px]" :class="fechaActiva === dia.fecha ? 'text-primary' : 'text-muted-color'">{{ dia.cantidad }} pac.</span>
                    </button>

                    <!-- Píldora para Sábado o Domingo si la fecha activa cae en fin de semana -->
                    <button
                        v-if="diaFinDeSemana"
                        type="button"
                        :data-testid="`day-pill-${diaFinDeSemana.fecha}`"
                        class="flex flex-col items-center px-3.5 py-2 rounded-xl border transition-all cursor-pointer min-w-[70px] bg-highlight border-primary text-primary"
                        @click="fechaActiva = diaFinDeSemana.fecha"
                    >
                        <span class="text-[10px] uppercase font-bold text-primary">{{ diaFinDeSemana.nombreCorto }}</span>
                        <span class="text-sm font-bold leading-tight">{{ diaFinDeSemana.fechaCorta }}</span>
                        <span class="text-[11px] text-primary">{{ diaFinDeSemana.cantidad }} pac.</span>
                    </button>
                </div>

                <div class="flex flex-wrap items-center gap-2">
                    <button type="button" data-testid="btn-semana-anterior" class="px-3 py-2 rounded-lg border border-surface bg-subtle text-color text-xs font-semibold hover:bg-emphasis cursor-pointer" @click="cambiarSemana(-7)">
                        <i class="pi pi-chevron-left mr-1 text-[10px]"></i> Semana anterior
                    </button>
                    <button type="button" data-testid="btn-hoy" class="px-3 py-2 rounded-lg border border-surface bg-subtle text-color text-xs font-semibold hover:bg-emphasis cursor-pointer" @click="irAHoy">Hoy</button>
                    <button type="button" data-testid="btn-semana-siguiente" class="px-3 py-2 rounded-lg border border-surface bg-subtle text-color text-xs font-semibold hover:bg-emphasis cursor-pointer" @click="cambiarSemana(7)">
                        Semana siguiente <i class="pi pi-chevron-right ml-1 text-[10px]"></i>
                    </button>
                    <input
                        v-model="fechaActiva"
                        type="date"
                        data-testid="input-fecha-activa"
                        aria-label="Seleccionar fecha"
                        class="px-3 py-1.5 rounded-lg border border-surface bg-surface-0 text-color text-xs font-sans focus:outline-none focus:ring-2 focus:ring-primary/30"
                    />
                </div>
            </div>

            <!-- Filtros por equipo y texto -->
            <div class="flex flex-wrap items-center gap-3">
                <select
                    v-if="!esModoDedicado"
                    v-model="filtroGrupoId"
                    data-testid="select-filtro-grupo"
                    aria-label="Filtrar por equipo"
                    class="px-3 py-2 rounded-lg border border-surface bg-surface-0 text-sm text-color min-w-56 font-sans focus:outline-none focus:ring-2 focus:ring-primary/30 cursor-pointer"
                    @change="cargarTurnos"
                >
                    <option value="">Todos los equipos</option>
                    <option v-for="g in gruposRehab" :key="g.id" :value="g.id">{{ g.nombre }}</option>
                </select>

                <div class="relative flex-1 min-w-[220px]">
                    <i class="pi pi-search absolute left-3 top-1/2 -translate-y-1/2 text-muted-color text-xs"></i>
                    <input
                        v-model="busqueda"
                        type="text"
                        data-testid="input-busqueda"
                        placeholder="Buscar paciente por nombre, DNI, cobertura o motivo..."
                        class="w-full pl-8 pr-3 py-2 rounded-lg border border-surface bg-surface-0 text-sm text-color placeholder:text-muted-color focus:outline-none focus:ring-2 focus:ring-primary/30"
                    />
                </div>
            </div>

            <!-- 4 KPIs clicables -->
            <div class="grid grid-cols-2 md:grid-cols-4 gap-2.5">
                <button
                    type="button"
                    data-testid="kpi-all"
                    class="flex items-center justify-between px-3.5 py-2.5 rounded-xl border text-left transition-all cursor-pointer"
                    :class="estadoFiltro === 'all' ? 'bg-highlight border-primary ring-1 ring-primary' : 'bg-subtle border-surface hover:bg-emphasis'"
                    @click="seleccionarFiltroEstado('all')"
                >
                    <span class="text-xs font-medium text-muted-color">Total del día</span>
                    <span class="text-base font-bold text-color">{{ kpis.all }}</span>
                </button>

                <button
                    type="button"
                    data-testid="kpi-presente"
                    class="flex items-center justify-between px-3.5 py-2.5 rounded-xl border text-left transition-all cursor-pointer"
                    :class="estadoFiltro === 'presente' ? 'bg-status-presente-bg border-status-presente-border ring-1 ring-status-presente-border' : 'bg-subtle border-surface hover:bg-emphasis'"
                    @click="seleccionarFiltroEstado('presente')"
                >
                    <span class="text-xs font-medium text-muted-color">Presentes</span>
                    <span class="text-base font-bold text-status-presente-fg">{{ kpis.presente }}</span>
                </button>

                <button
                    type="button"
                    data-testid="kpi-programado"
                    class="flex items-center justify-between px-3.5 py-2.5 rounded-xl border text-left transition-all cursor-pointer"
                    :class="estadoFiltro === 'programado' ? 'bg-status-programado-bg border-status-programado-border ring-1 ring-status-programado-border' : 'bg-subtle border-surface hover:bg-emphasis'"
                    @click="seleccionarFiltroEstado('programado')"
                >
                    <span class="text-xs font-medium text-muted-color">Pendientes</span>
                    <span class="text-base font-bold text-status-programado-fg">{{ kpis.programado }}</span>
                </button>

                <button
                    type="button"
                    data-testid="kpi-ausente"
                    class="flex items-center justify-between px-3.5 py-2.5 rounded-xl border text-left transition-all cursor-pointer"
                    :class="estadoFiltro === 'ausente' ? 'bg-status-sin-aviso-bg border-status-sin-aviso-border ring-1 ring-status-sin-aviso-border' : 'bg-subtle border-surface hover:bg-emphasis'"
                    @click="seleccionarFiltroEstado('ausente')"
                >
                    <span class="text-xs font-medium text-muted-color">Ausentes</span>
                    <span class="text-base font-bold text-status-sin-aviso-fg">{{ kpis.ausente }}</span>
                </button>
            </div>
        </div>

        <!-- Vista Por Franja Horaria -->
        <div v-if="agrupamiento === 'horario' || esModoDedicado" class="flex flex-col gap-3">
            <div v-if="!franjasHorarias.length" class="bg-card border border-surface rounded-2xl p-6 shadow-sm">
                <EmptyState icon="pi pi-calendar" title="Sin turnos para este día" message="No hay turnos grupales que coincidan con los filtros seleccionados.">
                    <template v-if="canEdit()" #action>
                        <Button label="Agendar turno" icon="pi pi-plus" class="!rounded-lg !text-sm !border-0 !text-primary-contrast" :style="{ backgroundColor: accentColor }" @click="abrirModalNuevo('08:30')" />
                    </template>
                </EmptyState>
            </div>

            <div v-for="franja in franjasHorarias" :key="franja.hora" :data-testid="`franja-bloque-${franja.hora}`" class="bg-card border border-surface rounded-2xl p-4 shadow-sm flex flex-col gap-3">
                <div class="flex flex-wrap items-center justify-between gap-2 pb-2.5 border-b border-surface">
                    <div class="flex flex-wrap items-center gap-2.5">
                        <span class="px-2.5 py-1 rounded-lg bg-highlight text-primary font-mono text-xs font-bold"> {{ franja.hora }} – {{ franja.horaFin }} </span>
                        <span class="font-heading font-bold text-base text-color">Franja de {{ franja.hora }} hs</span>
                        <span class="text-xs text-muted-color font-medium"> ({{ franja.items.length }} pacientes · {{ franja.presentesCount }} presentes) </span>
                    </div>

                    <button
                        v-if="canEdit()"
                        type="button"
                        :data-testid="`btn-sumar-franja-${franja.hora}`"
                        class="px-2.5 py-1.5 rounded-lg border border-dashed border-surface bg-transparent text-color text-xs font-semibold hover:border-primary hover:text-primary transition-colors cursor-pointer"
                        @click="abrirModalNuevo(franja.hora)"
                    >
                        + Sumar a las {{ franja.hora }}
                    </button>
                </div>

                <div class="flex flex-col gap-2">
                    <div
                        v-for="turno in franja.items"
                        :key="turno.id"
                        :data-testid="`paciente-row-${turno.id}`"
                        class="flex flex-wrap items-center justify-between gap-3 px-3 py-2.5 rounded-xl border border-surface border-l-4 bg-subtle hover:bg-emphasis transition-colors cursor-pointer"
                        :style="{ borderLeftColor: turno.color }"
                        @click="abrirDetalle(turno)"
                    >
                        <div class="flex items-center gap-3 min-w-[220px] flex-1">
                            <div class="w-9 h-9 rounded-full flex items-center justify-center text-xs font-bold text-primary-contrast shrink-0" :style="{ backgroundColor: turno.color }">
                                {{ turno.iniciales }}
                            </div>
                            <div class="flex flex-col gap-0.5 min-w-0">
                                <div class="flex flex-wrap items-center gap-2">
                                    <span class="text-sm font-bold text-color" :class="{ 'line-through opacity-65': turno.estado_asistencia === 'sin_aviso' }">
                                        {{ turno.paciente }}
                                    </span>
                                    <span class="text-[11px] font-bold px-2 py-0.5 rounded-full text-primary-contrast" :style="{ backgroundColor: turno.color }">
                                        {{ turno.grupo_nombre }}
                                    </span>
                                    <span
                                        v-if="esModoDedicado"
                                        class="text-[11px] font-semibold px-2 py-0.5 rounded-full border border-surface bg-card text-color"
                                        :data-testid="`sesiones-${turno.id}`"
                                    >
                                        {{ contadorSesiones(turno).posicion }}/{{ contadorSesiones(turno).total }} sesiones de {{ configDedicado.etiqueta }}
                                    </span>
                                    <span
                                        v-if="esModoDedicado && faltasSinAvisoRecientes(turno) >= 2"
                                        class="text-[11px] font-semibold px-2 py-0.5 rounded-full border bg-status-sin-aviso-bg text-status-sin-aviso-fg border-status-sin-aviso-border"
                                        :data-testid="`falta-seguido-${turno.id}`"
                                        :title="`${faltasSinAvisoRecientes(turno)} faltas sin aviso en las últimas 10 sesiones`"
                                    >
                                        Falta seguido
                                    </span>
                                </div>
                                <div class="text-xs text-muted-color flex flex-wrap items-center gap-x-1.5">
                                    <span>DNI {{ turno.dni || '-' }}</span>
                                    <template v-if="turno.cobertura">
                                        <span>·</span>
                                        <strong class="font-semibold text-color">{{ turno.cobertura }}</strong>
                                    </template>
                                    <template v-if="turno.description">
                                        <span>·</span>
                                        <span>{{ turno.description }}</span>
                                    </template>
                                </div>
                            </div>
                        </div>

                        <div v-if="turno.editable" class="flex flex-wrap items-center gap-1.5" @click.stop>
                            <button
                                v-for="acc in ACCIONES_ASISTENCIA"
                                :key="acc.key"
                                type="button"
                                :data-testid="`quick-asistencia-${turno.id}-${acc.key}`"
                                :title="acc.title"
                                :disabled="actualizandoAsistenciaId === turno.id"
                                class="px-2.5 py-1 rounded-md border text-xs font-semibold transition-colors cursor-pointer"
                                :class="claseBotonAsistencia(turno, acc.key)"
                                @click.stop="cambiarAsistenciaRapida(turno, acc.key)"
                            >
                                {{ acc.label }}
                            </button>
                        </div>
                    </div>
                </div>
            </div>
        </div>

        <!-- Vista Por Equipo (solo modo Rehab) -->
        <div v-else class="grid grid-cols-1 md:grid-cols-2 gap-3">
            <div v-for="eq in bloquesEquipos" :key="eq.id" :data-testid="`equipo-bloque-${eq.id}`" class="bg-card border border-surface border-t-4 rounded-2xl p-4 shadow-sm flex flex-col gap-3" :style="{ borderTopColor: eq.color }">
                <div class="flex items-center justify-between gap-2 pb-2 border-b border-surface">
                    <div class="flex items-center gap-2">
                        <span class="w-2.5 h-2.5 rounded-full inline-block shrink-0" :style="{ backgroundColor: eq.color }"></span>
                        <span class="font-heading font-bold text-base text-color">{{ eq.nombre }}</span>
                    </div>
                    <span class="text-xs text-muted-color font-medium">{{ eq.items.length }} turnos</span>
                </div>

                <div v-if="!eq.items.length" class="text-xs text-muted-color py-4 text-center">Sin pacientes asignados para este filtro.</div>

                <div v-else class="flex flex-col gap-2.5">
                    <div v-for="turno in eq.items" :key="turno.id" class="flex flex-col gap-1">
                        <div class="text-[11px] font-bold text-muted-color"><i class="pi pi-clock mr-1 text-[10px]"></i>{{ turno.hora }} – {{ turno.horaFin }}</div>
                        <div
                            :data-testid="`paciente-row-${turno.id}`"
                            class="flex flex-wrap items-center justify-between gap-2 px-3 py-2.5 rounded-xl border border-surface border-l-4 bg-subtle hover:bg-emphasis transition-colors cursor-pointer"
                            :style="{ borderLeftColor: turno.color }"
                            @click="abrirDetalle(turno)"
                        >
                            <div class="flex items-center gap-2.5 min-w-[180px] flex-1">
                                <div class="w-8 h-8 rounded-full flex items-center justify-center text-xs font-bold text-primary-contrast shrink-0" :style="{ backgroundColor: turno.color }">
                                    {{ turno.iniciales }}
                                </div>
                                <div class="flex flex-col gap-0.5 min-w-0">
                                    <span class="text-sm font-bold text-color" :class="{ 'line-through opacity-65': turno.estado_asistencia === 'sin_aviso' }">
                                        {{ turno.paciente }}
                                    </span>
                                    <span class="text-xs text-muted-color">
                                        DNI {{ turno.dni || '-' }}<template v-if="turno.cobertura"> · {{ turno.cobertura }}</template
                                        ><template v-if="turno.description"> · {{ turno.description }}</template>
                                    </span>
                                </div>
                            </div>

                            <div v-if="turno.editable" class="flex flex-wrap items-center gap-1" @click.stop>
                                <button
                                    v-for="acc in ACCIONES_ASISTENCIA"
                                    :key="acc.key"
                                    type="button"
                                    :data-testid="`quick-asistencia-${turno.id}-${acc.key}`"
                                    :title="acc.title"
                                    :disabled="actualizandoAsistenciaId === turno.id"
                                    class="px-2 py-1 rounded-md border text-[11px] font-semibold transition-colors cursor-pointer"
                                    :class="claseBotonAsistencia(turno, acc.key)"
                                    @click.stop="cambiarAsistenciaRapida(turno, acc.key)"
                                >
                                    {{ acc.label }}
                                </button>
                            </div>
                        </div>
                    </div>
                </div>
            </div>
        </div>

        <!-- Modal: Nuevo turno grupal -->
        <Dialog v-model:visible="modalNuevoVisible" modal :header="configDedicado?.headerNuevo || 'Nuevo turno de rehabilitación'" :style="{ width: '540px' }" :pt="{ header: { class: 'font-heading' } }">
            <div class="space-y-4">
                <!-- Modo selector -->
                <div>
                    <label class="font-heading font-semibold text-sm block mb-1.5 text-color">Modo de carga</label>
                    <div class="flex gap-2">
                        <button
                            type="button"
                            data-testid="btn-carga-simple"
                            class="flex-1 px-4 py-2.5 rounded-lg text-sm font-medium transition-all cursor-pointer border"
                            :class="nuevo.modo_creacion === 'simple' ? 'bg-primary text-primary-contrast border-primary shadow-sm' : 'bg-subtle text-color border-surface hover:bg-emphasis'"
                            @click="nuevo.modo_creacion = 'simple'"
                        >
                            <i class="pi pi-calendar mr-1.5"></i> Simple
                        </button>
                        <button
                            type="button"
                            data-testid="btn-carga-tanda"
                            class="flex-1 px-4 py-2.5 rounded-lg text-sm font-medium transition-all cursor-pointer border"
                            :class="nuevo.modo_creacion === 'tanda' ? 'bg-primary text-primary-contrast border-primary shadow-sm' : 'bg-subtle text-color border-surface hover:bg-emphasis'"
                            @click="nuevo.modo_creacion = 'tanda'"
                        >
                            <i class="pi pi-replay mr-1.5"></i> Tanda
                        </button>
                    </div>
                </div>

                <!-- Grupo selector -->
                <div v-if="!esModoDedicado && nuevo.modo_creacion === 'simple'">
                    <label class="font-heading font-semibold text-sm block mb-1.5 text-color"><i class="pi pi-users mr-1.5 text-primary"></i>Grupo</label>
                    <select
                        v-model="nuevo.grupo_id"
                        data-testid="select-nuevo-grupo"
                        class="w-full px-3 py-2 rounded-lg border border-surface bg-surface-0 text-sm text-color font-sans focus:outline-none focus:ring-2 focus:ring-primary/30 cursor-pointer"
                    >
                        <option value="" disabled>Seleccionar grupo</option>
                        <option v-for="g in gruposDisponiblesCreacion" :key="g.id" :value="g.id">{{ g.nombre }}</option>
                    </select>
                </div>
                <div v-else-if="esModoDedicado" class="flex items-center justify-between px-3 py-2 rounded-lg bg-subtle border border-surface text-sm">
                    <span class="font-semibold text-color"><i class="pi pi-bolt mr-1.5 text-primary"></i>Grupo asignado</span>
                    <span class="px-2.5 py-0.5 rounded-full text-xs font-bold text-primary-contrast" :style="{ backgroundColor: accentColor }">
                        {{ grupoDedicado?.nombre || configDedicado?.etiqueta }}
                    </span>
                </div>

                <!-- Simple mode -->
                <div v-if="nuevo.modo_creacion === 'simple'">
                    <label class="font-heading font-semibold text-sm block mb-1.5 text-color"><i class="pi pi-calendar mr-1.5 text-primary"></i>Fecha/hora</label>
                    <InputText data-testid="input-nuevo-fecha-inicio" type="datetime-local" v-model="nuevo.fecha_inicio" class="w-full" />
                </div>

                <!-- Tanda mode FKT -->
                <div v-else-if="esModoDedicado" class="space-y-3 p-3 rounded-xl bg-subtle border border-surface">
                    <div class="grid grid-cols-2 gap-3">
                        <div>
                            <label class="font-heading font-semibold text-sm block mb-1.5 text-color">Fecha base</label>
                            <InputText data-testid="input-tanda-fecha-base" type="date" v-model="nuevo.fecha_base" class="w-full" />
                        </div>
                        <div>
                            <label class="font-heading font-semibold text-sm block mb-1.5 text-color">Hora</label>
                            <InputText data-testid="input-tanda-hora" type="time" v-model="nuevo.hora_tanda" class="w-full" />
                        </div>
                    </div>
                    <div>
                        <label class="font-heading font-semibold text-sm block mb-1.5 text-color">Días de la semana</label>
                        <div class="flex flex-wrap gap-1.5">
                            <button
                                v-for="d in DIAS_TANDA"
                                :key="d.value"
                                type="button"
                                class="w-10 h-10 rounded-lg text-sm font-semibold transition-all cursor-pointer border"
                                :class="nuevo.dias_tanda.includes(d.value) ? 'bg-primary text-primary-contrast border-primary shadow-sm' : 'bg-card text-muted-color border-surface hover:border-primary'"
                                @click="toggleDiaTanda(d.value)"
                            >
                                {{ d.label }}
                            </button>
                        </div>
                    </div>
                    <div class="grid grid-cols-2 gap-3">
                        <div>
                            <label class="font-heading font-semibold text-sm block mb-1.5 text-color">Frecuencia</label>
                            <Dropdown v-model="nuevo.frecuencia_semanas" :options="opcionesFrecuencia" optionLabel="label" optionValue="value" class="w-full" />
                        </div>
                        <div>
                            <label class="font-heading font-semibold text-sm block mb-1.5 text-color">Cantidad total de turnos</label>
                            <InputText type="number" min="1" step="1" v-model.number="nuevo.cantidad_tanda" class="w-full" />
                        </div>
                    </div>
                </div>
                <div v-else-if="nuevo.modo_creacion === 'tanda'" class="space-y-3">
                    <div>
                        <label class="font-heading font-semibold text-sm block mb-1.5 text-color">Fecha de inicio</label>
                        <InputText data-testid="input-tanda-fecha-base" type="date" v-model="nuevo.fecha_base" class="w-full" />
                    </div>
                    <div v-if="rolUsuario === 'profesional'">
                        <label class="font-heading font-semibold text-sm block mb-1.5 text-color">Grupo de la tanda</label>
                        <select v-model="grupoAnualProfesional" data-testid="select-grupo-tanda-profesional" class="w-full px-3 py-2 rounded-lg border border-surface bg-surface-0 text-sm text-color">
                            <option value="" disabled>Seleccionar grupo autorizado</option>
                            <option v-for="g in gruposDisponiblesCreacion" :key="g.id" :value="g.id">{{ g.nombre }}</option>
                        </select>
                    </div>
                    <div
                        v-for="(linea, indice) in lineasTanda"
                        :key="indice"
                        class="space-y-3 p-3 rounded-xl bg-subtle border border-surface"
                        :data-testid="`linea-tanda-${indice}`"
                    >
                        <div class="flex items-center justify-between">
                            <span class="font-heading font-semibold text-sm text-color">Línea {{ indice + 1 }}</span>
                            <button
                                v-if="lineasTanda.length > 1"
                                type="button"
                                class="text-sm text-muted-color cursor-pointer border-0 bg-transparent"
                                :data-testid="`btn-quitar-linea-${indice}`"
                                @click="lineasTanda.splice(indice, 1)"
                            >
                                Quitar
                            </button>
                        </div>
                        <select v-if="rolUsuario !== 'profesional'" v-model="linea.grupo_id" :data-testid="`select-linea-grupo-${indice}`" class="w-full px-3 py-2 rounded-lg border border-surface bg-surface-0 text-sm text-color">
                            <option value="" disabled>Seleccionar grupo</option>
                            <option v-for="g in gruposDisponiblesCreacion" :key="g.id" :value="g.id">{{ g.nombre }}</option>
                        </select>
                        <div class="flex flex-wrap gap-1.5">
                            <button
                                v-for="d in DIAS_TANDA"
                                :key="d.value"
                                type="button"
                                class="w-10 h-10 rounded-lg text-sm font-semibold cursor-pointer border"
                                :class="linea.dias.includes(d.value) ? 'bg-primary text-primary-contrast border-primary' : 'bg-card text-muted-color border-surface'"
                                :data-testid="`dia-linea-${indice}-${d.value}`"
                                @click="toggleDiaLinea(indice, d.value)"
                            >
                                {{ d.label }}
                            </button>
                        </div>
                        <InputText type="time" v-model="linea.hora" :data-testid="`input-linea-hora-${indice}`" class="w-full" />
                        <select v-model.number="linea.frecuencia_semanas" :data-testid="`select-linea-frecuencia-${indice}`" class="w-full px-3 py-2 rounded-lg border border-surface bg-surface-0 text-sm text-color">
                            <option v-for="op in opcionesFrecuencia" :key="op.value" :value="op.value">{{ op.label }}</option>
                        </select>
                        <InputText type="number" min="5" step="5" v-model.number="linea.duracion_minutos" :data-testid="`input-linea-duracion-${indice}`" class="w-full" />
                        <InputText v-model="linea.motivo" :data-testid="`input-linea-motivo-${indice}`" class="w-full" placeholder="Motivo" />
                        <Textarea v-model="linea.observaciones" rows="2" autoResize class="w-full" placeholder="Observaciones" />
                    </div>
                    <button type="button" data-testid="btn-sumar-linea" class="text-sm font-semibold text-primary cursor-pointer border-0 bg-transparent" @click="lineasTanda.push(lineaTandaVacia())">
                        Sumar grupo
                    </button>
                    <p data-testid="resumen-tanda-anual" class="text-sm text-color">{{ textoResumenTandaAnual }}</p>
                    <p v-if="errorTandaAnual" data-testid="error-tanda-anual" class="text-sm text-color">{{ errorTandaAnual }}</p>
                </div>

                <!-- Paciente -->
                <div>
                    <label class="font-heading font-semibold text-sm block mb-1.5 text-color"><i class="pi pi-user mr-1.5 text-primary"></i>Paciente</label>
                    <InputText data-testid="input-buscar-paciente" v-model="nuevo.pacienteBusqueda" @input="buscarPacientes" class="w-full" placeholder="Buscar por DNI o nombre..." />
                    <ul v-if="pacientes.length" class="border border-surface rounded-lg mt-1.5 max-h-40 overflow-y-auto bg-card shadow-lg">
                        <li v-for="p in pacientes" :key="p.id" class="px-3 py-2.5 hover:bg-highlight cursor-pointer transition-colors text-sm border-b border-surface last:border-0" @click="seleccionarPaciente(p)">
                            <span class="font-medium text-color">{{ p.apellido }} {{ p.nombre }}</span>
                            <span class="text-muted-color ml-1">DNI: {{ p.dni }}</span>
                        </li>
                    </ul>
                    <div v-if="nuevo.paciente" class="flex items-center gap-2 mt-2 px-3 py-1.5 rounded-lg bg-status-presente-bg text-status-presente-fg text-xs font-medium">
                        <i class="pi pi-check-circle"></i> {{ nuevo.paciente.apellido }} {{ nuevo.paciente.nombre }}
                    </div>
                    <div v-if="nuevo.paciente && ausenciasConteoNuevoTurno" class="flex flex-col gap-1.5 mt-2">
                        <div v-if="ausenciasConteoNuevoTurno.sin_aviso >= 3" class="flex items-center gap-2 px-3 py-2 rounded-lg bg-status-sin-aviso-bg text-status-sin-aviso-fg text-xs font-semibold border border-status-sin-aviso-border">
                            <i class="pi pi-exclamation-triangle text-sm"></i>
                            <span>¡Alerta! El paciente tiene {{ ausenciasConteoNuevoTurno.sin_aviso }} ausencias sin aviso.</span>
                        </div>
                        <div class="text-[11px] text-muted-color px-1">
                            Historial de ausencias: <strong class="text-color">{{ ausenciasConteoNuevoTurno.total }}</strong> total ( <span class="text-status-con-aviso-fg font-semibold">{{ ausenciasConteoNuevoTurno.con_aviso }} con aviso</span>,
                            <span class="text-status-sin-aviso-fg font-semibold">{{ ausenciasConteoNuevoTurno.sin_aviso }} sin aviso</span>)
                        </div>
                    </div>
                </div>

                <div class="grid grid-cols-2 gap-3">
                    <div>
                        <label class="font-heading font-semibold text-sm block mb-1.5 text-color"><i class="pi pi-comment mr-1.5 text-primary"></i>Motivo</label>
                        <InputText v-model="nuevo.motivo" class="w-full" />
                    </div>
                    <div>
                        <label class="font-heading font-semibold text-sm block mb-1.5 text-color"><i class="pi pi-clock mr-1.5 text-primary"></i>Duración (min)</label>
                        <InputText type="number" min="5" step="5" v-model.number="nuevo.duracion_minutos" class="w-full" />
                    </div>
                </div>

                <div>
                    <label class="font-heading font-semibold text-sm block mb-1.5 text-color"><i class="pi pi-align-left mr-1.5 text-primary"></i>Observaciones</label>
                    <Textarea v-model="nuevo.observaciones" rows="3" autoResize class="w-full" placeholder="Observaciones adicionales" />
                </div>
            </div>
            <template #footer>
                <Button label="Cancelar" text severity="secondary" class="!rounded-lg" @click="modalNuevoVisible = false" />
                <Button label="Guardar" icon="pi pi-check" :loading="guardandoNuevo" class="!rounded-lg !border-0 !text-primary-contrast" :style="{ backgroundColor: accentColor }" @click="crearTurno" />
            </template>
        </Dialog>

        <!-- Modal: Detalle turno -->
        <Dialog v-model:visible="detalleVisible" modal header="Detalle de turno" :style="{ width: '480px' }" :pt="{ header: { class: 'font-heading' } }">
            <div v-if="seleccionado" class="space-y-4">
                <div class="flex items-center gap-3 p-3 rounded-lg bg-highlight">
                    <div class="w-9 h-9 rounded-full flex items-center justify-center text-primary-contrast text-sm font-heading font-bold shrink-0" :style="{ backgroundColor: seleccionado.color || accentColor }">
                        {{ (seleccionado.paciente || '?')[0].toUpperCase() }}
                    </div>
                    <div>
                        <p class="font-semibold text-color m-0">{{ seleccionado.paciente }}</p>
                        <div class="flex flex-wrap items-center gap-x-2 text-xs text-muted-color">
                            <span>DNI: {{ seleccionado.dni || '-' }}</span>
                            <span v-if="seleccionado.cobertura">· Cobertura: {{ seleccionado.cobertura }}</span>
                            <span v-if="seleccionado.nro_certificado">· Nº Cobertura: {{ seleccionado.nro_certificado }}</span>
                        </div>
                    </div>
                </div>

                <div class="space-y-2 text-sm">
                    <p class="flex items-center gap-2 m-0">
                        <i class="pi pi-users text-primary"></i>
                        <span class="text-color">{{ seleccionado.grupo_nombre }}</span>
                    </p>
                    <p class="flex items-center gap-2 m-0">
                        <i class="pi pi-comment text-primary"></i>
                        <span class="text-color">{{ seleccionado.description || 'Sin motivo' }}</span>
                    </p>
                    <div v-if="seleccionado.observaciones" class="p-3 rounded-lg bg-subtle text-xs border border-surface">
                        <span class="font-semibold text-muted-color block mb-1"><i class="pi pi-align-left mr-1 text-primary"></i>Observaciones:</span>
                        <p class="text-color whitespace-pre-wrap m-0">{{ seleccionado.observaciones }}</p>
                    </div>

                    <div class="p-3 rounded-lg bg-subtle border border-surface space-y-2">
                        <span class="font-semibold text-muted-color text-xs block"><i class="pi pi-check-square mr-1 text-primary"></i>Asistencia del Paciente:</span>
                        <div v-if="seleccionado.editable" class="flex flex-wrap gap-2 pt-1">
                            <Button
                                label="Programado"
                                icon="pi pi-calendar"
                                :severity="seleccionado.estado_asistencia === 'programado' ? 'info' : 'secondary'"
                                :outlined="seleccionado.estado_asistencia !== 'programado'"
                                size="small"
                                class="!text-xs !py-1 !px-2.5 !rounded-lg"
                                :loading="guardandoAusencia"
                                @click="guardarAsistenciaDetalle('programado')"
                            />
                            <Button
                                label="Presente"
                                icon="pi pi-check"
                                :severity="seleccionado.estado_asistencia === 'presente' ? 'success' : 'secondary'"
                                :outlined="seleccionado.estado_asistencia !== 'presente'"
                                size="small"
                                class="!text-xs !py-1 !px-2.5 !rounded-lg"
                                :loading="guardandoAusencia"
                                @click="guardarAsistenciaDetalle('presente')"
                            />
                            <Button
                                label="Faltó con aviso"
                                icon="pi pi-envelope"
                                :severity="seleccionado.estado_asistencia === 'con_aviso' ? 'warning' : 'secondary'"
                                :outlined="seleccionado.estado_asistencia !== 'con_aviso'"
                                size="small"
                                class="!text-xs !py-1 !px-2.5 !rounded-lg"
                                :loading="guardandoAusencia"
                                @click="guardarAsistenciaDetalle('con_aviso')"
                            />
                            <Button
                                label="Faltó sin aviso"
                                icon="pi pi-times"
                                :severity="seleccionado.estado_asistencia === 'sin_aviso' ? 'danger' : 'secondary'"
                                :outlined="seleccionado.estado_asistencia !== 'sin_aviso'"
                                size="small"
                                class="!text-xs !py-1 !px-2.5 !rounded-lg"
                                :loading="guardandoAusencia"
                                @click="guardarAsistenciaDetalle('sin_aviso')"
                            />
                        </div>
                        <div v-if="ausenciasConteoDetalle" class="text-[11px] text-muted-color pt-1">
                            Historial: {{ ausenciasConteoDetalle.total }} ausencias ({{ ausenciasConteoDetalle.con_aviso }} con aviso, {{ ausenciasConteoDetalle.sin_aviso }} sin aviso)
                        </div>
                    </div>

                    <div class="pt-3 border-t border-surface text-xs text-muted-color">
                        <i class="pi pi-user-edit mr-1"></i>
                        <template v-if="seleccionado.creado_por_nombre">
                            Cargado por <span class="font-medium text-color">{{ seleccionado.creado_por_nombre }}</span>
                            <template v-if="seleccionado.creado_en"> el {{ fechaBonitaCompleta(seleccionado.creado_en) }}</template>
                        </template>
                        <template v-else>Sin registro de carga</template>
                    </div>
                </div>

                <div class="flex justify-between pt-4 border-t border-surface">
                    <div class="flex gap-2">
                        <Button v-if="seleccionado.editable" label="Editar" icon="pi pi-pencil" text severity="warning" class="!rounded-lg" @click="abrirEditar" />
                        <Button v-if="seleccionado.editable" label="Eliminar" icon="pi pi-trash" text severity="danger" :loading="preparandoBaja || eliminando" :disabled="preparandoBaja || eliminando" class="!rounded-lg" @click="pedirBaja" />
                    </div>
                    <Button label="Cerrar" text severity="secondary" class="!rounded-lg" @click="detalleVisible = false" />
                </div>
            </div>
        </Dialog>

        <!-- Modal: Editar turno -->
        <Dialog v-model:visible="modalEditarVisible" modal header="Editar turno" :style="{ width: '480px' }" :pt="{ header: { class: 'font-heading' } }">
            <div class="space-y-4">
                <div>
                    <label class="font-heading font-semibold text-sm block mb-1.5 text-color"><i class="pi pi-calendar mr-1.5 text-primary"></i>Fecha/hora</label>
                    <InputText type="datetime-local" v-model="edit.fecha_inicio" class="w-full" />
                </div>
                <div class="grid grid-cols-2 gap-3">
                    <div>
                        <label class="font-heading font-semibold text-sm block mb-1.5 text-color"><i class="pi pi-comment mr-1.5 text-primary"></i>Motivo</label>
                        <InputText v-model="edit.motivo" class="w-full" />
                    </div>
                    <div>
                        <label class="font-heading font-semibold text-sm block mb-1.5 text-color"><i class="pi pi-clock mr-1.5 text-primary"></i>Duración (min)</label>
                        <InputText type="number" min="5" step="5" v-model.number="edit.duracion_minutos" class="w-full" />
                    </div>
                </div>
                <div>
                    <label class="font-heading font-semibold text-sm block mb-1.5 text-color"><i class="pi pi-align-left mr-1.5 text-primary"></i>Observaciones</label>
                    <Textarea v-model="edit.observaciones" rows="3" autoResize class="w-full" placeholder="Observaciones adicionales" />
                </div>
            </div>
            <template #footer>
                <Button label="Cancelar" text severity="secondary" class="!rounded-lg" @click="modalEditarVisible = false" />
                <Button label="Guardar" icon="pi pi-check" :loading="guardandoEdit" class="!rounded-lg !border-0 !text-primary-contrast" :style="{ backgroundColor: accentColor }" @click="guardarEdicion" />
            </template>
        </Dialog>

        <Dialog v-model:visible="confirmacionBajaVisible" modal header="Eliminar turnos del grupo" :style="{ width: '420px' }">
            <p data-testid="confirmacion-baja" class="text-sm text-color">
                Se eliminan {{ confirmacionBaja?.cantidad }} turnos de {{ confirmacionBaja?.paciente }} en {{ confirmacionBaja?.grupo }}.
                Entran este turno y los que empiezan a esa hora o después.
            </p>
            <template #footer>
                <Button data-testid="btn-cancelar-baja" label="Cancelar" text severity="secondary" @click="confirmacionBaja = null" />
                <Button data-testid="btn-confirmar-baja" label="Eliminar" icon="pi pi-trash" severity="danger" :loading="eliminando" @click="confirmarBaja" />
            </template>
        </Dialog>
    </div>
</template>
