"""Generate the M.Tech Phase 1 Mid-Semester Evaluation PPTX for Ganraj Sangle.

Follows the clean dark-cover / light-content executive academic design of the
reference presentation, covering Zonal Architecture, Advantages vs Distributed &
Central, Zone Functional Mapping, IEEE Literature & Gap, Objectives, Phase 1
Progress, Root-Cause USP, Limp-Home Precautions, Implementation, and Plan.
"""
from __future__ import annotations

from pathlib import Path
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches, Pt

ROOT = Path(__file__).resolve().parents[1]
OUT_PATH = ROOT / "results" / "Ganraj_Sangle_MTech_Phase1_Evaluation.pptx"

# Palette matching the reference academic dark-cover + crisp light-content style
NAVY = RGBColor(11, 19, 43)       # #0B132B
NAVY_2 = RGBColor(20, 33, 61)     # #14213D
BLUE = RGBColor(29, 78, 216)      # #1D4ED8
TEAL = RGBColor(14, 165, 233)     # #0EA5E9
CYAN = RGBColor(56, 189, 248)     # #38BDF8
BG_LIGHT = RGBColor(246, 248, 251)# #F6F8FB
WHITE = RGBColor(255, 255, 255)
SLATE_900 = RGBColor(15, 23, 42)
SLATE_700 = RGBColor(51, 65, 85)
SLATE_500 = RGBColor(100, 116, 139)
BORDER = RGBColor(214, 222, 234)
GREEN = RGBColor(22, 163, 74)
ORANGE = RGBColor(234, 88, 12)
RED = RGBColor(220, 38, 38)
SOFT_BLUE = RGBColor(239, 246, 255)
SOFT_GREEN = RGBColor(240, 253, 244)
SOFT_ORANGE = RGBColor(255, 247, 237)
SOFT_RED = RGBColor(254, 242, 242)


def _set_bg(slide, color: RGBColor) -> None:
    fill = slide.background.fill
    fill.solid()
    fill.fore_color.rgb = color


def _add_rect(slide, x, y, w, h, fill: RGBColor, border: RGBColor | None = None, radius: bool = False):
    shape_type = MSO_SHAPE.ROUNDED_RECTANGLE if radius else MSO_SHAPE.RECTANGLE
    shp = slide.shapes.add_shape(shape_type, Inches(x), Inches(y), Inches(w), Inches(h))
    shp.fill.solid()
    shp.fill.fore_color.rgb = fill
    if border is not None:
        shp.line.color.rgb = border
        shp.line.width = Pt(1.0)
    else:
        shp.line.fill.background()
    if radius and len(shp.adjustments) > 0:
        shp.adjustments[0] = 0.04
    return shp


def _add_textbox(
    slide,
    x,
    y,
    w,
    h,
    text: str,
    size: int = 12,
    color: RGBColor = SLATE_900,
    bold: bool = False,
    align=PP_ALIGN.LEFT,
    valign=MSO_ANCHOR.TOP,
):
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = valign
    tf.margin_left = Inches(0.04)
    tf.margin_right = Inches(0.04)
    tf.margin_top = Inches(0.02)
    tf.margin_bottom = Inches(0.02)
    p = tf.paragraphs[0]
    p.alignment = align
    run = p.add_run()
    run.text = text
    run.font.name = "Calibri"
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.color.rgb = color
    return tb


def _add_bullets(slide, x, y, w, h, items: list[tuple[str, str]], size: int = 11, gap: int = 5):
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.margin_left = Inches(0.04)
    tf.margin_right = Inches(0.04)
    tf.margin_top = Inches(0.02)
    tf.margin_bottom = Inches(0.02)
    for idx, (lead, body) in enumerate(items):
        p = tf.paragraphs[0] if idx == 0 else tf.add_paragraph()
        p.space_after = Pt(gap)
        if lead:
            r1 = p.add_run()
            r1.text = f"• {lead}: " if body else f"• {lead}"
            r1.font.name = "Calibri"
            r1.font.size = Pt(size)
            r1.font.bold = True
            r1.font.color.rgb = SLATE_900
        if body:
            r2 = p.add_run()
            r2.text = body if lead else f"• {body}"
            r2.font.name = "Calibri"
            r2.font.size = Pt(size)
            r2.font.bold = False
            r2.font.color.rgb = SLATE_700
    return tb


def _add_header(slide, section_kicker: str, title: str, slide_num: int) -> None:
    _set_bg(slide, BG_LIGHT)
    # Top slim accent bar
    _add_rect(slide, 0, 0, 13.333, 0.08, BLUE)
    _add_textbox(slide, 0.55, 0.22, 8.0, 0.28, section_kicker.upper(), size=10, color=BLUE, bold=True)
    _add_textbox(slide, 0.55, 0.45, 11.8, 0.50, title, size=22, color=SLATE_900, bold=True)
    _add_rect(slide, 0.55, 0.98, 12.23, 0.02, BORDER)
    # Footer
    _add_rect(slide, 0, 7.18, 13.333, 0.32, WHITE, BORDER)
    _add_textbox(
        slide,
        0.55,
        7.22,
        10.0,
        0.24,
        "Ganraj Sangle  |  Guide: PhD Prof. Suhas Mohite  |  M.Tech Automotive Systems — Sem 1 Evaluation",
        size=9,
        color=SLATE_500,
    )
    _add_textbox(slide, 11.8, 7.22, 0.98, 0.24, f"{slide_num} / 16", size=9, color=SLATE_500, bold=True, align=PP_ALIGN.RIGHT)


def _style_table(table, col_widths: list[float], headers: list[str], rows: list[list[str]], font_size: int = 10):
    for i, w in enumerate(col_widths):
        table.columns[i].width = Inches(w)
    # Header row
    for c_idx, h_text in enumerate(headers):
        cell = table.cell(0, c_idx)
        cell.fill.solid()
        cell.fill.fore_color.rgb = NAVY
        cell.vertical_anchor = MSO_ANCHOR.MIDDLE
        p = cell.text_frame.paragraphs[0]
        p.alignment = PP_ALIGN.LEFT
        r = p.add_run()
        r.text = h_text
        r.font.name = "Calibri"
        r.font.size = Pt(font_size)
        r.font.bold = True
        r.font.color.rgb = WHITE
    # Body rows
    for r_idx, row_vals in enumerate(rows, start=1):
        bg = WHITE if r_idx % 2 == 1 else RGBColor(241, 245, 249)
        is_last = (r_idx == len(rows)) and ("Proposed" in row_vals[0])
        if is_last:
            bg = SOFT_BLUE
        for c_idx, val in enumerate(row_vals):
            cell = table.cell(r_idx, c_idx)
            cell.fill.solid()
            cell.fill.fore_color.rgb = bg
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            p = cell.text_frame.paragraphs[0]
            p.alignment = PP_ALIGN.LEFT
            r = p.add_run()
            r.text = val
            r.font.name = "Calibri"
            r.font.size = Pt(font_size)
            r.font.bold = is_last or (c_idx == 0)
            if val in ("Yes", "Full"):
                r.font.color.rgb = GREEN
                r.font.bold = True
            elif val == "No":
                r.font.color.rgb = RED
            elif val.startswith("Partial"):
                r.font.color.rgb = ORANGE
            else:
                r.font.color.rgb = SLATE_900 if (c_idx == 0 or is_last) else SLATE_700


def build_ppt() -> Path:
    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)
    blank = prs.slide_layouts[6]

    # =========================================================================
    # SLIDE 1: TITLE SLIDE
    # =========================================================================
    s1 = prs.slides.add_slide(blank)
    _set_bg(s1, NAVY)
    _add_rect(s1, 0, 0, 13.333, 0.12, CYAN)
    _add_textbox(
        s1, 0.75, 0.65, 11.8, 0.35,
        "M.TECH AUTOMOTIVE SYSTEMS  ·  FIRST SEMESTER EVALUATION",
        size=12, color=CYAN, bold=True,
    )
    _add_textbox(
        s1, 0.75, 1.25, 11.8, 1.55,
        "Fault-Resilient Service Continuation in Automotive Zonal E/E Architectures",
        size=34, color=WHITE, bold=True,
    )
    _add_textbox(
        s1, 0.75, 2.75, 11.6, 0.85,
        "Using Multi-Signal Health Monitoring, Root-Cause Fault Diagnosis, Criticality-Aware Reallocation, and Controlled Degradation",
        size=16, color=RGBColor(203, 213, 225),
    )

    # 4-stage flow bar matching reference cover slide
    stages = [
        ("1. 4-Zone Model", "Front · Rear · Driver · Passenger + CVC"),
        ("2. Fault Injection", "CPU · Mem · Net · Link · Power · ECU"),
        ("3. Root-Cause USP", "Multi-Signal F1–F6 & DTC Alerts"),
        ("4. Safe Continuation", "Reallocation & Limp-Home Shift"),
    ]
    for i, (st_t, st_d) in enumerate(stages):
        bx = 0.75 + i * 3.05
        _add_rect(s1, bx, 4.10, 2.75, 1.25, NAVY_2, CYAN, radius=True)
        _add_textbox(s1, bx + 0.14, 4.24, 2.47, 0.35, st_t, size=13, color=CYAN, bold=True)
        _add_textbox(s1, bx + 0.14, 4.64, 2.47, 0.55, st_d, size=11, color=WHITE)
        if i < 3:
            _add_textbox(s1, bx + 2.77, 4.48, 0.26, 0.4, "→", size=18, color=CYAN, bold=True, align=PP_ALIGN.CENTER)

    _add_rect(s1, 0.75, 6.05, 11.83, 0.02, RGBColor(51, 65, 85))
    _add_textbox(
        s1, 0.75, 6.22, 11.8, 0.45,
        "Presented by: Ganraj Sangle      |      Guide: PhD Prof. Suhas Mohite      |      December 2026",
        size=14, color=WHITE, bold=True,
    )

    # =========================================================================
    # SLIDE 2: CONTENTS / AGENDA
    # =========================================================================
    s2 = prs.slides.add_slide(blank)
    _add_header(s2, "Contents", "Agenda", 2)
    agenda = [
        ("1", "What Is Zonal Architecture?", "Physical zone grouping and decoupling I/O from central compute"),
        ("2", "Advantages Over Distributed & Central", "Harness reduction, scalability, fault containment, and trade-offs"),
        ("3", "Zone-Wise Car Functionalities", "Detailed function mapping for Front, Rear, Driver (Controller), Passenger"),
        ("4", "Problem Statement & Research Gap", "CPU overload, link ambiguity, and physical I/O blindness in existing work"),
        ("5", "Literature Survey & Gap Analysis", "Seven IEEE / SDV studies scored against target fault-tolerance criteria"),
        ("6", "Objectives & Phase 1 Progress", "Thesis goals and completed architecture, simulator & dashboard"),
        ("7", "Proposed Framework & Project USP", "Multi-signal root-cause diagnosis, DTC alerts & 8-stage recovery"),
        ("8", "Limp-Home Precautions & Implementation", "Bare-minimum safety shifts, software stack, timeline & outcomes"),
    ]
    for idx, (num, head, desc) in enumerate(agenda):
        col = idx // 4
        row = idx % 4
        cx = 0.55 + col * 6.25
        cy = 1.25 + row * 1.42
        _add_rect(s2, cx, cy, 5.95, 1.20, WHITE, BORDER, radius=True)
        _add_rect(s2, cx + 0.16, cy + 0.24, 0.56, 0.70, SOFT_BLUE, BLUE, radius=True)
        _add_textbox(s2, cx + 0.16, cy + 0.36, 0.56, 0.45, num, size=16, color=BLUE, bold=True, align=PP_ALIGN.CENTER)
        _add_textbox(s2, cx + 0.86, cy + 0.20, 4.90, 0.36, head, size=14, color=SLATE_900, bold=True)
        _add_textbox(s2, cx + 0.86, cy + 0.58, 4.90, 0.50, desc, size=11, color=SLATE_700)

    # =========================================================================
    # SLIDE 3: WHAT IS ZONAL ARCHITECTURE?
    # =========================================================================
    s3 = prs.slides.add_slide(blank)
    _add_header(s3, "Context — Architecture Evolution", "What Is Automotive Zonal E/E Architecture?", 3)

    _add_rect(s3, 0.55, 1.18, 12.23, 1.35, SOFT_BLUE, BLUE, radius=True)
    _add_textbox(s3, 0.78, 1.28, 11.8, 0.32, "Definition", size=12, color=BLUE, bold=True)
    _add_textbox(
        s3, 0.78, 1.60, 11.8, 0.82,
        "A Zonal E/E Architecture groups vehicle sensors, actuators, and smart power feeds by physical vehicle location into regional Zone Control Units (ZCUs), linked via a high-speed Automotive Ethernet backbone (1000BASE-T1) to a Central Vehicle Computer / Supervisor. It decouples local physical I/O aggregation from centralized software execution.",
        size=13, color=SLATE_900,
    )

    evol = [
        ("1. Distributed E/E (Legacy)", "Function-per-ECU",
         [("50–100+ dedicated ECUs", "Separate box for door, lamp, seat, wiper, HVAC"),
          ("Complex point-to-point wiring", "Heavy harness crossing the full vehicle body"),
          ("Low scalability", "Difficult OTA updates and cross-domain integration")],
         WHITE, BORDER),
        ("2. Domain / Central E/E", "Logical Grouping",
         [("Grouped by logical function", "Body, Chassis, Powertrain, ADAS, Infotainment"),
          ("Fewer compute boxes", "Consolidates software onto domain/central servers"),
          ("Long wire runs remain", "Body sensors spread across car still wire back to one domain")],
         WHITE, BORDER),
        ("3. Zonal E/E (Modern SDV)", "Physical Location Grouping",
         [("Regional Zone Controllers", "Front, Rear, Driver (Controller), Passenger zones"),
          ("Short local sensor cables", "Devices plug into nearest zone; single Ethernet trunk to central"),
          ("Service-Oriented Software", "Enables OTA, health monitoring & dynamic task reallocation")],
         SOFT_GREEN, GREEN),
    ]
    for i, (t_top, badge, pts, bg, brd) in enumerate(evol):
        ex = 0.55 + i * 4.18
        _add_rect(s3, ex, 2.75, 3.88, 4.15, bg, brd, radius=True)
        _add_textbox(s3, ex + 0.18, 2.90, 3.52, 0.36, t_top, size=14, color=SLATE_900, bold=True)
        _add_textbox(s3, ex + 0.18, 3.26, 3.52, 0.28, badge, size=11, color=BLUE, bold=True)
        _add_bullets(s3, ex + 0.18, 3.65, 3.52, 3.05, pts, size=11.5, gap=10)

    # =========================================================================
    # SLIDE 4: ADVANTAGES OVER DISTRIBUTED & CENTRAL ARCHITECTURES
    # =========================================================================
    s4 = prs.slides.add_slide(blank)
    _add_header(s4, "Comparative Analysis", "Advantages of Zonal Over Distributed & Central Architectures", 4)

    t4 = s4.shapes.add_table(7, 4, Inches(0.55), Inches(1.22), Inches(12.23), Inches(4.55)).table
    _style_table(
        t4,
        [2.43, 3.20, 3.20, 3.40],
        ["Criterion", "Distributed Architecture", "Pure Central Architecture", "Zonal E/E Architecture (Proposed)"],
        [
            ["Wiring Harness & Weight", "Heavy, long point-to-point looms across chassis", "Still requires long sensor cables back to central bay", "Short local cables to nearest ZCU; Ethernet trunk cuts harness"],
            ["ECU & Power Consolidation", "50–100+ single-function ECUs; separate fuse box", "Centralized compute, but single-bay power bottleneck", "Regional ZCUs + smart e-fuses per zone (PD1 / PD2)"],
            ["Software & OTA Updates", "Fragmented firmware; complex cross-ECU flashing", "Centralized software, limited local I/O abstraction", "Service-Oriented (SOA); unified OTA & dynamic placement"],
            ["Cross-Domain Fusion", "Slow multi-gateway CAN hops", "Fast inside central compute", "High-bandwidth Ethernet feeds central fusion cleanly"],
            ["Fault Containment", "Narrow failure per ECU (1 ECU = 1 function)", "Single central bay risk if power/thermal fails", "Smart isolation + cross-zone service reallocation"],
            ["Key Limitation", "High cost, weight & integration bottleneck", "Heavy central wiring & cooling concentration", "ZCU failure affects multiple co-located zone services"],
        ],
        font_size=10,
    )

    _add_rect(s4, 0.55, 5.95, 12.23, 0.95, SOFT_ORANGE, ORANGE, radius=True)
    _add_textbox(
        s4, 0.78, 6.08, 11.8, 0.70,
        "Critical Research Insight: While Zonal E/E eliminates wiring bloat and ECU fragmentation, consolidating unrelated functions (lighting, doors, wheel sensors, comfort) behind one zonal controller creates a single-point multi-service failure risk—which this thesis directly solves.",
        size=12, color=SLATE_900, bold=True,
    )

    # =========================================================================
    # SLIDE 5: WHICH ZONE HAS WHICH CAR FUNCTIONALITIES
    # =========================================================================
    s5 = prs.slides.add_slide(blank)
    _add_header(s5, "4-Zone Vehicle Model", "Zone-Wise Car Functionalities (Front · Rear · Driver · Passenger)", 5)

    zones_data = [
        ("1. Front Zone (FRONT · PD1)", "Front-End Actuation, Sensing & Thermal",
         [("Front Lighting (lamp_front · P1 · Class C)", "Headlamps, DRLs, front turn indicators"),
          ("Front Wheel / Brake Speed (wheel_front · P0 · Class B)", "ABS/ESC front wheel-speed (dual-wired to Rear)"),
          ("Front Latch / Grille (door_front · P2 · Class C)", "Hood latch, active grille shutter & front wiper"),
          ("Front Diagnostics (diag_front · P4 · Class A)", "DTC logger & front cooling-fan telemetry (software-only)")],
         0.55, 1.22),
        ("2. Rear Zone (REAR · PD2)", "Rear Lighting, Tailgate, Wiper & Comfort",
         [("Tail Lights & Brake Lamps (lamp_rear · P1 · Class C)", "Tail lamps, brake lights, reverse & fog lights"),
          ("Tailgate & Rear Wiper (door_rear · P2 · Class C)", "Power tailgate actuator, rear wiper & rear door locks"),
          ("Rear Wheel & Parking (wheel_rear · P0 · Class B)", "Rear wheel-speed & ultrasonic backup (dual-wired to Front)"),
          ("Cabin Comfort / HVAC (comfort · P3 · Class A)", "Rear climate blower & seat comfort (sheddable on overload)")],
         6.80, 1.22),
        ("3. Driver Zone — Primary Controller (DRIVER · PD1)", "Cockpit Control, Steering Interface & Zone Coordination",
         [("Primary Controller Role (CVC Coordinator)", "Coordinates local health checks alongside Central Supervisor"),
          ("Driver Wheel / Brake Monitor (wheel_driver · P0 · Class B)", "Driver-side wheel speed & pedal plausibility (dual-wired to Passenger)"),
          ("Driver Side Lighting & Door (lamp_driver P1 · door_driver P2)", "Driver mirror indicator, power window, central lock & steering switches"),
          ("ECU Thermal Monitor (temp_mon · P2 · Class C)", "Monitors driver-bay PCB/power stage temperature")],
         0.55, 4.18),
        ("4. Passenger Zone (PASSENGER · PD2)", "Passenger Cabin, Access & Infotainment",
         [("Passenger Wheel Monitor (wheel_passenger · P0 · Class B)", "Passenger-side wheel-speed tap (dual-wired to Driver)"),
          ("Passenger Side Lamp (lamp_passenger · P1 · Class C)", "Passenger mirror indicator & puddle/courtesy lighting"),
          ("Passenger Door & Window (door_passenger · P2 · Class C)", "Passenger door lock, window motor & mirror fold actuator"),
          ("Infotainment & HMI (infotain · P4 · Class A)", "Media/UI workload; terminated first during CPU/memory stress")],
         6.80, 4.18),
    ]
    for z_title, z_sub, z_pts, zx, zy in zones_data:
        is_ctrl = "DRIVER" in z_title
        _add_rect(s5, zx, zy, 5.98, 2.75, SOFT_BLUE if is_ctrl else WHITE, BLUE if is_ctrl else BORDER, radius=True)
        _add_textbox(s5, zx + 0.18, zy + 0.12, 5.62, 0.30, z_title, size=13.5, color=BLUE if is_ctrl else SLATE_900, bold=True)
        _add_textbox(s5, zx + 0.18, zy + 0.40, 5.62, 0.24, z_sub, size=10, color=SLATE_500, bold=True)
        _add_bullets(s5, zx + 0.18, zy + 0.68, 5.62, 1.98, z_pts, size=10.5, gap=4)

    # =========================================================================
    # SLIDE 6: PROBLEM STATEMENT
    # =========================================================================
    s6 = prs.slides.add_slide(blank)
    _add_header(s6, "Problem Statement", "What Breaks When a Zone Overloads or Fails?", 6)

    steps = [
        ("STEP 1 · Fault Trigger", "CPU Overload / Crash / Link Cut", "One zone hits >90% CPU, memory exhaustion, link drop, or ECU failure."),
        ("STEP 2 · Multi-Service Hit", "Unrelated Functions Drop Together", "Lighting, doors, wheel sensors, and diagnostics in that zone fail at once."),
        ("STEP 3 · Blind Failover Risk", "Heartbeat-Only False Alarms", "Ethernet timeout alone cannot distinguish link cut (F3) from dead ECU (F4)."),
        ("STEP 4 · Physical I/O Trap", "Unusable Software Migration", "Moving lamp software to another ECU cannot light a disconnected headlamp."),
    ]
    for i, (sk, st, sd) in enumerate(stages := steps):
        sx = 0.55 + i * 3.12
        _add_rect(s6, sx, 1.25, 2.86, 2.05, WHITE, BORDER, radius=True)
        _add_textbox(s6, sx + 0.15, 1.38, 2.56, 0.28, sk, size=10, color=RED, bold=True)
        _add_textbox(s6, sx + 0.15, 1.68, 2.56, 0.48, st, size=13, color=SLATE_900, bold=True)
        _add_textbox(s6, sx + 0.15, 2.22, 2.56, 0.92, sd, size=11, color=SLATE_700)
        if i < 3:
            _add_textbox(s6, sx + 2.86, 2.05, 0.26, 0.40, "→", size=16, color=BLUE, bold=True, align=PP_ALIGN.CENTER)

    _add_rect(s6, 0.55, 3.60, 12.23, 3.25, NAVY, BLUE, radius=True)
    _add_textbox(s6, 0.80, 3.78, 11.7, 0.34, "Central Research Question", size=12, color=CYAN, bold=True)
    _add_textbox(
        s6, 0.80, 4.16, 11.7, 0.92,
        "How can safety-critical vehicle services maintain service continuity when a zonal controller or its CPU, memory, or Ethernet link degrades—while accurately diagnosing the root cause and shifting non-recoverable physical I/O into a safe bare-minimum degraded state?",
        size=15, color=WHITE, bold=True,
    )
    _add_textbox(
        s6, 0.80, 5.30, 11.7, 1.35,
        "• Do not treat vehicle ECUs like stateless cloud containers (physical I/O wiring constrains placement).\n"
        "• Do not trigger blind failover on link loss when an out-of-band CAN side-channel shows the ECU is still alive.\n"
        "• Do not claim full recovery when physical hardware is damaged—enforce deterministic Limp-Home safety.",
        size=11.5, color=RGBColor(203, 213, 225),
    )

    # =========================================================================
    # SLIDE 7: LITERATURE SURVEY
    # =========================================================================
    s7 = prs.slides.add_slide(blank)
    _add_header(s7, "Literature Survey", "Seven Peer-Reviewed IEEE & Zonal Architecture Studies", 7)

    t7 = s7.shapes.add_table(8, 4, Inches(0.55), Inches(1.18), Inches(12.23), Inches(5.70)).table
    _style_table(
        t7,
        [2.30, 2.95, 3.55, 3.43],
        ["Ref / Year", "Focus Area", "Method & Key Contribution", "Observed Limitation / Gap"],
        [
            ["[1] Oszwald et al., 2019 (IEEE SOCC)", "Fail-operational E/E reconfiguration", "Dynamic software redundancy & task reallocation across ECUs", "Assumes migration feasibility; no physical I/O class model"],
            ["[2] Askaripoor et al., 2023 (IEEE TIV)", "Vehicle E/E architecture synthesis", "Automated synthesis of centralized & zonal E/E topologies", "Design-time topology synthesis; no runtime fault recovery"],
            ["[3] Oh et al., 2023 (IEEE ITC-CSCC)", "Zonal CAN-FD & Ethernet sync", "Time synchronization across CAN-FD & Ethernet backbones", "Focuses on clock sync; no service reallocation or shedding"],
            ["[4] Chou & Li, 2023 (IEEE GCCE)", "Zonal OTA update security", "STRIDE threat modeling for secure zonal software updates", "Security/OTA scope only; no runtime CPU/link fault handling"],
            ["[5] Lim et al., 2025 (IEEE TVT)", "Zonal wiring & traffic optimization", "Column-generation optimization for wiring length & comm load", "Static placement design; lacks CPU overload / ECU crash loop"],
            ["[6] Pesé et al., 2025 (IEEE IoT-J)", "SHIFTGUARD task migration", "Security-aware distributed task migration across SDV nodes", "Cyber/trust triggers; no CAN vs. Eth fault disambiguation"],
            ["[7] Mishra et al., 2025/26 (RAZA)", "MBSE domain-to-zonal migration", "INCOSE / ISO 15288 structured rearchitecting for zonal E/E", "Engineering methodology; no live discrete-time fault engine"],
        ],
        font_size=9.5,
    )

    # =========================================================================
    # SLIDE 8: GAP ANALYSIS
    # =========================================================================
    s8 = prs.slides.add_slide(blank)
    _add_header(s8, "Gap Analysis", "Scored Against Four Target Fault-Resilience Criteria", 8)

    t8 = s8.shapes.add_table(9, 5, Inches(0.55), Inches(1.18), Inches(12.23), Inches(4.25)).table
    _style_table(
        t8,
        [3.35, 2.25, 2.25, 2.25, 2.13],
        ["Reference / Work", "Multi-Signal Root-Cause Diagnosis", "Physical I/O Reachability (A/B/C)", "CPU Overload + P3/P4 Shedding", "Limp-Home Safe Degradation"],
        [
            ["[1] Oszwald et al. (IEEE SOCC 2019)", "No", "No", "Partial", "Partial"],
            ["[2] Askaripoor et al. (IEEE TIV 2023)", "No", "Partial", "No", "No"],
            ["[3] Oh et al. (IEEE ITC-CSCC 2023)", "No", "No", "No", "No"],
            ["[4] Chou & Li (IEEE GCCE 2023)", "No", "No", "No", "No"],
            ["[5] Lim et al. (IEEE TVT 2025)", "No", "Partial", "No", "No"],
            ["[6] Pesé et al. SHIFTGUARD (2025)", "Partial", "No", "Partial", "No"],
            ["[7] Mishra et al. RAZA (2025/26)", "No", "Partial", "No", "No"],
            ["Proposed Framework (This Thesis)", "Yes", "Yes", "Yes", "Yes"],
        ],
        font_size=10,
    )

    _add_rect(s8, 0.55, 5.62, 12.23, 1.30, SOFT_BLUE, BLUE, radius=True)
    _add_textbox(s8, 0.78, 5.72, 11.8, 0.30, "Research Gap Closed by This Thesis", size=12, color=BLUE, bold=True)
    _add_textbox(
        s8, 0.78, 6.04, 11.8, 0.78,
        "No existing IEEE study combines: (1) multi-signal root-cause diagnosis separating link loss (F3) from controller failure (F4) and CPU saturation (F2), (2) strict physical I/O reachability gating before migration, and (3) deterministic priority shedding + bare-minimum Limp-Home safety fallback.",
        size=11.5, color=SLATE_900,
    )

    # =========================================================================
    # SLIDE 9: OBJECTIVES
    # =========================================================================
    s9 = prs.slides.add_slide(blank)
    _add_header(s9, "Objectives", "What This M.Tech Thesis Sets Out to Build", 9)

    _add_rect(s9, 0.55, 1.18, 12.23, 1.05, NAVY, BLUE, radius=True)
    _add_textbox(
        s9, 0.78, 1.32, 11.75, 0.78,
        "Primary Objective: Design, simulate, and validate a fault-resilient zonal E/E service-continuation framework using multi-signal health monitoring, root-cause diagnosis (USP), criticality-aware feasible reallocation, and controlled Limp-Home degradation.",
        size=13, color=WHITE, bold=True,
    )

    objs = [
        ("1", "Four-Zone Reference Model & Manifest",
         "Formalize Front, Rear, Driver (Primary Controller), and Passenger zones + Central Supervisor (CVC) with 16 services classified by priority (P0–P4) and I/O wiring (Class A/B/C)."),
        ("2", "Multi-Signal Root-Cause Diagnosis (USP)",
         "Evaluate an 8-signal health vector {CPU, MEM, TEMP, RTT, LOSS, HB, CAN, DMR} to isolate exact fault classes (F1–F6), assign ISO DTCs, and eliminate false failovers."),
        ("3", "Feasibility-Gated Reallocation & Limp-Home",
         "Enforce 6 feasibility checks (Zone Health, CPU, Memory, Physical I/O, Capabilities, WCET+RTT ≤ Deadline) before moving tasks; shift unreachable Class C tasks to safe Limp-Home modes."),
        ("4", "Fault-Injection Console & Severity Alerts",
         "Build an interactive engineering dashboard with live scenario injection, 4-tier severity audio/visual alerts (INFO/WARNING/CRITICAL/FAILED), SQLite logging, and evidence verification."),
    ]
    for i, (num, ot, od) in enumerate(objs):
        col = i % 2
        row = i // 2
        ox = 0.55 + col * 6.22
        oy = 2.45 + row * 2.22
        _add_rect(s9, ox, oy, 6.00, 1.98, WHITE, BORDER, radius=True)
        _add_rect(s9, ox + 0.18, oy + 0.24, 0.55, 0.55, SOFT_BLUE, BLUE, radius=True)
        _add_textbox(s9, ox + 0.18, oy + 0.33, 0.55, 0.38, num, size=15, color=BLUE, bold=True, align=PP_ALIGN.CENTER)
        _add_textbox(s9, ox + 0.88, oy + 0.22, 4.92, 0.38, ot, size=14, color=SLATE_900, bold=True)
        _add_textbox(s9, ox + 0.88, oy + 0.66, 4.92, 1.15, od, size=11.5, color=SLATE_700)

    # =========================================================================
    # SLIDE 10: WORK DONE SO FAR (PHASE 1 PROGRESS)
    # =========================================================================
    s10 = prs.slides.add_slide(blank)
    _add_header(s10, "Progress — Phase 1 Outcomes", "Work Completed So Far", 10)

    done_items = [
        ("DONE", GREEN, "4-Zone Architecture & Service Manifest",
         "Configured Front, Rear, Driver (Controller), and Passenger zones + CVC with 16 services, P0–P4 priorities, and Class A/B/C I/O wiring in YAML."),
        ("DONE", GREEN, "Static Dependency & Failure-Impact Engine",
         "Implemented dependency matrix and static impact analyzer proving Class B survival and Class C physical-I/O containment."),
        ("DONE", GREEN, "Discrete-Time Simulator (dt = 10 ms)",
         "Built and verified deterministic simulation across 12 fault categories (CPU, Memory, Network, Link, Crash, Controller, Power, I/O, Physical Damage)."),
        ("DONE", GREEN, "Root-Cause USP & Severity Alert Engine",
         "Developed 8-signal F1–F6 root-cause diagnoser, ISO DTC fingerprint cards, duplicate-free AlertManager, SQLite persistence, and 4-tier audio patterns."),
        ("DONE", GREEN, "Interactive Engineering Console & Tests",
         "Built 4-module Streamlit dashboard with CAD schematic, live fault scenarios, Limp-Home view, and Reference Assistant — 67/67 checks passed."),
        ("NEXT", ORANGE, "Phase 2: Multi-Seed Statistical Validation",
         "Expand 30-seed paired campaign on the 4-zone Driver-Controller model, run Wilcoxon/Fisher statistical tests, and finalize IEEE paper."),
    ]
    for i, (badge, col, title, desc) in enumerate(done_items):
        y = 1.20 + i * 0.96
        _add_rect(s10, 0.55, y, 12.23, 0.82, WHITE, BORDER, radius=True)
        _add_rect(s10, 0.72, y + 0.18, 0.95, 0.44, SOFT_GREEN if badge == "DONE" else SOFT_ORANGE, col, radius=True)
        _add_textbox(s10, 0.72, y + 0.25, 0.95, 0.30, badge, size=11, color=col, bold=True, align=PP_ALIGN.CENTER)
        _add_textbox(s10, 1.85, y + 0.10, 10.7, 0.30, title, size=13, color=SLATE_900, bold=True)
        _add_textbox(s10, 1.85, y + 0.42, 10.7, 0.34, desc, size=10.5, color=SLATE_700)

    # =========================================================================
    # SLIDE 11: PROPOSED FRAMEWORK & USP
    # =========================================================================
    s11 = prs.slides.add_slide(blank)
    _add_header(s11, "Proposed Framework", "Root-Cause Diagnosis (USP) & 8-Stage Recovery Pipeline", 11)

    # Left: USP Root-Cause Disambiguation
    _add_rect(s11, 0.55, 1.20, 6.00, 5.72, WHITE, BLUE, radius=True)
    _add_textbox(s11, 0.78, 1.34, 5.55, 0.34, "Project USP: Multi-Signal Root-Cause Disambiguation", size=14, color=BLUE, bold=True)
    _add_textbox(
        s11, 0.78, 1.72, 5.55, 0.42,
        "Health Vector: H_i(t) = {CPU, MEM, TEMP, RTT, LOSS, HB, CAN, DMR}",
        size=11, color=SLATE_900, bold=True,
    )
    usp_rules = [
        ("F3-LINK (DTC-U0100 · CRITICAL)", "Eth HB missed ≥3 AND CAN side-channel ALIVE → Link fault only; block false failover, run local fallback."),
        ("F4-CTRL (DTC-P0600 · FAILED)", "Single zone Eth HB lost AND CAN DEAD → ECU failed; promote Class B standby & degrade Class C."),
        ("F5-POWER (DTC-P0562 · FAILED)", "≥2 zones on same power domain (PD1/PD2) drop together → Power outage; move to surviving PD."),
        ("F2-CPU/MEM (DTC-P0217/P0606)", "HB intact + CPU ≥78%/85% or Mem ≥75%/85% → Shed P3/P4 first, then evacuate movable A/B."),
        ("F4-PRED (DTC-P0218 · WARNING)", "EMA + linear slope TTF ≤ 10 s → Proactive migration before ECU crash."),
        ("F1 vs F6 (Software vs Physical)", "Process exit (F1) restarts/promotes; damaged sensor/region (F6) blocks migration → Safe degradation."),
    ]
    _add_bullets(s11, 0.78, 2.24, 5.55, 4.50, usp_rules, size=10.5, gap=8)

    # Right: 8-Stage Recovery Pipeline
    _add_rect(s11, 6.78, 1.20, 6.00, 5.72, WHITE, BORDER, radius=True)
    _add_textbox(s11, 7.00, 1.34, 5.55, 0.34, "8-Stage Criticality-Aware Recovery Pipeline", size=14, color=SLATE_900, bold=True)
    pipe = [
        ("1. Health Monitoring", "100 ms Ethernet heartbeat + CAN side-channel + resource telemetry"),
        ("2. Fault Detection & Classification", "Assign F1–F6 root cause, DTC code & severity tier"),
        ("3. Service Impact Analysis", "Order affected tasks by criticality (P0 → P4) & I/O Class (A/B/C)"),
        ("4. 6-Condition Feasibility Gate", "Verify Health, CPU, Mem, I/O Reachability, Capabilities, WCET+RTT ≤ Deadline"),
        ("5. Criticality-Aware Scoring", "Score feasible targets (health, headroom, latency, utilization, migration cost)"),
        ("6. Service Reallocation", "Promote hot/warm standbys or relocate Class A/B software"),
        ("7. Controlled Degradation", "Shed P3/P4 non-critical tasks or enter CVC Degraded Mode"),
        ("8. Recovery Verification", "Confirm valid output & hold timer before failback"),
    ]
    for idx, (pt, pd) in enumerate(pipe):
        py = 1.80 + idx * 0.62
        _add_rect(s11, 7.00, py, 5.55, 0.52, SOFT_BLUE if idx in (1, 3, 6) else BG_LIGHT, BORDER, radius=True)
        _add_textbox(s11, 7.12, py + 0.04, 5.30, 0.22, pt, size=10.5, color=BLUE if idx in (1, 3, 6) else SLATE_900, bold=True)
        _add_textbox(s11, 7.12, py + 0.26, 5.30, 0.22, pd, size=9.5, color=SLATE_700)

    # =========================================================================
    # SLIDE 12: LIMP-HOME & BARE-MINIMUM SAFETY PRECAUTIONS
    # =========================================================================
    s12 = prs.slides.add_slide(blank)
    _add_header(s12, "Fail-Operational Safety", "Bare-Minimum Safety Shift & Precautions When a Zone Is Damaged", 12)

    t12 = s12.shapes.add_table(5, 4, Inches(0.55), Inches(1.22), Inches(12.23), Inches(2.85)).table
    _style_table(
        t12,
        [1.55, 3.30, 3.60, 3.78],
        ["Priority", "Affected Vehicle Functions", "Migration / Action Taken", "Bare-Minimum Safety Outcome (Limp-Home)"],
        [
            ["P0 (Critical)", "Wheel-speed / Braking monitors (wheel_*)", "Class B Dual-Wired → Hot standby failover", "FULL continuity preserved across surviving power domain"],
            ["P1 (Essential)", "Headlamps, tail & indicator lamps (lamp_*)", "Class C Single-Wired → Migration blocked", "CVC activates reduced_lighting limp-home state"],
            ["P2 (Operational)", "Doors, tailgate, wiper, temp_mon", "Class C → Fallback state on CVC", "manual_lock fail-safe / last_known_value hold"],
            ["P3 / P4 (Low)", "Cabin comfort, diag_front, infotainment", "Controlled Policy Shedding (POL)", "Suspended/terminated first to protect P0/P1 CPU & power"],
        ],
        font_size=10,
    )

    _add_textbox(s12, 0.55, 4.25, 12.23, 0.32, "Five Required Hardware & Software Precautions (ISO 26262 Aligned)", size=13, color=SLATE_900, bold=True)
    precs = [
        ("1. Fail-Silent Watchdog & Bus Cut-Off", "Hardware watchdog isolates corrupted ECUs so they cannot corrupt Ethernet/CAN traffic."),
        ("2. Smart e-Fuse & Dual-Rail Power (PD1 / PD2)", "Zone-level smart switches isolate short circuits so surviving zones stay powered."),
        ("3. Cross-Domain Dual-Wired Safety I/O", "P0 braking/wheel sensors wire to alternate zones across independent power domains."),
        ("4. Priority Non-Critical Load Shedding", "Immediately drops HVAC comfort & infotainment to preserve power and CPU margins."),
        ("5. Deterministic Speed/Torque Limp-Home Cap", "Caps vehicle speed/torque and flags driver warning rather than faking full recovery."),
    ]
    for i, (pt, pd) in enumerate(precs):
        px = 0.55 + i * 2.48
        _add_rect(s12, px, 4.65, 2.34, 2.25, WHITE, BORDER, radius=True)
        _add_textbox(s12, px + 0.12, 4.78, 2.10, 0.62, pt, size=10.5, color=BLUE, bold=True)
        _add_textbox(s12, px + 0.12, 5.45, 2.10, 1.35, pd, size=9.8, color=SLATE_700)

    # =========================================================================
    # SLIDE 13: IMPLEMENTATION ARCHITECTURE & ALERT SYSTEM
    # =========================================================================
    s13 = prs.slides.add_slide(blank)
    _add_header(s13, "Implementation", "End-to-End Software Architecture & Severity Alert System", 13)

    layers = [
        ("YAML Config", "architecture.yaml\nservices.yaml\nfaults.yaml · params.yaml"),
        ("Simulation Core", "zonal/sim.py\ndt = 10 ms plant\n100 ms supervisor"),
        ("Diagnosis USP", "fault_diagnoser.py\nF1–F6 + ISO DTCs\n6-signal fingerprint"),
        ("Alert & SQLite", "alert_manager.py\nDedup + escalation\ndb_manager.py"),
        ("Engineering UI", "4-Module Console\nCAD SVG · Fault Lab\nLimp-Home · Q&A Bot"),
    ]
    for i, (lt, ld) in enumerate(layers):
        lx = 0.55 + i * 2.52
        _add_rect(s13, lx, 1.25, 2.22, 1.85, SOFT_BLUE if i == 2 else WHITE, BLUE if i == 2 else BORDER, radius=True)
        _add_textbox(s13, lx + 0.12, 1.38, 1.98, 0.34, lt, size=12, color=BLUE if i == 2 else SLATE_900, bold=True, align=PP_ALIGN.CENTER)
        _add_textbox(s13, lx + 0.12, 1.78, 1.98, 1.15, ld, size=10.5, color=SLATE_700, align=PP_ALIGN.CENTER)
        if i < 4:
            _add_textbox(s13, lx + 2.24, 1.95, 0.26, 0.36, "→", size=16, color=BLUE, bold=True, align=PP_ALIGN.CENTER)

    _add_textbox(s13, 0.55, 3.35, 12.23, 0.32, "Intelligent 4-Tier Severity Cockpit Alert Policy (No Duplicate Tick Spam)", size=13, color=SLATE_900, bold=True)
    t13 = s13.shapes.add_table(5, 4, Inches(0.55), Inches(3.75), Inches(12.23), Inches(3.10)).table
    _style_table(
        t13,
        [1.75, 2.65, 4.10, 3.73],
        ["Severity", "Sound Pattern", "Diagnostic Trigger Conditions", "Alert Behaviour & Persistence"],
        [
            ["INFO", "Silent (No sound)", "Simulation start/pause/reset, nominal recovery log", "Logged cleanly without audio distraction"],
            ["WARNING", "Single soft beep", "CPU ≥78%, Mem ≥75%, Temp ≥85°C, RTT >5ms, Predictive alarm", "Orange notification; deduplicated across ticks"],
            ["CRITICAL", "Double beep", "CPU/Mem ≥85%, Link Down (F3-LINK), P0/P1 service crash, I/O loss", "Red card + DTC + fingerprint; escalates from Warning"],
            ["FAILED", "Urgent 4-pulse sequence", "Controller failure (F4-CTRL), Power loss (F5), Phys damage (F6-PHYS)", "Finite urgent sequence; Acknowledge/Mute & SQLite history"],
        ],
        font_size=10,
    )

    # =========================================================================
    # SLIDE 14: EVALUATION METRICS & PHASE 2 PLAN
    # =========================================================================
    s14 = prs.slides.add_slide(blank)
    _add_header(s14, "Validation & Timeline", "Evaluation Metrics & Phase 2 Roadmap", 14)

    _add_rect(s14, 0.55, 1.22, 6.00, 5.65, WHITE, BORDER, radius=True)
    _add_textbox(s14, 0.78, 1.36, 5.55, 0.34, "Quantitative Evaluation Metrics", size=14, color=BLUE, bold=True)
    metrics_pts = [
        ("Service Continuity (%)", "Post-fault time share with valid FULL or DEG output."),
        ("Detection & Recovery Latency (s)", "Time from fault injection to diagnosis and valid restored output."),
        ("Longest Uncontrolled Interruption (s)", "Worst blackout interval checked against manifest max_downtime_ms."),
        ("Deadline-Miss Ratio (DMR %)", "Scheduled real-time jobs missing deadline under CPU/network load."),
        ("False-Failover Prevention Rate", "Elimination of unnecessary migrations during F3-LINK isolation."),
        ("Resource Overhead", "Standby CPU (%), Memory (%), and state-sync bandwidth (Mbps)."),
    ]
    _add_bullets(s14, 0.78, 1.82, 5.55, 4.85, metrics_pts, size=11, gap=10)

    _add_rect(s14, 6.78, 1.22, 6.00, 5.65, WHITE, BORDER, radius=True)
    _add_textbox(s14, 7.00, 1.36, 5.55, 0.34, "Execution Plan (Phase 1 Complete → Phase 2)", size=14, color=SLATE_900, bold=True)
    roadmap = [
        ("Aug–Dec 2026 [DONE]", "Literature gap, 4-zone manifest, simulator, Root-Cause USP, Limp-Home console & 67 verification checks."),
        ("Jan 2027 [Phase 2]", "Full 30-seed paired campaign on Front/Rear/Driver/Passenger across all 12 fault categories."),
        ("Feb 2027 [Phase 2]", "Wilcoxon signed-rank, Fisher exact & weight-sensitivity statistical validation."),
        ("Mar 2027 [Phase 2]", "Optional hardware-in-loop (Raspberry Pi / SocketCAN) validation & IEEE paper submission."),
    ]
    for i, (rt, rd) in enumerate(roadmap):
        ry = 1.88 + i * 1.18
        is_done = "DONE" in rt
        _add_rect(s14, 7.00, ry, 5.55, 0.98, SOFT_GREEN if is_done else BG_LIGHT, GREEN if is_done else BORDER, radius=True)
        _add_textbox(s14, 7.15, ry + 0.08, 5.25, 0.28, rt, size=11.5, color=GREEN if is_done else BLUE, bold=True)
        _add_textbox(s14, 7.15, ry + 0.38, 5.25, 0.52, rd, size=10.5, color=SLATE_700)

    # =========================================================================
    # SLIDE 15: REFERENCES
    # =========================================================================
    s15 = prs.slides.add_slide(blank)
    _add_header(s15, "References", "Verified IEEE, ISO & Academic Sources", 15)

    refs = [
        ("[1]", "F. Oszwald, P. Obergfell, M. Traub, and J. Becker, \"Reliable Fail-Operational Automotive E/E-Architectures by Dynamic Redundancy and Reconfiguration,\" Proc. 32nd IEEE Int. System-on-Chip Conf. (SOCC), pp. 203–208, 2019. DOI: 10.1109/SOCC46988.2019.1570547977."),
        ("[2]", "H. Askaripoor, M. Hashemi Farzaneh, and A. Knoll, \"Synthesize Vehicle E/E Architecture,\" IEEE Trans. Intelligent Vehicles, 2023. DOI: 10.1109/TIV.2023.3324617."),
        ("[3]", "S. B. Oh, Y. S. Do, and J. W. Jeon, \"The Time Synchronization of CAN-FD and Ethernet for Zonal E/E Architecture,\" Proc. IEEE ITC-CSCC, 2023. DOI: 10.1109/ITC-CSCC58803.2023.10212902."),
        ("[4]", "Y.-H. Chou and W.-W. Li, \"Enhancing OTA Update Security in Zonal Architecture for Automobiles,\" Proc. IEEE 12th Global Conf. Consumer Electronics (GCCE), 2023. DOI: 10.1109/GCCE59613.2023.10315400."),
        ("[5]", "J. Lim et al., \"A Framework for Designing Zonal Architectures for In-Vehicle Networks: Balancing Communication Load and Wiring Length,\" IEEE Trans. Vehicular Technology, vol. 74, no. 5, 2025. DOI: 10.1109/TVT.2024.3522659."),
        ("[6]", "M. D. Pesé, D. Lüdtke, and S. Steinhorst, \"Enhancing Security Through Task Migration in Software-Defined Vehicles (SHIFTGUARD),\" IEEE Internet of Things Journal, 2025."),
        ("[7]", "A. M. Mishra et al., \"RAZA: Rearchitecting Approach for Zonal Architecture,\" Automotive Systems Engineering / INCOSE-ISO 15288 MBSE Study, 2025/2026."),
        ("[8]", "ISO 26262-4:2018, \"Road Vehicles — Functional Safety — Part 4: Product Development at the System Level\" (Fail-Operational, FTTI & Dependent Failure Analysis concepts)."),
    ]
    _add_rect(s15, 0.55, 1.18, 12.23, 5.75, WHITE, BORDER, radius=True)
    tb15 = s15.shapes.add_textbox(Inches(0.78), Inches(1.32), Inches(11.78), Inches(5.45))
    tf15 = tb15.text_frame
    tf15.word_wrap = True
    for i, (tag, cit) in enumerate(refs):
        p = tf15.paragraphs[0] if i == 0 else tf15.add_paragraph()
        p.space_after = Pt(8)
        r1 = p.add_run()
        r1.text = f"{tag}  "
        r1.font.name = "Calibri"
        r1.font.size = Pt(11)
        r1.font.bold = True
        r1.font.color.rgb = BLUE
        r2 = p.add_run()
        r2.text = cit
        r2.font.name = "Calibri"
        r2.font.size = Pt(11)
        r2.font.color.rgb = SLATE_700

    # =========================================================================
    # SLIDE 16: THANK YOU / Q&A
    # =========================================================================
    s16 = prs.slides.add_slide(blank)
    _set_bg(s16, NAVY)
    _add_rect(s16, 0, 0, 13.333, 0.12, CYAN)
    _add_textbox(s16, 0.85, 2.05, 11.6, 0.85, "Thank You", size=44, color=WHITE, bold=True)
    _add_textbox(s16, 0.85, 2.95, 11.6, 0.55, "Questions and Discussion", size=22, color=CYAN, bold=True)
    _add_textbox(
        s16, 0.85, 3.70, 11.6, 0.70,
        "Fault-Resilient Service Continuation in Automotive Zonal E/E Architectures Using Health Monitoring, Criticality-Aware Reallocation, and Controlled Degradation",
        size=14, color=RGBColor(203, 213, 225),
    )
    _add_rect(s16, 0.85, 4.95, 11.6, 0.02, RGBColor(51, 65, 85))

    summary_pills = [
        ("PHASE 1 COMPLETE", "4-zone model, Root-Cause USP, Limp-Home safety & live console"),
        ("PRESENTED BY", "Ganraj Sangle  ·  M.Tech Automotive Systems (Sem 1)"),
        ("RESEARCH GUIDE", "PhD Prof. Suhas Mohite"),
    ]
    for i, (pk, pv) in enumerate(summary_pills):
        px = 0.85 + i * 3.95
        _add_rect(s16, px, 5.25, 3.70, 1.15, NAVY_2, CYAN, radius=True)
        _add_textbox(s16, px + 0.16, 5.38, 3.38, 0.28, pk, size=10, color=CYAN, bold=True)
        _add_textbox(s16, px + 0.16, 5.68, 3.38, 0.62, pv, size=11.5, color=WHITE, bold=True)

    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    prs.save(str(OUT_PATH))
    return OUT_PATH


if __name__ == "__main__":
    out = build_ppt()
    print(f"Generated PPTX: {out} ({out.stat().st_size} bytes)")
