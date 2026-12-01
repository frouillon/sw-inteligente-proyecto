# Datos del módulo 01 · Tasación Lima

## Estado actual: muestra sintética

Esta carpeta **no contiene un CSV real**. Cuando no hay ningún `.csv` aquí, el servicio
(`app/modules/lima_housing/service.py`, función `build_fallback_frame`) genera una muestra
sintética **reproducible** (semilla 42) de 800 inmuebles: 20 distritos × 40 avisos.

Cómo se genera cada precio de venta (USD):

```
precio = precio_m2_distrito × área × factor_tipo × factor_antigüedad
         × (1 + 0.02·(dormitorios−2)) × (1 + 0.03·(baños−1)) × (1 + 0.02·cocheras)
         × shocks aleatorios (±8 %, ±12 %) × ruido lognormal(σ = 0.09)
```

- `precio_m2_distrito`: referencias aproximadas del mercado de departamentos de Lima
  (de ~700 USD/m² en Comas a ~3 000 USD/m² en San Isidro), en `DISTRICT_USD_PER_M2`.
- `factor_tipo`: departamento 1.00 · casa 0.82 · dúplex 1.10.
- `factor_antigüedad`: `max(0.55, 1 − 0.006·años)`.

**Limitación:** las métricas del entrenamiento (R² ≈ 0.81, MAPE ≈ 18.6 %) miden qué tan bien
el Random Forest recupera la fórmula del generador, **no** su error sobre el mercado real.
La interfaz lo indica debajo de los resultados del entrenamiento.

### Por qué no hay datos reales

Se buscó un dataset público de **venta** de inmuebles en Lima con distrito, área, dormitorios
y precio. El único con esas columnas y licencia abierta encontrado
([Zenodo 7846211](https://zenodo.org/records/7846211), Properati, CC-BY-4.0) contiene solo
avisos de **alquiler** (1 079 filas), y el módulo tasa precios de venta. Los portales de venta
(Urbania, Adondevivir, Properati) no publican descargas abiertas.

## Cómo usar datos reales

Copia **un** archivo `.csv` en esta carpeta y pulsa **Entrenar modelo** en la interfaz (o
`POST /api/modules/lima-housing/train`). El servicio toma el primer `.csv` por orden alfabético,
detecta las columnas por su nombre (español o inglés) y limpia los valores:

| Columna requerida | Nombres que reconoce (ejemplos)                 | Formato aceptado                          |
|-------------------|-------------------------------------------------|-------------------------------------------|
| precio            | `precio`, `price`, `precio de venta`, `valor`   | `USD 250,000`, `S/ 900 000`, `250000`     |
| distrito          | `distrito`, `district`, `ubicacion`, `zona`     | texto                                     |
| tipo de inmueble  | `tipo`, `property_type`                         | departamento / casa / dúplex              |
| área              | `area`, `m2`, `area construida`, `superficie`   | `120 m²`, `120`                           |
| dormitorios       | `dormitorios`, `bedrooms`, `habitaciones`       | número                                    |
| baños             | `banos`, `bathrooms`                            | número                                    |
| cocheras          | `cocheras`, `estacionamientos`, `parking`       | número                                    |
| antigüedad        | `antiguedad`, `age`, `edad`                     | años                                      |

Los precios en soles se convierten a USD con 3.75 S/ por dólar. Si el CSV no se puede leer o
queda vacío tras la limpieza, el servicio vuelve a la muestra sintética. El origen de los datos
se informa en `GET /api/modules/lima-housing/status` → `dataset_stats.data_origin`
(`fallback` o `csv:<archivo>`).
