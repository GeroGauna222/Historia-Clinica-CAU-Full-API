import { afterEach, describe, it, expect, vi, beforeEach } from 'vitest';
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
        atencionesService.enviar.mockReset();
    });

    afterEach(() => vi.useRealTimers());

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

    it.each(['sin huecos', 'con preferencia', 'preferencia borrada'])('envía la solicitud y muestra la confirmación (%s)', async (caso) => {
        vi.useFakeTimers({ toFake: ['Date'] });
        vi.setSystemTime(new Date(2026, 11, 7, 8));
        const horario = '2026-12-09T10:00:00';
        atencionesService.consultarDni.mockResolvedValue({ data: { existe: true, faltantes: [] } });
        atencionesService.confirmarIdentidad.mockResolvedValue({ data: { solicitud_id: 4, visita_token: 'tok' } });
        atencionesService.listarEspecialidades.mockResolvedValue({ data: [{ codigo: 'kinesiologia', nombre: 'Kinesiología' }] });
        atencionesService.listarHuecos.mockResolvedValue({ data: caso === 'sin huecos' ? [] : ['2026-12-08T14:00:00', horario] });
        atencionesService.enviar.mockResolvedValue({ data: { ok: true } });
        const wrapper = mount(AtencionesPublico, { global: { plugins: [PrimeVue] } });
        await wrapper.get('[data-testid="input-dni"]').setValue('30111001');
        await wrapper.get('[data-testid="btn-continuar"]').trigger('click');
        await flushPromises();
        const especialidad = wrapper.findAll('button').find((button) => button.text() === 'Kinesiología');
        await especialidad.trigger('click');
        await flushPromises();
        await wrapper.get('[data-testid="orden-no"]').trigger('click');

        if (caso !== 'sin huecos') {
            expect(wrapper.find(`[data-testid="hueco-${horario}"]`).exists()).toBe(false);
            await wrapper.get('[data-testid="dia-2026-12-09"]').trigger('click');
            await wrapper.get(`[data-testid="hueco-${horario}"]`).trigger('click');
            expect(wrapper.get(`[data-testid="hueco-${horario}"]`).attributes('aria-pressed')).toBe('true');
            await wrapper.get('[data-testid="dia-2026-12-08"]').trigger('click');
            expect(wrapper.get('[data-testid="horario-elegido"]').text()).toContain('10:00');
            await wrapper.get('button[aria-label="Semana siguiente"]').trigger('click');
            await flushPromises();
            expect(wrapper.get('[data-testid="horario-elegido"]').text()).toContain('10:00');
        }
        if (caso === 'preferencia borrada') await wrapper.get('[data-testid="sin-preferencia"]').trigger('click');

        await wrapper.get('[data-testid="btn-enviar"]').trigger('click');
        await flushPromises();
        expect(atencionesService.enviar).toHaveBeenCalledWith(4, expect.any(FormData), 'tok');
        const form = atencionesService.enviar.mock.calls[0][1];
        expect(JSON.parse(form.get('respuestas'))).toEqual(caso === 'con preferencia' ? { horario_inicio: horario, orden_medica: 'no' } : { orden_medica: 'no' });
        expect(wrapper.get('h1').text()).toBe('Solicitud enviada');
        expect(wrapper.text()).toContain('Gracias por confiar en nosotros');
        expect(wrapper.text()).toContain('correo electrónico y WhatsApp');
    });
});
