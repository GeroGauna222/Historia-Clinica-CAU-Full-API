import { describe, it, expect, vi, beforeEach } from 'vitest';

const push = vi.fn();
let rutaActual = { path: '/' };
let rutaResuelta = null;
vi.mock('@/router', () => ({
    default: {
        push: (...a) => push(...a),
        resolve: () => rutaResuelta,
        currentRoute: {
            get value() {
                return rutaActual;
            }
        }
    }
}));

import api from './axios';

async function simular401(path, meta = {}) {
    // Una ruta ya navegada trae `matched`; la de arranque no.
    rutaActual = { path, meta, matched: [{}] };
    const handler = api.interceptors.response.handlers[0].rejected;
    await handler({ response: { status: 401 } }).catch(() => {});
}

describe('interceptor 401', () => {
    beforeEach(() => push.mockClear());

    it('en una página privada redirige al login', async () => {
        await simular401('/turnos');
        expect(push).toHaveBeenCalledWith('/auth/login');
    });
    it('en una ruta que solo empieza como /pantalla pero no es pública (administración) sí redirige al login', async () => {
        await simular401('/pantalla-de-llamados');
        expect(push).toHaveBeenCalledWith('/auth/login');
    });
    it('en una ruta con meta.publica (/pantalla) no redirige al login', async () => {
        await simular401('/pantalla', { publica: true });
        expect(push).not.toHaveBeenCalled();
    });
    it('tampoco redirige con barra final o distinto caso, porque lo decide la meta de la ruta', async () => {
        await simular401('/pantalla/', { publica: true });
        await simular401('/Pantalla', { publica: true });
        expect(push).not.toHaveBeenCalled();
    });
    it('sigue sin redirigir en el login', async () => {
        await simular401('/auth/login');
        expect(push).not.toHaveBeenCalled();
    });
    it('durante el arranque (navegación inicial sin terminar) usa la URL real y no redirige en /pantalla', async () => {
        rutaActual = { path: '/', meta: {}, matched: [] };
        rutaResuelta = { path: '/pantalla', meta: { publica: true } };
        const handler = api.interceptors.response.handlers[0].rejected;
        await handler({ response: { status: 401 } }).catch(() => {});
        expect(push).not.toHaveBeenCalled();
    });
    it('durante el arranque en una página privada igual redirige al login', async () => {
        rutaActual = { path: '/', meta: {}, matched: [] };
        rutaResuelta = { path: '/turnos', meta: {} };
        const handler = api.interceptors.response.handlers[0].rejected;
        await handler({ response: { status: 401 } }).catch(() => {});
        expect(push).toHaveBeenCalledWith('/auth/login');
    });
});
