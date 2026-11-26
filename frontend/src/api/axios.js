import axios from 'axios';
import router from '@/router';

const baseURL = import.meta.env.VITE_API_URL || '/api';

const api = axios.create({
    baseURL,
    withCredentials: true
});

/**
 * Ruta en la que realmente está el usuario. Durante la carga inicial (el componente de la vista se importa
 * de forma diferida) `currentRoute` todavía es la ruta de arranque ('/', sin `matched` ni meta); en ese momento
 * se resuelve la URL del navegador para no tratar una página pública como privada.
 */
function rutaVigente() {
    const actual = router.currentRoute?.value;
    if (actual?.matched?.length || typeof router.resolve !== 'function' || typeof window === 'undefined') {
        return actual;
    }
    return router.resolve(window.location.pathname + window.location.search);
}

api.interceptors.response.use(
    (response) => response,
    (error) => {
        if (error.response?.status === 401) {
            const ruta = rutaVigente();
            const currentPath = ruta?.path || '';
            const publicPaths = ['/auth/login', '/recuperar', '/logout'];
            // Las rutas públicas (p. ej. /pantalla) lo declaran con meta.publica; no se compara por prefijo de texto.
            const isPublic = ruta?.meta?.publica === true || publicPaths.some((p) => currentPath.startsWith(p)) || currentPath.startsWith('/reset/');

            if (!isPublic) {
                router.push('/auth/login');
            }
        }
        return Promise.reject(error);
    }
);

export default api;
