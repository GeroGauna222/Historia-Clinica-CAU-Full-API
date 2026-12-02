import { flushPromises, mount } from '@vue/test-utils';
import { nextTick } from 'vue';
import { afterEach, describe, expect, it, vi } from 'vitest';
import PrimeVue from 'primevue/config';
import api from '@/api/axios';
import CalendarioGrupo from './CalendarioGrupo.vue';

const toast = vi.hoisted(() => ({ add: vi.fn() }));
vi.mock('primevue/usetoast', () => ({ useToast: () => toast }));
vi.mock('vue-router', () => ({ useRoute: () => ({ params: { grupoId: '7' } }) }));
vi.mock('@fullcalendar/vue3', () => ({ default: { name: 'FullCalendar', props: ['options'], template: '<div />' } }));
vi.mock('@/composables/useAgendaCalendar', () => ({ useAgendaCalendar: (options) => options }));
vi.mock('@/api/axios', () => ({ default: { get: vi.fn(), post: vi.fn(), patch: vi.fn() } }));

const Dialog = {
    props: ['visible', 'header'],
    template: '<section v-if="visible" :aria-label="header"><slot /><slot name="footer" /></section>'
};
const turno = {
    id: 5,
    paciente: 'Paciente de prueba',
    estado_asistencia: 'programado',
    start: '2026-11-24T09:00:00',
    end: '2026-11-24T09:30:00'
};
let wrapper;

async function mountCalendario(permiso) {
    api.get.mockImplementation(async (url) => {
        if (url === '/usuarios/me') return { data: { rol: 'profesional' } };
        if (url === '/grupos/7') return { data: { id: 7, nombre: 'Grupo', puede_gestionar_turnos_grupales: permiso.value } };
        if (url === '/turnos/grupales') return { data: [{ ...turno, editable: permiso.value }] };
        if (url.startsWith('/pacientes/buscar')) return { data: { pacientes: [{ id: 9, nombre: 'Paciente', apellido: 'Prueba', dni: '1' }] } };
        return { data: [] };
    });
    wrapper = mount(CalendarioGrupo, { global: { plugins: [[PrimeVue, { theme: 'none' }]], stubs: { Dialog, Toast: true, Textarea: true } } });
    await flushPromises();
    return wrapper.getComponent({ name: 'FullCalendar' }).props('options');
}

afterEach(() => {
    wrapper?.unmount();
    vi.resetAllMocks();
});

describe('CalendarioGrupo', () => {
    it('permite al profesional habilitado cargar un turno en el grupo abierto', async () => {
        const calendario = await mountCalendario({ value: true });
        api.post.mockResolvedValue({ data: { id: 6 } });
        calendario.dateClick({ date: new Date(2026, 10, 24, 9) });
        await nextTick();
        const dialogo = wrapper.get('[aria-label="Nuevo turno grupal"]');
        await dialogo.get('input[placeholder="Buscar por DNI o nombre..."]').setValue('Prueba');
        await flushPromises();
        await dialogo.get('li').trigger('click');
        await dialogo.findAll('button').find((button) => button.text() === 'Guardar').trigger('click');
        await flushPromises();

        expect(api.post).toHaveBeenCalledWith(
            '/turnos/grupales',
            expect.objectContaining({ grupo_id: 7, paciente_id: 9, modo: 'simple' }),
            { withCredentials: true }
        );
    });

    it('refresca los controles cuando un cambio de asistencia es denegado tras revocar el permiso', async () => {
        const permiso = { value: true };
        const calendario = await mountCalendario(permiso);
        const evento = calendario.events[0];
        calendario.eventClick({ event: { ...evento, start: new Date(evento.start), end: new Date(evento.end) } });
        await nextTick();
        permiso.value = false;
        api.patch.mockRejectedValue({ response: { status: 403, data: { error: 'El permiso fue revocado' } } });
        const presente = wrapper.findAll('button').find((button) => button.text() === 'Presente');
        await presente.trigger('click');
        await flushPromises();

        expect(toast.add).toHaveBeenCalledWith(expect.objectContaining({ detail: 'El permiso fue revocado' }));
        expect(api.get.mock.calls.filter(([url]) => url === '/grupos/7')).toHaveLength(2);
        calendario.dateClick({ date: new Date(2026, 10, 24, 9) });
        await nextTick();
        expect(wrapper.find('[aria-label="Nuevo turno grupal"]').exists()).toBe(false);
    });
});
