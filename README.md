# Agente ConkoSafe IA

Agente de vigilancia multifuente. Recibe instrucciones desde una página web, consulta las
fuentes regulatorias ya cargadas en Supabase y entrega un informe. Vive en su propio repo
para no interferir con **Alertas-analyzer**: comparte solo la base de datos.

- Tablero: https://russali-ux.github.io/conkosafe-agente/
- Modelo por defecto: `claude-haiku-5-5` (cambiable con la variable de Actions `AGENTE_MODELO`)

```
index.html ──insert──▶ agente_tareas ──▶ Edge Function agente-despachar
     ▲                                          │ repository_dispatch
     │ tiempo real                              ▼
agente_eventos ◀── cada paso ── agente.py (GitHub Actions de ESTE repo + Claude)
                                   │ solo LEE las tablas de Alertas-analyzer:
                                   │ alertas_digemid, modificatorias_digemid, cima_cambios,
                                   │ pavs_alertas, fda_aems_senales, ema_prac_senales,
                                   │ ema_arbitrajes, alertas_cdsco, pvpi_senales, medicamentos,
                                   │ grafo_relaciones (Red de señales)
                                   └ escribe solo en agente_tareas / agente_eventos
```

## Red de señales

Herramienta `red_de_senales`: lee `grafo_relaciones`, que Alertas-analyzer regenera a diario (`obsidian_export.py`)
con todas las fuentes unificadas por principio activo y código ATC, incluidas las agencias de PAVS.
- Con término: qué agencias alertaron sobre la molécula, línea de tiempo y moléculas de la misma clase ATC (nivel 4).
- Sin término: ranking de señales cruzadas (moléculas alertadas por ≥ N agencias), opcionalmente filtrado por agencia.
- Devuelve el enlace `https://russali-ux.github.io/Alertas-analyzer/red/?m=<molécula>` para abrir el grafo centrado.
- Baldosa «Red de señales» en el tablero. Pruebas sin red: `tests/test_red.py`.

## Análisis de corridas de Conkosafe Lab (datos SIMULADOS)

La [Planta farmacéutica](https://conkosafe-lab-web.vercel.app/produccion) abre este tablero con
`?origen=lab_planta&corrida=<archivo>.json&p=<foto del producto en base64url>`. Tú revisas la instrucción y la envías;
la tarea queda con `tipo = analisis_corrida`, `origen = lab_planta` y la foto en `contexto` (migración `002`).

- Herramienta `leer_corrida_lab`: solo corridas listadas en `https://conkosafe-lab-web.vercel.app/data/index.json`
  con la clave `LAB_LECTURA_CLAVE`, porque el laboratorio pide sesión (URL fija, tope de tamaño, SHA-256 registrado en la bitácora, estación «Conkosafe Lab (simulado)»).
- Privilegio mínimo: estas tareas no ven el portafolio ni disparan scrapers.
- El informe tiene tres secciones (hallazgos simulados · contraste con fuentes reales · limitaciones). El código añade
  el aviso de datos simulados y lo **rechaza** si el contraste real nombra un fármaco ficticio o repite una métrica de
  la corrida (un reintento; luego `error`).
- Sin `ANTHROPIC_API_KEY`, el motor heurístico arma el mismo informe con tablas y conteos.

Pruebas sin red: `pip install pytest && python -m pytest`.

`.claude/agents/` trae 20 agentes de desarrollo de [agency-agents](https://github.com/msitarzewski/agency-agents) (MIT)
para trabajar este repo con Claude Code (ver `docs/AGENTES-IA.md` en conkosafe-lab).

## Qué comparte con Alertas-analyzer y qué no

| | Alertas-analyzer | conkosafe-agente |
|---|---|---|
| Código y workflows | scrapers, módulos | solo el agente |
| Supabase | escribe las tablas de fuentes | las **lee**; escribe solo `agente_*` |
| Inicio de sesión | formulario de login | reutiliza la misma sesión (mismo dominio `russali-ux.github.io`, clave `sb-alertas-digemid-auth`) |
| Scrapers | los ejecuta | puede dispararlos solo si tiene `ANALYZER_DISPATCH_TOKEN` (opcional) |

## Archivos

| Archivo | Qué es |
|---|---|
| `index.html` | Tablero (GitHub Pages) |
| `agente.py` | El agente: Claude + herramientas sobre Supabase; motor heurístico si Claude falla |
| `.github/workflows/agente.yml` | Ejecuta el agente |
| `supabase/functions/agente-despachar/index.ts` | Edge Function que despierta al agente |
| `supabase/migrations/001_agente.sql` | Tablas `agente_tareas` y `agente_eventos` (ya aplicada) |
| `supabase/migrations/002_agente_origen_lab.sql` | Columnas `tipo`, `origen`, `contexto` para tareas del lab (ya aplicada) |
| `tests/` | Pruebas sin red de la integración con Conkosafe Lab |

## Configuración

**GitHub → Settings → Secrets and variables → Actions** (de este repo):

| Secreto | Obligatorio | Valor |
|---|---|---|
| `SUPABASE_URL` | sí | `https://ggbnfdaxtsngsjssrwrl.supabase.co` |
| `SUPABASE_SERVICE_ROLE_KEY` | sí | Supabase → Project Settings → API keys → `service_role` |
| `ANTHROPIC_API_KEY` | respaldo | Ya no hace falta: la clave se pone en ConkoSafe → **Configuración IA** (ver abajo). Este secreto solo se usa si el panel no tiene clave |
| `LAB_LECTURA_CLAVE` | para «Encargar análisis» | Clave de 32 caracteres o más, igual a la variable `LAB_LECTURA_CLAVE` del proyecto `conkosafe-lab-web` en Vercel. Sin ella, el laboratorio no deja leer sus corridas |
| `ANALYZER_DISPATCH_TOKEN` | opcional | PAT con *Actions: Read and write* en Alertas-analyzer, para que el agente pueda pedir datos frescos |

**GitHub → Settings → Pages:** Source *Deploy from a branch*, rama `main`, carpeta `/ (root)`.

**Supabase → Edge Functions → Secrets:**
- `GH_DISPATCH_TOKEN` = PAT fine-grained con acceso a **conkosafe-agente** y permiso *Contents: Read and write*.

## Clave de Claude desde ConkoSafe

El administrador la coloca en https://conkosafe-ia.vercel.app/apps/configuracion-ia/ . Queda cifrada en Supabase Vault
(`public.ia_config`, migración `supabase/40_config_ia.sql` del repo conkosafe-ia) y `agente.py` la lee al iniciar cada
corrida con la `service_role` (`rpc/ia_estado` y `rpc/ia_obtener_clave`; anon y authenticated no tienen acceso).
Si el interruptor «IA activa» está apagado, el agente usa el motor heurístico aunque exista el secreto de GitHub.

## Probar en local

```bash
pip install -r requirements.txt
export SUPABASE_SERVICE_ROLE_KEY=...      # y ANTHROPIC_API_KEY si quieres Claude
python agente.py --pendientes            # o --simular para forzar el motor heurístico
```

`index.html#demo` reproduce una corrida de ejemplo sin sesión.
