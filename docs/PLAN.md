# Plan · muscledecode-final

La referencia es [`descripcion_tecnica_v2.md`](descripcion_tecnica_v2.md). Cada carpeta del código corresponde a una sección.
**A** = repo de equipo `muscledecode` · **B** = visor local (`musclemap_visor.py`, `analisi.py`, `visor.html`).

## Estructura

```
muscledecode-final/
├─ docs/            descripcion_tecnica_v2.md · PLAN.md · DECISIONES.md
├─ muscledecode/
│  ├─ contrato.py           §0  objetos en memoria entre bloques + validador
│  ├─ ingesta/              §1  series DICOM → volúmenes en memoria, pila por paciente
│  ├─ segmentacion/         §2  módulo aislado (Ports & Adapters)
│  │  ├─ puerto.py              interfaz: Volumen → Mascara
│  │  ├─ musclemap.py           adaptador MuscleMap wholebody 1.4
│  │  └─ escala_pediatrica.py   5 cortes × 5 factores, gana el que más músculo encuentra
│  ├─ cuantificacion/       §3
│  │  ├─ regiones.py            etiqueta → músculo/lado/región, «no avaluable»
│  │  ├─ grasa.py               N4, refs subcutánea / p10 músculo, % por píxel
│  │  ├─ mercuri.py             10/30/60/90, estabilidad ±10 %
│  │  └─ signos.py              S1–S11
│  ├─ comparador/           §4  whitelist 28 músculos → ranking → top 3 / «no concloent»
│  │  └─ patrones_musculares.json
│  ├─ informe/              §5  BM25 local · LLM local · control de citas y grados
│  └─ ui/                   §6  servidor local + visor.html en catalán
├─ validacion/              §4.4 leave-one-out (fuera del flujo clínico)
└─ tests/                   solo datos sintéticos
```

## Contrato entre bloques (en memoria)

Se reutiliza el esquema `case.json v1` de A (`docs/CONTRATO.md` y `contrato.py`), con un cambio: la descripción técnica pide **nada en disco**, así que `series[].image` y `series[].mask` pasan a ser objetos en memoria (array + spacing + afín) en lugar de rutas a ficheros. El `case.json` sigue sirviendo como exportación y para los tests.

```
Ingesta ──Volumen──▶ Segmentación ──Mascara──▶ Cuantificación ──muscles[]+signos──▶ Comparador ──pattern_match──▶ Informe ─▶ UI
```

## Qué versión gana en cada bloque

| § | Bloque | Base | Por qué | Se toma del otro |
|---|---|---|---|---|
| 1 | Ingesta | **A** | `ingesta.py` con tests, detección de duplicados y comprobación de grasa | De B: la pila única por paciente y la lectura en memoria (A escribe NIfTI en una carpeta temporal, que en Windows acaba en disco) |
| 2 | Segmentación | **A** | `segmentacion.py` ya prueba factores 1,25–2,4, como pide §2.1 | De B: la ejecución en memoria. Se envuelve detrás de `puerto.py` |
| 3 | Cuantificación | **B** | Cumple §3.2 al pie de la letra: N4, subcutánea = 100 %, p10 = 0 %, umbrales 10/30/60/90. A usa 10/30/50/75 y `min(p10, grasa/2,5)`, que no coincide con la descripción, y saca 2/8 en el top 3 | De A: «no graduable» por poco contraste, «no avaluable», la distribución de la grasa (S1–S3) y los tests |
| 4 | Comparador | **A** | `comparador.py` con tests: signos con peso 3 y salida en `pattern_match` | De B: el umbral de «no concloent» y el LOO en `validacion/` |
| 5 | Informe | **A** | `informe_llm.py`: LLM local solo por loopback, validador de citas y números, huecos para el especialista | Falta el **BM25 sobre los ~55 artículos**: A recupera solo de las fichas. Hay que confirmar que tenemos ese corpus en local |
| 6 | Interfaz | **B** | `visor.html` es la única interfaz que existe, y ya está en catalán | Leerá el contrato en vez de recalcular |

> Una advertencia sobre el bloque 3: A congeló su configuración antes de ver los resultados de T7. Si mejoramos los grados después de haberlos visto, hay que decirlo en la demo. No es una validación ciega.

## Calendario (hora de Madrid)

| Cuándo | Qué | Comprobación |
|---|---|---|
| Sáb 19:00–20:00 | Contrato, estructura y tests sintéticos vacíos | `pytest` en verde |
| Sáb 20:00–22:00 | Bloques 1 y 2 detrás del puerto, más un **camino de punta a punta** con grados provisionales | 1 caso: DICOM → tabla de músculos |
| Sáb 22:00–01:00 | **Bloque 3 (prioridad)**: grasa de B + controles de A, y repetir los 9 casos | Top 3 frente al 2/8 de A, con el mismo comparador |
| Sáb 01:00–02:30 | Bloque 4: whitelist, «no concloent» y LOO | LOO reproducible |
| Dom 08:00–10:00 | Bloque 6: el visor lee el contrato | Demo completa en local |
| Dom 10:00–11:30 | Bloque 5: informe, y BM25 solo si hay corpus | Informe sin citas inventadas |
| Dom 11:30–12:00 | Congelar y ensayar la demo | Fin del hacking a las 12:00 |
| Dom 13:30 | **DemoFair** | |
