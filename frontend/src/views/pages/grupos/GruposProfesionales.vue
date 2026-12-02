<script setup>
import { ref, onMounted, computed } from 'vue';
import api from '@/api/axios';
import { useRouter } from 'vue-router';
import { useUserStore } from '@/stores/user';

import Button from 'primevue/button';
import Card from 'primevue/card';
import Dialog from 'primevue/dialog';
import Skeleton from 'primevue/skeleton';
import Select from 'primevue/select';
import Avatar from 'primevue/avatar';
import turnosService from '@/service/turnosService';

const router = useRouter();
const userStore = useUserStore();

const grupos = ref([]);
const loading = ref(true);
const esDirector = computed(() => (userStore.rol || '').toLowerCase().trim() === 'director');

const modalMiembros = ref(false);
const grupoActual = ref(null);
const miembros = ref([]);
const cargandoMiembros = ref(false);

const usuarios = ref([]);
const nuevoMiembro = ref('');

onMounted(async () => {
    try {
        const res = await api.get('/grupos', { withCredentials: true });
        grupos.value = res.data || [];
    } catch (err) {
        console.error('Error cargando grupos:', err);
    } finally {
        loading.value = false;
    }
});

function editarGrupo(grupo) {
    router.push({ name: 'EditarGrupo', params: { id: grupo.id } });
}

function crearGrupo() {
    router.push({ name: 'CrearGrupo' });
}

async function eliminar(grupo) {
    if (!confirm(`Eliminar el grupo "${grupo.nombre}"?`)) return;

    try {
        await api.delete(`/grupos/${grupo.id}`, { withCredentials: true });
        grupos.value = grupos.value.filter((g) => g.id !== grupo.id);
    } catch (err) {
        console.error('Error eliminando grupo:', err);
    }
}

async function verMiembros(grupo) {
    grupoActual.value = grupo;
    modalMiembros.value = true;
    cargandoMiembros.value = true;

    try {
        const resMiembros = await api.get(`/grupos/${grupo.id}/miembros`, { withCredentials: true });
        const miembrosActuales = resMiembros.data || [];
        miembros.value = miembrosActuales;

        if (esDirector.value) {
            const resUsuarios = await api.get('/usuarios', { withCredentials: true });
            const todosUsuarios = resUsuarios.data || [];
            usuarios.value = todosUsuarios.filter((u) => !miembrosActuales.some((m) => m.id === u.id));
        } else {
            usuarios.value = [];
        }
    } catch (err) {
        console.error('Error cargando datos del grupo:', err);
    } finally {
        cargandoMiembros.value = false;
    }
}

async function agregarMiembro() {
    if (!esDirector.value || !nuevoMiembro.value) return;

    try {
        await api.post(`/grupos/${grupoActual.value.id}/miembros`, { usuario_id: nuevoMiembro.value }, { withCredentials: true });

        const userIndex = usuarios.value.findIndex((u) => u.id === nuevoMiembro.value);
        if (userIndex !== -1) {
            miembros.value.push(usuarios.value[userIndex]);
            usuarios.value.splice(userIndex, 1);
        }

        nuevoMiembro.value = '';
    } catch (err) {
        console.error('Error agregando miembro:', err);
        alert('Error al agregar miembro.');
    }
}

async function quitarMiembro(m) {
    if (!esDirector.value) return;
    if (!confirm(`Quitar a ${m.nombre}?`)) return;

    try {
        await api.delete(`/grupos/${grupoActual.value.id}/miembros/${m.id}`, { withCredentials: true });
        miembros.value = miembros.value.filter((x) => x.id !== m.id);

        if (['profesional', 'area'].includes(m.rol)) {
            usuarios.value.push(m);
            usuarios.value.sort((a, b) => a.nombre.localeCompare(b.nombre));
        }
    } catch (err) {
        console.error('Error quitando miembro:', err);
    }
}

async function cambiarPermisoTurnos(m, event) {
    const valorAnterior = Boolean(m.puede_gestionar_turnos);
    const nuevoValor = Boolean(event.target.checked);
    if (m.guardandoPermisoTurnos) return;
    m.guardandoPermisoTurnos = true;
    try {
        const res = await turnosService.actualizarPermisoTurnosGrupales(grupoActual.value.id, m.id, nuevoValor);
        m.puede_gestionar_turnos = Boolean(res.data.puede_gestionar_turnos);
    } catch (err) {
        event.target.checked = valorAnterior;
        alert(err?.response?.data?.error || 'No se pudo actualizar el permiso.');
    } finally {
        m.guardandoPermisoTurnos = false;
    }
}

function verCalendario(grupo) {
    router.push({ name: 'CalendarioGrupo', params: { grupoId: grupo.id } });
}

function irPosteos(grupo) {
    router.push({ name: 'PosteosGrupo', params: { grupoId: grupo.id } });
}
</script>

<template>
    <div class="p-6 md:p-8 max-w-7xl mx-auto">
        <div class="flex flex-col md:flex-row justify-between items-center mb-8 gap-4">
            <h1 class="text-3xl font-bold text-color">Agendas Grupales</h1>

            <Button v-if="esDirector" label="Nuevo Grupo" icon="pi pi-plus" @click="crearGrupo" raised />
        </div>

        <div v-if="loading" class="grid gap-6 sm:grid-cols-2 lg:grid-cols-3">
            <div v-for="i in 3" :key="i" class="p-4 border border-surface rounded-xl bg-card shadow-sm">
                <Skeleton width="60%" height="1.5rem" class="mb-2"></Skeleton>
                <Skeleton width="100%" height="1rem" class="mb-4"></Skeleton>
                <div class="flex gap-2">
                    <Skeleton width="3rem" height="2rem"></Skeleton>
                    <Skeleton width="3rem" height="2rem"></Skeleton>
                </div>
            </div>
        </div>

        <div v-else-if="grupos.length === 0" class="text-center py-10">
            <i class="pi pi-folder-open text-6xl text-muted-color mb-4"></i>
            <p class="text-muted-color text-lg">No hay grupos registrados.</p>
            <Button v-if="esDirector" label="Crear el primero" class="mt-4" text @click="crearGrupo" />
        </div>

        <div v-else class="grid gap-6 sm:grid-cols-2 lg:grid-cols-3">
            <Card v-for="grupo in grupos" :key="grupo.id" class="shadow-md hover:shadow-lg transition-shadow border-l-4 overflow-hidden" :style="{ borderLeftColor: grupo.color }">
                <template #title>
                    <div class="flex justify-between items-start">
                        <div class="flex items-center gap-2 min-w-0">
                            <span class="text-xl font-bold truncate" :title="grupo.nombre">{{ grupo.nombre }}</span>
                            <span v-if="grupo.es_rehabilitacion" class="text-[10px] uppercase tracking-wide px-2 py-1 rounded bg-status-presente-bg text-status-presente-fg border border-status-presente-border">Rehab</span>
                        </div>
                        <div v-if="esDirector" class="flex gap-1">
                            <Button icon="pi pi-pencil" text rounded size="small" @click="editarGrupo(grupo)" v-tooltip.top="'Editar'" />
                            <Button icon="pi pi-trash" text rounded severity="danger" size="small" @click="eliminar(grupo)" v-tooltip.top="'Eliminar'" />
                        </div>
                    </div>
                </template>

                <template #content>
                    <p class="text-muted-color text-sm h-10 line-clamp-2">
                        {{ grupo.descripcion || 'Sin descripcion' }}
                    </p>
                </template>

                <template #footer>
                    <div class="flex flex-col gap-2 mt-2">
                        <Button label="Ver Miembros" icon="pi pi-users" severity="secondary" outlined class="w-full" @click="verMiembros(grupo)" />
                        <Button label="Ver Calendario" icon="pi pi-calendar" class="w-full" @click="verCalendario(grupo)" />
                        <Button label="Posteos" icon="pi pi-comments" severity="contrast" outlined class="w-full" @click="irPosteos(grupo)" />
                    </div>
                </template>
            </Card>
        </div>

        <Dialog v-model:visible="modalMiembros" modal :header="`Miembros de ${grupoActual?.nombre}`" :style="{ width: '500px' }" class="p-fluid">
            <div v-if="cargandoMiembros" class="flex justify-center py-4">
                <i class="pi pi-spin pi-spinner text-3xl"></i>
            </div>

            <div v-else>
                <ul class="divide-y divide-line mb-6">
                    <li v-for="m in miembros" :key="m.id" class="flex justify-between items-center py-3">
                        <div class="flex items-center gap-3">
                            <Avatar :label="m.nombre[0]" shape="circle" class="bg-highlight text-primary" />
                            <div class="flex flex-col">
                                <span class="font-medium text-color">{{ m.nombre }}</span>
                                <span class="text-xs text-muted-color capitalize">{{ m.rol }}</span>
                            </div>
                        </div>
                        <label v-if="esDirector && m.rol === 'profesional'" class="flex items-center gap-2 text-sm">
                            <input type="checkbox" :checked="Boolean(m.puede_gestionar_turnos)" :disabled="m.guardandoPermisoTurnos" @change="cambiarPermisoTurnos(m, $event)" />
                            Gestiona turnos grupales
                        </label>
                        <Button v-if="esDirector" icon="pi pi-times" text rounded severity="danger" @click="quitarMiembro(m)" v-tooltip.left="'Quitar del grupo'" />
                    </li>
                    <li v-if="miembros.length === 0" class="text-center py-4 text-muted-color text-sm">Este grupo aun no tiene miembros.</li>
                </ul>

                <div v-if="esDirector" class="bg-subtle p-4 rounded-lg border border-surface">
                    <label class="block text-sm font-semibold mb-2 text-color">Agregar profesional:</label>
                    <div class="flex gap-2">
                        <Select v-model="nuevoMiembro" :options="usuarios" optionLabel="nombre" optionValue="id" placeholder="Seleccionar..." class="w-full" filter />
                        <Button icon="pi pi-plus" @click="agregarMiembro" :disabled="!nuevoMiembro" />
                    </div>
                </div>
            </div>
        </Dialog>
    </div>
</template>

<style scoped>
.line-clamp-2 {
    display: -webkit-box;
    -webkit-line-clamp: 2;
    -webkit-box-orient: vertical;
    overflow: hidden;
}
</style>
