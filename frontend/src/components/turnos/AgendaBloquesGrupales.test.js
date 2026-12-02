import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { flushPromises, mount } from '@vue/test-utils';
import PrimeVue from 'primevue/config';
import ToastService from 'primevue/toastservice';

vi.mock('@/service/turnosService', () => ({
    default: {
        listarGrupales: vi.fn(),
        crearGrupal: vi.fn(),
        actualizarGrupal: vi.fn(),
        eliminarGrupal: vi.fn(),
        consultarBajaGrupal: vi.fn(),
        actualizarAsistenciaGrupal: vi.fn(),
        obtenerGrupoFkt: vi.fn(),
        obtenerGrupoRpg: vi.fn(),
        listarGrupos: vi.fn(),
        obtenerUsuarioActual: vi.fn(),
        obtenerAusenciasPaciente: vi.fn(),
        buscarPacientes: vi.fn()
    }
}));

import turnosService from '@/service/turnosService';
import AgendaBloquesGrupales from './AgendaBloquesGrupales.vue';

vi.stubGlobal(
    'ResizeObserver',
    class {
        observe() {}
        unobserve() {}
        disconnect() {}
    }
);

vi.stubGlobal('matchMedia', (query) => ({
    matches: false,
    media: query,
    onchange: null,
    addListener: vi.fn(),
    removeListener: vi.fn(),
    addEventListener: vi.fn(),
    removeEventListener: vi.fn(),
    dispatchEvent: vi.fn()
}));

const DialogStub = {
    name: 'Dialog',
    props: {
        visible: Boolean,
        header: String,
        modal: Boolean
    },
    template: `
        <div v-if="visible" data-testid="modal-dialog" :data-header="header" :data-modal="String(modal)">
            <div class="modal-header-title">{{ header }}</div>
            <slot />
            <div class="modal-footer"><slot name="footer" /></div>
        </div>
    `
};

const GRUPOS_MOCK = [
    { id: 1, nombre: 'Módulo 1 · Rehab Compleja', color: '#059669', es_rehabilitacion: 1 },
    { id: 3, nombre: 'Módulo 3 · Comunicación (CAA)', color: '#7c3aed', es_rehabilitacion: 1 },
    { id: 7, nombre: 'FKT', color: '#0891B2', es_rehabilitacion: 0 }
];

const FKT_GRUPO_MOCK = {
    id: 7,
    nombre: 'FKT',
    descripcion: 'Fisio-Kinesioterapia',
    color: '#0891B2',
    es_rehabilitacion: false,
    mostrar_en_pantalla: false,
    miembros: []
};

const TURNOS_REHAB_MOCK = [
    {
        id: 10,
        grupo_id: 1,
        grupo_nombre: 'Módulo 1 · Rehab Compleja',
        color: '#059669',
        es_rehabilitacion: true,
        paciente_id: 101,
        paciente: 'Marcos Pereyra',
        dni: '31402881',
        cobertura: 'Medicus',
        nro_certificado: 'MED-01',
        start: '2026-11-18T10:30:00-03:00',
        end: '2026-11-18T11:00:00-03:00',
        description: 'Kinesiología motora',
        observaciones: 'Trae férula',
        ausencia: null,
        estado_asistencia: 'presente',
        creado_por_nombre: 'Admin CAU',
        creado_en: '2026-11-17T09:15:00-03:00',
        editable: true
    },
    {
        id: 11,
        grupo_id: 3,
        grupo_nombre: 'Módulo 3 · Comunicación (CAA)',
        color: '#7c3aed',
        es_rehabilitacion: true,
        paciente_id: 102,
        paciente: 'Benjamín Ríos',
        dni: '51023412',
        cobertura: 'OSUNSAM',
        nro_certificado: null,
        start: '2026-11-18T08:30:00-03:00',
        end: '2026-11-18T09:00:00-03:00',
        description: 'Evaluación CAA',
        observaciones: null,
        ausencia: null,
        estado_asistencia: 'programado',
        creado_por_nombre: 'Laura Admin',
        creado_en: '2026-11-16T14:00:00-03:00',
        editable: true
    },
    {
        id: 12,
        grupo_id: 1,
        grupo_nombre: 'Módulo 1 · Rehab Compleja',
        color: '#059669',
        es_rehabilitacion: true,
        paciente_id: 103,
        paciente: 'Sofía Herrera',
        dni: '37882104',
        cobertura: 'Swiss Medical',
        nro_certificado: 'SM-99',
        start: '2026-11-18T08:30:00-03:00',
        end: '2026-11-18T09:00:00-03:00',
        description: 'Jornada Simple',
        observaciones: null,
        ausencia: 'sin_aviso',
        estado_asistencia: 'sin_aviso',
        creado_por_nombre: 'Admin CAU',
        creado_en: '2026-11-16T15:00:00-03:00',
        editable: true
    },
    {
        id: 13,
        grupo_id: 1,
        grupo_nombre: 'Módulo 1 · Rehab Compleja',
        color: '#059669',
        es_rehabilitacion: true,
        paciente_id: 104,
        paciente: 'Carlos Méndez',
        dni: '24511309',
        cobertura: 'OSPOCE',
        nro_certificado: null,
        start: '2026-11-19T09:30:00-03:00',
        end: '2026-11-19T10:00:00-03:00',
        description: 'Rehab miembro superior',
        observaciones: null,
        ausencia: 'con_aviso',
        estado_asistencia: 'con_aviso',
        creado_por_nombre: 'Admin CAU',
        creado_en: '2026-11-17T11:00:00-03:00',
        editable: true
    },
    {
        id: 14,
        grupo_id: 1,
        grupo_nombre: 'Módulo 1 · Rehab Compleja',
        color: '#059669',
        es_rehabilitacion: true,
        paciente_id: 105,
        paciente: 'Luciana Acosta',
        dni: '28994120',
        cobertura: 'Medicus',
        nro_certificado: null,
        start: '2026-11-21T09:00:00-03:00',
        end: '2026-11-21T09:30:00-03:00',
        description: 'Control sábado',
        observaciones: null,
        ausencia: null,
        estado_asistencia: 'programado',
        creado_por_nombre: 'Admin CAU',
        creado_en: '2026-11-17T11:30:00-03:00',
        editable: true
    }
];

const TURNOS_FKT_MOCK = [
    {
        id: 201,
        grupo_id: 7,
        grupo_nombre: 'FKT',
        color: '#0891B2',
        es_rehabilitacion: false,
        paciente_id: 201,
        paciente: 'Martín Domínguez',
        dni: '35221908',
        cobertura: 'OSPOCE',
        nro_certificado: null,
        start: '2026-11-18T08:30:00-03:00',
        end: '2026-11-18T09:00:00-03:00',
        description: 'Post-operatorio LCA',
        observaciones: null,
        ausencia: null,
        estado_asistencia: 'presente',
        creado_por_nombre: 'Admin CAU',
        creado_en: '2026-11-17T10:00:00-03:00',
        editable: true
    }
];

const mountedWrappers = [];

async function mountComponent({ modo = 'rehab', rol = 'administrativo', turnosRehab = TURNOS_REHAB_MOCK, turnosFkt = TURNOS_FKT_MOCK, grupos = GRUPOS_MOCK } = {}) {
    vi.mocked(turnosService.obtenerUsuarioActual).mockResolvedValue({ data: { id: 1, rol } });
    vi.mocked(turnosService.listarGrupos).mockResolvedValue({ data: grupos });
    vi.mocked(turnosService.obtenerGrupoFkt).mockResolvedValue({ data: FKT_GRUPO_MOCK });
    vi.mocked(turnosService.listarGrupales).mockImplementation(async (params) => {
        if (params?.solo_rehabilitacion) {
            const lista = params.grupo_id ? turnosRehab.filter((t) => Number(t.grupo_id) === Number(params.grupo_id)) : turnosRehab;
            return { data: lista.map((t) => ({ ...t })) };
        }
        if (params?.grupo_id) {
            return { data: turnosFkt.filter((t) => Number(t.grupo_id) === Number(params.grupo_id)).map((t) => ({ ...t })) };
        }
        return { data: [] };
    });
    vi.mocked(turnosService.obtenerAusenciasPaciente).mockResolvedValue({ data: { total: 1, con_aviso: 1, sin_aviso: 0 } });
    vi.mocked(turnosService.actualizarAsistenciaGrupal).mockResolvedValue({ data: { mensaje: 'ok' } });

    const wrapper = mount(AgendaBloquesGrupales, {
        props: { modo },
        global: {
            plugins: [[PrimeVue, { theme: 'none' }], ToastService],
            stubs: {
                Dialog: DialogStub,
                Toast: true
            }
        }
    });
    mountedWrappers.push(wrapper);
    await flushPromises();
    return wrapper;
}

describe('AgendaBloquesGrupales', () => {
    beforeEach(() => {
        vi.useFakeTimers();
        vi.setSystemTime(new Date('2026-11-18T12:00:00-03:00'));
        vi.clearAllMocks();
    });

    afterEach(() => {
        mountedWrappers.splice(0).forEach((w) => w.unmount());
        vi.useRealTimers();
    });

    it('renderiza únicamente las franjas horarias con turnos en el día activo, ordenadas cronológicamente', async () => {
        const wrapper = await mountComponent({ modo: 'rehab' });

        const bloques = wrapper.findAll('[data-testid^="franja-bloque-"]');
        expect(bloques).toHaveLength(2);
        expect(bloques[0].attributes('data-testid')).toBe('franja-bloque-08:30');
        expect(bloques[1].attributes('data-testid')).toBe('franja-bloque-10:30');

        expect(bloques[0].text()).toContain('08:30 – 09:00');
        expect(bloques[0].text()).toContain('Franja de 08:30 hs');
        expect(bloques[0].text()).toContain('2 pacientes · 0 presentes');
        expect(bloques[0].text()).toContain('Benjamín Ríos');
        expect(bloques[0].text()).toContain('Sofía Herrera');

        expect(bloques[1].text()).toContain('10:30 – 11:00');
        expect(bloques[1].text()).toContain('1 pacientes · 1 presentes');
        expect(bloques[1].text()).toContain('Marcos Pereyra');
    });

    it('muestra los 5 días hábiles Lun–Vie con conteo de pacientes y permite cambiar de día o saltar a un sábado', async () => {
        const wrapper = await mountComponent({ modo: 'rehab' });

        const dayButtons = wrapper.findAll('[data-testid^="day-pill-"]');
        expect(dayButtons).toHaveLength(5);
        expect(dayButtons[0].text()).toContain('Lun');
        expect(dayButtons[0].text()).toContain('16/11');
        expect(dayButtons[0].text()).toContain('0 pac.');
        expect(dayButtons[2].text()).toContain('Mié');
        expect(dayButtons[2].text()).toContain('18/11');
        expect(dayButtons[2].text()).toContain('3 pac.');
        expect(dayButtons[3].text()).toContain('Jue');
        expect(dayButtons[3].text()).toContain('19/11');
        expect(dayButtons[3].text()).toContain('1 pac.');

        // Cambiar a Jueves 19/11
        await wrapper.find('[data-testid="day-pill-2026-11-19"]').trigger('click');
        expect(wrapper.text()).toContain('Carlos Méndez');
        expect(wrapper.text()).not.toContain('Marcos Pereyra');

        // Saltar a Sábado 21/11 mediante selector de fecha
        const dateInput = wrapper.find('[data-testid="input-fecha-activa"]');
        await dateInput.setValue('2026-11-21');
        expect(wrapper.find('[data-testid="day-pill-2026-11-21"]').exists()).toBe(true);
        expect(wrapper.text()).toContain('Luciana Acosta');
    });

    it('filtra en vivo por los 4 KPIs, por equipo y por texto de búsqueda', async () => {
        const wrapper = await mountComponent({ modo: 'rehab' });

        expect(wrapper.find('[data-testid="kpi-all"]').text()).toContain('3');
        expect(wrapper.find('[data-testid="kpi-presente"]').text()).toContain('1');
        expect(wrapper.find('[data-testid="kpi-programado"]').text()).toContain('1');
        expect(wrapper.find('[data-testid="kpi-ausente"]').text()).toContain('1');

        // Filtrar por Presentes
        await wrapper.find('[data-testid="kpi-presente"]').trigger('click');
        expect(wrapper.text()).toContain('Marcos Pereyra');
        expect(wrapper.text()).not.toContain('Benjamín Ríos');
        expect(wrapper.text()).not.toContain('Sofía Herrera');

        // Volver a Total del día
        await wrapper.find('[data-testid="kpi-all"]').trigger('click');
        expect(wrapper.text()).toContain('Benjamín Ríos');

        // Buscar por cobertura o DNI
        await wrapper.find('[data-testid="input-busqueda"]').setValue('OSUNSAM');
        expect(wrapper.text()).toContain('Benjamín Ríos');
        expect(wrapper.text()).not.toContain('Marcos Pereyra');
        await wrapper.find('[data-testid="input-busqueda"]').setValue('');

        // Filtrar por equipo
        await wrapper.find('[data-testid="select-filtro-grupo"]').setValue('3');
        await flushPromises();
        expect(turnosService.listarGrupales).toHaveBeenLastCalledWith({ solo_rehabilitacion: 1, grupo_id: 3 });
        expect(wrapper.text()).toContain('Benjamín Ríos');
        expect(wrapper.text()).not.toContain('Marcos Pereyra');
    });

    it('permite alternar entre vista Por Franja Horaria y Por Equipo en modo rehab', async () => {
        const wrapper = await mountComponent({ modo: 'rehab' });

        await wrapper.find('[data-testid="btn-vista-equipo"]').trigger('click');
        const equipos = wrapper.findAll('[data-testid^="equipo-bloque-"]');
        expect(equipos).toHaveLength(2);
        expect(equipos[0].text()).toContain('Módulo 1 · Rehab Compleja');
        expect(equipos[0].text()).toContain('Marcos Pereyra');
        expect(equipos[1].text()).toContain('Módulo 3 · Comunicación (CAA)');
        expect(equipos[1].text()).toContain('Benjamín Ríos');
    });

    it('en modo fkt carga el grupo FKT, oculta filtros de equipo y consulta por grupo_id', async () => {
        const wrapper = await mountComponent({ modo: 'fkt' });

        expect(turnosService.obtenerGrupoFkt).toHaveBeenCalledTimes(1);
        expect(turnosService.listarGrupales).toHaveBeenCalledWith({ grupo_id: 7 });
        expect(wrapper.text()).toContain('Grupo FKT');
        expect(wrapper.text()).toContain('Martín Domínguez');
        expect(wrapper.find('[data-testid="select-filtro-grupo"]').exists()).toBe(false);
        expect(wrapper.find('[data-testid="btn-vista-equipo"]').exists()).toBe(false);
        expect(wrapper.find('[data-testid="sesiones-201"]').text()).toBe('1/1 sesiones de FKT');
    });

    it('en modo rpg muestra el contador sobre todas las sesiones del paciente', async () => {
        vi.mocked(turnosService.obtenerGrupoRpg).mockResolvedValue({
            data: { id: 8, nombre: 'RPG', color: '#7C3AED', es_rehabilitacion: false }
        });
        const wrapper = await mountComponent({
            modo: 'rpg',
            turnosFkt: [
                { ...TURNOS_FKT_MOCK[0], id: 301, grupo_id: 8, grupo_nombre: 'RPG', start: '2026-11-18T10:00:00-03:00' },
                { ...TURNOS_FKT_MOCK[0], id: 302, grupo_id: 8, grupo_nombre: 'RPG', start: '2026-11-25T10:00:00-03:00' }
            ]
        });

        expect(turnosService.obtenerGrupoRpg).toHaveBeenCalledTimes(1);
        expect(wrapper.text()).toContain('Grupo RPG');
        expect(wrapper.find('[data-testid="sesiones-301"]').text()).toBe('1/2 sesiones de RPG');
    });

    it('marca al paciente de FKT con 2 faltas sin aviso en las últimas 10 sesiones', async () => {
        const base = TURNOS_FKT_MOCK[0];
        const serie = Array.from({ length: 10 }, (_, indice) => ({
            ...base,
            id: 400 + indice,
            start: `2026-11-${String(indice + 1).padStart(2, '0')}T08:30:00-03:00`,
            estado_asistencia: indice === 8 || indice === 9 ? 'sin_aviso' : 'presente',
            ausencia: indice === 8 || indice === 9 ? 'sin_aviso' : null
        }));
        serie[7].start = '2026-11-18T08:30:00-03:00';
        const wrapper = await mountComponent({ modo: 'fkt', turnosFkt: serie });

        expect(wrapper.find('[data-testid="falta-seguido-407"]').text()).toBe('Falta seguido');
    });

    it('no marca al paciente de FKT con una sola falta sin aviso', async () => {
        const base = TURNOS_FKT_MOCK[0];
        const serie = Array.from({ length: 10 }, (_, indice) => ({
            ...base,
            id: 500 + indice,
            start: `2026-10-${String(indice + 1).padStart(2, '0')}T08:30:00-03:00`,
            estado_asistencia: indice === 9 ? 'sin_aviso' : 'presente',
            ausencia: indice === 9 ? 'sin_aviso' : null
        }));
        serie[0].start = '2026-11-18T08:30:00-03:00';
        const wrapper = await mountComponent({ modo: 'fkt', turnosFkt: serie });

        expect(wrapper.find('[data-testid="falta-seguido-500"]').exists()).toBe(false);
    });

    it('al hacer clic en un botón rápido de asistencia actualiza sin abrir el modal de detalle', async () => {
        const wrapper = await mountComponent({ modo: 'rehab' });

        const btnPresente = wrapper.find('[data-testid="quick-asistencia-11-presente"]');
        await btnPresente.trigger('click');
        await flushPromises();

        expect(turnosService.actualizarAsistenciaGrupal).toHaveBeenCalledWith(11, 'presente');
        expect(wrapper.find('[data-testid="modal-dialog"]').exists()).toBe(false);
        expect(wrapper.find('[data-testid="kpi-presente"]').text()).toContain('2');
    });

    it('al hacer clic en + Sumar a las HH:MM abre el Dialog modal con la fecha y hora precargadas', async () => {
        const wrapper = await mountComponent({ modo: 'rehab' });

        await wrapper.find('[data-testid="btn-sumar-franja-08:30"]').trigger('click');
        const modal = wrapper.find('[data-testid="modal-dialog"]');
        expect(modal.exists()).toBe(true);
        expect(modal.attributes('data-modal')).toBe('true');

        const inputFechaHora = wrapper.find('[data-testid="input-nuevo-fecha-inicio"]');
        expect(inputFechaHora.element.value).toBe('2026-11-18T08:30');
    });

    it('al hacer clic sobre la fila del paciente abre el Dialog de detalle con auditoría y acciones', async () => {
        const wrapper = await mountComponent({ modo: 'rehab' });

        await wrapper.find('[data-testid="paciente-row-10"]').trigger('click');
        await flushPromises();

        const modal = wrapper.find('[data-testid="modal-dialog"]');
        expect(modal.exists()).toBe(true);
        expect(modal.attributes('data-header')).toBe('Detalle de turno');
        expect(modal.text()).toContain('Marcos Pereyra');
        expect(modal.text()).toContain('31402881');
        expect(modal.text()).toContain('Medicus');
        expect(modal.text()).toContain('Cargado por Admin CAU');
        expect(turnosService.obtenerAusenciasPaciente).toHaveBeenCalledWith(101);
        expect(modal.text()).toContain('Editar');
        expect(modal.text()).toContain('Eliminar');
    });

    it('navega entre semanas con Semana anterior, Semana siguiente y Hoy', async () => {
        const wrapper = await mountComponent({ modo: 'rehab' });

        await wrapper.find('[data-testid="btn-semana-siguiente"]').trigger('click');
        expect(wrapper.find('[data-testid="day-pill-2026-11-25"]').exists()).toBe(true);

        await wrapper.find('[data-testid="btn-semana-anterior"]').trigger('click');
        expect(wrapper.find('[data-testid="day-pill-2026-11-18"]').exists()).toBe(true);

        await wrapper.find('[data-testid="btn-semana-anterior"]').trigger('click');
        expect(wrapper.find('[data-testid="day-pill-2026-11-11"]').exists()).toBe(true);

        await wrapper.find('[data-testid="btn-hoy"]').trigger('click');
        expect(wrapper.find('[data-testid="day-pill-2026-11-18"]').exists()).toBe(true);
    });

    it('permite buscar paciente con alerta de 3+ ausencias sin aviso y crear turno en modo Tanda en FKT', async () => {
        const wrapper = await mountComponent({ modo: 'fkt' });

        vi.mocked(turnosService.buscarPacientes).mockResolvedValue({
            data: { pacientes: [{ id: 500, nombre: 'Laura', apellido: 'Gómez', dni: '34912110' }] }
        });
        vi.mocked(turnosService.obtenerAusenciasPaciente).mockResolvedValue({
            data: { total: 4, con_aviso: 1, sin_aviso: 3 }
        });
        vi.mocked(turnosService.crearGrupal).mockResolvedValue({
            data: { message: 'ok', modo: 'tanda', cantidad_creada: 4 }
        });

        await wrapper.find('[data-testid="btn-nuevo-turno"]').trigger('click');
        await wrapper.find('[data-testid="btn-carga-tanda"]').trigger('click');

        const searchInput = wrapper.find('[data-testid="input-buscar-paciente"]');
        await searchInput.setValue('Gómez');
        await searchInput.trigger('input');
        await flushPromises();

        const li = wrapper.find('ul li');
        expect(li.exists()).toBe(true);
        await li.trigger('click');
        await flushPromises();

        expect(wrapper.text()).toContain('3 ausencias sin aviso');

        const saveBtn = wrapper.findAll('[data-testid="modal-dialog"] button').find((b) => b.text().includes('Guardar'));
        await saveBtn.trigger('click');
        await flushPromises();

        expect(turnosService.crearGrupal).toHaveBeenCalledWith(
            expect.objectContaining({
                grupo_id: 7,
                paciente_id: 500,
                modo: 'tanda',
                cantidad: 4,
                hora: '08:30',
                frecuencia_semanas: 1
            })
        );
    });

    it('permite editar y eliminar un turno desde el modal de detalle', async () => {
        vi.mocked(turnosService.actualizarGrupal).mockResolvedValue({ data: { message: 'ok' } });
        vi.mocked(turnosService.eliminarGrupal).mockResolvedValue({ data: { message: 'ok' } });

        const wrapper = await mountComponent({ modo: 'rehab' });

        await wrapper.find('[data-testid="paciente-row-10"]').trigger('click');
        await flushPromises();

        const editBtn = wrapper.findAll('[data-testid="modal-dialog"] button').find((b) => b.text().includes('Editar'));
        await editBtn.trigger('click');

        const saveEditBtn = wrapper
            .findAll('[data-testid="modal-dialog"]')
            .find((m) => m.attributes('data-header') === 'Editar turno')
            .findAll('button')
            .find((b) => b.text().includes('Guardar'));
        await saveEditBtn.trigger('click');
        await flushPromises();

        expect(turnosService.actualizarGrupal).toHaveBeenCalledWith(
            10,
            expect.objectContaining({
                fecha_inicio: '2026-11-18T10:30:00',
                motivo: 'Kinesiología motora'
            })
        );

        vi.mocked(turnosService.consultarBajaGrupal).mockResolvedValue({
            data: {
                cantidad: 10,
                ids: [11, 20],
                alcance: 'posteriores_del_grupo',
                grupo_nombre: 'Módulo 3 · Comunicación (CAA)',
                paciente_nombre: 'Ríos Benjamín'
            }
        });
        vi.mocked(turnosService.eliminarGrupal).mockResolvedValue({
            data: { message: 'Turno grupal eliminado', cantidad_eliminada: 8 }
        });

        await wrapper.find('[data-testid="paciente-row-11"]').trigger('click');
        await flushPromises();
        const deleteBtn = wrapper.findAll('[data-testid="modal-dialog"] button').find((b) => b.text().includes('Eliminar'));
        await deleteBtn.trigger('click');
        await flushPromises();

        expect(turnosService.eliminarGrupal).not.toHaveBeenCalled();
        const confirmacion = wrapper.find('[data-testid="confirmacion-baja"]');
        expect(confirmacion.text()).toContain('10');
        expect(confirmacion.text()).toContain('Ríos Benjamín');
        expect(confirmacion.text()).toContain('Módulo 3 · Comunicación (CAA)');

        await wrapper.find('[data-testid="btn-cancelar-baja"]').trigger('click');
        expect(turnosService.eliminarGrupal).not.toHaveBeenCalled();

        const deleteOtraVez = wrapper.findAll('[data-testid="modal-dialog"] button').find((b) => b.text().includes('Eliminar'));
        await deleteOtraVez.trigger('click');
        await flushPromises();
        await wrapper.find('[data-testid="btn-confirmar-baja"]').trigger('click');
        await flushPromises();
        expect(turnosService.eliminarGrupal).toHaveBeenCalledWith(11, { ids: [11, 20] });
    });

    it('un segundo clic en Eliminar no dispara otra consulta mientras la primera sigue', async () => {
        let resolver;
        vi.mocked(turnosService.consultarBajaGrupal).mockImplementation(
            () => new Promise((resolve) => {
                resolver = resolve;
            })
        );
        const wrapper = await mountComponent({ modo: 'rehab' });
        await wrapper.find('[data-testid="paciente-row-11"]').trigger('click');
        await flushPromises();
        const deleteBtn = wrapper.findAll('[data-testid="modal-dialog"] button').find((b) => b.text().includes('Eliminar'));
        await deleteBtn.trigger('click');
        await deleteBtn.trigger('click');

        expect(turnosService.consultarBajaGrupal).toHaveBeenCalledTimes(1);
        resolver({
            data: {
                cantidad: 1,
                ids: [11],
                paciente_nombre: 'Ríos Benjamín',
                grupo_nombre: 'Módulo 3 · Comunicación (CAA)'
            }
        });
        await flushPromises();
    });

    it('en FKT eliminar saca solo el turno abierto', async () => {
        vi.mocked(turnosService.eliminarGrupal).mockResolvedValue({ data: { message: 'ok', cantidad_eliminada: 1 } });
        const wrapper = await mountComponent({ modo: 'fkt' });

        await wrapper.find('[data-testid="paciente-row-201"]').trigger('click');
        await flushPromises();
        const deleteBtn = wrapper.findAll('[data-testid="modal-dialog"] button').find((b) => b.text().includes('Eliminar'));
        await deleteBtn.trigger('click');
        await flushPromises();

        expect(turnosService.consultarBajaGrupal).not.toHaveBeenCalled();
        expect(turnosService.eliminarGrupal).toHaveBeenCalledWith(201);
    });

    it('en rehabilitación la tanda arma varias líneas y envía tanda_anual', async () => {
        vi.mocked(turnosService.buscarPacientes).mockResolvedValue({
            data: { pacientes: [{ id: 500, nombre: 'Laura', apellido: 'Gómez', dni: '34912110' }] }
        });
        vi.mocked(turnosService.crearGrupal).mockResolvedValue({
            data: { message: 'ok', modo: 'tanda_anual', cantidad_creada: 104, lineas: [{ grupo_id: 1, cantidad_creada: 104 }] }
        });
        const wrapper = await mountComponent({ modo: 'rehab' });

        await wrapper.find('[data-testid="btn-nuevo-turno"]').trigger('click');
        await wrapper.find('[data-testid="btn-carga-tanda"]').trigger('click');
        await wrapper.find('[data-testid="input-tanda-fecha-base"]').setValue('2026-11-24');
        await wrapper.find('[data-testid="select-linea-grupo-0"]').setValue('1');
        await wrapper.find('[data-testid="dia-linea-0-0"]').trigger('click');
        await wrapper.find('[data-testid="dia-linea-0-2"]').trigger('click');
        await wrapper.find('[data-testid="input-linea-hora-0"]').setValue('09:00');
        await wrapper.find('[data-testid="input-linea-motivo-0"]').setValue('Kinesiología');

        expect(wrapper.find('[data-testid="btn-quitar-linea-0"]').exists()).toBe(false);
        expect(wrapper.find('[data-testid="resumen-tanda-anual"]').text()).toContain('104');

        await wrapper.find('[data-testid="btn-sumar-linea"]').trigger('click');
        await wrapper.find('[data-testid="select-linea-grupo-1"]').setValue('3');
        await wrapper.find('[data-testid="dia-linea-1-0"]').trigger('click');
        await wrapper.find('[data-testid="input-linea-hora-1"]').setValue('11:00');
        await wrapper.find('[data-testid="input-linea-motivo-1"]').setValue('Fono');

        await wrapper.find('[data-testid="input-buscar-paciente"]').setValue('Gómez');
        await wrapper.find('[data-testid="input-buscar-paciente"]').trigger('input');
        await flushPromises();
        await wrapper.find('ul li').trigger('click');

        const saveBtn = wrapper.findAll('[data-testid="modal-dialog"] button').find((b) => b.text().includes('Guardar'));
        await saveBtn.trigger('click');
        await flushPromises();

        expect(turnosService.crearGrupal).toHaveBeenCalledWith(
            expect.objectContaining({
                modo: 'tanda_anual',
                paciente_id: 500,
                fecha_inicio: '2026-11-24',
                lineas: [
                    expect.objectContaining({
                        grupo_id: 1,
                        dias_semana: [0, 2],
                        hora: '09:00',
                        frecuencia_semanas: 1,
                        motivo: 'Kinesiología'
                    }),
                    expect.objectContaining({
                        grupo_id: 3,
                        dias_semana: [0],
                        hora: '11:00',
                        frecuencia_semanas: 1,
                        motivo: 'Fono'
                    })
                ]
            })
        );
    });

    it('permite una tanda anual con un único grupo autorizado y conserva la vista de los demás grupos', async () => {
        vi.mocked(turnosService.buscarPacientes).mockResolvedValue({
            data: { pacientes: [{ id: 500, nombre: 'Laura', apellido: 'Gómez', dni: '34912110' }] }
        });
        vi.mocked(turnosService.crearGrupal).mockResolvedValue({ data: { cantidad_creada: 104 } });
        const grupos = [
            ...GRUPOS_MOCK.map((grupo) => ({ ...grupo, puede_gestionar_turnos_grupales: [1, 3].includes(grupo.id) })),
            { id: 90, nombre: 'Grupo sin permiso', es_rehabilitacion: true, puede_gestionar_turnos_grupales: false }
        ];
        const wrapper = await mountComponent({ rol: 'profesional', grupos });
        expect(wrapper.text()).toContain('Grupo sin permiso');
        await wrapper.get('[data-testid="btn-nuevo-turno"]').trigger('click');
        await wrapper.get('[data-testid="btn-carga-tanda"]').trigger('click');

        const grupoTanda = wrapper.get('[data-testid="select-grupo-tanda-profesional"]');
        expect(grupoTanda.findAll('option').map((opcion) => opcion.element.value)).toEqual(['', '1', '3']);
        await grupoTanda.setValue('3');
        await wrapper.get('[data-testid="input-tanda-fecha-base"]').setValue('2026-11-24');
        await wrapper.get('[data-testid="dia-linea-0-0"]').trigger('click');
        await wrapper.get('[data-testid="input-linea-hora-0"]').setValue('09:00');
        await wrapper.get('[data-testid="btn-sumar-linea"]').trigger('click');
        await wrapper.get('[data-testid="dia-linea-1-2"]').trigger('click');
        await wrapper.get('[data-testid="input-linea-hora-1"]').setValue('10:00');
        expect(wrapper.find('[data-testid="select-linea-grupo-0"]').exists()).toBe(false);
        expect(wrapper.find('[data-testid="select-linea-grupo-1"]').exists()).toBe(false);

        await wrapper.get('[data-testid="input-buscar-paciente"]').setValue('Gómez');
        await wrapper.get('[data-testid="input-buscar-paciente"]').trigger('input');
        await flushPromises();
        await wrapper.get('ul li').trigger('click');
        const saveBtn = wrapper.findAll('[data-testid="modal-dialog"] button').find((button) => button.text() === 'Guardar');
        await saveBtn.trigger('click');
        await flushPromises();

        expect(turnosService.crearGrupal).toHaveBeenCalledWith(
            expect.objectContaining({
                modo: 'tanda_anual',
                paciente_id: 500,
                lineas: [expect.objectContaining({ grupo_id: 3 }), expect.objectContaining({ grupo_id: 3 })]
            })
        );
    });

    it('no envía la tanda anual si dos líneas del mismo grupo se superponen', async () => {
        vi.mocked(turnosService.buscarPacientes).mockResolvedValue({
            data: { pacientes: [{ id: 500, nombre: 'Laura', apellido: 'Gómez', dni: '34912110' }] }
        });
        const wrapper = await mountComponent({ modo: 'rehab' });
        await wrapper.find('[data-testid="btn-nuevo-turno"]').trigger('click');
        await wrapper.find('[data-testid="btn-carga-tanda"]').trigger('click');
        await wrapper.find('[data-testid="input-tanda-fecha-base"]').setValue('2026-11-24');
        await wrapper.find('[data-testid="input-buscar-paciente"]').setValue('Gómez');
        await wrapper.find('[data-testid="input-buscar-paciente"]').trigger('input');
        await flushPromises();
        await wrapper.find('ul li').trigger('click');

        await wrapper.find('[data-testid="select-linea-grupo-0"]').setValue('1');
        await wrapper.find('[data-testid="dia-linea-0-2"]').trigger('click');
        await wrapper.find('[data-testid="input-linea-hora-0"]').setValue('09:00');
        await wrapper.find('[data-testid="input-linea-duracion-0"]').setValue('45');
        await wrapper.find('[data-testid="btn-sumar-linea"]').trigger('click');
        await wrapper.find('[data-testid="select-linea-grupo-1"]').setValue('1');
        await wrapper.find('[data-testid="dia-linea-1-2"]').trigger('click');
        await wrapper.find('[data-testid="input-linea-hora-1"]').setValue('09:30');

        const saveBtn = wrapper.findAll('[data-testid="modal-dialog"] button').find((b) => b.text().includes('Guardar'));
        await saveBtn.trigger('click');
        await flushPromises();

        expect(turnosService.crearGrupal).not.toHaveBeenCalled();
        expect(wrapper.find('[data-testid="error-tanda-anual"]').text()).toContain('2');
        expect(wrapper.find('[data-testid="modal-dialog"]').exists()).toBe(true);
    });
});
