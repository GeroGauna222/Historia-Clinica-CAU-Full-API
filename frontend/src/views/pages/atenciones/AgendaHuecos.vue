<script setup>
import { computed } from 'vue';
import Button from 'primevue/button';

const props = defineProps({
    huecos: { type: Array, default: () => [] },
    modelValue: { type: String, default: '' },
    semana: { type: String, required: true },
    puedeAnterior: { type: Boolean, default: false },
    puedeSiguiente: { type: Boolean, default: false }
});

const emit = defineEmits(['update:modelValue', 'anterior', 'siguiente']);

const NOMBRES = ['Lun', 'Mar', 'Mié', 'Jue', 'Vie', 'Sáb', 'Dom'];
const MESES = ['ene', 'feb', 'mar', 'abr', 'may', 'jun', 'jul', 'ago', 'sep', 'oct', 'nov', 'dic'];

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
            esHoy: clave === hoy,
            horas: props.huecos
                .filter((iso) => String(iso).startsWith(clave))
                .slice()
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
    <div class="flex flex-col gap-3">
        <div class="flex items-center justify-between gap-2">
            <Button type="button" icon="pi pi-chevron-left" rounded text :disabled="!puedeAnterior" aria-label="Semana anterior" @click="emit('anterior')" />
            <p class="font-medium text-color">{{ titulo }}</p>
            <Button type="button" icon="pi pi-chevron-right" rounded text :disabled="!puedeSiguiente" aria-label="Semana siguiente" @click="emit('siguiente')" />
        </div>
        <p v-if="!hayHuecos" class="text-muted-color text-sm text-center py-6">No hay horarios libres en los que este equipo atienda esta semana.</p>
        <div v-else class="flex gap-2 overflow-x-auto pb-1">
            <section v-for="dia in dias" :key="dia.clave" class="min-w-[7rem] flex-1">
                <header class="text-center mb-2">
                    <p class="text-xs uppercase tracking-wide text-muted-color">{{ dia.nombre }}</p>
                    <p class="text-lg font-medium" :class="dia.esHoy ? 'text-primary' : 'text-color'">{{ dia.numero }}</p>
                </header>
                <div v-if="dia.horas.length" class="flex flex-col gap-1.5">
                    <button
                        v-for="hora in dia.horas"
                        :key="hora.iso"
                        type="button"
                        :data-testid="`hueco-${hora.iso}`"
                        class="rounded-lg border px-2 py-1.5 text-sm"
                        :class="modelValue === hora.iso ? 'bg-primary text-primary-contrast border-primary' : 'bg-card text-color border-surface'"
                        @click="emit('update:modelValue', hora.iso)"
                    >
                        {{ hora.label }}
                    </button>
                </div>
                <p v-else class="text-center text-xs text-muted-color py-3">Sin huecos</p>
            </section>
        </div>
    </div>
</template>
