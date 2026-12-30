"""Orquestador principal de recolección y armado de dataset EventJach v3.

Uso:
    python v3/pipeline/run_pipeline.py
    python v3/pipeline/run_pipeline.py --offline
"""

from __future__ import annotations

import argparse
import json
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import date, datetime
from pathlib import Path
from typing import Any

# Permitir ejecución directa desde cualquier carpeta
PIPELINE_DIR = Path(__file__).resolve().parent
if str(PIPELINE_DIR) not in sys.path:
    sys.path.insert(0, str(PIPELINE_DIR))

from collectors import ALL_COLLECTORS
from schema import CATEGORIES, merge_events, normalize_event

ROOT_DIR = PIPELINE_DIR.parent
WEB_DATA_DIR = ROOT_DIR / "web" / "data"
SEED_PATH = PIPELINE_DIR / "curated_seed.json"
EVENTS_OUT = WEB_DATA_DIR / "events.json"
REPORT_OUT = WEB_DATA_DIR / "sources_report.json"


def load_previous_state() -> tuple[dict[str, str], dict[str, list[dict[str, Any]]]]:
    if not EVENTS_OUT.exists():
        return {}, {}
    try:
        prev = json.loads(EVENTS_OUT.read_text(encoding="utf-8"))
        first_seen: dict[str, str] = {}
        by_source: dict[str, list[dict[str, Any]]] = {}
        for e in prev.get("events", []):
            if e.get("id") and e.get("first_seen"):
                first_seen[e["id"]] = e["first_seen"]
            src = e.get("source")
            if src:
                by_source.setdefault(src, []).append(e)
        return first_seen, by_source
    except Exception:
        return {}, {}


def run(offline: bool = False) -> dict[str, Any]:
    today = date.today()
    now_iso = datetime.now().astimezone().isoformat(timespec="seconds")
    previous_first_seen, previous_by_source = load_previous_state()

    raw_events: list[dict[str, Any]] = []
    sources_report: list[dict[str, Any]] = []

    # 1. Capa curada de horizonte 6 meses
    seed_items = json.loads(SEED_PATH.read_text(encoding="utf-8"))
    raw_events.extend(seed_items)
    sources_report.append({
        "id": "curated",
        "name": "Agenda Curada (Horizonte 6M + Deportes Espectador)",
        "status": "ok",
        "raw_count": len(seed_items),
        "error": "",
    })

    # 2. Conectores HTTP en vivo (paralelo)
    if not offline:
        with ThreadPoolExecutor(max_workers=6) as pool:
            futures = {
                pool.submit(fn, today): (src_id, src_name)
                for src_id, src_name, fn in ALL_COLLECTORS
            }
            for fut in as_completed(futures):
                src_id, src_name = futures[fut]
                try:
                    items = fut.result()
                    raw_events.extend(items)
                    sources_report.append({
                        "id": src_id,
                        "name": src_name,
                        "status": "ok",
                        "raw_count": len(items),
                        "error": "",
                    })
                except Exception as exc:
                    # Si la fuente falla (ej. 403 en GitHub Actions para .gob.ar), conservar sus eventos vigentes previos
                    cached_prev = [
                        ev for ev in previous_by_source.get(src_id, [])
                        if (ev.get("end_date") or ev.get("start_date") or "") >= today.isoformat()
                    ]
                    if cached_prev:
                        raw_events.extend(cached_prev)
                        sources_report.append({
                            "id": src_id,
                            "name": src_name,
                            "status": "cached",
                            "raw_count": len(cached_prev),
                            "error": f"Conservados de corrida previa ({str(exc)[:100]})",
                        })
                    else:
                        sources_report.append({
                            "id": src_id,
                            "name": src_name,
                            "status": "error",
                            "raw_count": 0,
                            "error": str(exc)[:160],
                        })
    else:
        for src_id, src_name, _ in ALL_COLLECTORS:
            sources_report.append({
                "id": src_id,
                "name": src_name,
                "status": "skipped_offline",
                "raw_count": 0,
                "error": "",
            })

    # 3. Normalizar, validar horizonte y filtrar deportes excluidos
    normalized: list[dict[str, Any]] = []
    for item in raw_events:
        ev = normalize_event(item, today)
        if ev:
            normalized.append(ev)

    # 4. Deduplicar y preservar historial first_seen
    merged = merge_events(normalized, previous_first_seen)

    # 5. Estadísticas
    by_cat = {k: 0 for k in CATEGORIES}
    by_zone: dict[str, int] = {}
    by_status: dict[str, int] = {}
    for ev in merged:
        by_cat[ev["category"]] = by_cat.get(ev["category"], 0) + 1
        by_zone[ev["zone"]] = by_zone.get(ev["zone"], 0) + 1
        by_status[ev["ticket_status"]] = by_status.get(ev["ticket_status"], 0) + 1

    sources_report.sort(key=lambda s: (0 if s["status"] == "ok" else (1 if s["status"] == "cached" else 2), s["name"]))

    payload = {
        "schema_version": "3.0",
        "generated_at": now_iso,
        "reference_date": today.isoformat(),
        "horizon_days": 186,
        "reference_location": {
            "label": "Caballito, CABA",
            "lat": -34.6186,
            "lng": -58.4365,
        },
        "taxonomy": CATEGORIES,
        "stats": {
            "total": len(merged),
            "by_category": by_cat,
            "by_zone": by_zone,
            "by_status": by_status,
            "sources_ok": sum(1 for s in sources_report if s["status"] in ("ok", "cached")),
            "sources_live": sum(1 for s in sources_report if s["status"] == "ok"),
            "sources_cached": sum(1 for s in sources_report if s["status"] == "cached"),
            "sources_total": len(sources_report),
        },
        "sources": sources_report,
        "events": merged,
    }

    WEB_DATA_DIR.mkdir(parents=True, exist_ok=True)
    EVENTS_OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    REPORT_OUT.write_text(json.dumps({
        "generated_at": now_iso,
        "stats": payload["stats"],
        "sources": sources_report,
    }, ensure_ascii=False, indent=2), encoding="utf-8")

    return payload


def main() -> None:
    parser = argparse.ArgumentParser(description="Recolector multi-fuente EventJach v3")
    parser.add_argument("--offline", action="store_true", help="Solo usar capa curada sin consultar red")
    args = parser.parse_args()
    payload = run(offline=args.offline)
    st = payload["stats"]
    print(f"EventJach v3 · Generado: {payload['generated_at']}")
    print(f"Total eventos vigentes (6 meses): {st['total']}")
    print(f"Por categoría: {st['by_category']}")
    print(f"Por zona:      {st['by_zone']}")
    print(f"Por estado:    {st['by_status']}")
    print(f"Fuentes OK:    {st['sources_ok']}/{st['sources_total']}")
    for s in payload["sources"]:
        mark = "OK" if s["status"] == "ok" else s["status"].upper()
        err = f" ({s['error']})" if s["error"] else ""
        print(f"  - [{mark}] {s['name']}: {s['raw_count']} crudos{err}")


if __name__ == "__main__":
    main()
