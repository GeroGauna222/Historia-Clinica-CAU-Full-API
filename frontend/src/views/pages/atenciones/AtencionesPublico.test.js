import { describe, it, expect, vi, beforeEach } from 'vitest';
import { mount, flushPromises } from '@vue/test-utils';
import PrimeVue from 'primevue/config';

vi.mock('@/service/atencionesService', () => ({
    default: {
        consultarDni: vi.fn(),
        confirmarIdentidad: vi.fn(),
        listarEspecialidades: vi.fn(),
        listarHuecos: vi.fn(),
        enviar: vi.fn()
    }
}));

import atencionesService from '@/service/atencionesService';
import AtencionesPublico from './AtencionesPublico.vue';

describe('AtencionesPublico', () => {
    beforeEach(() => {
        atencionesService.consultarDni.mockReset();
        atencionesService.confirmarIdentidad.mockReset();
        atencionesService.listarEspecialidades.mockReset();
        atencionesService.listarHuecos.mockResolvedValue({ data: [] });
    });

    it('un DNI completo pasa a especialidad sin pedir otra vez los datos', async () => {
        atencionesService.consultarDni.mockResolvedValue({
            data: { existe: true, nombre: 'ANA', apellido: 'GOMEZ', faltantes: [] }
        });
        atencionesService.confirmarIdentidad.mockResolvedValue({
            data: { solicitud_id: 4, visita_token: 'tok', nombre: 'ANA', apellido: 'GOMEZ' }
        });
        atencionesService.listarEspecialidades.mockResolvedValue({ data: [] });
        const wrapper = mount(AtencionesPublico, { global: { plugins: [PrimeVue] } });
        await wrapper.get('[data-testid="input-dni"]').setValue('30111001');
        await wrapper.get('[data-testid="btn-continuar"]').trigger('click');
        await flushPromises();
        expect(wrapper.text()).toContain('ANA GOMEZ');
        expect(wrapper.text()).toContain('Elegí una especialidad');
        expect(atencionesService.confirmarIdentidad).toHaveBeenCalled();
    });

    it('kinesiologia sin orden habilita el envio', async () => {
        const wrapper = mount(AtencionesPublico, {
            props: { inicioPaso: 'pedido', inicioEspecialidad: 'kinesiologia' },
            global: { plugins: [PrimeVue] }
        });
        await wrapper.get('[data-testid="orden-no"]').trigger('click');
        expect(wrapper.get('[data-testid="btn-enviar"]').attributes('disabled')).toBeUndefined();
    });
});
