import { describe, expect, it } from 'vitest';
import { mount } from '@vue/test-utils';
import ModuloRehabilitacion from './ModuloRehabilitacion.vue';

describe('ModuloRehabilitacion', () => {
    it('muestra la agenda por bloques de rehabilitación', () => {
        const wrapper = mount(ModuloRehabilitacion, {
            global: {
                stubs: {
                    AgendaBloquesGrupales: {
                        props: ['modo'],
                        template: '<div data-testid="agenda-rehab">{{ modo }}</div>'
                    }
                }
            }
        });

        expect(wrapper.find('[data-testid="agenda-rehab"]').text()).toBe('rehab');
    });
});
