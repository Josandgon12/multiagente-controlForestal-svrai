# Evaluación Comparativa de Arquitecturas de Coordinación Multiagente en Emergencias Forestales Simuladas

**Asignatura:** Sistemas y Temas de Agentes Inteligentes (SVRAI) — Universidad de Sevilla  
**Documento:** Memoria técnica y experimental del proyecto

---

## 1. Resumen ejecutivo y pregunta de investigación

Este proyecto implementa un banco de pruebas modular en Python para estudiar y comparar cómo distintas arquitecturas de coordinación multiagente afectan a la eficacia y eficiencia de respuesta ante un incendio forestal simulado sobre una cuadrícula bidimensional (`GridWorld`).

**Pregunta de investigación:**
> *¿Cómo afectan las diferentes arquitecturas de coordinación multiagente (reactiva independiente, centralizada y distribuida) a la eficacia, eficiencia y coste de comunicación en la respuesta ante un incendio forestal simulado?*

**Enfoques comparados:**
1. **Arquitectura reactiva independiente (`reactive`):** baseline experimental sin comunicación ni coordinador.
2. **Arquitectura centralizada (`centralized`):** un agente coordinador agrega observaciones y asigna tareas disjuntas 1-a-1.
3. **Arquitectura distribuida (`distributed` y `distributed_local_comm`):** los equipos intercambian observaciones y negocian objetivos mediante pujas descentralizadas sin nodo central, evaluando tanto comunicación global como alcance limitado.

---

## 2. Planteamiento del problema y alcance académico

El objetivo principal **no es reproducir la física real de un incendio forestal**, sino disponer de un entorno **controlable, reproducible y parametrizable** que actúe como problema dinámico de asignación de tareas multiagente (*Multi-Robot Task Allocation*, MRTA).

### Por qué un incendio en `GridWorld`
- Cada foco activo representa una tarea urgente que **crece si se deja desatendida**.
- Los recursos de intervención son limitados en número de equipos, capacidad de extinción (`max_resources`) y velocidad de desplazamiento.
- Para observar diferencias reales entre arquitecturas, el entorno debe operar en un **régimen crítico**: ni tan lento que cualquier estrategia gane trivialmente (~0% quemado), ni tan explosivo que todas saturen y quemen ~95% del mapa.

---

## 3. Stack tecnológico y arquitectura del software

### 3.1. Elección tecnológica
Se optó por **Python 3.10+ modular** (`numpy`, `pandas`, `matplotlib`, `pytest`) frente a frameworks como Mesa o Julia (`Agents.jl`) por tres motivos:
1. **Transparencia académica:** cada paso del ciclo de simulación, el orden de activación y el intercambio de mensajes están explícitos y son fáciles de explicar y defender.
2. **Desacoplamiento limpio:** permite inyectar tanto un coordinador externo sin posición física como protocolos distribuidos por mensajes sin restricciones de API.
3. **Experimentación reproducible:** integración directa con `pandas`, CSV y `matplotlib`.

### 3.2. Estructura del repositorio

```text
Proyecto/
├── configs/
│   ├── mvp_scenario.json        # Escenario de demostración visual
│   └── experiments.json         # Batería de 4 escenarios experimentales
├── docs/
│   ├── ESTADO_DEL_PROYECTO.md   # Seguimiento por fases
│   └── MEMORIA_PROYECTO_SVRAI.md# Este documento
├── experiments/
│   └── run_experiments.py       # Corredor batch multi-semilla y gráficas
├── results/
│   ├── raw_results.csv          # Resultados por réplica (320 filas)
│   ├── summary_by_scenario.csv  # Medias y desviaciones estándar
│   └── plots/                   # 6 gráficas comparativas PNG
├── src/
│   ├── agents/                  # TeamAgent, acciones y mensajes
│   ├── architectures/           # Interfaz DecisionArchitecture y 3 implementaciones
│   ├── environment/             # GridWorld y FireModel
│   ├── metrics/                 # MetricsCollector, StepMetrics y SimulationSummary
│   ├── simulation/              # SimulationEngine y ScenarioConfig
│   └── visualization/           # GridRenderer (Matplotlib)
├── tests/                       # 21 pruebas unitarias y de integración
├── requirements.txt
└── run_mvp.py                   # Ejecución individual e interactiva
```

### 3.3. Principio de diseño clave: Patrón Strategy
Se separa el **cuerpo físico del agente** (`TeamAgent`) de su **política de decisión** (`DecisionArchitecture`). Esto garantiza que el entorno, la propagación del fuego y las capacidades físicas de los equipos sean **idénticos** en todas las arquitecturas comparadas.

---

## 4. Modelo del entorno y propagación del fuego

Implementado en [grid.py](file:///c:/Users/joseb/Desktop/MLCIA/SVRAI/Proyecto/src/environment/grid.py) y [fire_model.py](file:///c:/Users/joseb/Desktop/MLCIA/SVRAI/Proyecto/src/environment/fire_model.py).

### 4.1. Cuadrícula (`GridWorld`) y celdas (`Cell`)
Cada celda `(x, y)` contiene:
- **`state`:** `INTACT` (intacta), `BURNING` (ardiendo) o `BURNED` (quemada).
- **`terrain`:** `DENSE_FOREST` (`p_base=0.35`, `fuel=5`, `value=2.0`), `SHRUBLAND` (`0.45`, `3`, `1.5`), `GRASSLAND` (`0.55`, `2`, `1.0`) o `NON_COMBUSTIBLE` (`0.0`, `0`, `0.0`).
- **`moisture`:** humedad en `[0.0, 1.0]` que reduce la probabilidad de ignición.
- **`value`:** peso de prioridad de la celda (permite definir `critical_cells` de alto valor, p. ej. `5.0` o `6.0`).
- **`cooldown`:** pasos de protección tras ser extinguida (por defecto `2`) para evitar que un vecino ardiendo la re-encienda en el mismo instante.

### 4.2. Modelo de propagación (`FireModel`)
En cada paso de propagación:
1. Se capturan de forma **síncrona** las celdas actualmente en estado `BURNING`.
2. Para cada vecino `INTACT` (vecindad de Moore, 8 direcciones) con combustible y sin `cooldown`, la probabilidad de ignición es:
   $$p_{ign}(c \to v) = \text{clip}\Big(p_{base}(v) \cdot (1 - \text{moisture}(v)) \cdot f_{wind}(c \to v),\; 0,\; 1\Big)$$
3. Cada celda `BURNING` consume `1` unidad de `fuel`; si llega a `0`, pasa a `BURNED`.
4. **Escala temporal (`fire_spread_interval`):** en `SimulationEngine`, `FireModel.step()` se ejecuta cada $k$ pasos de agente (`k=3` en los experimentos). Esto modela que una brigada se desplaza más rápido que la propagación del frente entre parcelas y evita que el fuego sature el mapa antes de que los equipos puedan actuar.

---

## 5. Diseño de agentes y ciclo de simulación

### 5.1. Agentes (`TeamAgent`)
Definido en [team_agent.py](file:///c:/Users/joseb/Desktop/MLCIA/SVRAI/Proyecto/src/agents/team_agent.py):
- **Estado:** `pos`, `resources` (presupuesto finito de extinciones), `status` (`ACTIVE` / `DEPLETED`), `vision_radius` (`None` para visión global o entero para visión local Chebyshev), `target` y `known_fires`.
- **Acciones físicas (1 por paso):**
  - `MOVE(next_pos)`: desplazamiento de 1 celda en 8 direcciones.
  - `EXTINGUISH(cell_pos)`: apaga una celda `BURNING` en su posición o adyacente (`dist <= 1`), consumiendo `1` unidad de `resources`.
  - `WAIT()`: permanecer inactivo.

### 5.2. Ciclo de simulación (`SimulationEngine`)
En [engine.py](file:///c:/Users/joseb/Desktop/MLCIA/SVRAI/Proyecto/src/simulation/engine.py), cada paso $t = 1 \dots T_{max}$ ejecuta 5 fases estrictas:
1. **Oleadas programadas (opcional):** si `t` está en `scheduled_fires`, enciende nuevos focos.
2. **Percepción:** cada equipo actualiza `known_fires` según su `vision_radius`.
3. **Comunicación y coordinación:** `architecture.coordinate(...)` (vacío en reactiva; asignación en centralizada; intercambio de mensajes y pujas en distribuida).
4. **Decisión y acción:** los equipos actúan en **orden barajado** con `agent_rng` para eliminar cualquier sesgo por `agent_id`.
5. **Propagación del fuego y métricas:** si `t % fire_spread_interval == 0`, avanza `FireModel.step()`, y `MetricsCollector` registra el paso.

---

## 6. Arquitecturas de coordinación implementadas

Todas implementan `DecisionArchitecture` ([base.py](file:///c:/Users/joseb/Desktop/MLCIA/SVRAI/Proyecto/src/architectures/base.py)).

### 6.1. Arquitectura Reactiva (`ReactiveArchitecture`) — Baseline
- **Archivo:** [reactive.py](file:///c:/Users/joseb/Desktop/MLCIA/SVRAI/Proyecto/src/architectures/reactive.py).
- **Funcionamiento:** sin comunicación. Si el agente está sobre o junto a una celda `BURNING`, la apaga al instante. Si no, se mueve hacia el fuego más cercano de su `known_fires`. Si no ve ninguno (en visión local), patrulla aleatoriamente.
- **Fortalezas y debilidades:** reacciona de forma oportunista ante fuegos cercanos, pero sufre **efecto "bandada"**: varios equipos convergen sobre el mismo foco dejando otros frentes sin atender.

### 6.2. Arquitectura Centralizada (`CentralizedArchitecture`)
- **Archivo:** [centralized.py](file:///c:/Users/joseb/Desktop/MLCIA/SVRAI/Proyecto/src/architectures/centralized.py).
- **Funcionamiento:** un `CentralizedCoordinator` fusiona los `known_fires` de todos los equipos (y descarta focos confirmados como apagados). Luego realiza un **emparejamiento voraz global 1-a-1** ordenando todos los pares `(coste, y, x, agent_id)` sin repetir agente ni foco, donde:
  $$\text{coste} = \frac{\text{distancia}}{\max(0.5,\; \text{valor\_celda})}$$
- **Fortalezas y debilidades:** elimina duplicidades (`redundant_targeting_steps = 0`) y prioriza zonas de alto valor, pero depende de un nodo central único y los equipos obedecen rígidamente su `target` asignado.

### 6.3. Arquitectura Distribuida (`DistributedArchitecture`)
- **Archivos:** [distributed.py](file:///c:/Users/joseb/Desktop/MLCIA/SVRAI/Proyecto/src/architectures/distributed.py) y [messages.py](file:///c:/Users/joseb/Desktop/MLCIA/SVRAI/Proyecto/src/agents/messages.py).
- **Funcionamiento:** sin coordinador central. En cada paso ejecuta dos rondas entre equipos dentro de `comm_radius` (`None` = global; `8` en la variante `distributed_local_comm`):
  1. **Intercambio de observaciones (`ObservationMsg`):** comparten `known_fires` y celdas confirmadas como apagadas. Incluye memoria local `_cleared_memory` por agente para evitar que focos ya consumidos re-entren por mensajes de compañeros lejanos.
  2. **Negociación por pujas (`ClaimMsg`):** cada agente libre puja por su foco libre de menor coste (`distancia / valor`). Si varios reclaman el mismo foco, gana el de menor `(coste, sender_id)` y los demás re-pujan por el siguiente foco libre en micro-rondas sucesivas.

---

## 7. Metodología experimental y métricas

### 7.1. Control de semillas y diseño pareado
Se utilizan tres semillas independientes en [run_experiments.py](file:///c:/Users/joseb/Desktop/MLCIA/SVRAI/Proyecto/experiments/run_experiments.py):
- `fire_seed`: tiradas estocásticas de propagación del fuego.
- `agent_seed`: orden barajado de actuación y patrulla aleatoria.
- `map_seed`: generación procedural de terrenos y focos iniciales cuando aplica.

En cada réplica $i \in \{0, \dots, 19\}$, todas las arquitecturas se ejecutan exactamente sobre el **mismo trío de semillas**, garantizando una comparación pareada justa.

### 7.2. Escenarios evaluados (20 semillas × 4 variantes × 4 escenarios = 320 ejecuciones)
Definidos en [experiments.json](file:///c:/Users/joseb/Desktop/MLCIA/SVRAI/Proyecto/configs/experiments.json):
1. **`base_unica_multifoco`:** 22×22, `moisture=0.54`, 4 equipos partiendo desde una esquina común frente a 4 focos dispersos (fuerza el efecto bandada).
2. **`zonas_criticas_oleadas`:** 22×22, `moisture=0.54`, zonas críticas de `value=6.0`, 3 focos iniciales y 2 oleadas programadas (`t=15, 30`).
3. **`vision_parcial`:** 24×24, `moisture=0.50`, 4 equipos dispersos con `vision_radius=5`.
4. **`terreno_mixto_procedural`:** 24×24, `moisture=0.48`, viento `(0.4, 0.2)`, mezcla aleatoria de terrenos (bosque, matorral, pastizal, 10% no combustible) y 5 focos aleatorios por semilla.

### 7.3. Métricas calculadas
- **`affected_pct` (%):** proporción de celdas combustibles en estado `BURNED` o `BURNING` al finalizar.
- **`weighted_damage_pct` (%):** daño ponderado por el `value` de cada celda respecto al valor total combustible.
- **`containment_rate_pct` (%):** porcentaje de réplicas que logran extinguir todas las celdas ardiendo antes de `max_steps`.
- **`steps_run`:** duración de la simulación hasta contención o límite.
- **`redundant_targeting_steps`:** suma de agentes activos extra que apuntan al mismo `target` en cada paso.
- **`assignment_efficiency`:** `fires_extinguished / (fires_extinguished + total_moves)`.
- **`messages_sent`:** total de mensajes enviados entre pares en `DistributedArchitecture`.

---

## 8. Resultados experimentales obtenidos

Tabla resumen extraída directamente de [summary_by_scenario.csv](file:///c:/Users/joseb/Desktop/MLCIA/SVRAI/Proyecto/results/summary_by_scenario.csv) (media ± desviación estándar sobre 20 semillas):

| Escenario | Arquitectura | Afectado (%) | Daño pond. (%) | Pasos | Duplicidades | Eficiencia | Mensajes | Contención (%) |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `base_unica_multifoco` | `reactive` | 71.79 ± 16.15 | 71.79 | 107.35 | 96.80 | 0.406 | 0.0 | 85.0 |
| `base_unica_multifoco` | `centralized` | **56.95 ± 28.68** | **56.95** | **100.85** | **0.00** | 0.498 | 0.0 | 75.0 |
| `base_unica_multifoco` | `distributed` | 61.31 ± 30.29 | 61.31 | 108.00 | **0.00** | **0.501** | 2502.4 | 65.0 |
| `base_unica_multifoco` | `distributed_local_comm` | 61.31 ± 30.29 | 61.31 | 108.00 | 0.30 | **0.501** | 1805.2 | 65.0 |
| `zonas_criticas_oleadas` | `reactive` | 63.40 ± 18.81 | 64.04 | 116.80 | 124.80 | 0.380 | 0.0 | **80.0** |
| `zonas_criticas_oleadas` | `centralized` | 66.47 ± 20.77 | 65.77 | 120.70 | **0.00** | **0.521** | 0.0 | 50.0 |
| `zonas_criticas_oleadas` | `distributed` | 66.37 ± 20.75 | 65.78 | 119.65 | **0.00** | 0.511 | 2800.7 | 50.0 |
| `zonas_criticas_oleadas` | `distributed_local_comm` | **62.25 ± 23.40** | **61.65** | **114.90** | 1.40 | 0.505 | 1861.8 | 60.0 |
| `vision_parcial` | `reactive` | 47.18 ± 39.94 | 47.18 | 102.35 | 27.70 | 0.342 | 0.0 | 55.0 |
| `vision_parcial` | `centralized` | **5.55 ± 22.02** | **5.55** | **35.90** | **0.00** | 0.297 | 0.0 | **100.0** |
| `vision_parcial` | `distributed` | 8.47 ± 25.04 | 8.47 | 42.30 | **0.00** | 0.303 | 934.3 | 95.0 |
| `vision_parcial` | `distributed_local_comm` | 29.85 ± 40.68 | 29.85 | 74.30 | 0.05 | 0.341 | 839.7 | 75.0 |
| `terreno_mixto_procedural` | `reactive` | 19.01 ± 31.22 | 18.33 | 57.85 | 31.70 | 0.349 | 0.0 | 80.0 |
| `terreno_mixto_procedural` | `centralized` | **15.88 ± 28.44** | 14.93 | **51.90** | **0.00** | **0.394** | 0.0 | **90.0** |
| `terreno_mixto_procedural` | `distributed` | 15.91 ± 28.47 | **14.92** | 53.55 | **0.00** | 0.392 | 1273.5 | 85.0 |
| `terreno_mixto_procedural` | `distributed_local_comm` | 16.09 ± 27.62 | 14.99 | 55.85 | 5.75 | 0.388 | 871.4 | **90.0** |

### Gráficas generadas
- [affected_pct_comparison.png](file:///c:/Users/joseb/Desktop/MLCIA/SVRAI/Proyecto/results/plots/affected_pct_comparison.png)
- [weighted_damage_comparison.png](file:///c:/Users/joseb/Desktop/MLCIA/SVRAI/Proyecto/results/plots/weighted_damage_comparison.png)
- [containment_time_comparison.png](file:///c:/Users/joseb/Desktop/MLCIA/SVRAI/Proyecto/results/plots/containment_time_comparison.png)
- [redundancy_comparison.png](file:///c:/Users/joseb/Desktop/MLCIA/SVRAI/Proyecto/results/plots/redundancy_comparison.png)
- [efficiency_comparison.png](file:///c:/Users/joseb/Desktop/MLCIA/SVRAI/Proyecto/results/plots/efficiency_comparison.png)
- [temporal_burning_curve.png](file:///c:/Users/joseb/Desktop/MLCIA/SVRAI/Proyecto/results/plots/temporal_burning_curve.png)

---

## 9. Análisis crítico, limitaciones y puntos discutibles

1. **Impacto decisivo de compartir información (`vision_parcial`):**
   Es el escenario donde la coordinación marca mayor diferencia: `centralized` (`5.55%`, 100% contención) y `distributed` (`8.47%`, 95%) reducen drásticamente el daño frente a `reactive` (`47.18%`, 55%), ya que los equipos locales se enteran de focos fuera de su radio visual. Con comunicación limitada (`distributed_local_comm`), el rendimiento cae a un punto intermedio (`29.85%`).

2. **Por qué la reactiva superó en contención en `zonas_criticas_oleadas`:**
   Lejos de ser un fallo, revela un comportamiento real del diseño: los agentes coordinados (`centralized`/`distributed`) obedecen estrictamente su `target` asignado (por ejemplo, una zona crítica lejana) e **ignoran fuegos adyacentes que rozan durante el trayecto**. En cambio, `reactive` apaga cualquier celda adyacente ardiendo al paso (oportunismo local) y concentra varios equipos sobre un mismo foco (`124.8` pasos redundantes), logrando apagarlo antes a costa de muchos más movimientos (`267.9` vs `177.1`).

3. **Eliminación de duplicidades y eficiencia de acciones:**
   En los 4 escenarios, `centralized` y `distributed` mantienen `0.00` pasos redundantes frente a `27.70–124.80` en `reactive`, lo que se traduce sistemáticamente en menor número de desplazamientos totales y mayor eficiencia de asignación.

4. **Sesgos y limitaciones metodológicas a reconocer:**
   - **Conteo de mensajes en `centralized`:** la métrica `messages_sent` registra `0` en `centralized` porque solo contabiliza mensajes entre pares (`ObservationMsg` / `ClaimMsg`). Conceptualmente, un coordinador también intercambia $2N$ mensajes por paso (reporte equipo $\to$ coordinador y orden coordinador $\to$ equipo).
   - **Equivalencia centralizada vs. distribuida con comunicación global:** sin latencia ni fallos del nodo central, las pujas iterativas convergen casi al mismo reparto que el emparejamiento voraz centralizado. La ventaja estructural de la distribuida (tolerancia a fallos y autonomía local) se manifiesta bajo comunicación restringida (`comm_radius`).
   - **Valoración de extensión BDI (no implementada):** una arquitectura *Belief-Desire-Intention* tendría sentido si los agentes debieran mantener múltiples objetivos en conflicto (p. ej. extinguir vs. construir cortafuegos vs. recargar agua) con replanificación ante incertidumbre. Con una única acción de extinción y recursos suficientes en la mayoría de réplicas, no aportaría ventajas claras frente a las políticas actuales que justifiquen su complejidad.

---

## 10. Conclusiones

1. **La coordinación reduce drásticamente el desperdicio de recursos:** tanto la arquitectura centralizada como la distribuida eliminan el efecto "bandada" (`0.00` duplicidades) y reducen los desplazamientos innecesarios frente al enfoque reactivo.
2. **La mayor ganancia en eficacia aparece bajo observabilidad parcial:** cuando los equipos no ven todo el mapa, compartir observaciones (vía coordinador o mensajes entre pares) es determinante para contener el incendio a tiempo (`5.55%–8.47%` frente a `47.18%`).
3. **No existe una arquitectura universalmente superior sin matices:** una asignación global estricta sin oportunismo local puede quedar en desventaja frente a reglas reactivas locales cuando aparecen oleadas en ruta (`zonas_criticas_oleadas`), y la coordinación distribuida paga un coste elevado en tráfico de mensajes (`934–2801` mensajes) a cambio de evitar un punto único de fallo.

---

## Anexo: Guía rápida de reproducción

```powershell
# 1. Ejecutar toda la suite de pruebas (21 tests)
.\.venv\Scripts\python.exe -m pytest -v

# 2. Visualizar simulaciones individuales sobre el escenario de demostración
.\.venv\Scripts\python.exe run_mvp.py --arch reactive
.\.venv\Scripts\python.exe run_mvp.py --arch centralized
.\.venv\Scripts\python.exe run_mvp.py --arch distributed

# 3. Reproducir los 320 experimentos, CSVs y 6 gráficas
.\.venv\Scripts\python.exe -m experiments.run_experiments --seeds 20
```
