<script setup>
import { computed, ref } from 'vue';
import Button from 'primevue/button';

const props = defineProps({
    huecos: { type: Array, default: () => [] },
    modelValue: { type: String, default: '' },
    semana: { type: String, required: true },
    puedeAnterior: { type: Boolean, default: false },
    puedeSiguiente: { type: Boolean, default: false },
    permiteSinPreferencia: { type: Boolean, default: false },
    cargando: { type: Boolean, default: false },
    errorCarga: { type: String, default: '' }
});

const emit = defineEmits(['update:modelValue', 'anterior', 'siguiente']);

const NOMBRES = ['Lun', 'Mar', 'Mié', 'Jue', 'Vie', 'Sáb', 'Dom'];
const MESES = ['ene', 'feb', 'mar', 'abr', 'may', 'jun', 'jul', 'ago', 'sep', 'oct', 'nov', 'dic'];
const fechaCompleta = new Intl.DateTimeFormat('es-AR', { weekday: 'long', day: 'numeric', month: 'long' });
const diaElegido = ref('');

const dias = computed(() => {
    const lunes = fechaLocal(props.semana);
    const hoy = ymd(new Date());
    return NOMBRES.map((nombre, offset) => {
        const fecha = new Date(lunes);
        fecha.setDate(lunes.getDate() + offset);
        const clave = ymd(fecha);
        return {
            nombre,
            numero: fecha.getDate(),
            clave,
            fecha,
            horas: props.huecos
                .filter((iso) => String(iso).startsWith(clave))
                .sort()
                .map((iso) => ({ iso, label: String(iso).slice(11, 16) }))
        };
    }).filter((dia, offset) => dia.clave >= hoy && (offset < 5 || dia.horas.length));
});

const titulo = computed(() => {
    const lunes = fechaLocal(props.semana);
    const domingo = new Date(lunes);
    domingo.setDate(lunes.getDate() + 6);
    if (lunes.getMonth() === domingo.getMonth()) {
        return `${lunes.getDate()}–${domingo.getDate()} ${MESES[lunes.getMonth()]}`;
    }
    return `${lunes.getDate()} ${MESES[lunes.getMonth()]} – ${domingo.getDate()} ${MESES[domingo.getMonth()]}`;
});

const hayHuecos = computed(() => dias.value.some((dia) => dia.horas.length));
const diaActivo = computed(
    () =>
        dias.value.find((dia) => dia.clave === diaElegido.value) ||
        dias.value.find((dia) => props.modelValue.startsWith(dia.clave)) ||
        dias.value.find((dia) => dia.horas.length)
);
const franjas = computed(() => {
    const horas = diaActivo.value?.horas || [];
    return [
        { nombre: 'Mañana', horas: horas.filter(({ label }) => label < '12:00') },
        { nombre: 'Tarde', horas: horas.filter(({ label }) => label >= '12:00') }
    ].filter((franja) => franja.horas.length);
});
const horarioElegido = computed(() => {
    if (!props.modelValue) return '';
    return `${fechaCompleta.format(fechaLocal(props.modelValue.slice(0, 10)))} · ${props.modelValue.slice(11, 16)}`;
});

function cantidadHorarios(dia) {
    if (!dia.horas.length) return 'Sin horarios';
    return dia.horas.length === 1 ? '1 horario' : `${dia.horas.length} horarios`;
}

function fechaLocal(iso) {
    const [anio, mes, dia] = String(iso).split('-').map(Number);
    return new Date(anio, (mes || 1) - 1, dia || 1);
}

function ymd(fecha) {
    const mes = String(fecha.getMonth() + 1).padStart(2, '0');
    const dia = String(fecha.getDate()).padStart(2, '0');
    return `${fecha.getFullYear()}-${mes}-${dia}`;
}
</script>

<template>
    <section class="flex min-w-0 flex-col gap-3 rounded-xl border border-surface bg-ground p-3 sm:p-4" aria-label="Horario">
        <h2 class="text-lg font-semibold text-color">Elegí un horario</h2>
        <div class="grid grid-cols-[auto_1fr_auto] items-center gap-2">
            <Button
                type="button"
                icon="pi pi-chevron-left"
                outlined
                class="min-h-11 min-w-11"
                :disabled="!puedeAnterior || cargando"
                aria-label="Semana anterior"
                @click="emit('anterior')"
            />
            <p class="text-center text-sm font-semibold text-color" aria-live="polite">{{ titulo }}</p>
            <Button
                type="button"
                icon="pi pi-chevron-right"
                outlined
                class="min-h-11 min-w-11"
                :disabled="!puedeSiguiente || cargando"
                aria-label="Semana siguiente"
                @click="emit('siguiente')"
            />
        </div>

        <div :aria-busy="cargando">
            <p v-if="cargando" class="py-3 text-sm text-muted-color" role="status">Cargando horarios…</p>
            <p v-else-if="errorCarga" class="py-3 text-sm text-status-sin-aviso-fg" role="status">{{ errorCarga }}</p>
            <p v-else-if="!hayHuecos" class="py-3 text-sm text-muted-color" role="status">No hay horarios disponibles esta semana.</p>
            <template v-else>
                <div class="grid grid-cols-2 gap-2 min-[360px]:grid-cols-3 sm:grid-cols-5" role="group" aria-label="Días de la semana">
                    <button
                        v-for="dia in dias"
                        :key="dia.clave"
                        type="button"
                        :data-testid="`dia-${dia.clave}`"
                        :aria-label="`${fechaCompleta.format(dia.fecha)}, ${cantidadHorarios(dia)}`"
                        :aria-pressed="diaActivo?.clave === dia.clave"
                        class="flex min-h-14 flex-col items-center justify-center gap-0.5 rounded-lg border px-1 py-2 hover:border-primary focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary"
                        :class="diaActivo?.clave === dia.clave ? 'border-primary bg-primary/10 ring-1 ring-primary' : 'border-surface bg-card'"
                        @click="diaElegido = dia.clave"
                    >
                        <span class="text-sm font-semibold" :class="diaActivo?.clave === dia.clave ? 'text-primary' : 'text-color'">{{ dia.nombre }} {{ dia.numero }}</span>
                        <span class="text-xs text-muted-color">{{ cantidadHorarios(dia) }}</span>
                    </button>
                </div>
                <p v-if="!franjas.length" class="pt-3 text-sm text-muted-color" role="status">Este día no tiene horarios disponibles.</p>
                <div v-for="franja in franjas" :key="franja.nombre" class="mt-3">
                    <h3 class="mb-2 text-xs font-semibold text-muted-color">{{ franja.nombre }}</h3>
                    <div class="grid grid-cols-3 gap-2 sm:grid-cols-4" role="group" :aria-label="franja.nombre">
                        <button
                            v-for="hora in franja.horas"
                            :key="hora.iso"
                            type="button"
                            :data-testid="`hueco-${hora.iso}`"
                            :aria-label="`${fechaCompleta.format(diaActivo.fecha)}, ${hora.label}`"
                            :aria-pressed="modelValue === hora.iso"
                            class="flex min-h-11 items-center justify-center gap-1 rounded-lg border px-1 text-sm font-semibold tabular-nums hover:border-primary focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary"
                            :class="modelValue === hora.iso ? 'border-primary bg-primary/10 text-primary ring-1 ring-primary' : 'border-surface bg-card text-color'"
                            @click="emit('update:modelValue', hora.iso)"
                        >
                            <i v-if="modelValue === hora.iso" class="pi pi-check text-xs" aria-hidden="true" />
                            {{ hora.label }}
                        </button>
                    </div>
                </div>
            </template>
        </div>

        <div v-if="permiteSinPreferencia || horarioElegido" class="flex flex-col gap-2 border-t border-surface pt-3">
            <p v-if="horarioElegido" data-testid="horario-elegido" class="text-sm font-medium text-color" role="status">
                <i class="pi pi-check mr-1 text-primary" aria-hidden="true" />
                {{ horarioElegido }}
            </p>
            <button
                v-if="permiteSinPreferencia"
                type="button"
                data-testid="sin-preferencia"
                :aria-pressed="!modelValue"
                class="flex min-h-11 items-center gap-2 rounded-lg border bg-card px-3 text-left text-sm font-medium hover:border-primary focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary"
                :class="modelValue ? 'border-surface text-color' : 'border-primary text-primary'"
                @click="emit('update:modelValue', '')"
            >
                <i :class="modelValue ? 'pi pi-circle' : 'pi pi-check-circle'" aria-hidden="true" />
                Sin preferencia de horario
            </button>
        </div>
    </section>
</template>
