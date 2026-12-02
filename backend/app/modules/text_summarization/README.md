# 05 · Resumen abstractivo de texto (mT5 XLSum)

> Guía de exposición: arriba está lo esencial (puntos clave, capturas y código); abajo hay material extra para profundizar o responder preguntas.


## Lo esencial

![Ejemplo de resumen](../../../../docs/img/expo/05_ejemplo_resumen.jpg)

*Ejemplo real: 321 palabras -> 41 (87 % de compresión) en 2 fragmentos. Ojo: el resumen menciona "la Universidad de Stanford", que **no está en el texto**. Es una alucinación típica de los modelos abstractivos.*

**Puntos clave:**

1. **Problema:** resumir textos largos en español. Es **abstractivo**: genera frases nuevas, no copia oraciones.
2. **Modelo:** mT5 multilingüe afinado en XLSum. Solo acepta unos 512 tokens, así que partimos el texto en fragmentos de oraciones completas y resumimos cada uno.
3. **Generación:** beam search con 4 haces y sin repetir bigramas. Si hay un resumen de referencia, se mide con ROUGE-1/2/L.
4. **Cierre:** comprime mucho, pero puede alucinar (como Stanford en el ejemplo), así que siempre hay que revisarlo.

**Código para mostrar:**

| Qué | Dónde |
|---|---|
| Partir en fragmentos sin cortar oraciones | `backend/app/modules/text_summarization/service.py:67` |
| Cargar mT5 bajo demanda | `backend/app/modules/text_summarization/service.py:91` |
| Generar con beam search | `backend/app/modules/text_summarization/service.py:120` (parámetros en `:129`) |
| ROUGE | `backend/app/modules/text_summarization/service.py:175` |
| Flujo completo | `backend/app/modules/text_summarization/service.py:201` (`summarize`) |

---

## Material extra (para profundizar o responder preguntas)

## 1. El problema

Leer documentos largos (bases de licitaciones, noticias, informes) toma tiempo. El módulo **resume textos largos en español con sus propias palabras**.

## 2. Extractivo vs abstractivo

- **Extractivo:** copia las oraciones más importantes tal cual.
- **Abstractivo (este):** **genera texto nuevo**, parafrasea y junta ideas, como lo haría una persona.

## 3. El modelo

**mT5 multilingüe afinado en XLSum** (`csebuetnlp/mT5_multilingual_XLSum`), un transformer encoder-decoder entrenado con 1 millón de pares noticia-resumen de la BBC en 45 idiomas, incluido el español.

```python
# service.py · _load_model (se carga bajo demanda, una sola vez)
tokenizer = AutoTokenizer.from_pretrained(self.model_name, use_fast=False)
model = AutoModelForSeq2SeqLM.from_pretrained(self.model_name)
```

**El problema del contexto:** mT5 acepta unos 512 tokens. Por eso el texto se parte en **fragmentos de oraciones completas** (máx. 220 palabras), se resume cada uno y se unen los resúmenes.

```python
# service.py · chunk_sentences
if current and current_words + words > max_words:
    chunks.append(" ".join(current))   # cierra el fragmento sin cortar oraciones
    current = [sentence]
```

**Generación con beam search:** explora 4 caminos a la vez y prohíbe repetir bigramas.

```python
output = self.pipeline(chunk, max_length=max_length, min_length=min_length,
                       do_sample=False, num_beams=num_beams, no_repeat_ngram_size=2)
```

## 4. Evaluación

- **ROUGE-1 / 2 / L:** si pegas un resumen de referencia, compara palabras, bigramas y la secuencia común más larga.
- **Compresión:** cuánto se redujo el texto.
- **Tiempo** de generación (CPU o GPU).

## 5. Demo

1. Pulsar *Ejemplo* (texto sobre contrataciones públicas) y luego *Generar resumen*.
2. Mostrar palabras de origen contra palabras del resumen, la compresión y los fragmentos.
3. Bajar `num_beams` a 1 y comparar la calidad y el tiempo.

## 6. Limitaciones

- El modelo pesa unos 2.3 GB y la primera vez se descarga.
- Puede inventar detalles ("alucinar"); siempre conviene revisar el resumen.
- Al unir resúmenes de fragmentos se pierde algo de coherencia global.

## Archivos

| Capa | Archivo |
|---|---|
| Fragmentación, modelo y ROUGE | `backend/app/modules/text_summarization/service.py` |
| API | `GET /status`, `POST /summarize` |
| Pantalla | `frontend/src/modules/text-summarization/index.tsx` |
