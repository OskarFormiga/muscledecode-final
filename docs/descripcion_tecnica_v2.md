# MuscleDecode — Descripción técnica y funcional del sistema (v2, corregida)

Prototipo para analizar resonancias magnéticas (RM) musculares de niños con enfermedades neuromusculares raras. El sistema estima la infiltración grasa de cada músculo, señala qué músculos están afectados y cuáles se conservan, y compara ese patrón con la literatura publicada. El resultado es una descripción estructurada músculo por músculo y un ranking de patrones compatibles. **No es un diagnóstico:** es una herramienta de apoyo que revisa y firma un especialista.

**Requisitos transversales del reto:** todo corre en local y offline. Las imágenes, las máscaras y los informes se procesan **en memoria**, sin escribir nada en disco. Los modelos son locales y no se reentrena nada con los casos.

## Principio arquitectónico clave: segmentación aislada

Los modelos de segmentación disponibles están entrenados con adultos y fallan en niños por la diferencia de escala. Por eso **la etapa 2 (Segmentación) es un módulo desacoplado** con un contrato de entrada y salida fijo (patrón *Ports & Adapters*):

- **Entrada:** volumen NIfTI **en memoria** (tensor de intensidades + spacing + matriz afín). Es un contrato de datos, no un archivo.
- **Salida:** máscara volumétrica en memoria, en la misma rejilla de píxeles que la entrada, con una etiqueta por músculo, hueso y lado.
- **Sustituibilidad:** el modelo y el ajuste de escala pediátrico viven dentro de este módulo. Cuando existan modelos pediátricos, se sustituye entero sin tocar la ingesta, la cuantificación, el comparador ni la interfaz.

---

## 1. Ingesta de datos

### 1.1 Adquisición DICOM
Estudios de RM muscular en DICOM. **El sistema usa secuencias axiales T1**, que son las que tenemos. Dixon daría un % de grasa real y queda como mejora futura; el sistema no depende de ella.

### 1.2 Curación de series
**Ya implementado:**
- Agrupación por serie (SeriesInstanceUID).
- Ordenación por posición física real (ImagePositionPatient), no por número de instancia.
- Exclusión de series fuera de cobertura (tórax, tobillo/pie) y de duplicados.
- **Pila única por paciente:** se unen las series de la cadera al tobillo, sin niveles repetidos.

**Planificado (v2):** filtrado automático por orientación (ImageOrientationPatient), por tipo de secuencia y grosor, y un mínimo de cortes por serie.

### 1.3 Carga en memoria
Lectura con SimpleITK (que usa GDCM por debajo). Se extrae el volumen de intensidades con su geometría y se separa de los metadatos clínicos. El volumen pasa a la etapa 2 **en memoria**, sin escribir NIfTI en disco.

---

## 2. Segmentación muscular (módulo aislado)

Modelo: **MuscleMap wholebody v1.4** (licencia MIT, segmenta sobre T1). Devuelve **músculos y huesos**, con lado derecho e izquierdo.

### 2.1 Ajuste de escala pediátrico (adaptador eliminable)
A tamaño real, el modelo confunde la anatomía infantil (por ejemplo, lee el muslo como si fuera la pierna). La solución es hacerle ver la imagen «de adulto», indicándole un tamaño de píxel mayor:

1. Se toman **5 cortes de prueba** de la serie.
2. Se segmentan con **5 factores de escala**: 1,25 · 1,5 · 1,75 · 2,0 · 2,4.
3. **Gana el factor que encuentra más vóxeles de músculo** de la extremidad inferior.
4. Se segmenta la serie entera **una sola vez** con ese factor.

La imagen no se remuestrea: solo cambia el tamaño de píxel que ve el modelo. La máscara vuelve en la rejilla original, así que no hace falta desescalar.

**Probado y descartado (con datos):**
- Escala calculada midiendo fémur/tibia: 47 % de músculos esperados frente a ~62 %. Para medir el hueso hay que segmentarlo bien primero, que es justo lo que falla.
- Elegir la escala por coherencia anatómica por serie: 57,7 % y 12 músculos imposibles.
- Combinar escalas: 58 %.

**Resultado:** ~62 % de los músculos esperados encontrados, 0 etiquetas imposibles (45 cortes, 5 pacientes). Hay respaldo bibliográfico: ampliar la imagen mejora los modelos de adultos en niños (Liu et al. 2024, arXiv 2404.13185).

### 2.2 Inferencia
Segmentación de la serie completa con el factor elegido. La máscara es la referencia espacial para toda la cuantificación.

---

## 3. Cuantificación

### 3.1 Regiones anatómicas y alertas
- Cada etiqueta se asigna a músculo, compartimento y lado (D/E).
- **Los huesos que aparecen indican la región** del corte (pelvis, muslo o pierna).
- **«No avaluable»:** si un músculo esperado en esa región no aparece, **no se da por sano**. Se marca ❗ «no avaluable / possible substitució greixosa» y llega como NA al comparador y a la interfaz.
- Morfometría: **área transversal por corte** (en mm², con el tamaño de píxel del DICOM). Los cortes están separados ~8 mm y no hay referencia pediátrica, así que **no se afirma atrofia ni hipertrofia**.

### 3.2 Grasa y escala de Mercuri
1. **Corrección de brillo N4:** quita el sombreado de las bobinas, para que un músculo sano cerca de la antena no parezca graso.
2. **Dos referencias por corte:**
   - **100 % grasa** = grasa subcutánea (mediana del anillo bajo la piel).
   - **0 % grasa** = **músculo limpio** del propio paciente (percentil 10 del músculo).
   - *No* se usan hueso cortical ni aire: son negros en T1 pero no representan «0 % grasa», y sobreestimarían la grasa.
3. **% de grasa por píxel:** según su brillo entre las dos referencias. Es una **estimación a partir de T1**, no una fracción grasa medida.
4. **Por músculo y lado:** se encoge el borde 1–2 px y se promedia en la mitad central de sus cortes.
5. **Grado Mercuri 0–4** (0 = normal) con umbrales **fijos**: 10 / 30 / 60 / 90 %. Los cortes 30/60 vienen de la literatura; 10 y 90 son una decisión nuestra documentada.
6. **Estabilidad:** se comprueba si el grado cambia al mover los umbrales ±10 %.

### 3.3 Signos orientativos
11 signos descritos en la literatura (S1–S11):
- **S4–S11, a partir de los grados** (por ejemplo, semitendinoso más afectado que el resto de isquiotibiales, o el «trébol» preservado). Si falta un músculo, el signo queda «no calculable».
- **S1–S3, a partir de dónde está la grasa dentro del músculo** (borde del vasto lateral, sombra central del recto, borde sóleo–gemelos). Son **experimentales**: dependen mucho de la calidad del borde de la máscara.

Son signos orientativos, no patognomónicos.

---

## 4. Comparador con la literatura (Top-N)

### 4.1 Base de conocimiento
Fichas de patrones: **10 enfermedades × 28 músculos**, cada celda con estado (afectado/preservado/variable), rango de grado, peso y **cita verbatim con página**. Más los 11 signos.

### 4.2 Filtro de músculos (whitelist)
Justo antes del comparador se quedan solo los **28 músculos de las fichas**. Los huesos se descartan aquí, después de haber deducido la región.

### 4.3 Ranking
- Puntuación de **compatibilidad** (no probabilidad). Pesos fijos de la literatura, sin ajustar con los casos. Por cada músculo se usa el lado más afectado. Los signos pesan 3.
- **Top 3** con los hallazgos que apoyan y penalizan cada candidato, y sus citas.
- **«No concloent»** si los dos primeros están casi empatados.

### 4.4 Validación (fuera del flujo clínico)
Prueba **leave-one-out** con los 8 pacientes etiquetados (sin DMD): ¿está la enfermedad real en el top 3? Con 8 casos es una prueba de concepto, no una estadística. No se muestra al médico en cada caso.

---

## 5. Informe con RAG local

- **Biblioteca:** párrafos de los ~55 artículos (artículo + página) y las celdas de las fichas, indexados con **BM25** en local. Sin base de datos vectorial.
- **Recuperación:** búsqueda construida a partir de los grados, los NA, los signos y el top 3, filtrada por las enfermedades del top.
- **LLM local** (Ollama/llama.cpp, 3–8B en CPU): **solo redacta** con el JSON del paciente y los párrafos recuperados. En catalán, «patró compatible amb», nunca diagnóstico.
- **Control final:** cada cita debe estar entre los párrafos dados y cada grado mencionado debe coincidir con la tabla. Si no, se elimina la frase.

---

## 6. Interfaz (catalán, offline)

- **Visor:** cortes axiales con la máscara superpuesta y el mapa de grasa, navegable por la pila del paciente.
- **Tabla por músculo y lado (D/E):** % de grasa estimado, grado Mercuri, ❗ no avaluable y signos.
- **Prediagnòstic orientatiu:** top 3 de compatibilidad, con justificación y citas, y aviso de «no concloent».
- **Resum i preguntes:** informe redactado por el RAG y chat sobre las fuentes.
- **Trazabilidad:** cada hallazgo indica su corte y la escala usada en la segmentación.

---

## 7. Revisión del especialista

El médico revisa, corrige y firma el informe final. El sistema no emite diagnósticos.

---

## Limitaciones conocidas
- Modelo de adultos: ~62 % de los músculos esperados encontrados. Los músculos muy grasos no se reconocen a ninguna escala, y por eso salen como «no avaluable».
- La grasa se estima con T1, no se mide con Dixon.
- S1–S3 solo están descritos en las fichas para COL6, así que favorecen esa enfermedad.
- Las fuentes de TK2 y TPM3 son mayoritariamente de cohortes adultas.
- 8 pacientes etiquetados: la validación es una prueba de concepto.
