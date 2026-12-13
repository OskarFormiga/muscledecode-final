# Dependencies

Exact versions of the environment the prototype was built and tested in (Windows 11, Python 3.10.11, CPU). The demo PC used the same versions with the CUDA 12.1 build of torch.

## Direct dependencies

| Package | Version | Used for | Needed by |
|---|---|---|---|
| numpy | 1.24.4 | arrays everywhere | core |
| scipy | 1.15.3 | morphology, distance transforms (signs, fat map) | core |
| SimpleITK | 2.5.8 | DICOM reading, bias correction | core |
| torch | 2.4.1 | MuscleMap inference | segmentation |
| monai | 1.3.2 | MuscleMap network and sliding-window inference | segmentation |
| pypdf | 7.3.1 | text of the papers for the report library | report |
| pytest | 9.2.0 | tests | development |

The standard library covers the rest: the HTTP server, PNG encoding, BM25 and the Ollama client have no third-party dependency. The viewer is one HTML file with no JavaScript libraries.

## External tools and models

| Tool | Version | Used for |
|---|---|---|
| Python | 3.10.11 | runtime |
| MuscleMap | git `35a2138` (2026-10-25), wholebody weights v1.4 | segmentation model, https://github.com/MuscleMap/MuscleMap (MIT) |
| Ollama | any recent release | local LLM server on 127.0.0.1:11434 |
| qwen3:8b | Ollama tag | writes the interpretation and answers the chat |
| Raleway | 4.026 (variable, weights 100–900) | the printable report's typeface, bundled in `muscledecode/ui/fonts/` with its licence (SIL Open Font License 1.1); served locally at `/font/raleway.ttf` |
| Vall d'Hebron logo | `muscledecode/ui/logo/vh.svg` (master RGB, blue, unmodified) | trademark of its owner, Vall d'Hebron Barcelona Hospital Campus; used in the viewer (sidebar and faint background symbol) and at the top of both reports; served at `/logo/vh.svg` and embedded in the scientific report |
| Node.js | 20.19.5 | only to check the viewer's script syntax (`node --check`) |

## Full environment (pip freeze)

Generated with `python -m pip freeze` in the virtual environment. It includes MuscleMap's own requirements (`MuscleMap/requirements.txt`), some of which our code does not import.

```
cloudpickle==3.1.3
colorama==0.4.6
contourpy==1.3.2
customtkinter==5.2.2
cycler==0.12.1
darkdetect==0.8.0
exceptiongroup==1.3.2
filelock==4.1.0
fonttools==4.65.0
fsspec==2026.9.0
ImageIO==2.38.0
iniconfig==2.3.1
Jinja2==3.1.6
joblib==1.6.0
kiwisolver==1.5.1
lazy-loader==0.6
MarkupSafe==3.0.4
matplotlib==3.9.4
monai==1.3.2
mpmath==1.3.0
networkx==3.4.2
nibabel==5.2.1
numpy==1.24.4
packaging==26.4
pandas==2.0.3
pillow==11.3.0
pluggy==1.7.0
portalocker==3.1.1
psutil==6.1.1
pyflakes==4.0.3
Pygments==2.21.0
pyparsing==3.3.3
pypdf==7.3.1
pytest==9.2.0
python-dateutil==3.0.0
pytz==2026.6
PyWavelets==1.8.0
pywin32==312
scikit-image==0.21.0
scikit-learn==1.3.2
scipy==1.15.3
simpleitk==2.5.8
six==1.17.0
sympy==1.14.0
threadpoolctl==3.8.0
tifffile==2025.5.10
tomli==2.5.0
torch==2.4.1
tqdm==4.67.1
transforms3d==0.4.2
typing_extensions==4.16.0
tzdata==2026.6
```

To regenerate after an upgrade: `python -m pip freeze` and replace the block above.
