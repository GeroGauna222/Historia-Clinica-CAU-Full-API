<script setup>
import { computed } from 'vue';
import AppMenuItem from './AppMenuItem.vue';
import authService from '@/service/authService';
import { useRouter } from 'vue-router';
import { useUserStore } from '@/stores/user';

const router = useRouter();
const userStore = useUserStore();

async function handleLogout() {
    userStore.startLogout();
    const logoutPromise = authService.logout().catch((e) => {
        console.error('Error cerrando sesion:', e);
    });
    try {
        userStore.logout();
        await router.replace('/auth/login?logged_out=1');
    } finally {
        await logoutPromise;
    }
}

const model = computed(() => {
    const esDirector = userStore.rol?.toLowerCase().trim() === 'director';

    return [
        {
            label: 'Inicio',
            items: [{ label: 'Dashboard', icon: 'pi pi-fw pi-home', to: '/' }]
        },
        {
            label: 'Pacientes',
            items: [
                { label: 'Listado', icon: 'pi pi-fw pi-users', to: '/pacientes' },
                { label: 'Registrar', icon: 'pi pi-fw pi-user-plus', to: '/pacientes/registrar' }
            ]
        },
        {
            label: 'Historias Clinicas',
            items: [{ label: 'Ver Historias', icon: 'pi pi-fw pi-book', to: '/historias' }]
        },
        {
            label: 'Recetas',
            visible: ['director', 'profesional'].includes(userStore.rol),
            items: [{ label: 'Electronicas', icon: 'pi pi-fw pi-file-edit', to: '/recetas' }]
        },
        {
            label: 'Presupuestos',
            visible: ['director', 'administrativo'].includes(userStore.rol?.toLowerCase().trim()),
            items: [{ label: 'Generador', icon: 'pi pi-fw pi-calculator', to: '/presupuestos' }]
        },
        {
            label: 'Facturacion',
            visible: ['director', 'administrativo'].includes(userStore.rol?.toLowerCase().trim()),
            items: [{ label: 'Planillas y Exportacion', icon: 'pi pi-fw pi-dollar', to: '/facturacion' }]
        },
        {
            label: 'Pantalla de llamados',
            // Oculta temporalmente del menú. La ruta /pantalla-de-llamados sigue existiendo.
            visible: false,
            items: [{ label: 'Pantalla de llamados', icon: 'pi pi-fw pi-desktop', to: '/pantalla-de-llamados' }]
        },
        {
            label: 'Solicitudes de atención',
            visible: ['director', 'administrativo'].includes(userStore.rol?.toLowerCase().trim()),
            items: [{ label: 'Bandeja', icon: 'pi pi-fw pi-inbox', to: '/atenciones/solicitudes' }]
        },
        {
            label: 'Turnos',
            items: [
                { label: 'Agenda', icon: 'pi pi-fw pi-calendar', to: '/turnos' },
                { label: 'Nuevo Turno', icon: 'pi pi-fw pi-calendar-plus', to: '/turnos/nuevo' },
                {
                    label: 'Configuracion',
                    icon: 'pi pi-fw pi-cog',
                    items: [
                        { label: 'Disponibilidad', icon: 'pi pi-fw pi-clock', to: '/disponibilidad' },
                        {
                            label: 'Configuracion de Turnos',
                            icon: 'pi pi-fw pi-sliders-h',
                            to: '/turnos/configuracion',
                            visible: ['profesional', 'director', 'area'].includes(userStore.rol)
                        }
                    ]
                }
            ]
        },
        {
            label: 'Usuarios',
            visible: esDirector,
            items: [
                { label: 'Listado', icon: 'pi pi-fw pi-id-card', to: '/usuarios' },
                { label: 'Crear Usuario', icon: 'pi pi-fw pi-user-edit', to: '/usuarios/crear' },
                { label: 'Inactivos', icon: 'pi pi-fw pi-user-minus', to: '/usuarios/inactivos' }
            ]
        },
        {
            label: 'Comunicados',
            items: [{ label: 'Institucionales', icon: 'pi pi-fw pi-megaphone', to: '/comunicados' }]
        },
        {
            label: 'Agendas Grupales',
            items: [
                { label: 'Ver grupos', icon: 'pi pi-fw pi-users', to: '/grupos' },
                { label: 'Crear grupo', icon: 'pi pi-plus', to: '/grupos/crear', visible: esDirector },
                { label: 'Modulo de Rehabilitacion', icon: 'pi pi-fw pi-heart', to: '/modulo-rehabilitacion' },
                { label: 'Grupo FKT', icon: 'pi pi-fw pi-bolt', to: '/grupo-fkt' },
                { label: 'Grupo RPG', icon: 'pi pi-fw pi-expand', to: '/grupo-rpg' }
            ]
        },
        {
            label: 'Blockchain',
            items: [{ label: 'Verificar Hash', icon: 'pi pi-fw pi-search', to: '/blockchain/verificar' }]
        },
        {
            label: 'Salir',
            items: [{ label: 'Cerrar sesion', icon: 'pi pi-fw pi-sign-out', command: handleLogout }]
        }
    ];
});
</script>

<template>
    <ul class="layout-menu">
        <template v-for="(item, i) in model" :key="i">
            <app-menu-item v-if="!item.separator && item.visible !== false" :item="item" :index="i" />
            <li v-if="item.separator" class="menu-separator"></li>
        </template>
    </ul>
</template>
