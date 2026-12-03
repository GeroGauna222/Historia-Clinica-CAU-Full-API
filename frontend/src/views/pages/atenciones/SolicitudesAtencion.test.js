import { describe, it, expect, vi, beforeEach } from 'vitest';
import { mount, flushPromises } from '@vue/test-utils';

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
    estado: 'pendiente'
};

describe('SolicitudesAtencion', () => {
    beforeEach(() => {
        atencionesService.listar.mockResolvedValue({ data: [solicitudPendiente] });
        atencionesService.listarHuecos.mockResolvedValue({ data: ['2026-12-04T09:00:00'] });
        atencionesService.agendar.mockResolvedValue({ data: { estado: 'agendada', turno_id: 9 } });
    });

    it('abre la solicitud en un dialogo centrado', async () => {
        const wrapper = mount(SolicitudesAtencion, { global: { stubs: { Dialog: DialogStub } } });
        await flushPromises();
        await wrapper.get('[data-testid="fila-solicitud-1"]').trigger('click');
        expect(wrapper.get('[data-testid="dialogo-solicitud"]').isVisible()).toBe(true);
    });

    it('agendar manda el horario elegido', async () => {
        const wrapper = mount(SolicitudesAtencion, { global: { stubs: { Dialog: DialogStub } } });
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
        const wrapper = mount(SolicitudesAtencion, { global: { stubs: { Dialog: DialogStub } } });
        await flushPromises();
        await wrapper.get('[data-testid="fila-solicitud-1"]').trigger('click');
        expect(wrapper.get('[data-testid="btn-agendar"]').attributes('disabled')).toBeDefined();
    });
});
