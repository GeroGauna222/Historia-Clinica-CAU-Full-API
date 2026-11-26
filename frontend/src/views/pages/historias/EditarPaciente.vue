<script setup>
import PacienteForm from '@/components/PacienteForm.vue';
import pacienteService from '@/service/pacienteService';
import { aFechaISOLocal } from '@/utils/formatDate';
import { onMounted, ref } from 'vue';
import { useRoute, useRouter } from 'vue-router';

const route = useRoute();
const router = useRouter();

const paciente = ref({});

onMounted(async () => {
    const res = await pacienteService.getPaciente(route.params.id);
    const p = res.data;

    // Convertir fecha si existe sin desfase UTC
    if (p.fecha_nacimiento) {
        const normalizada = aFechaISOLocal(p.fecha_nacimiento);
        if (normalizada) {
            p.fecha_nacimiento = normalizada;
        }
    }

    paciente.value = p;
});

const actualizarPaciente = async (data) => {
    const res = await pacienteService.updatePaciente(route.params.id, data);
    setTimeout(() => {
        router.push('/pacientes');
    }, 1200);
    return res;
};
</script>

<template>
    <div class="p-4">
        <h1 class="text-2xl font-bold mb-4">Editar Paciente</h1>
        <PacienteForm :paciente="paciente" :onSubmit="actualizarPaciente" submitText="Guardar Cambios" />
    </div>
</template>
