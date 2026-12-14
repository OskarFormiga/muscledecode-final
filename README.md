# MuscleDecode - Group: Shadowing

> 🏆 **Winners of BitsxlaMarató 2026** (FIB, UPC, 11–13 December 2026), MuscleDecode challenge proposed by Vall d'Hebron.

Prototype for the **MuscleDecode** challenge (BitsxlaMarató 2026): read the axial T1 muscle MRI of a child with a rare neuromuscular disease, describe muscle by muscle what is affected (fat infiltration, atrophy) and what is spared, and compare that pattern with the patterns published for 10 diseases.

**It is not a diagnosis.** It is a support tool for specialists. Everything runs on one PC: the viewer listens on 127.0.0.1 and the LLM is local.

The viewer and the report are in Catalan; the code and these documents are in English.

| Document | For |
|---|---|
| [README.md](README.md) | Installing and starting everything (this page) |
| [DEVELOPMENT.md](DEVELOPMENT.md) | The next developer: map of the code, data flow, where to change what |
| [LIMITATIONS.md](LIMITATIONS.md) | What the tool cannot do and why the result must be read with care |
| [DEPENDENCIES.md](DEPENDENCIES.md) | Every library with its exact version |
| [docs/RUN.md](docs/RUN.md) | Details: validation run, timings, GPU, Ollama |
| [docs/DECISIONS.md](docs/DECISIONS.md) | Why each block is built the way it is |
| [docs/descripcion_tecnica_v2.md](docs/descripcion_tecnica_v2.md) | Technical reference (method, §1–§6) |

## 1. Install (once)

You need Windows or Linux, Python 3.10, git and, for the report, [Ollama](https://ollama.com). A CUDA GPU makes segmentation fast but is optional.

```powershell
git clone https://github.com/OskarFormiga/muscledecode-final.git
git clone https://github.com/MuscleMap/MuscleMap.git
cd muscledecode-final
python -m venv .venv
.venv\Scripts\activate
pip install torch==2.4.1 --index-url https://download.pytorch.org/whl/cu121   # GPU; for CPU only: pip install torch==2.4.1
pip install -r ..\MuscleMap\requirements.txt
pip install -e .[test,report]
pytest                                                                        # synthetic data only, ~30 s
ollama pull qwen3:8b                                                          # with internet, before the demo
```

The first segmentation downloads the MuscleMap wholebody v1.4 weights from Zenodo into `..\MuscleMap\scripts\models\`. Without internet, copy that folder from a PC that has it.

## 2. Prepare the cases

One subfolder per case, with the DICOM files inside (any depth). Keep it **outside** the repo folder and outside cloud-synced folders.

```
<cases>\col6\...   <cases>\lama2\...   <cases>\ttn\...
```

## 3. Start the viewer

```powershell
python -m muscledecode.ui C:\path\to\cases --musclemap ..\MuscleMap --papers "C:\path\to\papers" --llm
```

Open **http://127.0.0.1:8765/**. Each case appears in the side bar when its series are processed (a few minutes per case on a GPU, ~11 min per series on CPU, so start it before the demo).

| Option | Effect |
|---|---|
| `--papers <folder>` | Papers to cite (one subfolder per disease). Indexing takes ~25 s. |
| `--llm` | Local LLM (Ollama, `qwen3:8b`) writes the interpretation and answers the chat. Without it the report keeps «[A completar per l'especialista]». |
| `--names` | Show the folder name («DMD») instead of «Cas 01». It shows the answer next to the ranking. |
| `--port 8770` | Another port, if 8765 is taken. |
| `--ranking chance` | Order the diseases by how much they beat the same grades shuffled at random, with the verdict «Cap fitxa destaca» (default `compat`: order by compatibility). |

The **+** button next to «Pacients» uploads another case from the browser. The selector in the status bar switches the screen theme (Clar, Vall d'Hebron, Fosc, Daltonisme; remembered by the browser). «Informe» opens each report in a new browser tab (nothing is written to disk), with a bar to print or save it as PDF; the long one can also be saved as HTML. Two reports: the one-page report (PDF, through the browser's print dialog) and the long technical report (one self-contained HTML file: method, results, comparison with the literature and why the first comes out, interpretation, limitations, references).

## 4. Other entry points

```powershell
python -m muscledecode C:\path\to\cases\lama2 --musclemap ..\MuscleMap --papers "C:\path\to\papers" --llm   # one case → Catalan report on screen
python -m validation.evaluate --cases C:\path\to\cases --musclemap ..\MuscleMap                             # is the real disease in the top 3?
```

Neither writes anything to disk.

## Data rules (mandatory)

1. No patient data in the repo: no DICOM, NIfTI, masks, screenshots of a case or inventories.
2. Cases live outside the repo folder.
3. `git add` with explicit paths only. Never `git add .` or `git add -A`. Run `git status -sb` before each commit.
4. No images or DICOM headers to cloud services. Share only aggregate numbers.
5. Tests use synthetic data only.
