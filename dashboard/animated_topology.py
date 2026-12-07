"""CAD-grade SVG vehicle zonal architecture diagram with live heartbeat & migration flow."""
from __future__ import annotations

import html

from dashboard.theme import get_palette
from engine.architecture_view import STATUS_COLORS


def build_animated_topology_html(snapshot: dict, flows: list[dict], mode: str | None = None) -> str:
    """Return a clean engineering SVG showing Front, Rear, Driver (Controller), Passenger & CVC."""
    p = get_palette(mode)
    zones = {z.id: z for z in snapshot["zones"]}
    sup = snapshot["supervisor"]

    zone_boxes = {
        "FRONT": (320, 18, 220, 96),
        "REAR": (320, 346, 220, 96),
        "DRIVER": (20, 174, 222, 112),
        "PASSENGER": (618, 174, 222, 112),
    }
    zone_ports = {
        "FRONT": (430, 114),
        "REAR": (430, 346),
        "DRIVER": (242, 230),
        "PASSENGER": (618, 230),
    }
    cvc_center = (430, 230)

    flow_paths: list[str] = []
    for idx, fl in enumerate(flows):
        src, dst, kind = fl["src"], fl["dst"], fl["kind"]
        if kind in ("heartbeat", "warning", "fault") and src in zone_ports:
            x0, y0 = zone_ports[src]
            x1, y1 = cvc_center
            pid = f"backbone_{src}_{idx}"
            path_d = f"M {x0},{y0} L {x1},{y1}"

            lx = (x0 + x1) / 2 + (58 if src in ("FRONT", "REAR") else 0)
            ly = (y0 + y1) / 2 + (-10 if src in ("DRIVER", "PASSENGER") else 0)

            if kind == "fault":
                stroke = STATUS_COLORS["Failed"]
                flow_paths.append(
                    f'<path d="{path_d}" fill="none" stroke="{stroke}" stroke-width="2.4" stroke-dasharray="5 5" opacity="0.85"/>'
                    f'<text x="{lx:.0f}" y="{ly:.0f}" fill="{stroke}" font-size="9.8" font-weight="700" text-anchor="middle">✕ {html.escape(fl["label"])}</text>'
                )
            else:
                stroke = STATUS_COLORS["Warning"] if kind == "warning" else STATUS_COLORS["Healthy"]
                dur = "1.2s" if kind == "warning" else "2.2s"
                flow_paths.append(
                    f'<path id="{pid}" d="{path_d}" fill="none" stroke="{stroke}" stroke-width="2.2" '
                    f'stroke-dasharray="6 4" class="flow-line" opacity="0.88"/>'
                    f'<circle r="4.0" fill="{stroke}">'
                    f'  <animateMotion dur="{dur}" repeatCount="indefinite"><mpath href="#{pid}"/></animateMotion>'
                    f'</circle>'
                    f'<text x="{lx:.0f}" y="{ly:.0f}" fill="{stroke}" font-size="9.5" font-weight="600" text-anchor="middle">{html.escape(fl["label"])}</text>'
                )

        elif kind in ("migration", "relocated", "degraded") and src in zone_ports:
            x0, y0 = zone_ports[src]
            if dst == "CVC":
                x1, y1 = cvc_center
                ctrl_x = (x0 + x1) / 2 - (62 if src in ("FRONT", "REAR") else 0)
                ctrl_y = (y0 + y1) / 2 + (30 if src in ("DRIVER", "PASSENGER") else 0)
            elif dst in zone_ports:
                x1, y1 = zone_ports[dst]
                ctrl_x = 430 + (155 if src in ("FRONT", "REAR") else 0)
                ctrl_y = 230 + (-115 if src in ("DRIVER", "PASSENGER") else 0)
            else:
                continue

            path_d = f"M {x0},{y0} Q {ctrl_x},{ctrl_y} {x1},{y1}"
            pid = f"mig_{src}_{dst}_{idx}"
            stroke = "#1D4ED8" if kind in ("migration", "relocated") else "#EA580C"
            flow_paths.append(
                f'<path id="{pid}" d="{path_d}" fill="none" stroke="{stroke}" stroke-width="2.8" '
                f'stroke-dasharray="7 4" class="flow-fast"/>'
                f'<circle r="4.8" fill="{stroke}">'
                f'  <animateMotion dur="1.1s" repeatCount="indefinite"><mpath href="#{pid}"/></animateMotion>'
                f'</circle>'
                f'<rect x="{ctrl_x - 62:.0f}" y="{ctrl_y - 11:.0f}" width="124" height="19" rx="4" '
                f'fill="{p["bg_card"]}" stroke="{stroke}" stroke-width="1.2"/>'
                f'<text x="{ctrl_x:.0f}" y="{ctrl_y + 2:.0f}" fill="{stroke}" font-size="9.2" '
                f'font-weight="700" text-anchor="middle">{html.escape(fl["label"])}</text>'
            )

    zone_svg = []
    for zid, (bx, by, bw, bh) in zone_boxes.items():
        if zid not in zones:
            continue
        z = zones[zid]
        col = STATUS_COLORS.get(z.status, p["accent"])
        tint = p["zone_card_bg"].get(z.status, p["bg_card"])
        hb_str = "HB OK" if z.heartbeat_ok else f"HB LOST ({z.hb_misses})"
        role_tag = f"PRIMARY CONTROLLER · {z.power_domain}" if zid == "DRIVER" else z.power_domain
        title_txt = "Driver Zone (Controller)" if zid == "DRIVER" else z.label
        zone_svg.append(
            f"""
            <g>
              <rect x="{bx}" y="{by}" width="{bw}" height="{bh}" rx="6"
                    fill="{p['bg_card']}" stroke="{col}" stroke-width="2.0"/>
              <rect x="{bx}" y="{by}" width="{bw}" height="{bh}" rx="6" fill="{tint}"/>
              <text x="{bx + 11}" y="{by + 20}" fill="{p['text_primary']}" font-size="11.5" font-weight="700">{html.escape(title_txt)}</text>
              <rect x="{bx + bw - 64}" y="{by + 8}" width="54" height="16" rx="3" fill="{col}" opacity="0.14" stroke="{col}" stroke-width="1"/>
              <text x="{bx + bw - 37}" y="{by + 19}" fill="{col}" font-size="8.6" font-weight="700" text-anchor="middle">{html.escape(z.status.upper())}</text>
              <text x="{bx + 11}" y="{by + 37}" fill="{p['accent'] if zid == 'DRIVER' else p['text_muted']}" font-size="9.2" font-weight="600">{html.escape(role_tag)} · {html.escape(hb_str)}</text>
              <text x="{bx + 11}" y="{by + 57}" fill="{p['text_primary']}" font-size="10.4" font-family="monospace">CPU {z.cpu_pct:.0f}% | Mem {z.mem_pct:.0f}% | {z.temp_c:.0f}°C</text>
              <text x="{bx + 11}" y="{by + 74}" fill="{p['text_primary']}" font-size="10.2" font-family="monospace">RTT {z.rtt_ms:.2f}ms | Loss {z.packet_loss_pct:.1f}%</text>
              <text x="{bx + 11}" y="{by + 91}" fill="{col}" font-size="9.8" font-weight="600">Services Active {z.active_services}/{z.total_services} · Failed {z.failed_services}</text>
            </g>
            """
        )

    sys_col = STATUS_COLORS.get(snapshot["system_health"], p["accent"])

    return f"""
    <!DOCTYPE html>
    <html>
    <head>
    <style>
      body {{
        margin: 0;
        padding: 0;
        background: transparent;
        font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
      }}
      @keyframes dashMove {{
        to {{ stroke-dashoffset: -48; }}
      }}
      .flow-line {{ animation: dashMove 1.8s linear infinite; }}
      .flow-fast {{ animation: dashMove 0.9s linear infinite; }}
    </style>
    </head>
    <body>
    <svg viewBox="0 0 860 460" width="100%" height="445" style="background:{p['plot_bg']};border-radius:8px;border:1px solid {p['border']};">
      <!-- Vehicle CAD Chassis Wireframe -->
      <rect x="358" y="136" width="144" height="188" rx="28" fill="{p['car_fill']}" stroke="{p['car_stroke']}" stroke-width="2"/>
      <!-- Hood & cabin structural lines -->
      <rect x="372" y="160" width="116" height="40" rx="8" fill="{p['car_glass']}" stroke="{p['car_stroke']}" stroke-width="1"/>
      <rect x="374" y="264" width="112" height="32" rx="6" fill="{p['car_glass']}" stroke="{p['car_stroke']}" stroke-width="1"/>
      <!-- Wheels -->
      <rect x="348" y="156" width="10" height="36" rx="2" fill="{p['text_muted']}"/>
      <rect x="502" y="156" width="10" height="36" rx="2" fill="{p['text_muted']}"/>
      <rect x="348" y="268" width="10" height="36" rx="2" fill="{p['text_muted']}"/>
      <rect x="502" y="268" width="10" height="36" rx="2" fill="{p['text_muted']}"/>

      <!-- Animated Links & Migration Flows -->
      {''.join(flow_paths)}

      <!-- Central Supervisor Hub -->
      <g>
        <polygon points="430,192 468,211 468,249 430,268 392,249 392,211"
                 fill="{p['bg_card']}" stroke="{sys_col}" stroke-width="2.5"/>
        <text x="430" y="226" fill="{p['accent']}" font-size="13" font-weight="800" text-anchor="middle">CVC</text>
        <text x="430" y="240" fill="{p['text_muted']}" font-size="8.4" font-weight="600" text-anchor="middle">SUPERVISOR</text>
        <text x="430" y="253" fill="{p['text_primary']}" font-size="8.4" text-anchor="middle">Fallback: {sup['hosted_count']}</text>
      </g>

      <!-- Four Zones: Front, Rear, Driver (Controller), Passenger -->
      {''.join(zone_svg)}
    </svg>
    </body>
    </html>
    """
