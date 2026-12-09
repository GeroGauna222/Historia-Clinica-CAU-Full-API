<script setup>
import { computed, onMounted, ref } from 'vue';
import Button from 'primevue/button';
import Dialog from 'primevue/dialog';
import AgendaHuecos from './AgendaHuecos.vue';
import atencionesService from '@/service/atencionesService';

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
const abierta = ref(false);
const seleccion = ref(null);
const huecos = ref([]);
const semanaAgenda = ref(lunesIso(new Date()));
const mostrandoAgenda = ref(false);
const aviso = ref('');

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
        ['Horario preferido', textoFecha(item.horario_preferido_inicio)]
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
    const respuesta = await atencionesService.listar();
    solicitudes.value = respuesta.data;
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
    const respuesta = await atencionesService.listarHuecos(seleccion.value.especialidad_codigo, semanaAgenda.value);
    huecos.value = respuesta.data;
    mostrandoAgenda.value = true;
}

async function moverSemana(dias) {
    const siguiente = fechaLocal(semanaAgenda.value);
    siguiente.setDate(siguiente.getDate() + dias);
    semanaAgenda.value = ymdFecha(siguiente);
    await mostrarHuecos();
}

async function agendar(horario) {
    const respuesta = await atencionesService.agendar(seleccion.value.id, horario);
    aviso.value = 'Turno creado y ligado a esta solicitud.';
    seleccion.value = { ...seleccion.value, estado: respuesta.data.estado, turno_id: respuesta.data.turno_id };
    mostrandoAgenda.value = false;
    await cargar();
}
</script>

<template>
    <div class="p-6 md:p-8">
        <div class="bg-card shadow-xl rounded-2xl p-6">
            <h1 class="text-3xl font-bold text-color mb-6">Solicitudes</h1>
            <table class="w-full">
                <thead>
                    <tr class="text-left text-muted-color">
                        <th class="p-3">Paciente</th>
                        <th class="p-3">DNI</th>
                        <th class="p-3">Especialidad</th>
                        <th class="p-3">Estado</th>
                    </tr>
                </thead>
                <tbody>
                    <tr v-for="item in solicitudes" :key="item.id" :data-testid="`fila-solicitud-${item.id}`" class="border-t border-surface cursor-pointer" @click="abrir(item)">
                        <td class="p-3">{{ item.apellido }} {{ item.nombre }}</td>
                        <td class="p-3">{{ item.dni }}</td>
                        <td class="p-3">{{ item.especialidad || 'Sin especialidad' }}</td>
                        <td class="p-3">{{ item.estado }}</td>
                    </tr>
                </tbody>
            </table>
        </div>

        <Dialog
            v-model:visible="abierta"
            modal
            header="Solicitud"
            :style="{ width: '44rem' }"
            :pt="{ mask: { style: 'backdrop-filter: blur(6px)' } }"
            data-testid="dialogo-solicitud"
        >
            <div v-if="seleccion" class="max-h-[70vh] overflow-y-auto flex flex-col gap-4 pr-1">
                <div>
                    <p class="font-bold text-color text-xl">{{ seleccion.apellido }} {{ seleccion.nombre }}</p>
                    <p class="text-muted-color">{{ seleccion.especialidad || 'Sin especialidad' }} · {{ seleccion.estado }}</p>
                </div>
                <dl class="grid grid-cols-1 sm:grid-cols-2 gap-3">
                    <div v-for="[etiqueta, valor] in ficha" :key="etiqueta">
                        <dt class="text-muted-color text-sm">{{ etiqueta }}</dt>
                        <dd class="text-color">{{ valor }}</dd>
                    </div>
                </dl>
                <div>
                    <h2 class="font-medium mb-2">Lo que cargó</h2>
                    <p v-if="respuestasVisibles.length === 0" class="text-muted-color">Todavía no completó el pedido de la especialidad.</p>
                    <dl v-else class="flex flex-col gap-3">
                        <div v-for="fila in respuestasVisibles" :key="fila.etiqueta">
                            <dt class="text-muted-color text-sm">{{ fila.etiqueta }}</dt>
                            <dd class="text-color whitespace-pre-wrap">{{ fila.valor }}</dd>
                        </div>
                    </dl>
                </div>
                <div v-if="seleccion.archivos?.length">
                    <h2 class="font-medium mb-2">Archivos</h2>
                    <div class="flex flex-col gap-2">
                        <Button
                            v-for="archivo in seleccion.archivos"
                            :key="archivo.id"
                            type="button"
                            severity="secondary"
                            outlined
                            icon="pi pi-download"
                            :label="`${ETIQUETAS_ARCHIVO[archivo.campo] || 'Archivo'} · ${archivo.nombre_original}`"
                            @click="descargar(archivo)"
                        />
                    </div>
                </div>
                <p v-if="aviso">{{ aviso }}</p>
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
                <Button data-testid="btn-agendar" type="button" label="Agendar" :disabled="!seleccion || !seleccion.especialidad_codigo" @click="mostrarHuecos" />
            </template>
        </Dialog>
    </div>
</template>
