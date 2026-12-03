<script setup>
import { computed, ref } from 'vue';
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
const semana = ref(lunesDe(new Date()));
const error = ref('');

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
        payload[campo] = datos.value[campo] || '';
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
    error.value = '';
    paso.value = 'pedido';
    await cargarHuecos();
}

async function cargarHuecos() {
    const respuesta = await atencionesService.listarHuecos(codigo.value, ymd(semana.value), token.value);
    huecos.value = respuesta.data;
}

async function moverSemana(dias) {
    const siguiente = new Date(semana.value);
    siguiente.setDate(siguiente.getDate() + dias);
    semana.value = siguiente;
    hueco.value = '';
    await cargarHuecos();
}

function armarRespuestas() {
    const base = { horario_inicio: hueco.value };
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
    error.value = '';
    if (!hueco.value) {
        error.value = 'Elegí un horario.';
        return;
    }
    const form = new FormData();
    form.append('especialidad_codigo', codigo.value);
    form.append('respuestas', JSON.stringify(armarRespuestas()));
    if (archivoOrden.value) form.append(esBiomecanica.value ? 'orden_derivacion' : 'orden', archivoOrden.value);
    if (archivoComplementarios.value) form.append('estudios_complementarios', archivoComplementarios.value);
    try {
        await atencionesService.enviar(solicitudId.value, form, token.value);
        paso.value = 'lista';
    } catch (fallo) {
        if (fallo.response?.status === 409) {
            error.value = 'Ese horario se ocupó. Elegí otro hueco libre.';
            hueco.value = '';
            await cargarHuecos();
            return;
        }
        error.value = fallo.response?.data?.error || 'No se pudo enviar la solicitud.';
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
        <div v-if="paso === 'dni'" class="max-w-xl mx-auto p-6">
            <h1 class="text-3xl font-medium mb-2">Pedí un turno</h1>
            <p class="text-muted-color mb-4">Empezá con tu DNI.</p>
            <label class="block mb-1" for="dni">DNI</label>
            <input id="dni" data-testid="input-dni" v-model="dni" class="w-full border border-surface rounded-lg p-3 bg-card" />
            <p v-if="error" class="text-status-sin-aviso-fg mt-2">{{ error }}</p>
            <button data-testid="btn-continuar" class="mt-4 bg-primary text-primary-contrast rounded-lg px-4 py-2" type="button" @click="continuarDni">Continuar</button>
        </div>

        <div v-else-if="paso === 'datos'" class="max-w-xl mx-auto p-6">
            <h1 class="text-3xl font-medium mb-2">{{ nombre ? `${nombre} ${apellido}` : 'Completá tus datos' }}</h1>
            <div v-for="campo in faltantes" :key="campo" class="mb-3">
                <label class="block mb-1">{{ ETIQUETAS[campo] || campo }}</label>
                <input v-model="datos[campo]" class="w-full border border-surface rounded-lg p-3 bg-card" />
            </div>
            <p v-if="error" class="text-status-sin-aviso-fg">{{ error }}</p>
            <button class="mt-4 bg-primary text-primary-contrast rounded-lg px-4 py-2" type="button" @click="guardarDatos">Confirmar identidad</button>
        </div>

        <div v-else-if="paso === 'especialidad'" class="max-w-xl mx-auto p-6">
            <h1 class="text-3xl font-medium mb-2">{{ nombre }} {{ apellido }}</h1>
            <h2 class="text-xl mb-4">Elegí una especialidad</h2>
            <button v-for="item in especialidades" :key="item.codigo" class="block w-full text-left border border-surface rounded-lg p-3 mb-2 bg-card" type="button" @click="elegirEspecialidad(item)">
                <strong>{{ item.nombre }}</strong>
                <span class="block text-muted-color">{{ item.destino }}</span>
            </button>
            <button class="mt-2" type="button" @click="cerrar">Cerrar visita</button>
        </div>

        <div v-else-if="paso === 'pedido'" class="max-w-xl mx-auto p-6">
            <h1 class="text-3xl font-medium mb-4">Datos de la especialidad</h1>
            <textarea v-if="esMotivo || (esRpg && ordenMedica === 'no')" v-model="motivo" data-testid="motivo" class="w-full border border-surface rounded-lg p-3 bg-card" placeholder="Motivo" />
            <div v-if="esOrdenSimple || esRpg" class="my-3">
                <label class="mr-3"><input data-testid="orden-si" type="radio" value="si" v-model="ordenMedica" /> Sí, tengo orden</label>
                <label><input data-testid="orden-no" type="radio" value="no" v-model="ordenMedica" /> No</label>
                <input v-if="ordenMedica === 'si'" type="file" class="block mt-2" @change="archivoOrden = $event.target.files[0]" />
            </div>
            <div v-if="esBiomecanica" class="mb-3">
                <p class="bg-status-con-aviso-bg text-status-con-aviso-fg border border-status-con-aviso-border rounded-lg p-3 mb-3">
                    Asistí con ropa deportiva y con todos los calzados deportivos y de uso cotidiano para el día del estudio.
                </p>
                <label class="block mb-1"><input type="checkbox" value="marcha_baropodometria_plantillas" v-model="estudios" /> Análisis de marcha + baropodometría + plantillas</label>
                <label class="block mb-1"><input type="checkbox" value="evaluacion_deportiva" v-model="estudios" /> Evaluación deportiva</label>
                <label class="block mb-1"><input type="checkbox" value="otro" v-model="estudios" /> Otro</label>
                <input v-if="estudios.includes('otro')" v-model="otroEstudio" class="w-full border border-surface rounded-lg p-3 bg-card mb-2" placeholder="Cuál" />
                <div class="my-2">
                    <label class="mr-3"><input type="radio" value="si" v-model="ordenDerivacion" /> Orden de derivación</label>
                    <label><input type="radio" value="no" v-model="ordenDerivacion" /> Sin orden</label>
                    <input v-if="ordenDerivacion === 'si'" type="file" class="block mt-2" @change="archivoOrden = $event.target.files[0]" />
                </div>
                <label class="block mb-1">Estudios complementarios</label>
                <input type="file" class="block mb-2" @change="archivoComplementarios = $event.target.files[0]" />
                <input v-model="textos.experiencia_deportiva" class="w-full border border-surface rounded-lg p-3 bg-card mb-2" placeholder="Experiencia deportiva" />
                <input v-model="textos.lesiones_pasadas" class="w-full border border-surface rounded-lg p-3 bg-card mb-2" placeholder="Lesiones pasadas" />
                <input v-model="textos.frecuencia_entrenamiento" class="w-full border border-surface rounded-lg p-3 bg-card mb-2" placeholder="Frecuencia de entrenamiento" />
                <input v-model="textos.tipo_entrenamiento" class="w-full border border-surface rounded-lg p-3 bg-card mb-2" placeholder="Actividad actual" />
                <select v-model="estadoActual" class="w-full border border-surface rounded-lg p-3 bg-card mb-2">
                    <option value="">Estado actual</option>
                    <option value="con_dolor">Con dolor o molestia</option>
                    <option value="compitiendo_con_dolor">Compitiendo con dolor o molestia</option>
                    <option value="rehabilitacion">En proceso de rehabilitación</option>
                    <option value="condicion_optima">Condición óptima</option>
                </select>
                <textarea v-model="textos.detalles" class="w-full border border-surface rounded-lg p-3 bg-card" placeholder="Detalles" />
            </div>
            <p class="bg-status-con-aviso-bg text-status-con-aviso-fg border border-status-con-aviso-border rounded-lg p-3">Este horario todavía no está tomado. Queda sujeto a disponibilidad.</p>
            <div class="flex gap-2 my-3">
                <button v-if="!esSemanaActual" type="button" @click="moverSemana(-7)">Semana anterior</button>
                <button v-if="puedeSemanaSiguiente" type="button" @click="moverSemana(7)">Semana siguiente</button>
            </div>
            <button v-for="item in huecos" :key="item" class="block w-full text-left border border-surface rounded-lg p-2 mb-2" :class="{ 'bg-primary text-primary-contrast': hueco === item }" type="button" @click="hueco = item">{{ item }}</button>
            <p v-if="error" class="text-status-sin-aviso-fg">{{ error }}</p>
            <button data-testid="btn-enviar" class="mt-4 bg-primary text-primary-contrast rounded-lg px-4 py-2" type="button" :disabled="!puedeEnviar" @click="enviar">Enviar solicitud</button>
        </div>

        <div v-else class="max-w-xl mx-auto p-6">
            <p class="bg-status-presente-bg text-status-presente-fg rounded-lg p-4">Solicitud enviada. El turno no está tomado.</p>
            <button class="mt-4 mr-2 bg-primary text-primary-contrast rounded-lg px-4 py-2" type="button" @click="otraEspecialidad">Pedir otra especialidad</button>
            <button type="button" @click="cerrar">Cerrar visita</button>
        </div>
    </div>
</template>
