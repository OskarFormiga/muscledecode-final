"""§5 Local LLM (Ollama): it only writes, from the patient's facts and the retrieved passages."""

import ipaddress
import json
import urllib.parse
import urllib.request

DEFAULT_MODEL = "qwen3:8b"
DEFAULT_URL = "http://127.0.0.1:11434"
# Ollama's default context (4096 on qwen3:8b) is shorter than the interpretation prompt (~4.4k tokens with
# the passages): Ollama then cuts the start of the prompt, which is the system prompt with the rules.
DEFAULT_NUM_CTX = 8192

SYSTEM = """Ets un assistent de redacció d'informes de ressonància magnètica muscular per a especialistes en malalties neuromusculars. Escrius en català, en registre científic i sense adjectius valoratius.
Regles:
1. No donis cap diagnòstic. Parla sempre de «patró compatible amb».
2. Fes servir només els FETS i els PASSATGES donats. No afegeixis músculs, graus ni números que no hi siguin.
3. Quan una frase es basi en un passatge, cita'l just després amb el seu número entre claudàtors, per exemple [3]. No citis res més.
4. Un sol paràgraf de text pla, de 60 a 150 paraules."""


class OllamaClient:
    """Minimal /api/chat client: loopback only, no proxies, nothing stored."""

    def __init__(self, model=DEFAULT_MODEL, url=DEFAULT_URL, timeout=120, num_ctx=DEFAULT_NUM_CTX):
        host = urllib.parse.urlparse(url).hostname or ""
        if host != "localhost" and not ipaddress.ip_address(host).is_loopback:
            raise ValueError("the LLM must run on this computer (loopback address)")
        self.model, self.url, self.timeout, self.num_ctx = model, url.rstrip("/"), timeout, num_ctx
        self.opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))

    def __call__(self, system, user):
        body = {"model": self.model, "stream": False, "think": False, "options": {"temperature": 0.3, "num_ctx": self.num_ctx},
                "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}]}
        request = urllib.request.Request(self.url + "/api/chat", data=json.dumps(body).encode(),
                                         headers={"Content-Type": "application/json"})
        with self.opener.open(request, timeout=self.timeout) as response:
            return json.loads(response.read())["message"]["content"]


def _numbered(passages):
    return "\n".join(f"[{i}] ({p.citation}, p. {p.page}) {p.text}" for i, p in enumerate(passages, 1))


def write_paragraphs(llm, facts, passages):
    """{'summary': ..., 'interpretation': ...}. The summary gets no literature; the interpretation gets the passages."""
    summary = llm(SYSTEM, "Redacta el «Resum de les troballes»: músculs afectats, conservats i no avaluables, "
                          "per regions. No parlis de malalties ni citis.\n\nFETS:\n" + json.dumps(facts, ensure_ascii=False))
    interpretation = llm(SYSTEM, "Redacta la «Interpretació del patró»: a quines fitxes s'assembla el patró i què hi "
                                 "dona suport o hi discrepa, amb cites.\n\nFETS:\n" + json.dumps(facts, ensure_ascii=False)
                                 + "\n\nPASSATGES:\n" + _numbered(passages))
    return {"summary": summary, "interpretation": interpretation}


def answer_question(llm, question, facts, passages):
    """Short answer to the specialist's question, from the same facts and the passages retrieved for it."""
    return llm(SYSTEM, "Respon la PREGUNTA de l'especialista sobre aquest cas o la literatura, en 1 a 4 frases. "
                       "Si els FETS i els PASSATGES no hi responen, digues-ho.\n\nPREGUNTA: " + question
                       + "\n\nFETS:\n" + json.dumps(facts, ensure_ascii=False) + "\n\nPASSATGES:\n" + _numbered(passages))
