import { afterEach, describe, it, expect, vi, beforeEach } from 'vitest';
import { mount, flushPromises } from '@vue/test-utils';
import PrimeVue from 'primevue/config';

vi.mock('@/service/atencionesService', () => ({
    default: {
        listar: vi.fn(),
        listarHuecos: vi.fn(),
        agendar: vi.fn(),
        contactar: vi.fn(),
        descartar: vi.fn()
    }
}));

import atencionesService from '@/service/atencionesService';
import SolicitudesAtencion from './SolicitudesAtencion.vue';

const DialogStub = {
    props: ['visible'],
    template: '<div v-if="visible" data-testid="dialogo-solicitud"><slot /><slot name="footer" /></div>'
};

const solicitudPendiente = {
    id: 1,
    nombre: 'ANA',
    apellido: 'GOMEZ',
    dni: '30111001',
    especialidad: 'Traumatología',
    especialidad_codigo: 'traumatologia',
    estado: 'pendiente',
    respuestas: { motivo: 'Dolor de rodilla' },
    archivos: []
};

describe('SolicitudesAtencion', () => {
    beforeEach(() => {
        vi.useFakeTimers({ toFake: ['Date'] });
        vi.setSystemTime(new Date(2026, 11, 2, 12));
        atencionesService.listar.mockResolvedValue({ data: [solicitudPendiente] });
        atencionesService.listarHuecos.mockResolvedValue({ data: ['2026-12-04T09:00:00'] });
        atencionesService.agendar.mockResolvedValue({ data: { estado: 'agendada', turno_id: 9 } });
    });

    afterEach(() => vi.useRealTimers());

    it('abre la solicitud en un dialogo centrado', async () => {
        const wrapper = mount(SolicitudesAtencion, { global: { plugins: [PrimeVue], stubs: { Dialog: DialogStub } } });
        await flushPromises();
        await wrapper.get('[data-testid="fila-solicitud-1"] button').trigger('click');
        expect(wrapper.get('[data-testid="dialogo-solicitud"]').isVisible()).toBe(true);
        expect(wrapper.text()).toContain('Datos cargados');
        expect(wrapper.text()).toContain('Dolor de rodilla');
        expect(wrapper.text()).toContain('Motivo');
        expect(wrapper.text()).toContain('Sin preferencia de horario');
    });

    it('distingue los cuatro estados con texto y color', async () => {
        const estados = [
            ['pendiente', 'Pendiente', 'warn'],
            ['contactada', 'Contactada', 'info'],
            ['agendada', 'Agendada', 'success'],
            ['descartada', 'Descartada', 'danger']
        ];
        atencionesService.listar.mockResolvedValue({ data: estados.map(([estado], index) => ({ ...solicitudPendiente, id: index + 1, estado })) });
        const wrapper = mount(SolicitudesAtencion, { global: { plugins: [PrimeVue], stubs: { Dialog: DialogStub } } });
        await flushPromises();

        estados.forEach(([, etiqueta, severidad], index) => {
            const tag = wrapper.get(`[data-testid="fila-solicitud-${index + 1}"] .p-tag`);
            expect(tag.text()).toBe(etiqueta);
            expect(tag.classes()).toContain(`p-tag-${severidad}`);
        });
    });

    it('agendar manda el horario elegido', async () => {
        const wrapper = mount(SolicitudesAtencion, { global: { plugins: [PrimeVue], stubs: { Dialog: DialogStub } } });
        await flushPromises();
        await wrapper.get('[data-testid="fila-solicitud-1"]').trigger('click');
        await wrapper.get('[data-testid="btn-agendar"]').trigger('click');
        await flushPromises();
        await wrapper.get('[data-testid="hueco-2026-12-04T09:00:00"]').trigger('click');
        expect(atencionesService.agendar).toHaveBeenCalledWith(1, '2026-12-04T09:00:00');
    });

    it('sin especialidad el boton agendar esta deshabilitado', async () => {
        atencionesService.listar.mockResolvedValue({
            data: [{ ...solicitudPendiente, especialidad: null, especialidad_codigo: null }]
        });
        const wrapper = mount(SolicitudesAtencion, { global: { plugins: [PrimeVue], stubs: { Dialog: DialogStub } } });
        await flushPromises();
        await wrapper.get('[data-testid="fila-solicitud-1"]').trigger('click');
        expect(wrapper.get('[data-testid="btn-agendar"]').attributes('disabled')).toBeDefined();
    });

    it('avisa y actualiza los huecos si otro operador reservó el horario', async () => {
        atencionesService.listarHuecos
            .mockResolvedValueOnce({ data: ['2026-12-04T09:00:00'] })
            .mockResolvedValueOnce({ data: ['2026-12-04T09:30:00'] });
        atencionesService.agendar.mockRejectedValueOnce({
            response: { status: 409, data: { error: 'El horario elegido ya no está disponible' } }
        });
        const wrapper = mount(SolicitudesAtencion, { global: { plugins: [PrimeVue], stubs: { Dialog: DialogStub } } });
        await flushPromises();
        await wrapper.get('[data-testid="fila-solicitud-1"]').trigger('click');
        await wrapper.get('[data-testid="btn-agendar"]').trigger('click');
        await flushPromises();
        await wrapper.get('[data-testid="hueco-2026-12-04T09:00:00"]').trigger('click');
        await flushPromises();

        expect(wrapper.get('[role="alert"]').text()).toBe('El horario elegido ya no está disponible');
        expect(wrapper.find('[data-testid="hueco-2026-12-04T09:00:00"]').exists()).toBe(false);
        expect(wrapper.get('[data-testid="hueco-2026-12-04T09:30:00"]').exists()).toBe(true);
    });
});
