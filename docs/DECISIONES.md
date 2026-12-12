# Decisiones por bloque

Una entrada por bloque, **antes** de subir su código: qué hacen A y B, la evidencia, qué se queda y por qué.

## Bloque 1 · Ingesta (§1)

**Base:** la ingesta de A (`ingesta.py`), reescrita y reducida de 661 a ~190 líneas en `muscledecode/ingesta/` (lectura, curación, carga).

**De A se conserva:** lista blanca de etiquetas, agrupación por SeriesInstanceUID, orden por ImagePositionPatient, filtros de orientación, número de cortes y supresión grasa, duplicados por geometría.

**Se cambia:**
- Todo en memoria: devuelve un `Volumen` (contrato.py) en vez de escribir NIfTI en una carpeta temporal.
- Solo depende de SimpleITK (sin pydicom).
- Las series con supresión grasa (TIRM/STIR) se **descartan**: la biblia usa T1. A las dejaba pasar marcadas como no graduables.

**Se quita (no lo pide la biblia y no aparece en nuestros datos):** DICOM multiframe/Enhanced, duplicados por contenido segmentado, partir series con huecos (queda un aviso) y los avisos de geometría.

**De B:** nada en este bloque. Sus exclusiones estaban escritas a mano para dos pacientes concretos. La pila única por paciente y la exclusión de tórax y pie necesitan la región que detecta la segmentación, así que pasan al bloque 3.

**Umbrales (decisión técnica, sin calibrar):** axial si |normal·z| ≥ 0,8; mínimo 5 cortes; duplicada si solapa ≥ 80 % en z con la misma FrameOfReference; supresión si el nombre lo dice o TI entre 80 y 300 ms.

**Comprobación:** 5 tests con el caso sintético único (`tests/sintetico.py`). En local, con los casos reales: 9 casos leídos en ≤ 1,1 s cada uno; el de DMD queda sin series (solo TIRM); un duplicado descartado; ningún aviso de huecos.
