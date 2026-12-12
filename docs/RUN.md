# Running the 8-case evaluation

Run this on the PC with the GPU. **The cases never leave that PC and never go into the repo.**

## 1. Setup (once)

```powershell
git clone https://github.com/OskarFormiga/muscledecode-final.git
git clone https://github.com/MuscleMap/MuscleMap.git
cd muscledecode-final
python -m venv .venv
.venv\Scripts\activate
pip install torch==2.4.1 --index-url https://download.pytorch.org/whl/cu121   # CUDA build of torch
pip install -r ..\MuscleMap\requirements.txt
pip install -e .[test,report]
pytest                                                                        # 13 tests, a few seconds
```

Check that the GPU is visible: `python -c "import torch; print(torch.cuda.is_available())"` must print `True`.

**Model weights:** MuscleMap downloads the wholebody v1.4 weights from Zenodo the first time and keeps them in `MuscleMap\scripts\models\wholebody\v1.4\`. If that PC has no internet during the hackathon, copy that folder from a PC that already has it.

## 2. Cases folder

One subfolder per case, named by its disease id in the sheets, with the DICOM files inside (any depth):

```
<cases>\col6\...   <cases>\lama2\...   <cases>\lmna\...   <cases>\ryr1\...
<cases>\sma\...    <cases>\tk2\...     <cases>\tpm3\...   <cases>\ttn\...
```

Keep `<cases>` outside the repo folder and outside OneDrive. A `dmd` folder can stay: it has only TIRM series and is skipped (the method needs T1).

## 3. Run

```powershell
python -m validation.evaluate --cases C:\path\to\cases --musclemap ..\MuscleMap
```

It prints one line per case (position of the real disease, its compatibility, the first candidate, how many muscles were graded, affected, spared and not evaluable, time) and a final line: real disease in the top 3, X of 8. Nothing is written to disk.

**Time:** on CPU one series takes ~11 min (scale search + full pass). On the RTX 4060 expect a few minutes per case.

**Reference:** the team repo's frozen pipeline put the real disease in the top 3 in 2 of 8 cases (chance ≈ 2.4). Our thresholds were chosen after seeing that result, so this is not a blind validation and must be said at the demo.

Copy only the printed aggregate lines into the project chat. No screenshots, masks or per-muscle tables of a case.


## 4. Report with the local LLM (block 5)

Install [Ollama](https://ollama.com) on that PC and, **with internet, before the demo**, download the model:

```powershell
ollama pull qwen3:8b
ollama list            # qwen3:8b must appear
```

Ollama listens on `127.0.0.1:11434`; the code refuses any non-local address, so case data never leaves the PC.

Run one case end to end and print the Catalan report:

```powershell
python -m muscledecode C:\path\to\cases\lama2 --musclemap ..\MuscleMap --papers "C:\path\to\Muscle Decode\Información" --llm
```

- `--papers`: the folder with the 54 papers (one subfolder per disease plus `globales`). Building the BM25 index takes ~25 s.
- Without `--llm`, the two written paragraphs stay as «[A completar per l'especialista]».
- Sentences removed by the final check (invented citation, grade not matching the table, diagnostic wording) are listed at the end of the report.
