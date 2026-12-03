<script setup>
import { onMounted, ref } from 'vue';
import Dialog from 'primevue/dialog';
import atencionesService from '@/service/atencionesService';

const solicitudes = ref([]);
const abierta = ref(false);
const seleccion = ref(null);
const huecos = ref([]);
const mostrandoAgenda = ref(false);
const aviso = ref('');

onMounted(cargar);

async function cargar() {
    const respuesta = await atencionesService.listar();
    solicitudes.value = respuesta.data;
}

function abrir(item) {
    seleccion.value = item;
    mostrandoAgenda.value = false;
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
    const hoy = new Date();
    const dia = (hoy.getDay() + 6) % 7;
    hoy.setDate(hoy.getDate() - dia);
    const mes = String(hoy.getMonth() + 1).padStart(2, '0');
    const numero = String(hoy.getDate()).padStart(2, '0');
    const semana = `${hoy.getFullYear()}-${mes}-${numero}`;
    const respuesta = await atencionesService.listarHuecos(seleccion.value.especialidad_codigo, semana);
    huecos.value = respuesta.data;
    mostrandoAgenda.value = true;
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

        <Dialog v-model:visible="abierta" modal header="Solicitud" :style="{ width: '36rem' }" data-testid="dialogo-solicitud">
            <div v-if="seleccion">
                <p class="font-bold text-color">{{ seleccion.apellido }} {{ seleccion.nombre }}</p>
                <p class="text-muted-color">{{ seleccion.especialidad || 'Sin especialidad' }} · {{ seleccion.estado }}</p>
                <p v-if="aviso" class="mt-3">{{ aviso }}</p>
                <div v-if="mostrandoAgenda" class="mt-4 flex flex-col gap-2">
                    <button v-for="horario in huecos" :key="horario" :data-testid="`hueco-${horario}`" class="text-left border border-surface rounded-lg p-2" type="button" @click="agendar(horario)">{{ horario }}</button>
                </div>
            </div>
            <template #footer>
                <button type="button" :disabled="!seleccion || seleccion.estado !== 'pendiente'" @click="contactar">Contactar</button>
                <button type="button" :disabled="!seleccion || !['pendiente', 'contactada'].includes(seleccion.estado)" @click="descartar">Descartar</button>
                <button data-testid="btn-agendar" type="button" :disabled="!seleccion || !seleccion.especialidad_codigo" @click="mostrarHuecos">Agendar</button>
            </template>
        </Dialog>
    </div>
</template>
