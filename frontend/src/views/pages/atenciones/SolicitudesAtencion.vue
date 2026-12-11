<script setup>
import { computed, onMounted, ref } from 'vue';
import Button from 'primevue/button';
import Dialog from 'primevue/dialog';
import Tag from 'primevue/tag';
import EmptyState from '@/components/ui/EmptyState.vue';
import PageHeader from '@/components/ui/PageHeader.vue';
import AgendaHuecos from './AgendaHuecos.vue';
import atencionesService from '@/service/atencionesService';

const ESTADOS_SOLICITUD = {
    pendiente: { etiqueta: 'Pendiente', color: 'warn' },
    contactada: { etiqueta: 'Contactada', color: 'info' },
    agendada: { etiqueta: 'Agendada', color: 'success' },
    descartada: { etiqueta: 'Descartada', color: 'danger' }
};

const ETIQUETAS_RESPUESTA = {
    motivo: 'Motivo',
    orden_medica: 'Orden médica',
    orden_derivacion: 'Orden de derivación',
    estudios: 'Estudios',
    otro_estudio: 'Otro estudio',
    experiencia_deportiva: 'Experiencia deportiva',
    lesiones_pasadas: 'Lesiones pasadas',
    frecuencia_entrenamiento: 'Frecuencia de entrenamiento',
    tipo_entrenamiento: 'Tipo de entrenamiento',
    estado_actual: 'Estado actual',
    detalles: 'Detalles',
    horario_inicio: 'Horario elegido'
};
const ETIQUETAS_ESTADO = {
    con_dolor: 'Con dolor o molestia',
    compitiendo_con_dolor: 'Compitiendo con dolor o molestia',
    rehabilitacion: 'En proceso de rehabilitación',
    condicion_optima: 'Condición óptima'
};
const ETIQUETAS_ESTUDIO = {
    marcha_baropodometria_plantillas: 'Análisis de marcha + baropodometría + plantillas',
    evaluacion_deportiva: 'Evaluación deportiva',
    otro: 'Otro'
};
const ETIQUETAS_ARCHIVO = {
    orden: 'Orden médica',
    orden_derivacion: 'Orden de derivación',
    estudios_complementarios: 'Estudios complementarios'
};

const solicitudes = ref([]);
const cargando = ref(true);
const errorCarga = ref('');
const abierta = ref(false);
const seleccion = ref(null);
const huecos = ref([]);
const semanaAgenda = ref(lunesIso(new Date()));
const mostrandoAgenda = ref(false);
const aviso = ref('');
const errorAgenda = ref('');
const agendando = ref(false);
const puedeAgendar = computed(() => Boolean(seleccion.value?.especialidad_codigo && ['pendiente', 'contactada'].includes(seleccion.value.estado)));

const ficha = computed(() => {
    const item = seleccion.value;
    if (!item) return [];
    return [
        ['DNI', item.dni],
        ['Historia clínica', item.nro_hc],
        ['Teléfono', item.telefono],
        ['Celular', item.celular],
        ['Mail', item.email],
        ['Domicilio', [item.direccion, item.codigo_postal].filter(Boolean).join(' · ')],
        ['Obra social', item.cobertura],
        ['Número de cobertura', item.nro_certificado],
        ['Destino', item.destino],
        ['Horario preferido', item.especialidad_codigo ? textoFecha(item.horario_preferido_inicio) || 'Sin preferencia de horario' : '']
    ].filter(([, valor]) => valor);
});

const respuestasVisibles = computed(() => {
    const respuestas = seleccion.value?.respuestas;
    if (!respuestas || typeof respuestas !== 'object') return [];
    return Object.entries(respuestas)
        .filter(([, valor]) => valor !== null && valor !== '' && !(Array.isArray(valor) && valor.length === 0))
        .map(([clave, valor]) => ({ etiqueta: ETIQUETAS_RESPUESTA[clave] || clave, valor: textoRespuesta(clave, valor) }));
});

onMounted(cargar);

function textoFecha(valor) {
    if (!valor) return '';
    const fecha = new Date(String(valor).replace(' ', 'T'));
    if (Number.isNaN(fecha.getTime())) return String(valor);
    return new Intl.DateTimeFormat('es-AR', {
        weekday: 'short',
        day: '2-digit',
        month: 'short',
        hour: '2-digit',
        minute: '2-digit'
    }).format(fecha);
}

function textoRespuesta(clave, valor) {
    if (clave === 'horario_inicio') return textoFecha(valor);
    if (clave === 'orden_medica' || clave === 'orden_derivacion') return valor === 'si' ? 'Sí' : 'No';
    if (clave === 'estado_actual') return ETIQUETAS_ESTADO[valor] || valor;
    if (clave === 'estudios' && Array.isArray(valor)) return valor.map((item) => ETIQUETAS_ESTUDIO[item] || item).join(', ');
    if (Array.isArray(valor)) return valor.join(', ');
    return String(valor);
}

async function descargar(archivo) {
    const respuesta = await atencionesService.descargarArchivo(archivo.id);
    const url = URL.createObjectURL(respuesta.data);
    const enlace = document.createElement('a');
    enlace.href = url;
    enlace.download = archivo.nombre_original || 'archivo';
    enlace.click();
    URL.revokeObjectURL(url);
}

async function cargar() {
    errorCarga.value = '';
    try {
        const respuesta = await atencionesService.listar();
        solicitudes.value = respuesta.data;
    } catch {
        errorCarga.value = 'No se pudieron cargar las solicitudes.';
    } finally {
        cargando.value = false;
    }
}

const puedeSemanaAnterior = computed(() => semanaAgenda.value > lunesIso(new Date()));
const puedeSemanaSiguiente = computed(() => {
    const siguiente = fechaLocal(semanaAgenda.value);
    siguiente.setDate(siguiente.getDate() + 7);
    const limite = new Date();
    limite.setDate(limite.getDate() + 28);
    return siguiente <= limite;
});

function lunesIso(fecha) {
    const copia = new Date(fecha);
    const dia = (copia.getDay() + 6) % 7;
    copia.setDate(copia.getDate() - dia);
    return ymdFecha(copia);
}

function fechaLocal(iso) {
    const [anio, mes, dia] = iso.split('-').map(Number);
    return new Date(anio, mes - 1, dia);
}

function ymdFecha(fecha) {
    const mes = String(fecha.getMonth() + 1).padStart(2, '0');
    const dia = String(fecha.getDate()).padStart(2, '0');
    return `${fecha.getFullYear()}-${mes}-${dia}`;
}

function abrir(item) {
    seleccion.value = item;
    mostrandoAgenda.value = false;
    semanaAgenda.value = lunesIso(new Date());
    aviso.value = '';
    errorAgenda.value = '';
    abierta.value = true;
}

async function contactar() {
    const respuesta = await atencionesService.contactar(seleccion.value.id);
    aviso.value = 'Quedó contactada. No se creó un turno.';
    seleccion.value = { ...seleccion.value, estado: respuesta.data.estado };
    await cargar();
}

async function descartar() {
    const respuesta = await atencionesService.descartar(seleccion.value.id);
    seleccion.value = { ...seleccion.value, estado: respuesta.data.estado };
    await cargar();
}

async function mostrarHuecos() {
    huecos.value = [];
    try {
        const respuesta = await atencionesService.listarHuecos(seleccion.value.especialidad_codigo, semanaAgenda.value);
        huecos.value = respuesta.data;
        mostrandoAgenda.value = true;
    } catch {
        errorAgenda.value = 'No se pudieron actualizar los horarios.';
    }
}

async function moverSemana(dias) {
    const siguiente = fechaLocal(semanaAgenda.value);
    siguiente.setDate(siguiente.getDate() + dias);
    semanaAgenda.value = ymdFecha(siguiente);
    await mostrarHuecos();
}

async function agendar(horario) {
    if (agendando.value || !puedeAgendar.value) return;
    const id = seleccion.value.id;
    agendando.value = true;
    errorAgenda.value = '';
    try {
        const respuesta = await atencionesService.agendar(id, horario);
        if (seleccion.value?.id === id) {
            aviso.value = 'Turno creado y ligado a esta solicitud.';
            seleccion.value = { ...seleccion.value, ...respuesta.data };
            mostrandoAgenda.value = false;
        }
        await cargar();
    } catch (fallo) {
        if (seleccion.value?.id !== id) return;
        errorAgenda.value = fallo.response?.data?.error || 'No se pudo agendar la solicitud.';
        if (fallo.response?.status === 409) {
            await cargar();
            if (seleccion.value?.id !== id) return;
            seleccion.value = solicitudes.value.find((item) => item.id === id) || seleccion.value;
            if (puedeAgendar.value) await mostrarHuecos();
            else mostrandoAgenda.value = false;
        }
    } finally {
        agendando.value = false;
    }
}
</script>

<template>
    <div class="p-3 sm:p-6 md:p-8">
        <PageHeader title="Solicitudes de atención" />
        <div class="overflow-hidden rounded-xl border border-surface bg-card">
            <p v-if="cargando" class="p-4 text-sm text-muted-color" role="status">Cargando solicitudes…</p>
            <p v-if="errorCarga" class="p-4 text-sm text-status-sin-aviso-fg" role="alert">{{ errorCarga }}</p>
            <table v-if="solicitudes.length" class="w-full text-sm">
                <thead class="border-b border-surface bg-ground text-left text-muted-color">
                    <tr>
                        <th scope="col" class="px-3 py-3 font-semibold sm:px-5">Paciente</th>
                        <th scope="col" class="hidden px-4 py-3 font-semibold sm:table-cell">DNI</th>
                        <th scope="col" class="hidden px-4 py-3 font-semibold sm:table-cell">Especialidad</th>
                        <th scope="col" class="px-3 py-3 font-semibold sm:px-5">Estado</th>
                    </tr>
                </thead>
                <tbody class="divide-y divide-line">
                    <tr
                        v-for="item in solicitudes"
                        :key="item.id"
                        :data-testid="`fila-solicitud-${item.id}`"
                        class="cursor-pointer transition-colors hover:bg-ground focus-within:bg-ground motion-reduce:transition-none"
                        @click="abrir(item)"
                    >
                        <th scope="row" class="px-3 py-3 text-left sm:px-5">
                            <button
                                type="button"
                                class="inline-flex min-h-8 items-center gap-2 rounded px-1 text-left font-semibold text-color hover:text-primary focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary"
                                @click.stop="abrir(item)"
                            >
                                <span class="[overflow-wrap:anywhere]">{{ item.apellido }} {{ item.nombre }}</span>
                                <i class="pi pi-chevron-right text-xs text-muted-color" aria-hidden="true" />
                            </button>
                            <span class="block px-1 text-xs font-normal text-muted-color [overflow-wrap:anywhere] sm:hidden">
                                {{ item.dni }} · {{ item.especialidad || 'Sin especialidad' }}
                            </span>
                        </th>
                        <td class="hidden px-4 py-3 tabular-nums text-muted-color sm:table-cell">{{ item.dni }}</td>
                        <td class="hidden px-4 py-3 text-color [overflow-wrap:anywhere] sm:table-cell">{{ item.especialidad || 'Sin especialidad' }}</td>
                        <td class="px-3 py-3 sm:px-5">
                            <Tag
                                :value="ESTADOS_SOLICITUD[item.estado]?.etiqueta || item.estado"
                                :severity="ESTADOS_SOLICITUD[item.estado]?.color || 'secondary'"
                                rounded
                            />
                        </td>
                    </tr>
                </tbody>
            </table>
            <EmptyState v-else-if="!cargando && !errorCarga" title="Todavía no hay solicitudes" />
        </div>

        <Dialog
            v-model:visible="abierta"
            modal
            header="Detalle de la solicitud"
            :style="{ width: '46rem', maxWidth: 'calc(100vw - 2rem)', maxHeight: 'calc(100dvh - 2rem)' }"
            :pt="{ mask: { style: 'backdrop-filter: blur(6px)' }, content: { class: 'min-h-0 overscroll-contain' }, footer: { class: 'flex-wrap gap-2' } }"
            data-testid="dialogo-solicitud"
        >
            <div v-if="seleccion" class="flex flex-col gap-5">
                <div class="flex flex-wrap items-start justify-between gap-x-4 gap-y-3 rounded-xl border border-surface bg-ground p-4">
                    <div class="flex min-w-0 items-center gap-3">
                        <span class="flex size-10 shrink-0 items-center justify-center rounded-lg bg-primary/10 text-primary" aria-hidden="true">
                            <i class="pi pi-user" />
                        </span>
                        <div class="min-w-0 [overflow-wrap:anywhere]">
                            <p class="text-xl font-semibold leading-tight text-color">{{ seleccion.apellido }} {{ seleccion.nombre }}</p>
                            <p class="mt-1 text-sm text-muted-color">{{ seleccion.especialidad || 'Sin especialidad' }}</p>
                        </div>
                    </div>
                    <Tag
                        :value="ESTADOS_SOLICITUD[seleccion.estado]?.etiqueta || seleccion.estado"
                        :severity="ESTADOS_SOLICITUD[seleccion.estado]?.color || 'secondary'"
                        rounded
                    />
                </div>
                <section v-if="ficha.length">
                    <h2 class="mb-2 text-sm font-semibold text-color">Ficha del paciente</h2>
                    <dl class="grid grid-cols-1 gap-x-4 gap-y-3 rounded-xl border border-surface p-3 sm:grid-cols-2 sm:p-4">
                        <div v-for="[etiqueta, valor] in ficha" :key="etiqueta" class="min-w-0">
                            <dt class="text-xs text-muted-color">{{ etiqueta }}</dt>
                            <dd class="mt-0.5 text-sm font-medium text-color [overflow-wrap:anywhere]">{{ valor }}</dd>
                        </div>
                    </dl>
                </section>
                <section>
                    <h2 class="mb-2 text-sm font-semibold text-color">Datos cargados</h2>
                    <p v-if="respuestasVisibles.length === 0" class="rounded-lg bg-ground p-3 text-sm text-muted-color">Todavía no completó el pedido de la especialidad.</p>
                    <dl v-else class="divide-y divide-line rounded-xl border border-surface bg-ground px-3 sm:px-4">
                        <div v-for="fila in respuestasVisibles" :key="fila.etiqueta" class="grid grid-cols-1 gap-1 py-2.5 sm:grid-cols-[minmax(8rem,1fr)_minmax(0,2fr)] sm:gap-4">
                            <dt class="text-sm text-muted-color">{{ fila.etiqueta }}</dt>
                            <dd class="whitespace-pre-wrap text-sm text-color [overflow-wrap:anywhere]">{{ fila.valor }}</dd>
                        </div>
                    </dl>
                </section>
                <section v-if="seleccion.archivos?.length">
                    <h2 class="mb-2 text-sm font-semibold text-color">Archivos adjuntos</h2>
                    <div class="grid gap-2 sm:grid-cols-2">
                        <Button
                            v-for="archivo in seleccion.archivos"
                            :key="archivo.id"
                            type="button"
                            severity="secondary"
                            outlined
                            class="min-w-0"
                            @click="descargar(archivo)"
                        >
                            <i class="pi pi-download shrink-0" aria-hidden="true" />
                            <span class="min-w-0 text-left leading-snug [overflow-wrap:anywhere]">
                                {{ ETIQUETAS_ARCHIVO[archivo.campo] || 'Archivo' }} · {{ archivo.nombre_original }}
                            </span>
                        </Button>
                    </div>
                </section>
                <p v-if="aviso" class="rounded-lg border border-status-presente-border bg-status-presente-bg p-3 text-sm text-status-presente-fg" role="status">{{ aviso }}</p>
                <p v-if="errorAgenda" class="rounded-lg border border-status-sin-aviso-border bg-status-sin-aviso-bg p-3 text-sm text-status-sin-aviso-fg" role="alert">
                    {{ errorAgenda }}
                </p>
                <AgendaHuecos
                    v-if="mostrandoAgenda"
                    :huecos="huecos"
                    :semana="semanaAgenda"
                    :puede-anterior="puedeSemanaAnterior"
                    :puede-siguiente="puedeSemanaSiguiente"
                    @anterior="moverSemana(-7)"
                    @siguiente="moverSemana(7)"
                    @update:model-value="agendar"
                />
            </div>
            <template #footer>
                <Button type="button" label="Contactar" severity="secondary" outlined :disabled="!seleccion || seleccion.estado !== 'pendiente'" @click="contactar" />
                <Button type="button" label="Descartar" severity="danger" outlined :disabled="!seleccion || !['pendiente', 'contactada'].includes(seleccion.estado)" @click="descartar" />
                <Button data-testid="btn-agendar" type="button" label="Agendar" :disabled="!puedeAgendar || agendando" @click="mostrarHuecos" />
            </template>
        </Dialog>
    </div>
</template>
