<script setup>
import { computed, nextTick, ref } from 'vue';
import Button from 'primevue/button';
import Checkbox from 'primevue/checkbox';
import InputText from 'primevue/inputtext';
import Select from 'primevue/select';
import Textarea from 'primevue/textarea';
import AgendaHuecos from './AgendaHuecos.vue';
import atencionesService from '@/service/atencionesService';

const props = defineProps({
    inicioPaso: { type: String, default: 'dni' },
    inicioEspecialidad: { type: String, default: '' }
});

const ETIQUETAS = {
    nombre: 'Nombre',
    apellido: 'Apellido',
    fecha_nacimiento: 'Fecha de nacimiento',
    sexo: 'Sexo',
    celular: 'Celular',
    telefono_o_celular: 'Teléfono o celular',
    email: 'Mail',
    direccion: 'Domicilio',
    codigo_postal: 'Código postal',
    cobertura: 'Obra social',
    nro_certificado: 'Número de cobertura'
};

const paso = ref(props.inicioPaso);
const dni = ref('');
const nombre = ref('');
const apellido = ref('');
const faltantes = ref([]);
const datos = ref({});
const token = ref('');
const solicitudId = ref(null);
const especialidades = ref([]);
const codigo = ref(props.inicioEspecialidad);
const ordenMedica = ref('');
const motivo = ref('');
const estudios = ref([]);
const otroEstudio = ref('');
const ordenDerivacion = ref('');
const textos = ref({
    experiencia_deportiva: '',
    lesiones_pasadas: '',
    frecuencia_entrenamiento: '',
    tipo_entrenamiento: '',
    detalles: ''
});
const estadoActual = ref('');
const archivoOrden = ref(null);
const archivoComplementarios = ref(null);
const huecos = ref([]);
const hueco = ref('');
const cargandoHuecos = ref(false);
const errorHuecos = ref('');
const enviando = ref(false);
const tituloConfirmacion = ref(null);
const semana = ref(lunesDe(new Date()));
const error = ref('');
const sexos = [
    { label: 'Masculino', value: 'Masculino' },
    { label: 'Femenino', value: 'Femenino' },
    { label: 'Otro', value: 'Otro' }
];
const estados = [
    { label: 'Con dolor o molestia', value: 'con_dolor' },
    { label: 'Compitiendo con dolor o molestia', value: 'compitiendo_con_dolor' },
    { label: 'En proceso de rehabilitación', value: 'rehabilitacion' },
    { label: 'Condición óptima', value: 'condicion_optima' }
];
const opcionesEstudio = [
    { value: 'marcha_baropodometria_plantillas', label: 'Análisis de marcha + baropodometría + plantillas' },
    { value: 'evaluacion_deportiva', label: 'Evaluación deportiva' },
    { value: 'otro', label: 'Otro' }
];

const esMotivo = computed(() =>
    ['traumatologia', 'clinica_medica', 'cardiologia_manana', 'cardiologia_tarde', 'fisiatria', 'neuropediatria', 'ginecologia', 'oftalmologia'].includes(codigo.value)
);
const esOrdenSimple = computed(() => ['kinesiologia', 'plantillas'].includes(codigo.value));
const esRpg = computed(() => codigo.value === 'rpg');
const esBiomecanica = computed(() => codigo.value === 'biomecanica');
const puedeEnviar = computed(() => {
    if (esMotivo.value) return motivo.value.trim().length > 0;
    if (esOrdenSimple.value) {
        if (ordenMedica.value === 'no') return true;
        return ordenMedica.value === 'si' && archivoOrden.value;
    }
    if (esRpg.value) {
        if (ordenMedica.value === 'si') return Boolean(archivoOrden.value);
        if (ordenMedica.value === 'no') return motivo.value.trim().length > 0;
        return false;
    }
    if (esBiomecanica.value) {
        if (!estudios.value.length) return false;
        if (estudios.value.includes('otro') && !otroEstudio.value.trim()) return false;
        if (ordenDerivacion.value === 'si' && !archivoOrden.value) return false;
        if (!ordenDerivacion.value) return false;
        return ['experiencia_deportiva', 'lesiones_pasadas', 'frecuencia_entrenamiento', 'tipo_entrenamiento'].every((campo) => textos.value[campo].trim()) && Boolean(estadoActual.value);
    }
    return false;
});
const puedeSemanaSiguiente = computed(() => {
    const siguiente = new Date(semana.value);
    siguiente.setDate(siguiente.getDate() + 7);
    const limite = new Date();
    limite.setDate(limite.getDate() + 28);
    return siguiente <= limite;
});
const esSemanaActual = computed(() => ymd(semana.value) === ymd(lunesDe(new Date())));

function valorCampo(valor) {
    if (valor instanceof Date && !Number.isNaN(valor.getTime())) {
        const mes = String(valor.getMonth() + 1).padStart(2, '0');
        const dia = String(valor.getDate()).padStart(2, '0');
        return `${valor.getFullYear()}-${mes}-${dia}`;
    }
    return valor == null ? '' : String(valor);
}

function elegirArchivo(evento, destino) {
    const archivo = evento.target.files?.[0] || null;
    if (destino === 'orden') archivoOrden.value = archivo;
    else archivoComplementarios.value = archivo;
}

function lunesDe(fecha) {
    const copia = new Date(fecha);
    const dia = (copia.getDay() + 6) % 7;
    copia.setDate(copia.getDate() - dia);
    copia.setHours(0, 0, 0, 0);
    return copia;
}

function ymd(fecha) {
    const mes = String(fecha.getMonth() + 1).padStart(2, '0');
    const dia = String(fecha.getDate()).padStart(2, '0');
    return `${fecha.getFullYear()}-${mes}-${dia}`;
}

async function continuarDni() {
    error.value = '';
    const limpio = dni.value.replace(/\D/g, '');
    if (limpio.length < 7) {
        error.value = 'Ingresá un DNI.';
        return;
    }
    const consulta = await atencionesService.consultarDni(limpio);
    nombre.value = consulta.data.nombre || '';
    apellido.value = consulta.data.apellido || '';
    faltantes.value = consulta.data.faltantes || [];
    if (consulta.data.existe && faltantes.value.length === 0) {
        await confirmar({ dni: limpio });
        return;
    }
    paso.value = 'datos';
}

async function confirmar(payload) {
    const respuesta = await atencionesService.confirmarIdentidad(payload);
    token.value = respuesta.data.visita_token;
    solicitudId.value = respuesta.data.solicitud_id;
    nombre.value = respuesta.data.nombre;
    apellido.value = respuesta.data.apellido;
    const lista = await atencionesService.listarEspecialidades(token.value);
    especialidades.value = lista.data;
    paso.value = 'especialidad';
}

async function guardarDatos() {
    const payload = { dni: dni.value.replace(/\D/g, '') };
    for (const campo of faltantes.value) {
        payload[campo] = valorCampo(datos.value[campo]);
    }
    if (faltantes.value.some((campo) => !String(payload[campo]).trim())) {
        error.value = 'Completá los datos que faltan.';
        return;
    }
    try {
        await confirmar(payload);
    } catch (fallo) {
        error.value = fallo.response?.data?.error || 'No se pudo guardar los datos.';
    }
}

async function elegirEspecialidad(item) {
    codigo.value = item.codigo;
    hueco.value = '';
    semana.value = lunesDe(new Date());
    error.value = '';
    paso.value = 'pedido';
    await cargarHuecos();
}

async function cargarHuecos() {
    cargandoHuecos.value = true;
    errorHuecos.value = '';
    huecos.value = [];
    try {
        const respuesta = await atencionesService.listarHuecos(codigo.value, ymd(semana.value), token.value);
        huecos.value = respuesta.data;
    } catch {
        errorHuecos.value = 'No se pudieron cargar los horarios.';
    } finally {
        cargandoHuecos.value = false;
    }
}

async function moverSemana(dias) {
    const siguiente = new Date(semana.value);
    siguiente.setDate(siguiente.getDate() + dias);
    semana.value = siguiente;
    await cargarHuecos();
}

function armarRespuestas() {
    const base = hueco.value ? { horario_inicio: hueco.value } : {};
    if (esMotivo.value) return { ...base, motivo: motivo.value.trim() };
    if (esOrdenSimple.value || esRpg.value) {
        const respuestas = { ...base, orden_medica: ordenMedica.value };
        if (esRpg.value && ordenMedica.value === 'no') respuestas.motivo = motivo.value.trim();
        return respuestas;
    }
    return {
        ...base,
        estudios: estudios.value,
        otro_estudio: otroEstudio.value.trim(),
        orden_derivacion: ordenDerivacion.value,
        ...textos.value,
        estado_actual: estadoActual.value
    };
}

async function enviar() {
    if (!puedeEnviar.value || enviando.value) return;
    error.value = '';
    const horarioPreferido = hueco.value;
    const form = new FormData();
    form.append('especialidad_codigo', codigo.value);
    form.append('respuestas', JSON.stringify(armarRespuestas()));
    if (archivoOrden.value) form.append(esBiomecanica.value ? 'orden_derivacion' : 'orden', archivoOrden.value);
    if (archivoComplementarios.value) form.append('estudios_complementarios', archivoComplementarios.value);
    enviando.value = true;
    try {
        await atencionesService.enviar(solicitudId.value, form, token.value);
        paso.value = 'lista';
        await nextTick();
        tituloConfirmacion.value?.focus();
    } catch (fallo) {
        if (horarioPreferido && fallo.response?.status === 409 && fallo.response.data?.error === 'El horario elegido ya no está disponible') {
            error.value = 'Ese horario se ocupó. Elegí otro o enviá la solicitud sin preferencia.';
            if (hueco.value === horarioPreferido) hueco.value = '';
            await cargarHuecos();
            return;
        }
        error.value = fallo.response?.data?.error || 'No se pudo enviar la solicitud.';
    } finally {
        enviando.value = false;
    }
}

async function otraEspecialidad() {
    const respuesta = await atencionesService.confirmarIdentidad({ dni: dni.value.replace(/\D/g, '') });
    token.value = respuesta.data.visita_token;
    solicitudId.value = respuesta.data.solicitud_id;
    codigo.value = '';
    hueco.value = '';
    paso.value = 'especialidad';
}

function cerrar() {
    token.value = '';
    solicitudId.value = null;
    paso.value = 'dni';
    dni.value = '';
}
</script>

<template>
    <div class="bg-ground min-h-screen text-color">
        <div class="max-w-xl mx-auto p-6">
            <div v-if="paso === 'dni'" class="bg-card border border-surface shadow-xl rounded-2xl p-6 flex flex-col gap-4">
                <div>
                    <h1 class="text-3xl font-medium">Pedí un turno</h1>
                    <p class="text-muted-color mt-1">Empezá con tu DNI.</p>
                </div>
                <div class="flex flex-col gap-2">
                    <label class="font-medium" for="dni">DNI</label>
                    <InputText id="dni" data-testid="input-dni" v-model="dni" inputmode="numeric" fluid />
                </div>
                <p v-if="error" class="text-status-sin-aviso-fg">{{ error }}</p>
                <Button data-testid="btn-continuar" label="Continuar" @click="continuarDni" />
            </div>

            <div v-else-if="paso === 'datos'" class="bg-card border border-surface shadow-xl rounded-2xl p-6 flex flex-col gap-4">
                <h1 class="text-3xl font-medium">{{ nombre ? `${nombre} ${apellido}` : 'Completá tus datos' }}</h1>
                <div v-for="campo in faltantes" :key="campo" class="flex flex-col gap-2">
                    <label class="font-medium" :for="`dato-${campo}`">{{ ETIQUETAS[campo] || campo }}</label>
                    <Select
                        v-if="campo === 'sexo'"
                        :inputId="`dato-${campo}`"
                        v-model="datos[campo]"
                        :options="sexos"
                        optionLabel="label"
                        optionValue="value"
                        placeholder="Elegí una opción"
                        fluid
                    />
                    <InputText v-else-if="campo === 'fecha_nacimiento'" :id="`dato-${campo}`" v-model="datos[campo]" type="date" fluid />
                    <InputText v-else :id="`dato-${campo}`" v-model="datos[campo]" :type="campo === 'email' ? 'email' : 'text'" fluid />
                </div>
                <p v-if="error" class="text-status-sin-aviso-fg">{{ error }}</p>
                <Button label="Confirmar identidad" @click="guardarDatos" />
            </div>

            <div v-else-if="paso === 'especialidad'" class="flex flex-col gap-4">
                <div>
                    <h1 class="text-3xl font-medium">{{ nombre }} {{ apellido }}</h1>
                    <h2 class="text-xl text-muted-color mt-1">Elegí una especialidad</h2>
                </div>
                <button
                    v-for="item in especialidades"
                    :key="item.codigo"
                    class="w-full text-left border border-surface rounded-xl p-4 bg-card shadow-sm hover:border-primary"
                    type="button"
                    @click="elegirEspecialidad(item)"
                >
                    <strong class="block">{{ item.nombre }}</strong>
                    <span class="block text-muted-color mt-1">{{ item.destino }}</span>
                </button>
                <Button label="Cerrar visita" severity="secondary" outlined @click="cerrar" />
            </div>

            <div v-else-if="paso === 'pedido'" class="bg-card border border-surface shadow-xl rounded-2xl p-6 flex flex-col gap-4">
                <h1 class="text-3xl font-medium">Datos de la especialidad</h1>
                <div v-if="esMotivo || (esRpg && ordenMedica === 'no')" class="flex flex-col gap-2">
                    <label class="font-medium" for="motivo">Motivo</label>
                    <Textarea id="motivo" v-model="motivo" data-testid="motivo" rows="4" autoResize fluid />
                </div>
                <div v-if="esOrdenSimple || esRpg" class="flex flex-col gap-3">
                    <span class="font-medium">Orden médica</span>
                    <div class="flex flex-wrap gap-2">
                        <Button data-testid="orden-si" type="button" label="Sí, tengo orden" :outlined="ordenMedica !== 'si'" @click="ordenMedica = 'si'" />
                        <Button data-testid="orden-no" type="button" label="No" :outlined="ordenMedica !== 'no'" @click="ordenMedica = 'no'" />
                    </div>
                    <label v-if="ordenMedica === 'si'" class="inline-flex items-center gap-2 border border-surface rounded-lg px-3 py-2 cursor-pointer w-fit">
                        <i class="pi pi-paperclip" />
                        <span>{{ archivoOrden ? archivoOrden.name : 'Adjuntar PDF o imagen' }}</span>
                        <input class="sr-only" type="file" accept="image/*,.pdf" @change="elegirArchivo($event, 'orden')" />
                    </label>
                </div>
                <div v-if="esBiomecanica" class="flex flex-col gap-3">
                    <p class="bg-status-con-aviso-bg text-status-con-aviso-fg border border-status-con-aviso-border rounded-lg p-3">
                        Asistí con ropa deportiva y con todos los calzados deportivos y de uso cotidiano para el día del estudio.
                    </p>
                    <span class="font-medium">Estudios</span>
                    <div v-for="opcion in opcionesEstudio" :key="opcion.value" class="flex items-center gap-2">
                        <Checkbox v-model="estudios" :inputId="`estudio-${opcion.value}`" :value="opcion.value" />
                        <label :for="`estudio-${opcion.value}`">{{ opcion.label }}</label>
                    </div>
                    <InputText v-if="estudios.includes('otro')" v-model="otroEstudio" placeholder="Cuál" fluid />
                    <span class="font-medium">Orden de derivación</span>
                    <div class="flex flex-wrap gap-2">
                        <Button type="button" label="Con orden" :outlined="ordenDerivacion !== 'si'" @click="ordenDerivacion = 'si'" />
                        <Button type="button" label="Sin orden" :outlined="ordenDerivacion !== 'no'" @click="ordenDerivacion = 'no'" />
                    </div>
                    <label v-if="ordenDerivacion === 'si'" class="inline-flex items-center gap-2 border border-surface rounded-lg px-3 py-2 cursor-pointer w-fit">
                        <i class="pi pi-paperclip" />
                        <span>{{ archivoOrden ? archivoOrden.name : 'Adjuntar orden de derivación' }}</span>
                        <input class="sr-only" type="file" accept="image/*,.pdf" @change="elegirArchivo($event, 'orden')" />
                    </label>
                    <label class="inline-flex items-center gap-2 border border-surface rounded-lg px-3 py-2 cursor-pointer w-fit">
                        <i class="pi pi-paperclip" />
                        <span>{{ archivoComplementarios ? archivoComplementarios.name : 'Estudios complementarios (opcional)' }}</span>
                        <input class="sr-only" type="file" accept="image/*,.pdf" @change="elegirArchivo($event, 'complementarios')" />
                    </label>
                    <InputText v-model="textos.experiencia_deportiva" placeholder="Experiencia deportiva" fluid />
                    <InputText v-model="textos.lesiones_pasadas" placeholder="Lesiones pasadas" fluid />
                    <InputText v-model="textos.frecuencia_entrenamiento" placeholder="Frecuencia de entrenamiento" fluid />
                    <InputText v-model="textos.tipo_entrenamiento" placeholder="Actividad actual" fluid />
                    <Select v-model="estadoActual" :options="estados" optionLabel="label" optionValue="value" placeholder="Estado actual" fluid />
                    <Textarea v-model="textos.detalles" rows="3" autoResize placeholder="Detalles" fluid />
                </div>
                <AgendaHuecos
                    v-model="hueco"
                    :huecos="huecos"
                    :semana="ymd(semana)"
                    :cargando="cargandoHuecos"
                    :error-carga="errorHuecos"
                    :puede-anterior="!esSemanaActual"
                    :puede-siguiente="puedeSemanaSiguiente"
                    permite-sin-preferencia
                    @anterior="moverSemana(-7)"
                    @siguiente="moverSemana(7)"
                />
                <p v-if="hueco" class="text-sm text-muted-color">El horario elegido queda sujeto a disponibilidad.</p>
                <p v-if="error" class="text-status-sin-aviso-fg" role="alert">{{ error }}</p>
                <Button data-testid="btn-enviar" label="Enviar solicitud" :disabled="!puedeEnviar" :loading="enviando" @click="enviar" />
            </div>

            <div v-else class="bg-card border border-surface shadow-xl rounded-2xl p-6 flex flex-col gap-4">
                <h1 ref="tituloConfirmacion" tabindex="-1" class="text-2xl font-semibold">Solicitud enviada</h1>
                <p class="text-muted-color">
                    Gracias por confiar en nosotros. Nos comunicaremos a la brevedad para avanzar con su turno. Esté atento, por favor, a su correo electrónico y WhatsApp.
                </p>
                <div class="flex flex-wrap gap-2">
                    <Button label="Pedir otra especialidad" @click="otraEspecialidad" />
                    <Button label="Cerrar visita" severity="secondary" outlined @click="cerrar" />
                </div>
            </div>
        </div>
    </div>
</template>
