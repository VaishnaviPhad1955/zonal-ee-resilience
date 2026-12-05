"""Live animated SVG vehicle zonal architecture diagram (Dark & Light mode aware)."""
from __future__ import annotations

import html

from dashboard.theme import get_palette
from engine.architecture_view import STATUS_COLORS


def build_animated_topology_html(snapshot: dict, flows: list[dict], mode: str | None = None) -> str:
    """Return a self-contained animated SVG showing live heartbeat, alert, and migration flows."""
    p = get_palette(mode)
    zones = {z.id: z for z in snapshot["zones"]}
    sup = snapshot["supervisor"]

    # SVG coordinate layout (viewBox 0 0 820 430)
    zone_boxes = {
        "FL": (28, 36, 200, 118),
        "FR": (592, 36, 200, 118),
        "RL": (28, 276, 200, 118),
        "RR": (592, 276, 200, 118),
    }
    zone_ports = {
        "FL": (228, 95),
        "FR": (592, 95),
        "RL": (228, 335),
        "RR": (592, 335),
    }
    cvc_center = (410, 215)

    flow_paths: list[str] = []
    # Backbone heartbeat / alert / fault flows
    for idx, fl in enumerate(flows):
        src, dst, kind = fl["src"], fl["dst"], fl["kind"]
        if kind in ("heartbeat", "warning", "fault") and src in zone_ports:
            x0, y0 = zone_ports[src]
            x1, y1 = cvc_center
            # Curved Bezier path toward central supervisor
            mx = (x0 + x1) / 2
            path_d = f"M {x0},{y0} Q {mx},{y0} {x1},{y1}"
            pid = f"backbone_{src}_{idx}"

            if kind == "fault":
                stroke = STATUS_COLORS["Failed"]
                flow_paths.append(
                    f'<path d="{path_d}" fill="none" stroke="{stroke}" stroke-width="2.5" stroke-dasharray="6 6" opacity="0.75"/>'
                    f'<text x="{(x0 + x1)/2:.0f}" y="{y0 + (-10 if y0 < 200 else 16):.0f}" fill="{stroke}" '
                    f'font-size="10.5" font-weight="700" text-anchor="middle">✕ {html.escape(fl["label"])}</text>'
                )
            else:
                stroke = STATUS_COLORS["Warning"] if kind == "warning" else STATUS_COLORS["Healthy"]
                dur = "1.2s" if kind == "warning" else "2.2s"
                flow_paths.append(
                    f'<path id="{pid}" d="{path_d}" fill="none" stroke="{stroke}" stroke-width="2.6" '
                    f'stroke-dasharray="7 5" class="flow-line" opacity="0.88"/>'
                    f'<circle r="4.8" fill="{stroke}" class="pulse-dot">'
                    f'  <animateMotion dur="{dur}" repeatCount="indefinite"><mpath href="#{pid}"/></animateMotion>'
                    f'</circle>'
                    f'<text x="{(x0 + x1)/2:.0f}" y="{y0 + (-10 if y0 < 200 else 16):.0f}" fill="{stroke}" '
                    f'font-size="10" font-weight="600" text-anchor="middle">{html.escape(fl["label"])}</text>'
                )

        elif kind in ("migration", "relocated", "degraded") and src in zone_ports:
            x0, y0 = zone_ports[src]
            if dst == "CVC":
                x1, y1 = cvc_center
                ctrl_x, ctrl_y = (x0 + x1) / 2, (y0 + y1) / 2 + (36 if y0 < 200 else -36)
            elif dst in zone_ports:
                x1, y1 = zone_ports[dst]
                ctrl_x, ctrl_y = 410, (y0 + 55 if y0 < 200 else y0 - 55)
            else:
                continue

            path_d = f"M {x0},{y0} Q {ctrl_x},{ctrl_y} {x1},{y1}"
            pid = f"mig_{src}_{dst}_{idx}"
            stroke = "#A855F7" if kind in ("migration", "relocated") else "#F59E0B"
            flow_paths.append(
                f'<path id="{pid}" d="{path_d}" fill="none" stroke="{stroke}" stroke-width="3.0" '
                f'stroke-dasharray="8 4" class="flow-fast"/>'
                f'<circle r="5.5" fill="{stroke}">'
                f'  <animateMotion dur="1.1s" repeatCount="indefinite"><mpath href="#{pid}"/></animateMotion>'
                f'</circle>'
                f'<rect x="{ctrl_x - 58:.0f}" y="{ctrl_y - 12:.0f}" width="116" height="19" rx="6" '
                f'fill="{p["bg_card"]}" stroke="{stroke}" stroke-width="1.2"/>'
                f'<text x="{ctrl_x:.0f}" y="{ctrl_y + 1:.0f}" fill="{stroke}" font-size="9.5" '
                f'font-weight="700" text-anchor="middle">{html.escape(fl["label"])}</text>'
            )

    # Four Zone Cards
    zone_svg = []
    for zid, (bx, by, bw, bh) in zone_boxes.items():
        z = zones[zid]
        col = STATUS_COLORS.get(z.status, p["accent"])
        tint = p["zone_card_bg"].get(z.status, p["bg_card"])
        pulse_cls = "alert-pulse" if z.status in ("Warning", "Critical", "Failed") else ""
        hb_str = "HB OK" if z.heartbeat_ok else f"HB LOST ({z.hb_misses})"
        zone_svg.append(
            f"""
            <g class="{pulse_cls}">
              <rect x="{bx}" y="{by}" width="{bw}" height="{bh}" rx="12"
                    fill="{p['bg_card']}" stroke="{col}" stroke-width="2.4"/>
              <rect x="{bx}" y="{by}" width="{bw}" height="{bh}" rx="12" fill="{tint}"/>
              <text x="{bx + 12}" y="{by + 23}" fill="{p['text_primary']}" font-size="12.5" font-weight="700">{html.escape(z.label)}</text>
              <rect x="{bx + bw - 68}" y="{by + 10}" width="56" height="18" rx="9" fill="{col}" opacity="0.18" stroke="{col}" stroke-width="1"/>
              <text x="{bx + bw - 40}" y="{by + 22}" fill="{col}" font-size="9.5" font-weight="700" text-anchor="middle">{html.escape(z.status)}</text>
              <text x="{bx + 12}" y="{by + 44}" fill="{p['text_muted']}" font-size="10.2">{html.escape(z.power_domain)} · {html.escape(hb_str)}</text>
              <text x="{bx + 12}" y="{by + 67}" fill="{p['text_primary']}" font-size="11" font-family="monospace">CPU {z.cpu_pct:.0f}%  |  Mem {z.mem_pct:.0f}%</text>
              <text x="{bx + 12}" y="{by + 86}" fill="{p['text_primary']}" font-size="11" font-family="monospace">Temp {z.temp_c:.1f}°C | RTT {z.rtt_ms:.1f}ms</text>
              <text x="{bx + 12}" y="{by + 105}" fill="{col}" font-size="10.5" font-weight="600">Active {z.active_services}/{z.total_services} · Failed {z.failed_services}</text>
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
      @keyframes alertPulse {{
        0%, 100% {{ opacity: 1; }}
        50% {{ opacity: 0.72; }}
      }}
      .flow-line {{
        animation: dashMove 1.8s linear infinite;
      }}
      .flow-fast {{
        animation: dashMove 0.9s linear infinite;
      }}
      .alert-pulse {{
        animation: alertPulse 1.4s ease-in-out infinite;
      }}
    </style>
    </head>
    <body>
    <svg viewBox="0 0 820 430" width="100%" height="430" style="background:{p['plot_bg']};border-radius:12px;border:1px solid {p['border']};">
      <!-- Vehicle Top-Down Silhouette -->
      <text x="410" y="24" fill="{p['accent']}" font-size="11" font-weight="700" text-anchor="middle">▲ FRONT OF VEHICLE (LIVE 1000BASE-T1 TELEMETRY &amp; RECOVERY FLOW)</text>
      <rect x="332" y="42" width="156" height="344" rx="34" fill="{p['car_fill']}" stroke="{p['car_stroke']}" stroke-width="2.4"/>
      <!-- Wheels -->
      <rect x="320" y="78" width="12" height="52" rx="4" fill="{p['text_muted']}"/>
      <rect x="488" y="78" width="12" height="52" rx="4" fill="{p['text_muted']}"/>
      <rect x="320" y="294" width="12" height="52" rx="4" fill="{p['text_muted']}"/>
      <rect x="488" y="294" width="12" height="52" rx="4" fill="{p['text_muted']}"/>
      <!-- Front & Rear Glass -->
      <rect x="352" y="82" width="116" height="48" rx="12" fill="{p['car_glass']}" stroke="{p['car_stroke']}" stroke-width="1.2"/>
      <rect x="356" y="302" width="108" height="38" rx="10" fill="{p['car_glass']}" stroke="{p['car_stroke']}" stroke-width="1.2"/>
      <text x="410" y="408" fill="{p['text_muted']}" font-size="10" text-anchor="middle">REAR AXLE · SYSTEM STATUS: {html.escape(snapshot['system_health'].upper())}</text>

      <!-- Animated Communication & Migration Flows -->
      {''.join(flow_paths)}

      <!-- Central Supervisor Hub -->
      <g>
        <polygon points="410,168 450,191 450,239 410,262 370,239 370,191"
                 fill="{p['bg_card']}" stroke="{sys_col}" stroke-width="3"/>
        <text x="410" y="211" fill="{p['accent']}" font-size="14" font-weight="800" text-anchor="middle">CVC</text>
        <text x="410" y="227" fill="{p['text_muted']}" font-size="9" font-weight="600" text-anchor="middle">SUPERVISOR</text>
        <text x="410" y="241" fill="{p['text_primary']}" font-size="8.8" text-anchor="middle">Fallback: {sup['hosted_count']}</text>
      </g>

      <!-- Four Zone Cards -->
      {''.join(zone_svg)}
    </svg>
    </body>
    </html>
    """
