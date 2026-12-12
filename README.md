# MuscleDecode · versión integrada

Prototipo para el reto **MuscleDecode** (Vall d'Hebron, BitsxlaMarató 2026): describir, músculo a músculo, qué se ve en una RM muscular T1 de un niño con una enfermedad neuromuscular rara (infiltración grasa, atrofia, qué está afectado y qué conservado) y compararlo con los patrones publicados.

**No es un diagnóstico.** Es una herramienta de apoyo para especialistas. Todo se ejecuta en local.

## Cómo se construye

Partimos de cero y subimos el código **bloque a bloque**. En cada bloque comparamos las dos versiones que ya existen:

- **A**: el repo de equipo `muscledecode` (CLI con tests y `case.json` como contrato).
- **B**: el visor local (`musclemap_visor.py`, `analisi.py`, `visor.html`).

Por cada bloque: qué hace cada versión, con qué evidencia, qué se queda y por qué. La decisión se anota en `docs/DECISIONES.md` antes de subir el código.

## Bloques previstos

| # | Bloque | Entrada → salida | Estado |
|---|---|---|---|
| 1 | Ingesta DICOM | carpeta del caso → series axiales T1 con geometría | hecho |
| 2 | Segmentación (MuscleMap) | serie → máscara de etiquetas | pendiente |
| 3 | Grasa y grado por músculo | imagen + máscara → % grasa, grado 0–4 | pendiente |
| 4 | Signos y comparador | grados → P1–P7, compatibilidad con las fichas | pendiente |
| 5 | Informe | `case.json` → informe en catalán con citas verificadas | pendiente |
| 6 | Interfaz | visor en catalán | pendiente |

## Normas de datos (obligatorias)

1. Ningún dato de paciente entra en el repo: ni DICOM, ni NIfTI, ni máscaras, ni capturas de un caso, ni inventarios.
2. Los datos viven fuera de la carpeta del repo.
3. `git add` siempre con rutas explícitas. Nunca `git add .` ni `git add -A`. Antes de cada commit, `git status -sb`.
4. Nada de imágenes ni cabeceras DICOM a servicios en la nube.
5. Los tests usan solo datos sintéticos.

## Probar

```
pip install -e .[test]
pytest
```
