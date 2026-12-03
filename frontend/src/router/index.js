import AppLayout from '@/layout/AppLayout.vue';
import { createRouter, createWebHistory } from 'vue-router';
import { useUserStore } from '@/stores/user';
import { requiereSesion } from './accesoRutas';

const router = createRouter({
    history: createWebHistory(),
    routes: [
        // 🔐 Autenticación
        {
            path: '/auth/login',
            name: 'login',
            component: () => import('@/views/pages/auth/Login.vue')
        },
        {
            path: '/logout',
            name: 'logout',
            component: () => import('@/views/pages/auth/Logout.vue')
        },
        {
            path: '/recuperar',
            name: 'RecuperarContraseña',
            component: () => import('@/views/pages/auth/RecoverPassword.vue')
        },
        {
            path: '/reset/:token',
            name: 'ResetContraseña',
            component: () => import('@/views/pages/auth/ResetPassword.vue')
        },
        // 📺 Pantalla de llamados (pública, sin sesión: el televisor se vincula por código)
        {
            path: '/pantalla',
            name: 'pantalla',
            component: () => import('@/views/pages/pantalla/PantallaTV.vue'),
            meta: { publica: true }
        },
        {
            path: '/atenciones',
            name: 'atenciones',
            component: () => import('@/views/pages/atenciones/AtencionesPublico.vue'),
            meta: { publica: true }
        },
        // 🌐 App principal (protegida)
        {
            path: '/',
            component: AppLayout,
            children: [
                {
                    path: '',
                    name: 'dashboard',
                    component: () => import('@/views/Dashboard.vue')
                },
                // 📌 Pacientes
                {
                    path: 'pacientes',
                    name: 'pacientes',
                    component: () => import('@/views/pages/historias/Pacientes.vue')
                },
                {
                    path: 'pacientes/registrar',
                    name: 'registrarPaciente',
                    component: () => import('@/views/pages/historias/RegistrarPaciente.vue')
                },
                {
                    path: 'pacientes/:id/editar',
                    name: 'editarPaciente',
                    component: () => import('@/views/pages/historias/EditarPaciente.vue')
                },
                {
                    path: 'historias',
                    name: 'historias',
                    component: () => import('@/views/pages/historias/BuscarHistorias.vue')
                },
                {
                    path: 'pacientes/:id/historias',
                    name: 'historiaPaciente',
                    component: () => import('@/views/pages/historias/HistoriaPaciente.vue'),
                    props: true
                },
                {
                    path: 'pacientes/:id/evolucion/:evoId',
                    name: 'evolucionDetalle',
                    component: () => import('@/views/pages/evolucion/EvolucionDetalle.vue'),
                    props: true
                },
                // 📌 Presupuestos (🔒 DIRECTOR Y ADMINISTRATIVO)
                {
                    path: 'presupuestos',
                    name: 'presupuestos',
                    component: () => import('@/views/pages/presupuestos/PresupuestoGenerator.vue'),
                    meta: { roles: ['director', 'administrativo'] }
                },
                // 📌 Pantalla de llamados (🔒 DIRECTOR Y ADMINISTRATIVO; los televisores los vincula solo el director)
                {
                    path: 'pantalla-de-llamados',
                    name: 'pantalla-llamados',
                    component: () => import('@/views/pages/pantalla/PantallaLlamados.vue'),
                    meta: { roles: ['director', 'administrativo'] }
                },
                // 📌 Facturación (🔒 DIRECTOR Y ADMINISTRATIVO)
                {
                    path: 'facturacion',
                    name: 'facturacion',
                    component: () => import('@/views/pages/facturacion/Facturacion.vue'),
                    meta: { roles: ['director', 'administrativo'] }
                },
                // 📌 Recetas
                {
                    path: 'recetas',
                    name: 'recetasElectronicas',
                    component: () => import('@/views/pages/recetas/RecetasElectronicas.vue'),
                    meta: { roles: ['director', 'profesional'] }
                },
                {
                    path: 'atenciones/solicitudes',
                    name: 'solicitudes-atencion',
                    component: () => import('@/views/pages/atenciones/SolicitudesAtencion.vue'),
                    meta: { roles: ['director', 'administrativo'] }
                },
                {
                    path: 'turnos',
                    name: 'turnos',
                    component: () => import('@/views/pages/historias/Turnos.vue')
                },
                {
                    path: 'turnos/nuevo',
                    name: 'nuevoTurno',
                    component: () => import('@/views/pages/historias/NuevoTurno.vue')
                },
                {
                    path: 'turnos/configuracion',
                    name: 'configuracionTurnos',
                    component: () => import('@/views/pages/turnos/ConfiguracionTurnos.vue'),
                    // Permitimos a todos los que gestionan agenda
                    meta: { roles: ['profesional', 'director', 'area'] }
                },

                // 📌 Usuarios (🔒 SECCIÓN BLINDADA - SOLO DIRECTOR)
                {
                    path: 'usuarios',
                    name: 'usuarios',
                    component: () => import('@/views/pages/usuarios/Usuarios.vue'),
                    meta: { roles: ['director'] }
                },
                {
                    path: 'usuarios/crear',
                    name: 'crearUsuario',
                    component: () => import('@/views/pages/usuarios/CrearUsuario.vue'),
                    meta: { roles: ['director'] }
                },
                {
                    path: 'usuarios/inactivos',
                    name: 'usuariosInactivos',
                    component: () => import('@/views/pages/usuarios/UsuariosInactivos.vue'),
                    meta: { roles: ['director'] }
                },
                {
                    path: 'usuarios/:id/editar',
                    name: 'editarUsuario',
                    component: () => import('@/views/pages/usuarios/EditarUsuario.vue'),
                    props: true,
                    meta: { roles: ['director'] }
                },

                // 📌 Perfil (Para todos)
                {
                    path: 'mi-perfil',
                    name: 'miPerfil',
                    component: () => import('@/views/pages/usuarios/MiPerfil.vue'),
                    meta: { requiresAuth: true }
                },
                {
                    path: '/cambiar-password',
                    name: 'cambiarPassword',
                    component: () => import('@/views/pages/usuarios/CambiarPassword.vue'),
                    meta: { requiresAuth: true }
                },

                // 📌 Disponibilidades
                {
                    path: 'disponibilidad',
                    name: 'disponibilidadProfesional',
                    component: () => import('@/views/pages/disponibilidades/DisponibilidadProfesional.vue')
                },
                {
                    path: 'comunicados',
                    name: 'comunicados',
                    component: () => import('@/views/pages/comunicados/Comunicados.vue'),
                    meta: { requiresAuth: true }
                },

                // 📌 Grupos
                {
                    path: 'grupos',
                    name: 'GruposProfesionales',
                    component: () => import('../views/pages/grupos/GruposProfesionales.vue'),
                    meta: { requiresAuth: true } // Listado visible para todos
                },
                {
                    path: 'calendario-grupo/:grupoId',
                    name: 'CalendarioGrupo',
                    component: () => import('../views/pages/turnos/CalendarioGrupo.vue'),
                    meta: { requiresAuth: true }
                },
                {
                    path: 'grupos/:grupoId/posteos',
                    name: 'PosteosGrupo',
                    component: () => import('../views/pages/grupos/PosteosGrupo.vue'),
                    meta: { requiresAuth: true }
                },
                {
                    path: 'grupos/crear',
                    name: 'CrearGrupo',
                    component: () => import('../views/pages/grupos/CrearGrupo.vue'),
                    meta: { roles: ['director'] }
                },
                {
                    path: 'grupos/editar/:id',
                    name: 'EditarGrupo',
                    component: () => import('../views/pages/grupos/EditarGrupo.vue'),
                    props: true,
                    meta: { roles: ['director'] }
                },
                {
                    path: 'modulo-rehabilitacion',
                    name: 'ModuloRehabilitacion',
                    component: () => import('../views/pages/turnos/ModuloRehabilitacion.vue'),
                    meta: { requiresAuth: true }
                },
                {
                    path: 'grupo-fkt',
                    name: 'GrupoFkt',
                    component: () => import('../views/pages/turnos/GrupoFkt.vue'),
                    meta: { requiresAuth: true }
                },
                {
                    path: 'grupo-rpg',
                    name: 'GrupoRpg',
                    component: () => import('../views/pages/turnos/GrupoRpg.vue'),
                    meta: { requiresAuth: true }
                },

                // 📌 Blockchain
                {
                    path: 'blockchain/verificar',
                    name: 'blockchainVerificar',
                    component: () => import('@/views/pages/historias/BlockchainVerificar.vue')
                }
            ]
        },

        // 🚫 Ruta no encontrada
        {
            path: '/:pathMatch(.*)*',
            name: 'notfound',
            component: () => import('@/views/pages/NotFound.vue')
        }
    ]
});

// 🛡️ Guard global para proteger rutas
router.beforeEach(async (to) => {
    const authRequired = requiereSesion(to);
    const userStore = useUserStore();
    const needsUser = authRequired || Boolean(to.meta.roles);

    // Si la ruta requiere usuario y no está cargado, validamos contra backend.
    if (needsUser && !userStore.id) {
        try {
            await userStore.fetchUser();
        } catch {
            if (authRequired) return '/auth/login';
        }
    }

    // Si requiere auth y no pudimos cargar sesión válida -> login
    if (authRequired && !userStore.id) {
        return '/auth/login';
    }

    // Si está logueado y va a login, redirigimos al inicio.
    const forcedLogout = String(to.query.logged_out || '') === '1' || userStore.loggingOut;
    if (to.path === '/auth/login' && userStore.id && !forcedLogout) {
        return '/';
    }

    // Validación de roles basada en estado del store (derivado de backend)
    if (to.meta.roles) {
        const userRole = (userStore.rol || '').toLowerCase().trim();

        // Si el rol del usuario NO está en la lista permitida de la ruta
        if (!to.meta.roles.includes(userRole)) {
            console.warn(`⛔ Acceso denegado a ${to.path}. Rol actual: ${userRole}`);
            return '/';
        }
    }

    return true;
});

export default router;
