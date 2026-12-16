# Estado del Proyecto — Sistema Multiagente para Emergencias Forestales (SVRAI)

> Documento vivo de seguimiento técnico y académico. Se actualizará al finalizar cada fase del desarrollo.  
> **Última actualización:** Fase 4 (Evaluación Experimental) completada.

---

## 1. Pregunta de investigación y objetivo

**Pregunta:** ¿Cómo afectan las diferentes arquitecturas de coordinación multiagente a la eficacia de la respuesta ante un incendio forestal simulado?

**Enfoques planificados:**
1. **Reactiva independiente** *(baseline)* — **Implementada**
2. **Coordinación centralizada** — **Implementada**
3. **Coordinación distribuida** — **Implementada**
4. **Extensión BDI / mejoras** — *Valoración en Fase 5*

---

## 2. Progreso por fases

| Fase | Descripción | Estado |
| :--- | :--- | :--- |
| **Fase 0** | Análisis, diseño de arquitectura, modelo de entorno, agentes y métricas | Completada |
| **Fase 1 (MVP)** | GridWorld, FireModel, TeamAgent, Arquitectura Reactiva, Motor, Métricas básicas, Visualización 2D y Tests | Completada |
| **Fase 2** | Coordinación Centralizada (`CoordinatorAgent` y asignación de tareas) | Completada |
| **Fase 3** | Coordinación Distribuida (comunicación entre equipos y resolución de conflictos) | Completada |
| **Fase 4** | Evaluación experimental automatizada (múltiples semillas, escenarios, CSV y gráficas) | Completada |
| **Fase 5** | Análisis e incorporación justificada de extensiones (BDI, información parcial avanzada, etc.) | Pendiente |

---

## 3. Arquitectura y componentes implementados

### 3.1. Entorno (`src/environment/`)
- **`GridWorld`** ([grid.py](file:///c:/Users/joseb/Desktop/MLCIA/SVRAI/Proyecto/src/environment/grid.py)): cuadrícula 2D con vecindad de Moore (8 vecinos, configurable a Von Neumann).
  - Estados de celda (`CellState`): `INTACT`, `BURNING`, `BURNED`.
  - Tipos de terreno (`TerrainType`): `DENSE_FOREST`, `SHRUBLAND`, `GRASSLAND`, `NON_COMBUSTIBLE`, cada uno con probabilidad base de ignición y combustible inicial.
  - Enfriamiento (`cooldown`): al extinguir una celda vuelve a `INTACT` con protección temporal (por defecto 2 pasos) para evitar re-ignición inmediata.
- **`FireModel`** ([fire_model.py](file:///c:/Users/joseb/Desktop/MLCIA/SVRAI/Proyecto/src/environment/fire_model.py)): propagación probabilística síncrona por paso en función del terreno, humedad (`moisture`) y sesgo opcional de viento (`wind_bias`), usando su propio `random.Random(fire_seed)`.

### 3.2. Agentes y acciones (`src/agents/`)
- **`TeamAgent`** ([team_agent.py](file:///c:/Users/joseb/Desktop/MLCIA/SVRAI/Proyecto/src/agents/team_agent.py)): representa un equipo de intervención con posición `(x, y)`, presupuesto limitado (`resources`), estado operativo (`ACTIVE` / `DEPLETED`), `vision_radius` (global con `None` o local con entero) y memoria `known_fires`.
- **Acciones físicas (`ActionType`):** `MOVE` (1 paso en 8 direcciones), `EXTINGUISH` (celda actual o adyacente, consume 1 recurso) y `WAIT`.

### 3.3. Arquitecturas de decisión (`src/architectures/`)
- **Interfaz común:** `DecisionArchitecture` ([base.py](file:///c:/Users/joseb/Desktop/MLCIA/SVRAI/Proyecto/src/architectures/base.py)) separa la fase de coordinación (`coordinate(...)`) de la decisión individual (`decide(...)`).
- **Implementadas:**
  - `ReactiveArchitecture` ([reactive.py](file:///c:/Users/joseb/Desktop/MLCIA/SVRAI/Proyecto/src/architectures/reactive.py)):
    1. Si el agente está `DEPLETED` -> `WAIT`.
    2. Si su celda o una adyacente arde -> `EXTINGUISH`.
    3. Si conoce fuegos activos -> `MOVE` hacia el más cercano (distancia Chebyshev, desempate por `(y, x)`).
    4. Si no conoce fuegos -> `WAIT` (visión global) o patrulla aleatoria (visión local).
  - `CentralizedArchitecture` y `CentralizedCoordinator` ([centralized.py](file:///c:/Users/joseb/Desktop/MLCIA/SVRAI/Proyecto/src/architectures/centralized.py)):
    - El coordinador fusiona los `known_fires` de los equipos y descarta focos confirmados como apagados.
    - Asigna focos disjuntos 1-a-1 mediante emparejamiento voraz global ordenado por `(distancia, y, x, agent_id)`, evitando asignaciones redundantes.
    - Los equipos ejecutan la ruta hacia su `target` asignado y extinguen al llegar al alcance.
  - `DistributedArchitecture` ([distributed.py](file:///c:/Users/joseb/Desktop/MLCIA/SVRAI/Proyecto/src/architectures/distributed.py)) y mensajes ([messages.py](file:///c:/Users/joseb/Desktop/MLCIA/SVRAI/Proyecto/src/agents/messages.py)):
    - Sin coordinador central; soporta comunicación global (`comm_radius=None`) o local (`comm_radius=R`).
    - Ronda 1: intercambio de observaciones (`ObservationMsg`) con focos activos y celdas confirmadas como apagadas.
    - Ronda 2: protocolo descentralizado de pujas (`ClaimMsg`) con desempate determinista por `(coste, sender_id)` y re-puja de los perdedores por focos libres.

### 3.4. Motor de simulación y escenarios (`src/simulation/`)
- **`SimulationEngine`** ([engine.py](file:///c:/Users/joseb/Desktop/MLCIA/SVRAI/Proyecto/src/simulation/engine.py)) ejecuta en cada paso:
  1. Percepción de los agentes.
  2. Coordinación/comunicación (`architecture.coordinate`).
  3. Decisión y acción en orden barajado con `agent_rng`.
  4. Propagación del fuego (`fire_model.step()`).
  5. Registro de métricas y callback visual opcional.
- **`ScenarioConfig`** ([scenario.py](file:///c:/Users/joseb/Desktop/MLCIA/SVRAI/Proyecto/src/simulation/scenario.py)): carga escenarios reproducibles desde JSON, con soporte de `fire_spread_interval` (velocidad relativa fuego/agentes), `terrain_mix` (mapas heterogéneos procedurales), `random_initial_fires` y `map_seed` independiente por iteración.

### 3.5. Métricas y visualización (`src/metrics/`, `src/visualization/`)
- **`MetricsCollector`** ([collector.py](file:///c:/Users/joseb/Desktop/MLCIA/SVRAI/Proyecto/src/metrics/collector.py)) registra `StepMetrics` y genera `SimulationSummary` con:
  - `burned_cells`, `affected_cells`, `affected_pct`
  - `time_to_first_intervention`, `time_to_containment`, `contained`
  - `fires_extinguished`, `total_moves`, `resources_used`
  - `redundant_targeting_steps`, `assignment_efficiency`
- **`GridRenderer`** ([renderer.py](file:///c:/Users/joseb/Desktop/MLCIA/SVRAI/Proyecto/src/visualization/renderer.py)): renderizado 2D en `matplotlib` con soporte interactivo y guardado de instantáneas PNG.

---

## 4. Decisiones de diseño clave

1. **Python puro modular frente a Mesa / Agents.jl:** se priorizó transparencia total del ciclo de simulación, facilidad de defensa académica y ausencia de fricción al inyectar coordinadores externos y paso de mensajes.
2. **Semillas desacopladas (`fire_seed` y `agent_seed`):** evita que cambios en la toma de decisiones de los agentes alteren la secuencia aleatoria del fuego.
3. **Orden de actuación barajado:** elimina el sesgo sistemático por `agent_id`.
4. **Separación cuerpo-cerebro (`TeamAgent` vs `DecisionArchitecture`):** permite intercambiar arquitecturas sin tocar el entorno ni las capacidades físicas de los equipos.

---

## 5. Estado de verificación y resultados observados (MVP)

- **Entorno virtual:** `.venv` (Python 3.10.11) con `numpy`, `pandas`, `matplotlib` y `pytest`.
- **Pruebas unitarias y de integración:** `20 passed` en `pytest -v` (`test_environment.py`, `test_reactive_agent.py`, `test_simulation_mvp.py`, `test_centralized.py`, `test_distributed.py`, `test_experiments.py`).
- **Batería experimental en régimen crítico (`experiments/run_experiments.py --seeds 20`, `fire_spread_interval=3`):**
  - **Total:** `320` ejecuciones (`4 escenarios × 4 variantes × 20 semillas pareadas`, variando `fire_seed`, `agent_seed` y `map_seed` en cada réplica).
  - **Archivos generados:** [raw_results.csv](file:///c:/Users/joseb/Desktop/MLCIA/SVRAI/Proyecto/results/raw_results.csv), [summary_by_scenario.csv](file:///c:/Users/joseb/Desktop/MLCIA/SVRAI/Proyecto/results/summary_by_scenario.csv) y 4 gráficas en `results/plots/`.
  - **Hallazgos principales observados (media de 20 semillas):**
    - *Visión parcial (`vision_parcial`):* separación clara en superficie afectada (`reactive: 79.19%` > `distributed_local_comm: 65.88%` > `distributed: 39.53%` > `centralized: 29.51%`) y en pasos hasta fin (`136.55` vs `75.10`).
    - *Terreno mixto procedural (`terreno_mixto_procedural`):* la coordinación reduce el área afectada a menos de la mitad (`reactive: 29.57%` vs `centralized: 13.68%` y `distributed: 14.01%`), elevando la tasa de contención del `80%` al `95%`.
    - *Duplicidades (`redundant_targeting_steps`):* `centralized` y `distributed` (global) mantienen **`0.00`** en todos los escenarios, frente a `64.55` (`base_unica_multifoco`), `37.25` (`terreno_mixto_procedural`) y `25.05` (`vision_parcial`) en `reactive`.
    - *Coste de comunicación:* `distributed` intercambia más mensajes (`1111`–`2681` en escenarios largos) frente a `centralized` (`0` mensajes entre pares) y `distributed_local_comm` reduce el tráfico a costa de perder coordinación global.

---

## 6. Limitaciones conocidas actuales

- La diferencia en porcentaje de superficie afectada (`affected_pct`) entre arquitecturas es moderada cuando los focos crecen rápido frente a 4 equipos con una sola acción por turno; en escenarios donde el fuego es más lento o hay más focos que equipos, las diferencias en eficiencia y desplazamientos son mucho más marcadas que en área total.
- El desplazamiento (`step_towards`) avanza en línea recta y asume que los equipos pueden cruzar cualquier celda del mapa.
- Falta valorar en **Fase 5** si merece la pena incorporar una extensión (p. ej. arquitectura **BDI**, latencia/ruido en comunicaciones, o cortafuegos preventivos).

---

## 7. Próximos pasos inmediatos (Fase 5)

1. Analizar críticamente qué aportaría una extensión **BDI** (Belief-Desire-Intention) o mecanismos alternativos (p. ej. **construcción de cortafuegos / prioridad de focos por peligro**) frente a lo ya implementado.
2. Decidir contigo si implementamos la extensión seleccionada o cerramos el desarrollo preparando la documentación final para la memoria de SVRAI.
