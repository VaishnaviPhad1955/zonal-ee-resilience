"""Interactive simulation, architecture, recovery, and experiment adapters."""
from .alert_manager import SEVERITY_RANK, SOUND_PATTERNS, AlertManager
from .architecture_view import (
    STATUS_COLORS,
    ZONE_LABELS,
    build_architecture_snapshot,
    classify_zone_health,
)
from .experiment_service import STRATEGY_LABELS, build_fault_spec, run_experiment_suite
from .fault_diagnoser import diagnose_root_causes
from .message_bus import extract_active_flows, extract_protocol_messages, pop_new_alert_messages
from .project_helper import PRESET_QUESTIONS, answer_project_question
from .recovery_inspector import (
    PIPELINE_STAGES,
    evaluate_feasibility_matrix,
    inspect_recovery_pipeline,
)
from .session_sim import InteractiveSim

__all__ = [
    "AlertManager",
    "InteractiveSim",
    "PIPELINE_STAGES",
    "PRESET_QUESTIONS",
    "SEVERITY_RANK",
    "SOUND_PATTERNS",
    "STATUS_COLORS",
    "STRATEGY_LABELS",
    "ZONE_LABELS",
    "answer_project_question",
    "build_architecture_snapshot",
    "build_fault_spec",
    "classify_zone_health",
    "diagnose_root_causes",
    "evaluate_feasibility_matrix",
    "extract_active_flows",
    "extract_protocol_messages",
    "inspect_recovery_pipeline",
    "pop_new_alert_messages",
    "run_experiment_suite",
]
