# EventJach v3 · Radar Interactivo de Eventos

Web app PWA estática + pipeline automático en Python (sin dependencias externas) para monitorear eventos en un horizonte de **6 meses**:

* **Cultura y ocio:** Caballito (referencia de cercanía), CABA y AMBA / Zona Norte.
* **Deportivo:** Running, Trail, Trekking y Deportes espectador en toda Argentina (excluye MTB, ciclismo, kayak y remo).

## Uso rápido en Windows

1. **Actualizar eventos en vivo:** doble clic en `actualizar.bat` (o `python pipeline\run_pipeline.py`).
2. **Abrir la web app:** doble clic en `iniciar.bat` → se abre en `http://localhost:8080`.

## Estructura

* `pipeline/collectors.py` — 8 conectores HTTP en vivo (TrailRunning.ar, Club de Corredores, IndieHoy, Bebop Club, MNBA, CC Recoleta, Agenda de Cine, Teatro Picadero).
* `pipeline/curated_seed.json` — Eventos verificados de horizonte largo (estadios, festivales, deportes espectador, teatro verano, trekking).
* `pipeline/schema.py` — Normalización, filtro de deportes excluidos, geocodificación, distancia desde Caballito y deduplicación.
* `pipeline/run_pipeline.py` — Orquestador que genera `web/data/events.json`.
* `web/` — Carpeta estática PWA lista para subir a Netlify Drop o GitHub Pages cuando quieras acceder desde el celular.
* `.github/workflows/update-events.yml` — Workflow listo para actualización automática (lunes y jueves 08:00 hs AR) y despliegue en GitHub Pages.
* `MANUAL.md` — Manual gráfico paso a paso de instalación, uso diario y publicación gratuita en celular.
