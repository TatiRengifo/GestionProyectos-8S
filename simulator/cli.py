"""
Interactive Terminal Control & Inspector CLI for ESP32 Digital Twin (`simulator/cli.py`)
========================================================================================
Usage examples:
  python -m simulator.cli status
  python -m simulator.cli mode sobrecalentamiento
  python -m simulator.cli wifi off
  python -m simulator.cli wifi on
  python -m simulator.cli power off
  python -m simulator.cli corrupt 10
  python -m simulator.cli offline-burst 32 sobrecalentamiento
  python -m simulator.cli interactive
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from typing import Any

import httpx

DEFAULT_SIMULATOR_URL = os.getenv("SIMULATOR_URL", "http://localhost:8002")


def format_status_banner(status: dict[str, Any]) -> str:
    """Render a concise operator-friendly summary of the ESP32 Digital Twin state."""
    ls = status.get("local_status", {})
    last = status.get("last_telemetry", {}) or {}
    sensors = last.get("sensors", {}) or {}

    pwr_str = "ENCENDIDO" if status.get("node_powered") else "APAGADO (Sin emisión CP-07)"
    wifi_str = "CONECTADO" if status.get("wifi_connected") else "DESCONECTADO (Modo Offline LittleFS)"
    led_str = str(ls.get("led_color", "verde")).upper()
    alert_str = str(ls.get("alert_level", "normal")).upper()
    buzzer_str = "ACTIVO" if ls.get("buzzer_active") else "Inactivo"
    relay_str = "CORTE ACTIVO" if ls.get("relay_cutoff") else "Cerrado (Operativo)"

    lines = [
        "=" * 72,
        f" Nodo Gemelo Digital ESP32 : {status.get('motor_id', 'motor-01')} (Seq #{status.get('sequence_id', 0)})",
        f" Energía Nodo              : {pwr_str}",
        f" Estado Wi-Fi              : {wifi_str} | MQTT: {'OK' if status.get('mqtt_connected') else 'HTTP Directo'}",
        f" Modo Operativo Activo     : {status.get('operating_mode', 'normal')}",
        f" Búfer Circular LittleFS   : {status.get('buffered_frames_count', 0)} / {status.get('buffer_capacity_frames', 3600)} tramas "
        f"(Lotes sincronizados: {status.get('batches_flushed', 0)})",
        "-" * 72,
        f" Sensores -> Temp: {sensors.get('temperature_c', 0):.2f} °C | "
        f"Vib: {sensors.get('vibration_mms', 0):.2f} mm/s ({sensors.get('vibration_g', 0):.3f} g, "
        f"CF={sensors.get('vibration_crest_factor', 0):.2f}, K={sensors.get('vibration_kurtosis', 0):.2f}) | "
        f"I: {sensors.get('current_a', 0):.2f} A | RPM: {sensors.get('rpm', 0):.1f}",
        f" Alarma Física Autónoma    : [{alert_str}] LED={led_str} | Buzzer={buzzer_str} | "
        f"Relé={relay_str} | Umbrales v{ls.get('thresholds_version', 1)}",
        "=" * 72,
    ]
    return "\n".join(lines)


def _parse_bool_flag(raw: str) -> bool:
    val = raw.strip().lower()
    if val in ("1", "true", "on", "si", "sí", "yes", "conectado", "encendido"):
        return True
    if val in ("0", "false", "off", "no", "desconectado", "apagado"):
        return False
    raise ValueError(f"Valor booleano no reconocido: '{raw}'. Use on/off o true/false.")


def execute_command(base_url: str, args: argparse.Namespace) -> int:
    url = base_url.rstrip("/")
    with httpx.Client(timeout=15.0) as client:
        if args.command == "status":
            resp = client.get(f"{url}/status")
            resp.raise_for_status()
            data = resp.json()
            print(format_status_banner(data))
            if args.json:
                print(json.dumps(data, indent=2, ensure_ascii=False))
            return 0

        if args.command == "mode":
            resp = client.post(f"{url}/control/mode", json={"mode": args.mode})
            resp.raise_for_status()
            print(format_status_banner(resp.json()))
            return 0

        if args.command == "wifi":
            connected = _parse_bool_flag(args.state)
            resp = client.post(f"{url}/control/wifi", json={"connected": connected})
            resp.raise_for_status()
            print(format_status_banner(resp.json()))
            return 0

        if args.command == "power":
            powered = _parse_bool_flag(args.state)
            resp = client.post(f"{url}/control/power", json={"powered": powered})
            resp.raise_for_status()
            print(format_status_banner(resp.json()))
            return 0

        if args.command == "corrupt":
            resp = client.post(f"{url}/control/inject-corrupt", json={"count": args.count})
            resp.raise_for_status()
            print(json.dumps(resp.json(), indent=2, ensure_ascii=False))
            return 0

        if args.command == "offline-burst":
            body: dict[str, Any] = {
                "duration_minutes": args.minutes,
                "sample_every_sec": 1.0,
                "mode": args.mode,
            }
            if args.no_flush:
                body["auto_flush"] = False
            elif args.flush:
                body["auto_flush"] = True
            resp = client.post(f"{url}/control/simulate-offline-burst", json=body)
            resp.raise_for_status()
            print(json.dumps(resp.json(), indent=2, ensure_ascii=False))
            return 0

        if args.command == "interactive":
            return run_interactive_menu(url)

    return 1


def run_interactive_menu(url: str) -> int:
    menu = """
Consola Interactiva Gemelo Digital ESP32 (Puerto 8002):
  [1] Modo: normal                  [6] Cortar Wi-Fi (Offline LittleFS)
  [2] Modo: desbalance              [7] Reconectar Wi-Fi (Sincronizar lote CP-05)
  [3] Modo: sobrecalentamiento      [8] Ráfaga Offline 32 min + Sync (CP-05)
  [4] Modo: sobrecarga              [9] Apagar / Encender Nodo ESP32 (CP-07)
  [5] Modo: desgaste_rodamiento     [c] Inyectar 10 tramas corruptas (CP-04)
  [s] Ver estado actual             [q] Salir
"""
    mode_map = {
        "1": "normal",
        "2": "desbalance",
        "3": "sobrecalentamiento",
        "4": "sobrecarga",
        "5": "desgaste_rodamiento",
    }
    with httpx.Client(timeout=15.0) as client:
        while True:
            print(menu)
            choice = input("Seleccione opción > ").strip().lower()
            if choice in ("q", "salir", "exit"):
                return 0
            try:
                if choice == "s":
                    r = client.get(f"{url}/status")
                    r.raise_for_status()
                    print(format_status_banner(r.json()))
                elif choice in mode_map:
                    r = client.post(f"{url}/control/mode", json={"mode": mode_map[choice]})
                    r.raise_for_status()
                    print(format_status_banner(r.json()))
                elif choice == "6":
                    r = client.post(f"{url}/control/wifi", json={"connected": False})
                    r.raise_for_status()
                    print(format_status_banner(r.json()))
                elif choice == "7":
                    r = client.post(f"{url}/control/wifi", json={"connected": True})
                    r.raise_for_status()
                    print(format_status_banner(r.json()))
                elif choice == "8":
                    r = client.post(
                        f"{url}/control/simulate-offline-burst",
                        json={"duration_minutes": 32, "mode": "sobrecalentamiento", "auto_flush": True},
                    )
                    r.raise_for_status()
                    print(json.dumps(r.json(), indent=2, ensure_ascii=False))
                elif choice == "9":
                    st = client.get(f"{url}/status").json()
                    next_power = not bool(st.get("node_powered", True))
                    r = client.post(f"{url}/control/power", json={"powered": next_power})
                    r.raise_for_status()
                    print(format_status_banner(r.json()))
                elif choice == "c":
                    r = client.post(f"{url}/control/inject-corrupt", json={"count": 10})
                    r.raise_for_status()
                    print(json.dumps(r.json(), indent=2, ensure_ascii=False))
                else:
                    print("Opción no válida.")
            except httpx.HTTPError as exc:
                print(f"[ERROR HTTP] {exc}", file=sys.stderr)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="CLI de control e inspección del Gemelo Digital ESP32 (puerto 8002)."
    )
    parser.add_argument("--url", default=DEFAULT_SIMULATOR_URL, help="URL base del simulador (default: %(default)s)")
    sub = parser.add_subparsers(dest="command")

    st = sub.add_parser("status", help="Mostrar estado completo del nodo ESP32 emulado")
    st.add_argument("--json", action="store_true", help="Imprimir también el JSON crudo")

    md = sub.add_parser("mode", help="Cambiar modo de operación/falla en caliente")
    md.add_argument("mode", choices=["normal", "desbalance", "sobrecalentamiento", "sobrecarga", "desgaste_rodamiento"])

    wf = sub.add_parser("wifi", help="Conectar o desconectar Wi-Fi del nodo (on/off)")
    wf.add_argument("state", help="on | off | true | false")

    pw = sub.add_parser("power", help="Encender o apagar alimentación del nodo (on/off)")
    pw.add_argument("state", help="on | off | true | false")

    cr = sub.add_parser("corrupt", help="Inyectar tramas corruptas hacia el backend (CP-04)")
    cr.add_argument("count", nargs="?", type=int, default=10, help="Cantidad de tramas corruptas (default: 10)")

    ob = sub.add_parser("offline-burst", help="Generar ráfaga determinista >= 30 min en LittleFS (CP-05)")
    ob.add_argument("minutes", nargs="?", type=float, default=32.0, help="Duración en minutos (default: 32)")
    ob.add_argument("mode", nargs="?", default="sobrecalentamiento", help="Modo operativo de la ráfaga")
    ob.add_argument("--flush", action="store_true", help="Sincronizar automáticamente al backend")
    ob.add_argument("--no-flush", action="store_true", help="Dejar retenido en LittleFS sin enviar")

    sub.add_parser("interactive", help="Abrir menú interactivo en terminal")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if not args.command:
        args.command = "status"
        args.json = False
    try:
        return execute_command(args.url, args)
    except httpx.HTTPError as exc:
        print(f"No se pudo conectar al simulador en {args.url}: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
