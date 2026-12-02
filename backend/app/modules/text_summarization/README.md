# 05 · Resumen abstractivo de texto (mT5 XLSum)

> Guía de exposición: arriba está la versión de **1 minuto**; abajo hay material extra por si hay tiempo o preguntas.


## Expo de 1 minuto

![Ejemplo de resumen](../../../../docs/img/expo/05_ejemplo_resumen.jpg)

*Ejemplo real: 321 palabras -> 41 (87 % de compresión) en 2 fragmentos. Ojo: el resumen menciona "la Universidad de Stanford", que **no está en el texto**. Es una alucinación típica de los modelos abstractivos.*

| Seg. | Qué decir |
|---|---|
| 0-15 | **Problema:** resumir textos largos en español. Es **abstractivo**: genera frases nuevas, no copia oraciones. |
| 15-35 | **Modelo:** mT5 multilingüe afinado en XLSum. Solo acepta unos 512 tokens, así que partimos el texto en fragmentos de oraciones completas y resumimos cada uno. |
| 35-50 | **Generación:** beam search con 4 haces y sin repetir bigramas. Si hay un resumen de referencia, se mide con ROUGE-1/2/L. |
| 50-60 | **Cierre:** comprime mucho, pero puede alucinar (como Stanford en el ejemplo), así que siempre hay que revisarlo. |

**Código para mostrar:**

| Qué | Dónde |
|---|---|
| Partir en fragmentos sin cortar oraciones | `backend/app/modules/text_summarization/service.py:67` |
| Cargar mT5 bajo demanda | `backend/app/modules/text_summarization/service.py:91` |
| Generar con beam search | `backend/app/modules/text_summarization/service.py:120` (parámetros en `:129`) |
| ROUGE | `backend/app/modules/text_summarization/service.py:175` |
| Flujo completo | `backend/app/modules/text_summarization/service.py:201` (`summarize`) |

---

## Material extra (si hay tiempo o preguntas)

## 1. El problema (30 s)

Leer documentos largos (bases de licitaciones, noticias, informes) toma tiempo. El módulo **resume textos largos en español con sus propias palabras**.

## 2. Extractivo vs abstractivo (30 s)

- **Extractivo:** copia las oraciones más importantes tal cual.
- **Abstractivo (este):** **genera texto nuevo**, parafrasea y junta ideas, como lo haría una persona.

## 3. El modelo (1 min 30 s)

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

## 4. Evaluación (45 s)

- **ROUGE-1 / 2 / L:** si pegas un resumen de referencia, compara palabras, bigramas y la secuencia común más larga.
- **Compresión:** cuánto se redujo el texto.
- **Tiempo** de generación (CPU o GPU).

## 5. Demo (1 min)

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

## Guion largo (5 min, opcional)

| Tiempo | Qué decir |
|---|---|
| 0:00 a 0:30 | Problema |
| 0:30 a 1:00 | Extractivo vs abstractivo |
| 1:00 a 2:30 | mT5, fragmentación y beam search |
| 2:30 a 3:15 | ROUGE y compresión |
| 3:15 a 4:30 | Demo |
| 4:30 a 5:00 | Limitaciones y cierre |
