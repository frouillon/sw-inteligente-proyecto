# 04 · Clústeres de distritos del Perú (KMeans)

> Ficha de apoyo para exponer: lo principal del módulo, el código que conviene mostrar y respuestas rápidas a posibles preguntas.

**En una frase:** agrupa los 1 874 distritos del Perú según sus carencias de vivienda y servicios básicos, para priorizar dónde invertir primero.

## Datos clave

| | |
|---|---|
| **Problema** | El Estado necesita decidir dónde invertir primero en agua, saneamiento, energía y conectividad |
| **Dataset** | **Censo Nacional INEI 2017**: **1 874 distritos**, 10 indicadores de carencia (% de hogares) + GeoJSON para el mapa |
| **Variables** | Sin agua por red, agua no diaria, sin alcantarillado, sin alumbrado, cocina contaminante, sin internet, sin celular, piso de tierra, paredes no nobles, techo precario |
| **Técnica** | StandardScaler + **KMeans (k = 3)** |
| **Resultado** | **Silhouette 0.315** en prueba · Davies-Bouldin 1.20 · **ARI 0.90** en validación cruzada |
| **Salida** | Clúster, prioridad, comparación con el clúster y el promedio nacional, y aviso de distrito atípico |
| **Quién lo usaría** | MIDIS, MVCS, gobiernos regionales y municipalidades, ONG |

## Lo principal a mencionar

- Es **aprendizaje no supervisado**: no hay una respuesta correcta, el modelo encuentra grupos parecidos.
- Las variables se **estandarizan** para que ninguna domine por su escala.
- **k = 3** se eligió comparando silhouette e inercia de k = 2 a 8.
- Resultan 3 perfiles: **prioridad baja, media y alta**.
- Un distrito nuevo se clasifica por el **centroide más cercano**, y se marca como **atípico** si queda muy lejos.

## Cómo funciona

1. Se estandarizan los 10 indicadores con media y desviación del conjunto de ajuste.
2. KMeans con k-means++ y 20 inicializaciones forma 3 grupos.
3. Cada clúster recibe un perfil (sus carencias principales) y una prioridad.
4. Para un distrito nuevo: se estandariza con los mismos parámetros, se calcula la distancia a cada centroide y se elige el más cercano.

## Código para mostrar

**Estandarizar y elegir k** · `backend/scripts/entrenar_clusters.py:69-78`

```python
scaler = StandardScaler().fit(X[ajuste])
Z = scaler.transform(X)
for k in range(2, 9):                                   # barrido para justificar k = 3
    km_k = KMeans(k, init="k-means++", n_init=20, random_state=SEED).fit(Z[ajuste])
km = KMeans(3, init="k-means++", n_init=20, random_state=SEED).fit(Z[ajuste])
```

*Qué resaltar:* sin estandarizar, las variables con más varianza dominarían las distancias.

**Clasificar un distrito nuevo** · `backend/app/modules/district_clusters/service.py:342` y `:386`

```python
z = (x - media) / desviacion
distancias = np.linalg.norm(centroides - z, axis=1)
cluster = int(np.argmin(distancias))
...
"atipico": distancia > p95,   # más lejos que el 95 % de los distritos de entrenamiento
```

*Qué resaltar:* la API no necesita volver a entrenar; usa los parámetros guardados en JSON.

## Resultados

![Mapa de clústeres por prioridad](../../../../docs/img/04_mapa.jpg)

| Clúster | Perfil | Prioridad |
|---|---|---|
| C0 | Agua + Vivienda | Baja |
| C1 | Vivienda + Conectividad | Media |
| C2 | Agua + Energía | **Alta** |

![Perfiles de los clústeres](../../../../docs/img/expo/04_perfiles_clusters.jpg)

![Ejemplo de evaluación](../../../../docs/img/expo/04_ejemplo_evaluar.jpg)

*Ejemplo de evaluación: el distrito cae en C0, pero en el percentil 99 de distancia, así que se marca como **caso atípico**.*

## Preguntas probables

- **¿Por qué k = 3?** Por el barrido de silhouette e inercia, y porque 3 niveles de prioridad son fáciles de usar en política pública.
- **¿Una silhouette de 0.315 no es baja?** Los grupos se solapan porque la pobreza es un continuo; aun así son estables (ARI 0.90).
- **¿Qué es un distrito atípico?** Uno cuya combinación de carencias no se parece bien a ningún grupo; conviene analizarlo aparte.
- **¿Está actualizado?** Usa el Censo 2017; hay que actualizarlo con el próximo censo.

## Archivos del módulo

| Parte | Archivo |
|---|---|
| Entrenamiento | `backend/scripts/entrenar_clusters.py` |
| Clasificación y perfiles | `backend/app/modules/district_clusters/service.py` |
| Datos y parámetros | `backend/data/district_clusters/` |
| Pantalla y mapa | `frontend/src/modules/district-clusters/index.tsx` |
