"""Servicio de resumen abstractivo con mT5 XLSum."""

from __future__ import annotations

import logging
import re
import threading
import time
from typing import Any

MODEL_NAME = "csebuetnlp/mT5_multilingual_XLSum"
MAX_INPUT_CHARS = 20000
MAX_INPUT_WORDS = 3500
DEFAULTS = {
    "max_length": 80,
    "min_length": 25,
    "num_beams": 4,
    "chunk_max_words": 220,
}

logger = logging.getLogger(__name__)


def count_words(text: str) -> int:
    return len(re.findall(r"\w+", text, flags=re.UNICODE))


def clean_text(text: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"\n+", " ", text.strip()))


class TextSummarizationService:
    def __init__(self) -> None:
        self.model_name = MODEL_NAME
        self.model = None
        self.tokenizer = None
        self.pipeline = None
        self.device = "cpu"
        self.model_loaded = False
        self._lock = threading.Lock()
        self._nltk_ready = False
        self._rouge_scorer = None

    def _ensure_nltk(self) -> None:
        if self._nltk_ready:
            return
        import nltk

        for resource in ["punkt", "punkt_tab"]:
            try:
                nltk.download(resource, quiet=True)
            except Exception:
                logger.warning("No se pudo descargar recurso NLTK: %s", resource)
        self._nltk_ready = True

    def split_sentences(self, text: str) -> list[str]:
        self._ensure_nltk()
        from nltk.tokenize import sent_tokenize

        sentences = [s.strip() for s in sent_tokenize(text, language="spanish") if s.strip()]
        if sentences:
            return sentences
        # Fallback simple si NLTK no logra segmentar.
        parts = re.split(r"(?<=[.!?])\s+", text.strip())
        return [p.strip() for p in parts if p.strip()]

    def chunk_sentences(self, sentences: list[str], max_words: int) -> list[str]:
        chunks: list[str] = []
        current: list[str] = []
        current_words = 0
        for sentence in sentences:
            words = count_words(sentence)
            if words <= 0:
                continue
            if current and current_words + words > max_words:
                chunks.append(" ".join(current))
                current = [sentence]
                current_words = words
            else:
                current.append(sentence)
                current_words += words
            if words > max_words and len(current) == 1:
                # Oración muy larga: se envía sola; el tokenizador truncará si hace falta.
                chunks.append(" ".join(current))
                current = []
                current_words = 0
        if current:
            chunks.append(" ".join(current))
        return chunks

    def _load_model(self) -> None:
        if self.model_loaded:
            return
        with self._lock:
            if self.model_loaded:
                return
            from transformers import AutoModelForSeq2SeqLM, AutoTokenizer, pipeline
            import torch

            device = 0 if torch.cuda.is_available() else -1
            self.device = "cuda" if device == 0 else "cpu"
            tokenizer = AutoTokenizer.from_pretrained(self.model_name, use_fast=False)
            model = AutoModelForSeq2SeqLM.from_pretrained(self.model_name)
            try:
                summarizer = pipeline(
                    "summarization",
                    model=model,
                    tokenizer=tokenizer,
                    device=device,
                )
            except Exception:
                logger.exception("Pipeline summarization no disponible; usando generate directo.")
                model.to("cuda" if device == 0 else "cpu")
                summarizer = None
            self.tokenizer = tokenizer
            self.model = model
            self.pipeline = summarizer
            self.model_loaded = True

    def _generate_chunk(self, chunk: str, max_length: int, min_length: int, num_beams: int) -> str:
        chunk = clean_text(chunk)
        if self.pipeline is not None:
            output = self.pipeline(
                chunk,
                max_length=max_length,
                min_length=min_length,
                do_sample=False,
                num_beams=num_beams,
                no_repeat_ngram_size=2,
                truncation=True,
            )
            return str(output[0]["summary_text"]).strip()

        import torch

        inputs = self.tokenizer(chunk, return_tensors="pt", truncation=True, max_length=512)
        inputs = {k: v.to(self.model.device) for k, v in inputs.items()}
        with torch.no_grad():
            ids = self.model.generate(
                **inputs,
                max_length=max_length,
                min_length=min_length,
                do_sample=False,
                num_beams=num_beams,
                no_repeat_ngram_size=2,
            )
        return self.tokenizer.decode(ids[0], skip_special_tokens=True).strip()

    def _get_rouge(self):
        if self._rouge_scorer is not None:
            return self._rouge_scorer
        from nltk.stem.snowball import SnowballStemmer
        from rouge_score import rouge_scorer

        class SpanishTokenizer:
            def __init__(self):
                self.stemmer = SnowballStemmer("spanish")

            def tokenize(self, text):
                words = re.findall(r"\w+", text.lower(), flags=re.UNICODE)
                return [self.stemmer.stem(w) for w in words]

        self._ensure_nltk()
        try:
            import nltk

            nltk.download("stopwords", quiet=True)
        except Exception:
            pass
        self._rouge_scorer = rouge_scorer.RougeScorer(
            ["rouge1", "rouge2", "rougeL"], tokenizer=SpanishTokenizer()
        )
        return self._rouge_scorer

    def compute_rouge(self, reference: str, summary: str) -> dict[str, float]:
        scorer = self._get_rouge()
        scores = scorer.score(reference, summary)
        return {
            "rouge1": round(scores["rouge1"].fmeasure, 4),
            "rouge2": round(scores["rouge2"].fmeasure, 4),
            "rougeL": round(scores["rougeL"].fmeasure, 4),
        }

    def status(self) -> dict[str, Any]:
        import torch

        device = "cuda" if torch.cuda.is_available() else "cpu"
        if self.model_loaded:
            device = self.device
        return {
            "module": "text-summarization",
            "model_name": self.model_name,
            "model_loaded": self.model_loaded,
            "device": device,
            "supports_reference_rouge": True,
            "max_input_chars": MAX_INPUT_CHARS,
            "max_input_words": MAX_INPUT_WORDS,
            "defaults": DEFAULTS.copy(),
        }

    def summarize(
        self,
        text: str,
        reference_summary: str | None,
        max_length: int,
        min_length: int,
        num_beams: int,
        chunk_max_words: int,
    ) -> dict[str, Any]:
        clean = clean_text(text)
        original_words = count_words(clean)
        original_chars = len(clean)
        if original_chars > MAX_INPUT_CHARS:
            raise ValueError(f"El texto supera el máximo de {MAX_INPUT_CHARS} caracteres.")
        if original_words > MAX_INPUT_WORDS:
            raise ValueError(f"El texto supera el máximo de {MAX_INPUT_WORDS} palabras.")
        if original_words < 30:
            raise ValueError("El texto es demasiado corto para generar un resumen útil.")

        sentences = self.split_sentences(clean)
        chunks = self.chunk_sentences(sentences, chunk_max_words)
        if not chunks:
            raise ValueError("No se pudo segmentar el texto en fragmentos válidos.")

        start = time.perf_counter()
        self._load_model()

        warnings: list[str] = []
        partials: list[str] = []
        for i, chunk in enumerate(chunks, start=1):
            chunk_words = count_words(chunk)
            effective_min = min(min_length, max(10, chunk_words // 3))
            effective_max = max(max_length, effective_min + 5)
            try:
                partial = self._generate_chunk(chunk, effective_max, effective_min, num_beams)
            except Exception as exc:
                logger.exception("Error resumiendo fragmento %s", i)
                raise RuntimeError(f"No se pudo generar el resumen en el fragmento {i}.") from exc
            if partial:
                partials.append(partial)

        summary = " ".join(partials).strip()
        elapsed = time.perf_counter() - start
        summary_words = count_words(summary)
        compression = round((1 - summary_words / original_words) * 100, 2) if original_words else 0.0

        rouge = None
        if reference_summary:
            try:
                rouge = self.compute_rouge(reference_summary, summary)
            except Exception:
                logger.exception("No se pudo calcular ROUGE.")
                warnings.append("No se pudo calcular ROUGE para la referencia proporcionada.")

        if len(chunks) > 1:
            warnings.append(
                "El texto se dividió en fragmentos porque el modelo abstractivo tiene límite de contexto; el resumen final concatena los resúmenes parciales."
            )

        return {
            "summary": summary,
            "model_name": self.model_name,
            "device": self.device,
            "stats": {
                "original_chars": original_chars,
                "original_words": original_words,
                "original_sentences": len(sentences),
                "summary_words": summary_words,
                "compression_pct": compression,
                "chunks": len(chunks),
                "elapsed_seconds": round(elapsed, 4),
            },
            "rouge": rouge,
            "warnings": warnings,
        }


text_summarization_service = TextSummarizationService()
