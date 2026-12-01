/* generated from riglab/tiers.json by tools/make_tiers_js.py - edit tiers.json, not this file */
window.DEMO_TIERS = {
 "_read_me": "THE Free / Pro split. This is the only place it is decided. Safety features can never be moved out of always_free (RigLab refuses to start a build that tries - see tests/test_license.py).",
 "grace_days": 21,
 "device_limit": 3,
 "trial_days": 14,
 "always_free": {
  "monitor": "Live temperatures, fan speeds, usage and their history",
  "alerts": "Temperature and health alerts",
  "sysinfo": "Hardware details (System Info)",
  "health": "Health check and its one-click fixes",
  "reset_stock": "Reset GPU, overclock, fans and lighting to stock, and turn RGB off",
  "stop": "Stopping a stress test, benchmark or validation run",
  "fans_manual": "Manual fan speeds and handing fans back to the motherboard",
  "restore_point": "Making a Windows restore point",
  "undo": "Change history and Undo"
 },
 "free": {
  "fan_curves": "Fan curves (1 saved curve)",
  "lighting_static": "Solid colour lighting on every device",
  "stress": "Stress tests (up to 10 minutes)",
  "bench": "Benchmarks",
  "crash_scan": "Crash list (what crashed and when)",
  "net": "Network speed and ping",
  "cleanup": "Basic disk clean-up"
 },
 "free_limits": {
  "fan_curves": 1,
  "stress_minutes": 10
 },
 "pro": {
  "gpu_tune": "GPU tuning and guided validation",
  "oc_validate": "Overclock guide validation runs",
  "stress_unlimited": "Stress tests of any length",
  "bench_history": "Benchmark history and before/after comparison",
  "lighting_fx": "Animated lighting effects, LED mapping, painting and per-game lighting",
  "fan_curves_unlimited": "Unlimited fan curves and per-game fan profiles",
  "overlay": "In-game overlay",
  "logging": "Sensor logging to a file and report export",
  "crash_analyze": "Crash analysis (why it crashed)",
  "tweaks": "Windows tweaks, power plans and the startup manager",
  "accent_lighting": "App colours that follow your lighting",
  "monthly_summary": "Monthly health summary",
    "assistant_more": "RigLab Assistant: lots more chats each month, and Ask about this on every Health Check card"
 },
 "prices_aud": {
  "pro_month": 4.99,
  "pro_year": 39.99,
  "lifetime": 89.0
 }
};
