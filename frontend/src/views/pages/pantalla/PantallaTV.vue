<script setup>
import { onBeforeUnmount, onMounted, ref } from 'vue';
import PantallaTarjetas from '@/components/pantalla/PantallaTarjetas.vue';
import { usePantallaTV } from '@/composables/usePantallaTV';
import { desbloquearAudio } from '@/utils/avisoSonoro';
import logoCau from '@/assets/logo_cau_unsam2.png';
import '@/assets/pantalla.css';

const { estado, codigo, tarjetas, reconectando, iniciar, detener } = usePantallaTV();

const hora = ref('');
const pantallaCompleta = ref(false);
let relojTimer = null;
function actualizarHora() {
    hora.value = new Date().toLocaleTimeString('es-AR', { hour: '2-digit', minute: '2-digit' });
}

// El navegador solo permite la pantalla completa como respuesta a un gesto del usuario (clic o tecla), nunca automáticamente.
function sincronizarPantallaCompleta() {
    pantallaCompleta.value = Boolean(document.fullscreenElement);
}
async function entrarPantallaCompleta() {
    if (document.fullscreenElement || !document.documentElement.requestFullscreen) return;
    try {
        await document.documentElement.requestFullscreen();
    } catch {
        // Sin permiso (p. ej. el navegador lo bloquea): la pantalla sigue funcionando en ventana.
    }
}
async function alternarPantallaCompleta() {
    if (document.fullscreenElement) {
        await document.exitFullscreen?.();
    } else {
        await entrarPantallaCompleta();
    }
}
function alPresionarTecla(e) {
    desbloquearAudio();
    if ((e.key === 'f' || e.key === 'F') && !e.ctrlKey && !e.metaKey && !e.altKey) alternarPantallaCompleta();
}
function alApuntar() {
    desbloquearAudio();
}

onMounted(() => {
    actualizarHora();
    relojTimer = setInterval(actualizarHora, 1000);
    document.addEventListener('fullscreenchange', sincronizarPantallaCompleta);
    window.addEventListener('keydown', alPresionarTecla);
    window.addEventListener('pointerdown', alApuntar, true);
    sincronizarPantallaCompleta();
    desbloquearAudio();
    iniciar();
});
onBeforeUnmount(() => {
    clearInterval(relojTimer);
    document.removeEventListener('fullscreenchange', sincronizarPantallaCompleta);
    window.removeEventListener('keydown', alPresionarTecla);
    window.removeEventListener('pointerdown', alApuntar, true);
    detener();
});
</script>

<template>
    <main class="pantalla-tv pantalla-paleta" :class="{ completa: pantallaCompleta }">
        <header class="barra">
            <img :src="logoCau" alt="CAU UNSAM" class="logo" />
            <span class="reloj">{{ hora }}</span>
            <button v-if="!pantallaCompleta" class="pantalla-completa" type="button" title="Pantalla completa (tecla F)" @click="alternarPantallaCompleta">Pantalla completa</button>
        </header>

        <section v-if="estado === 'vinculada' && !reconectando" class="contenido">
            <PantallaTarjetas :tarjetas="tarjetas" />
        </section>
        <section v-else-if="estado === 'vinculada'" class="centro">
            <p class="mensaje">Reconectando…</p>
        </section>
        <section v-else-if="estado === 'pendiente'" class="centro">
            <p class="indicacion">Pedile al director que cargue este código en el sistema</p>
            <p class="codigo">{{ codigo }}</p>
        </section>
        <section v-else-if="estado === 'limite'" class="centro">
            <p class="mensaje">Probá en unos minutos</p>
        </section>
        <section v-else class="centro">
            <p class="mensaje">Iniciando…</p>
        </section>
    </main>
</template>

<style scoped>
/* Los colores vienen de .pantalla-paleta (assets/pantalla.css): el televisor es siempre blanco, sin depender del tema de la app. */
.pantalla-tv {
    position: fixed;
    inset: 0;
    display: flex;
    flex-direction: column;
    background: var(--pantalla-fondo);
    color: var(--pantalla-texto);
    font-family: 'Segoe UI', system-ui, sans-serif;
    padding: 1.1rem 2rem 0.9rem;
    gap: 0.75rem;
    overflow: hidden;
}
.pantalla-tv.completa {
    cursor: none;
}
.barra {
    display: flex;
    align-items: center;
    gap: 1.25rem;
    border-bottom: 2px solid var(--pantalla-marca);
    padding-bottom: 0.55rem;
}
.logo {
    display: block;
    height: 3.25rem;
    width: auto;
}
.reloj {
    margin-left: auto;
    font-size: 1.75rem;
    font-weight: 600;
    font-variant-numeric: tabular-nums;
    color: var(--pantalla-marca);
}
.pantalla-completa {
    font: inherit;
    font-size: 1rem;
    padding: 0.35rem 0.7rem;
    border-radius: 0;
    border: 1px solid var(--pantalla-marca);
    background: var(--pantalla-fondo);
    color: var(--pantalla-marca);
}
.pantalla-completa:focus-visible {
    outline: 2px solid var(--pantalla-marca);
    outline-offset: 2px;
}
.contenido {
    flex: 1;
    min-height: 0;
}
.centro {
    flex: 1;
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    gap: 2rem;
    text-align: center;
}
.indicacion,
.mensaje {
    font-size: clamp(1.5rem, 3vw, 3rem);
    color: var(--pantalla-texto-suave);
    margin: 0;
}
.codigo {
    font-size: clamp(4.5rem, 12vw, 11rem);
    font-weight: 600;
    letter-spacing: 0.12em;
    /* el espaciado se suma también tras la última letra: se compensa a la izquierda para que quede centrado */
    padding-left: 0.12em;
    color: var(--pantalla-marca);
    margin: 0;
}
</style>
