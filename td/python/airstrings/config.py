"""Every TouchDesigner-side tunable: Appendix C sections C.1-C.4, C.6 and C.7, names in lower case.

Sound values (C.5) live in sc/engine/presets.scd and config.scd. Units follow Appendix C: W = frame
widths, s = seconds, st = semitones; px values are at 1280 wide and scale with frame width.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class Config:
    # C.1 Coordinates and tracking
    frame_aspect: float = 0.5625
    one_euro_min_cutoff: float = 1.5
    one_euro_beta: float = 6.0
    one_euro_d_cutoff: float = 1.0
    hand_lost_ms: int = 150
    hand_match_max_dist: float = 0.15
    max_hands: int = 2
    camera_on_at_start: bool = False  # privacy: webcam off until switched on (COBRA)

    # C.2 Pinch and modes
    pinch_on_ratio: float = 0.25
    pinch_off_ratio: float = 0.40
    pinch_min_frames: int = 2
    pinch_index_ext_min: float = 0.45
    grab_radius: float = 0.035
    l_min: float = 0.04
    max_strings: int = 24
    pan_width: float = 0.7
    pan_send_eps: float = 0.02

    # C.3 Pitch
    pitch_ref_midi_at_full_width: float = 38.97
    scale_root: int = 0
    scale_steps: tuple[int, ...] = (0, 2, 3, 7, 8)
    midi_min: int = 39
    midi_max: int = 92
    note_hysteresis_st: float = 0.2

    # C.4 Plucking
    catch_radius: float = 0.010
    s_margin: float = 0.03
    release_displacement: float = 0.030
    min_pluck_displacement: float = 0.006
    fast_cross_min_speed: float = 0.6
    force_speed_ref: float = 2.0
    dt_min: float = 0.0083
    pluck_while_grabbed: bool = True
    mute_release: float = 0.035
    pluck_debounce_ms: int = 60
    plucker_landmark: int = 8

    # C.6 Visuals
    bg_brightness: float = -0.15
    bg_saturation: float = -0.20
    bone_color: str = "#2DB83D"
    joint_color: str = "#B5121B"
    ring_idle: str = "#FFFFFF"
    ring_pinch: str = "#FF9A3C"
    bone_width: float = 3.0
    joint_radius: float = 4.0
    ring_radius: float = 9.0
    ring_stroke: float = 2.0
    core_width: float = 2.5
    endpoint_ring_radius: float = 6.0
    end_cap: float = -0.012  # W on the non-ruler side; the cap runs from here to the ruler line
    ruler_offset: float = 0.012
    ruler_divisions: int = 12
    tick_long: float = 0.007
    tick_short: float = 0.0035
    preview_dash: float = 10.0
    preview_gap: float = 8.0
    palette: tuple[str, ...] = ("#FF4FD8", "#4FF6FF", "#D8FF4F")
    vis_freq_hz: tuple[float, float, float] = (8.0, 6.0, 0.6)  # base + span * (1 - clamp(L / l_ref, 0, 1))
    vis_decay_tau: tuple[float, float, float] = (0.45, 0.45, 0.6)  # base + span * clamp(L / l_ref, 0, 1)
    vis_modes: int = 6
    spark_count: tuple[int, int] = (20, 40)  # base + span * force
    spark_speed: tuple[float, float] = (0.25, 0.8)
    spark_gravity: float = 1.4
    spark_drag: float = 1.2
    spark_life: tuple[float, float] = (0.35, 0.9)
    spark_color: tuple[str, str] = ("#FFFFFF", "#FFF6C8")
    whammy_sag_per_st: float = 0.004
    growl_halo_width_gain: float = 0.8
    growl_glow_gain: float = 1.0
    fx_state_stale_s: float = 0.25
    role_ring_radius: float = 0.035
    role_ring_width: float = 4.0
    role_colors: tuple[tuple[str, str], ...] = (
        ("GROWL", "#4FF6FF"), ("WHAMMY", "#FF3B3B"), ("WOBBLE", "#FF4FD8"), ("HOLD", "#8A8A8A"))
    beat_pulse_scale: float = 1.3
    beat_pulse_decay: float = 0.15
    fps_target: int = 60

    # C.7 Poses and expression
    posture_metric: str = "auto"
    nominal_reach: tuple[tuple[str, float], ...] = (
        ("index", 1.86), ("middle", 1.95), ("ring", 1.87), ("pinky", 1.64))
    open_ext_min: float = 0.92
    ext_min: float = 0.85
    curl_max: float = 0.60
    thumb_out_min: float = 0.40
    palm_area_min: float = 0.15
    spread_min_deg: float = 25.0
    open_stay_palm_area: float = 0.10
    fist_stay_ext_max: float = 0.75
    horns_stay_ext_min: float = 0.70
    horns_stay_curl_max: float = 0.75
    posture_enter_s: float = 0.10
    posture_still_speed: float = 1.0
    posture_exit_s: float = 0.10
    growl_y_high: float = 0.10
    growl_y_low: float = 0.46
    whammy_st_per_w: float = 48.0
    whammy_deadzone_w: float = 0.008
    whammy_min_st: float = -12.0
    whammy_max_st: float = 2.0
    wobble_y_high: float = 0.10
    wobble_y_low: float = 0.46
    wobble_zone_hyst_w: float = 0.015
    tempo_bpm: float = 150.0
    tempo_step: float = 5.0
    tempo_min: float = 60.0
    tempo_max: float = 200.0
    expr_send_eps_w: float = 0.01
    expr_send_eps_st: float = 0.02
    osc_latency_ms: int = 30

    # Engine auto-start (Phase 5)
    sclang_path: str = ""  # empty = auto-detect


DEFAULT = Config()
