import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest';
import { mount, enableAutoUnmount, flushPromises } from '@vue/test-utils';
import { nextTick } from 'vue';

const mock = vi.hoisted(() => ({ tv: null }));
vi.mock('@/composables/usePantallaTV', async () => {
    const { ref } = await import('vue');
    mock.tv = {
        estado: ref('iniciando'),
        codigo: ref(''),
        tarjetas: ref([]),
        reconectando: ref(false),
        iniciar: vi.fn(),
        detener: vi.fn()
    };
    return { usePantallaTV: () => mock.tv };
});

const audio = vi.hoisted(() => ({ desbloquearAudio: vi.fn(() => Promise.resolve(true)) }));
vi.mock('@/utils/avisoSonoro', () => audio);

import PantallaTV from './PantallaTV.vue';

enableAutoUnmount(afterEach);

function montar() {
    return mount(PantallaTV, { attachTo: document.body });
}

describe('PantallaTV', () => {
    beforeEach(() => {
        mock.tv.estado.value = 'iniciando';
        mock.tv.codigo.value = '';
        mock.tv.tarjetas.value = [];
        mock.tv.reconectando.value = false;
        audio.desbloquearAudio.mockClear();
        mock.tv.iniciar.mockClear();
        mock.tv.detener.mockClear();
    });

    it('inicia al montar y detiene al desmontar', () => {
        const w = montar();
        expect(mock.tv.iniciar).toHaveBeenCalledTimes(1);
        w.unmount();
        expect(mock.tv.detener).toHaveBeenCalledTimes(1);
    });

    it('muestra el logo del CAU', () => {
        const img = montar().find('img');
        expect(img.attributes('alt')).toBe('CAU UNSAM');
        expect(img.attributes('src')).toBeTruthy();
    });

    it('iniciando muestra el mensaje de espera', () => {
        expect(montar().text()).toContain('Iniciando');
    });

    it('pendiente muestra la indicación y el código', () => {
        mock.tv.estado.value = 'pendiente';
        mock.tv.codigo.value = 'AB12CD';
        const w = montar();
        expect(w.text()).toContain('Pedile al director que cargue este código');
        expect(w.find('.codigo').text()).toBe('AB12CD');
    });

    it('limite pide probar en unos minutos', () => {
        mock.tv.estado.value = 'limite';
        expect(montar().text()).toContain('Probá en unos minutos');
    });

    it('vinculada muestra las tarjetas y no pide activar el sonido', () => {
        mock.tv.estado.value = 'vinculada';
        const w = montar();
        expect(w.text()).toContain('No hay turnos para mostrar por ahora');
        expect(w.text()).not.toContain('Reconectando');
        expect(w.text()).not.toContain('Activar sonido');
        expect(w.find('.sonido').exists()).toBe(false);
    });

    it('vinculada y reconectando muestra el aviso de reconexión en lugar de las tarjetas', () => {
        mock.tv.estado.value = 'vinculada';
        mock.tv.reconectando.value = true;
        const w = montar();
        expect(w.text()).toContain('Reconectando');
        expect(w.text()).not.toContain('No hay turnos');
    });

    it('habilita el audio al cargar y en cada clic o tecla', async () => {
        const w = montar();
        expect(audio.desbloquearAudio).toHaveBeenCalledTimes(1);
        window.dispatchEvent(new Event('pointerdown'));
        expect(audio.desbloquearAudio).toHaveBeenCalledTimes(2);
        window.dispatchEvent(new KeyboardEvent('keydown', { key: 'a' }));
        expect(audio.desbloquearAudio).toHaveBeenCalledTimes(3);
        w.unmount();
        audio.desbloquearAudio.mockClear();
        window.dispatchEvent(new Event('pointerdown'));
        expect(audio.desbloquearAudio).not.toHaveBeenCalled();
    });

    it('el reloj se actualiza cada segundo', async () => {
        vi.useFakeTimers();
        try {
            vi.setSystemTime(new Date(2026, 10, 16, 10, 0, 0));
            const w = montar();
            const antes = w.find('.reloj').text();
            vi.setSystemTime(new Date(2026, 10, 16, 10, 1, 0));
            await vi.advanceTimersByTimeAsync(1000);
            expect(w.find('.reloj').text()).not.toBe(antes);
        } finally {
            vi.useRealTimers();
        }
    });

    describe('pantalla completa', () => {
        let requestFullscreen;
        let exitFullscreen;
        let elementoCompleto;

        beforeEach(() => {
            elementoCompleto = null;
            requestFullscreen = vi.fn(async () => {
                elementoCompleto = document.documentElement;
            });
            exitFullscreen = vi.fn(async () => {
                elementoCompleto = null;
            });
            document.documentElement.requestFullscreen = requestFullscreen;
            document.exitFullscreen = exitFullscreen;
            Object.defineProperty(document, 'fullscreenElement', { configurable: true, get: () => elementoCompleto });
        });
        afterEach(() => {
            delete document.documentElement.requestFullscreen;
            delete document.exitFullscreen;
            delete document.fullscreenElement;
        });

        it('el botón entra en pantalla completa y se oculta al estar en ella', async () => {
            const w = montar();
            await w.find('.pantalla-completa').trigger('click');
            expect(requestFullscreen).toHaveBeenCalledTimes(1);
            document.dispatchEvent(new Event('fullscreenchange'));
            await nextTick();
            expect(w.find('.pantalla-completa').exists()).toBe(false);
            expect(w.find('main').classes()).toContain('completa');
        });

        it('al salir de pantalla completa (Esc) vuelve a mostrar el botón', async () => {
            elementoCompleto = document.documentElement;
            const w = montar();
            await nextTick();
            expect(w.find('.pantalla-completa').exists()).toBe(false);
            elementoCompleto = null;
            document.dispatchEvent(new Event('fullscreenchange'));
            await nextTick();
            expect(w.find('.pantalla-completa').exists()).toBe(true);
        });

        it('la tecla F alterna la pantalla completa', async () => {
            montar();
            window.dispatchEvent(new KeyboardEvent('keydown', { key: 'f' }));
            await flushPromises();
            expect(requestFullscreen).toHaveBeenCalledTimes(1);
            window.dispatchEvent(new KeyboardEvent('keydown', { key: 'F' }));
            await flushPromises();
            expect(exitFullscreen).toHaveBeenCalledTimes(1);
        });

        it('Ctrl+F (buscar) no activa la pantalla completa', async () => {
            montar();
            window.dispatchEvent(new KeyboardEvent('keydown', { key: 'f', ctrlKey: true }));
            await flushPromises();
            expect(requestFullscreen).not.toHaveBeenCalled();
        });

        it('si el navegador no soporta pantalla completa no falla', async () => {
            delete document.documentElement.requestFullscreen;
            const w = montar();
            await w.find('.pantalla-completa').trigger('click');
            expect(w.exists()).toBe(true);
        });
    });
});
