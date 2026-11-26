<script setup>
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue';
import { ordenarTarjetas, paginar } from '@/utils/pantallaTarjetas';
import '@/assets/pantalla.css';

const props = defineProps({
    tarjetas: { type: Array, default: () => [] },
    porPagina: { type: Number, default: 12 },
    // Se lee una sola vez al montar: cambiarla después no reinicia la rotación.
    rotacionMs: { type: Number, default: 10000 }
});

const pagina = ref(0);
const paginas = computed(() => paginar(ordenarTarjetas(props.tarjetas), props.porPagina));
const visibles = computed(() => paginas.value[pagina.value] || []);
// Con 10 o más filas la letra se achica; con 4 o menos se agranda (ver .densa y .grande).
const clasesEscala = computed(() => ({ densa: visibles.value.length >= 10, grande: visibles.value.length <= 4 }));
const COLOR_HEX = /^#[0-9A-Fa-f]{6}$/;
const MARCA = '#0f766e';

function marcaGrupo(tarjeta) {
    if (tarjeta?.tipo !== 'grupo') return null;
    return COLOR_HEX.test(tarjeta.color || '') ? tarjeta.color : MARCA;
}

// El temporizador se crea una sola vez al montar: que llegue un arreglo `tarjetas` nuevo (cada consulta)
// no lo reinicia ni cambia la página actual.
let timer = null;
onMounted(() => {
    timer = setInterval(() => {
        if (paginas.value.length > 1) pagina.value = (pagina.value + 1) % paginas.value.length;
    }, props.rotacionMs);
});
onBeforeUnmount(() => clearInterval(timer));
watch(
    () => paginas.value.length,
    (n) => {
        if (pagina.value >= n) pagina.value = 0;
    }
);
</script>

<template>
    <div class="tablero" :class="clasesEscala">
        <p v-if="!tarjetas.length" class="vacio">No hay turnos para mostrar por ahora</p>
        <div v-else class="lista">
            <div class="encabezado">
                <span>Consultorio</span>
                <span>Profesional</span>
                <span>En atención</span>
                <span>Siguientes</span>
            </div>
            <div v-for="t in visibles" :key="`${t.tipo}-${t.id}`" class="fila" :class="{ grupo: t.tipo === 'grupo' }" :style="marcaGrupo(t) ? { '--marca-grupo': marcaGrupo(t) } : null">
                <p class="consultorio">{{ t.consultorio || '—' }}</p>
                <p class="profesional"><template v-if="t.tipo === 'grupo'"><span class="etiqueta">Grupo</span> </template>{{ t.nombre }}</p>
                <div class="nombres">
                    <p v-if="!(t.en_atencion || []).length" class="nadie">—</p>
                    <p v-for="(p, i) in t.en_atencion || []" :key="i" class="en-atencion">{{ p.nombre }}</p>
                </div>
                <div class="nombres">
                    <p v-if="!(t.siguientes || []).length" class="nadie">—</p>
                    <p v-for="(p, i) in t.siguientes || []" :key="i" class="siguiente">{{ p.nombre }}</p>
                </div>
            </div>
        </div>
        <p v-if="paginas.length > 1" class="paginas">Página {{ pagina + 1 }} de {{ paginas.length }}</p>
    </div>
</template>

<style scoped>
/*
 * Colores: variables --pantalla-* de assets/pantalla.css; el contenedor debe tener la clase .pantalla-paleta.
 *
 * Tamaños: todo está en `em` a partir de una escala base. Por omisión depende del ancho y del alto del viewport
 * (min(1vw, 1.7vh)); un contenedor que no ocupe la pantalla (vista previa) puede fijarla con
 * `--pantalla-escala: 8px` (cualquier longitud) y no depender del viewport.
 *
 * Cuatro columnas fijas, las mismas del encabezado y de cada fila.
 */
.tablero {
    --escala-base: var(--pantalla-escala, min(1vw, 1.7vh));
    --factor: 1;
    --columnas: 6.5em 1.15fr 1.45fr 1.15fr;
    font-size: calc(var(--escala-base) * var(--factor));
    height: 100%;
    display: flex;
    flex-direction: column;
    min-height: 0;
    color: var(--pantalla-texto);
}
.tablero.grande {
    --factor: 1.25;
}
.tablero.densa {
    --factor: 0.82;
}
.lista {
    flex: 1;
    display: flex;
    flex-direction: column;
    min-height: 0;
}
.encabezado,
.fila {
    display: grid;
    grid-template-columns: var(--columnas);
    column-gap: 0.8em;
    align-items: center;
}
.encabezado {
    flex: 0 0 auto;
    padding: 0 0 0.35em;
    border-bottom: 2px solid var(--pantalla-marca);
    font-size: 0.95em;
    font-weight: 600;
    line-height: 1.2;
    color: var(--pantalla-marca);
}
.fila {
    flex: 1 1 0;
    min-height: 0;
    border-bottom: 1px solid var(--pantalla-borde);
    overflow: hidden;
}
.consultorio,
.profesional,
.nombres {
    min-width: 0;
    margin: 0;
}
.consultorio,
.profesional,
.en-atencion,
.siguiente,
.nadie {
    overflow-wrap: anywhere;
    margin: 0;
}
.consultorio {
    font-size: 2.4em;
    font-weight: 600;
    line-height: 1;
    color: var(--pantalla-marca);
}
.fila.grupo {
    background: color-mix(in srgb, var(--marca-grupo) 12%, #ffffff);
    box-shadow: inset 0.22em 0 0 var(--marca-grupo);
}
.fila.grupo .consultorio,
.etiqueta {
    color: var(--marca-grupo);
}
.etiqueta {
    font-size: 0.72em;
    font-weight: 700;
    margin-right: 0.45em;
}
.profesional {
    font-size: 1.35em;
    line-height: 1.15;
}
.nombres {
    display: flex;
    flex-direction: column;
    justify-content: center;
    gap: 0.05em;
}
.en-atencion {
    font-size: 2em;
    font-weight: 600;
    line-height: 1.05;
    color: var(--pantalla-marca);
}
.siguiente,
.nadie {
    font-size: 1.25em;
    line-height: 1.15;
    color: var(--pantalla-texto-suave);
}
.vacio {
    margin: auto;
    font-size: 2em;
    font-weight: 400;
    color: var(--pantalla-texto-suave);
}
.paginas {
    flex: 0 0 auto;
    text-align: right;
    font-size: 0.95em;
    line-height: 1.2;
    margin: 0.35em 0 0;
    color: var(--pantalla-texto-suave);
}
</style>
