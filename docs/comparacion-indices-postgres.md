# Comparación antes y después de un índice en PostgreSQL

Entregables RNF09 y RP19 (parte relacional). Se reproduce con `sql/postgres/05_indices_antes_despues.sql`, después de cargar `03_volumen.sql`.

## Qué se midió

- **Consulta:** informe Ingresos por plan (RF-ADM03) para una semana de pagos. Es la misma consulta que ejecuta `subscriptions/services.py:informe_ingresos`: suma los pagos del rango, agrupa por plan e incluye los planes sin pagos.
- **Índice:** `ix_payments_paidat ON payments (paidAt)`.
- **Datos de prueba:** 120 009 pagos y 120 009 suscripciones de 20 005 cuentas, repartidos en unos 7 meses. La semana medida tiene 4 666 pagos (3,9 %).
- **Entorno:** PostgreSQL 18 en Docker (`docker-compose.yml`), con los datos ya en memoria (todas las lecturas son `shared hit`).
- **Método:** `EXPLAIN (ANALYZE, BUFFERS)`. El "antes" borra el índice dentro de una transacción que se revierte, así la base queda igual.

## Resultado

| Consulta | Índice | Acceso a `payments` antes | Acceso a `payments` después | Tiempo antes (ms) | Tiempo después (ms) |
|---|---|---|---|---|---|
| Ingresos por plan, una semana | `ix_payments_paidat` | `Seq Scan`: lee 120 009 filas y descarta 115 343 | `Bitmap Index Scan` + `Bitmap Heap Scan`: el índice entrega solo las 4 666 filas | 38 | 16 |

Tiempos de ejecución (`Execution Time`) en cuatro corridas:

| Corrida | Sin índice (ms) | Con índice (ms) |
|---|---|---|
| 1 | 38,2 | 16,9 |
| 2 | 38,4 | 16,0 |
| 3 | 37,3 | 15,4 |
| 4 | 33,3 | 14,9 |
| **Mediana** | **37,8** | **15,7** |

El acceso a `payments` baja de 17,7 ms a 1,4 ms, y la consulta completa tarda menos de la mitad. El costo estimado por el planificador baja de 7 090 a 3 702.

## Lectura de los planes

- **Sin índice**, PostgreSQL recorre toda `payments` y evalúa el filtro de fechas en cada fila (`Rows Removed by Filter: 115343`).
- **Con índice**, `Bitmap Index Scan on ix_payments_paidat` encuentra las filas del rango leyendo 12 páginas del índice. Después `Bitmap Heap Scan` las trae de la tabla.
- Las páginas leídas de la tabla casi no cambian (1 000 frente a 1 012) porque los datos de volumen se insertaron por cuenta, así que los pagos de una semana quedan repartidos por todas las páginas. La ganancia viene de no evaluar el filtro sobre 115 343 filas que no sirven. Con datos insertados en orden de pago, como en producción, el índice también ahorraría lecturas.
- Lo que queda del tiempo es el `Seq Scan` sobre `subscriptions` (unos 5 ms) para el `Hash Join` que trae el plan de cada pago. No depende del índice medido.

## Planes completos

Última corrida.

### Antes: sin `ix_payments_paidat`

```
 Sort  (cost=7090.65..7090.66 rows=3 width=59) (actual time=33.173..33.177 rows=3.00 loops=1)
   Sort Key: pl.price
   Sort Method: quicksort  Memory: 25kB
   Buffers: shared hit=1887
   ->  Hash Left Join  (cost=7089.58..7090.63 rows=3 width=59) (actual time=33.142..33.148 rows=3.00 loops=1)
         Hash Cond: (pl.planid = t.planid)
         Buffers: shared hit=1884
         ->  Seq Scan on plans pl  (cost=0.00..1.03 rows=3 width=19) (actual time=0.007..0.009 rows=3.00 loops=1)
               Buffers: shared hit=1
         ->  Hash  (cost=7089.54..7089.54 rows=3 width=44) (actual time=33.124..33.127 rows=3.00 loops=1)
               Buckets: 1024  Batches: 1  Memory Usage: 9kB
               Buffers: shared hit=1883
               ->  Subquery Scan on t  (cost=7089.47..7089.54 rows=3 width=44) (actual time=33.109..33.114 rows=3.00 loops=1)
                     Buffers: shared hit=1883
                     ->  HashAggregate  (cost=7089.47..7089.51 rows=3 width=44) (actual time=33.108..33.111 rows=3.00 loops=1)
                           Group Key: s.planid
                           Batches: 1  Memory Usage: 32kB
                           Buffers: shared hit=1883
                           ->  Hash Join  (cost=4657.20..7055.32 rows=4554 width=11) (actual time=18.440..32.469 rows=4666.00 loops=1)
                                 Hash Cond: (s.subscriptionid = pa.subscriptionid)
                                 Buffers: shared hit=1883
                                 ->  Seq Scan on subscriptions s  (cost=0.00..2083.09 rows=120009 width=8) (actual time=0.005..6.380 rows=120009.00 loops=1)
                                       Buffers: shared hit=883
                                 ->  Hash  (cost=4600.27..4600.27 rows=4554 width=11) (actual time=18.398..18.399 rows=4666.00 loops=1)
                                       Buckets: 8192  Batches: 1  Memory Usage: 265kB
                                       Buffers: shared hit=1000
                                       ->  Seq Scan on payments pa  (cost=0.00..4600.27 rows=4554 width=11) (actual time=0.013..17.711 rows=4666.00 loops=1)
                                             Filter: ((paidat >= ((LOCALTIMESTAMP - '60 days'::interval))::date) AND (paidat < ((LOCALTIMESTAMP - '53 days'::interval))::date))
                                             Rows Removed by Filter: 115343
                                             Buffers: shared hit=1000
 Planning:
   Buffers: shared hit=225
 Planning Time: 0.989 ms
 Execution Time: 33.263 ms
```

### Después: con `ix_payments_paidat`

```
 Sort  (cost=3701.99..3702.00 rows=3 width=59) (actual time=14.822..14.826 rows=3.00 loops=1)
   Sort Key: pl.price
   Sort Method: quicksort  Memory: 25kB
   Buffers: shared hit=1896
   ->  Hash Left Join  (cost=3700.92..3701.96 rows=3 width=59) (actual time=14.813..14.818 rows=3.00 loops=1)
         Hash Cond: (pl.planid = t.planid)
         Buffers: shared hit=1896
         ->  Seq Scan on plans pl  (cost=0.00..1.03 rows=3 width=19) (actual time=0.003..0.005 rows=3.00 loops=1)
               Buffers: shared hit=1
         ->  Hash  (cost=3700.88..3700.88 rows=3 width=44) (actual time=14.805..14.808 rows=3.00 loops=1)
               Buckets: 1024  Batches: 1  Memory Usage: 9kB
               Buffers: shared hit=1895
               ->  Subquery Scan on t  (cost=3700.81..3700.88 rows=3 width=44) (actual time=14.772..14.777 rows=3.00 loops=1)
                     Buffers: shared hit=1895
                     ->  HashAggregate  (cost=3700.81..3700.85 rows=3 width=44) (actual time=14.771..14.774 rows=3.00 loops=1)
                           Group Key: s.planid
                           Batches: 1  Memory Usage: 32kB
                           Buffers: shared hit=1895
                           ->  Hash Join  (cost=1268.53..3666.66 rows=4554 width=11) (actual time=1.898..14.215 rows=4666.00 loops=1)
                                 Hash Cond: (s.subscriptionid = pa.subscriptionid)
                                 Buffers: shared hit=1895
                                 ->  Seq Scan on subscriptions s  (cost=0.00..2083.09 rows=120009 width=8) (actual time=0.003..5.169 rows=120009.00 loops=1)
                                       Buffers: shared hit=883
                                 ->  Hash  (cost=1211.61..1211.61 rows=4554 width=11) (actual time=1.887..1.888 rows=4666.00 loops=1)
                                       Buckets: 8192  Batches: 1  Memory Usage: 265kB
                                       Buffers: shared hit=1012
                                       ->  Bitmap Heap Scan on payments pa  (cost=74.99..1211.61 rows=4554 width=11) (actual time=0.283..1.425 rows=4666.00 loops=1)
                                             Recheck Cond: ((paidat >= ((LOCALTIMESTAMP - '60 days'::interval))::date) AND (paidat < ((LOCALTIMESTAMP - '53 days'::interval))::date))
                                             Heap Blocks: exact=1000
                                             Buffers: shared hit=1012
                                             ->  Bitmap Index Scan on ix_payments_paidat  (cost=0.00..73.85 rows=4554 width=0) (actual time=0.197..0.197 rows=4666.00 loops=1)
                                                   Index Cond: ((paidat >= ((LOCALTIMESTAMP - '60 days'::interval))::date) AND (paidat < ((LOCALTIMESTAMP - '53 days'::interval))::date))
                                                   Index Searches: 1
                                                   Buffers: shared hit=12
 Planning:
   Buffers: shared hit=44
 Planning Time: 0.325 ms
 Execution Time: 14.871 ms
```
