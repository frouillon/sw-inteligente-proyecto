# 05 · Resumen abstractivo de texto (mT5 XL-Sum)

> Ficha de apoyo para exponer: lo principal del módulo, el código que conviene mostrar y respuestas rápidas a posibles preguntas.

**En una frase:** resume textos largos en español generando frases nuevas, con un transformer mT5 preentrenado.

## Datos clave

| | |
|---|---|
| **Problema** | Leer documentos largos (bases, informes, noticias) toma mucho tiempo |
| **Modelo** | `csebuetnlp/mT5_multilingual_XLSum`: transformer encoder-decoder |
| **Dataset del modelo** | **XL-Sum** (Hasan et al., 2021): ~1 millón de pares noticia-resumen de la BBC en 45 idiomas, incluido el español. No se reentrena |
| **Técnica** | Resumen **abstractivo** + fragmentación por oraciones + beam search |
| **Evaluación** | **ROUGE-1/2/L** si hay un resumen de referencia, compresión y tiempo |
| **Ejemplo** | 321 palabras → 41 (**87 % de compresión**), en 2 fragmentos |

## Lo principal a mencionar

- **Extractivo** copia oraciones; **abstractivo** (este) **redacta frases nuevas**.
- mT5 solo acepta ~512 tokens, así que el texto se **divide en fragmentos** de oraciones completas.
- La generación usa **beam search** (4 caminos) y evita repetir bigramas.
- La calidad se mide con **ROUGE** contra un resumen de referencia.
- Puede **alucinar**: en el ejemplo menciona "Stanford", que no está en el texto.

## Cómo funciona

1. El texto se separa en oraciones con NLTK.
2. Las oraciones se agrupan en fragmentos de hasta 220 palabras, sin cortar ninguna.
3. Cada fragmento se resume con mT5 (beam search).
4. Los resúmenes parciales se unen y, si hay referencia, se calcula ROUGE.

## Código para mostrar

**Fragmentar sin cortar oraciones** · `backend/app/modules/text_summarization/service.py:67`

```python
for sentence in sentences:
    words = count_words(sentence)
    if current and current_words + words > max_words:
        chunks.append(" ".join(current))     # cierra el fragmento actual
        current = [sentence]
        current_words = words
```

*Qué resaltar:* así el modelo nunca recibe una oración partida a la mitad.

**Cargar el modelo** · `service.py:91`

```python
tokenizer = AutoTokenizer.from_pretrained(self.model_name, use_fast=False)
model = AutoModelForSeq2SeqLM.from_pretrained(self.model_name)
```

*Qué resaltar:* se carga una sola vez y bajo demanda (pesa ~2.3 GB).

**Generar con beam search** · `service.py:120-129`

```python
output = self.pipeline(chunk, max_length=max_length, min_length=min_length,
                       do_sample=False, num_beams=num_beams,   # 4 caminos
                       no_repeat_ngram_size=2, truncation=True)
```

*Qué resaltar:* `do_sample=False` hace el resultado reproducible; `no_repeat_ngram_size=2` evita frases repetidas.

**ROUGE** · `service.py:175`

```python
scores = scorer.score(reference, summary)   # rouge1, rouge2, rougeL (F1)
```

## Resultados

![Ejemplo de resumen](../../../../docs/img/expo/05_ejemplo_resumen.jpg)

*Texto de ejemplo sobre contrataciones públicas: 321 → 41 palabras (87 % de compresión), 12 oraciones, 2 fragmentos.*

| Indicador | Valor |
|---|---|
| Palabras origen / resumen | 321 / 41 |
| Compresión | 87.2 % |
| Fragmentos | 2 |
| Observación | Alucinación: agrega "Universidad de Stanford" |

## Preguntas probables

- **¿Por qué abstractivo y no extractivo?** Produce un texto más natural y corto, más parecido a como resume una persona.
- **¿Entrenaron el modelo?** No, se usa preentrenado en XL-Sum; el trabajo está en la fragmentación, los parámetros de generación y la evaluación.
- **¿Por qué inventa datos?** Los modelos generativos predicen texto probable, no verifican hechos; por eso el resumen debe revisarse.
- **¿Qué es ROUGE?** Mide coincidencias de palabras (ROUGE-1), pares de palabras (ROUGE-2) y la secuencia común más larga (ROUGE-L) con una referencia.

## Archivos del módulo

| Parte | Archivo |
|---|---|
| Fragmentación, modelo y ROUGE | `backend/app/modules/text_summarization/service.py` |
| Endpoints | `backend/app/modules/text_summarization/router.py` (`/status`, `/summarize`) |
| Pantalla | `frontend/src/modules/text-summarization/index.tsx` |
