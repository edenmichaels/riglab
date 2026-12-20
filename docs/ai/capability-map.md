# RigLab capability map (3.17)

Every thing RigLab can **read** or **do**, where it lives, whether it changes anything, and which tool in the
registry (`riglab/tools/catalog.py`) the buttons and RigLab Assistant share for it.

- **read**: looks only. Its registry tool runs straight away when the assistant asks.
- **action**: changes something. Its registry tool only runs after the person clicks **Do it** on a card (or the
  button on a screen), and the registry checks the values first.
- **ui-only**: something only the person should do on a screen (their own files, account, appearance, wizards,
  BIOS steps). The assistant can explain these and send the person there, but never does them.
- **window / internal / assistant**: plumbing (window buttons, progress polling, the chat itself).

`tests/test_assistant.py` reads this table. It fails if a method in `riglab/api.py` is missing here, if a read or
action row names a tool that doesn't exist, or if a tool has no description, schema or risk level.

## Data RigLab can read (for the assistant)
Hardware (processor, graphics cards + driver version/date, memory size/sticks/rated vs running speed/channels,
motherboard, BIOS, drives, Windows version, uptime, desktop/laptop), live sensors (temperatures, loads, clocks,
power, fan RPM), the last 30 minutes of key readings, offline Health Check findings, crashes (blue screens with
bug-check codes, sudden restarts / Kernel-Power 41, WHEA errors, graphics driver resets, app crashes), drive
health (S.M.A.R.T.-style counters, wear, free space), startup apps and their impact, busy programs, RGB devices
and effects, fans and presets, graphics card tuning state, restore points, power plans, Windows tweaks, Windows
Update age, change history, benchmark history, Game Doctor results.

## Every Api method
| Method | Kind | Registry tool | Changes something? | Where | Notes |
|---|---|---|---|---|---|
| `info` | read | `get_system_overview` | no | riglab/api.py | App version, admin, view - the assistant gets the view and plan with every message |
| `win_minimize` | window |  | no | riglab/api.py | Window buttons |
| `win_maximize` | window |  | no | riglab/api.py | Window buttons |
| `win_fullscreen` | window |  | no | riglab/api.py | Full-screen button (top bar) and F11 |
| `win_close` | window |  | no | riglab/api.py | Window buttons |
| `ui_set` | ui-only |  | yes | riglab/api.py | Theme, colours, text size, favourites - the person's own look; not something to change for them |
| `snapshot` | read | `get_live_sensors` | no | riglab/api.py | Check temperatures and speeds right now |
| `pc_status` | read | `get_disk_health` | no | riglab/api.py | Free space on the Windows drive (part of get_disk_health) |
| `series` | read | `get_sensor_history` | no | riglab/api.py | Look at the last half hour of readings |
| `inventory` | read | `get_system_overview` | no | riglab/api.py | See what's in this PC |
| `export_report` | action | `make_pc_report` | yes | riglab/api.py | Make a PC report to share |
| `diagnostics` | read | `get_health_check_results` | no | riglab/api.py | RigLab setup checks; covered by the Health Check |
| `fix` | action | `run_health_fix` | yes | riglab/api.py | Setup fixes (sensor library, lighting service) - the Health Check repairs are the assistant's version |
| `lhm_install` | action | `install_sensor_driver` | yes | riglab/api.py | Sensor library reinstall - the assistant offers the sensor driver install |
| `lhm_status` | internal |  | no | riglab/api.py | Progress of the sensor library install |
| `bench_start` | action | `run_quick_benchmark` | yes | riglab/api.py | Run a quick speed test |
| `bench_status` | internal |  | no | riglab/api.py | Progress polling for run_quick_benchmark |
| `bench_finish` | internal |  | no | riglab/api.py | Saves a benchmark run (screen) |
| `bench_history` | read | `get_benchmark_history` | no | riglab/api.py | See benchmark results |
| `drives` | internal |  | no | riglab/api.py | List of drives for the benchmark picker |
| `gpu_tune_state` | read | `get_current_overclock_state` | no | riglab/api.py | See overclock settings |
| `gpu_setup_check` | ui-only |  | no | riglab/api.py | Graphics card setup wizard (drivers/tools) - Advanced screen |
| `gpu_setup_fix` | ui-only |  | no | riglab/api.py | Graphics card setup wizard actions - Advanced screen, needs the person present |
| `gpu_setup_job` | internal |  | no | riglab/api.py | Wizard progress |
| `gpu_select` | ui-only |  | yes | riglab/api.py | Pick which graphics card to tune |
| `gpu_tune_apply` | action | `apply_overclock` | yes | riglab/api.py | Tune the graphics card |
| `gpu_tune_reset` | action | `reset_to_stock` | yes | riglab/api.py | Put everything back to normal |
| `gpu_tune_confirm` | internal |  | no | riglab/api.py | Marks GPU tuning as stable after a test (part of the tuning screen) |
| `gpu_metrics` | read | `get_live_sensors` | no | riglab/api.py | Live GPU readings (also in get_live_sensors) |
| `gpu_benchmarks` | internal |  | no | riglab/api.py | Benchmark list for the GPU screen |
| `gpu_bench_add` | ui-only |  | yes | riglab/api.py | Pick a benchmark .exe (file picker) |
| `gpu_run_start` | ui-only |  | no | riglab/api.py | GPU performance runs - Advanced screen |
| `gpu_run_status` | internal |  | no | riglab/api.py | Run progress |
| `gpu_run_stop` | ui-only |  | no | riglab/api.py | Stop a GPU run |
| `overlay_data` | internal |  | no | riglab/api.py | Overlay drawing data |
| `overlay_edit` | ui-only |  | no | riglab/api.py | Drag the overlay |
| `overlay_status` | internal |  | no | riglab/api.py | Overlay state |
| `overlay_lock` | ui-only |  | no | riglab/api.py | Lock overlay position |
| `overlay_minimise` | ui-only |  | no | riglab/api.py | Overlay minimise |
| `overlay_set` | action | `set_overlay` | yes | riglab/api.py | Turn the in-game overlay on or off |
| `overlay_corner` | ui-only |  | no | riglab/api.py | Overlay corner |
| `overlay_preview` | internal |  | no | riglab/api.py | Overlay settings preview picture |
| `overlay_fps` | read | `get_game_session` | no | riglab/api.py | FPS reading (overlay) |
| `gpu_results` | read | `get_benchmark_history` | no | riglab/api.py | GPU run reports |
| `gpu_runs` | read | `get_benchmark_history` | no | riglab/api.py | GPU run list |
| `gpu_run_edit` | ui-only |  | yes | riglab/api.py | Rename/delete a run |
| `gpu_window` | internal |  | no | riglab/api.py | Opens the GPU test window |
| `gpu_params` | internal |  | no | riglab/api.py | GPU test window |
| `gpu_result` | internal |  | no | riglab/api.py | GPU test window |
| `gpu_poll` | internal |  | no | riglab/api.py | GPU test window |
| `stress_start` | action | `run_stress_test` | yes | riglab/api.py | Run a stress test |
| `stress_stop` | action | `stop_stress_test` | yes | riglab/api.py | Stop the stress test |
| `stress_status` | internal |  | no | riglab/api.py | Progress polling for run_stress_test |
| `oc_state` | read | `get_current_overclock_state` | no | riglab/api.py | CPU overclock guide progress |
| `oc_step` | ui-only |  | yes | riglab/api.py | Overclock guide: you mark BIOS steps as done - only you can change BIOS settings |
| `oc_note` | ui-only |  | no | riglab/api.py | Overclock guide notes |
| `oc_windows_set` | action | `set_cpu_boost` | yes | riglab/api.py | Change how hard the processor boosts |
| `oc_validate` | ui-only |  | no | riglab/api.py | Overclock guide validation run (Pro) - part of the guide |
| `oc_validation` | internal |  | no | riglab/api.py | Validation progress |
| `oc_validation_stop` | action | `stop_stress_test` | yes | riglab/api.py | Stops a validation run |
| `crashes_scan` | read | `get_recent_crashes` | no | riglab/api.py | See recent crashes |
| `crash_analyze` | read | `analyze_crash_dump` | no | riglab/api.py | Read the newest crash file |
| `crash_analyze_status` | read | `analyze_crash_dump` | no | riglab/api.py | Crash file reading progress |
| `install_windbg` | ui-only |  | yes | riglab/api.py | Installs Microsoft's crash reader (download from Microsoft) - asked on the Crash page |
| `startup_notes` | internal |  | no | riglab/api.py | Start-up notices |
| `light_state` | read | `get_lighting_devices` | no | riglab/api.py | See your RGB devices |
| `light_live` | internal |  | no | riglab/api.py | The colours each lighting device shows right now (for the 3D PC on Home) |
| `light_frame` | internal |  | no | riglab/api.py | The exact colours last sent to each device, and whether each is live (the Lighting diagram) |
| `light_device_test` | ui-only |  | no | riglab/api.py | Test button: one dot runs through a device's LEDs in order |
| `light_check` | internal |  | no | riglab/api.py | Compare what the lighting service holds with what RigLab sent (report, startup log) |
| `light_preview` | ui-only |  | no | riglab/api.py | Try an effect live from the Effects Hub without saving (Cancel goes back) |
| `light_favourite` | ui-only |  | no | riglab/api.py | Star an effect in the Effects Hub |
| `light_note_seen` | internal |  | no | riglab/api.py | Dismiss the "your old effect was upgraded" note |
| `light_space` | internal |  | no | riglab/api.py | Where every light sits in the shared layout |
| `light_space_save` | ui-only |  | no | riglab/api.py | Drag lights to new places in the layout (Advanced view) |
| `light_reset` | internal |  | no | riglab/api.py | Lighting page opened |
| `light_connect` | action | `rescan_lighting` | yes | riglab/api.py | Restart lighting service |
| `light_pause` | ui-only |  | no | riglab/api.py | Hand RGB to another program |
| `light_own_drivers` | ui-only |  | no | riglab/api.py | Experimental own USB drivers (off by default) |
| `light_set` | action | `set_lighting` | yes | riglab/api.py | Change your lights |
| `light_device` | action | `set_device_lighting` | yes | riglab/api.py | Change one device's lights |
| `light_zone` | ui-only |  | no | riglab/api.py | Set up my lighting: a channel's LED count, fan model and where the fans sit |
| `light_test` | internal |  | no | riglab/api.py | LED zone test pattern (setup) |
| `light_identify` | ui-only |  | no | riglab/api.py | Flash one device white |
| `startup_log` | internal |  | no | riglab/api.py | Background event log |
| `light_rescan` | action | `rescan_lighting` | yes | riglab/api.py | Look for RGB devices again |
| `light_map` | ui-only |  | no | riglab/api.py | LED map editor |
| `light_map_save` | ui-only |  | no | riglab/api.py | LED map editor |
| `light_paint_save` | ui-only |  | no | riglab/api.py | LED painting |
| `light_report` | read | `get_lighting_devices` | no | riglab/api.py | Lighting diagnostic text |
| `rgb_off` | action | `lights_off` | yes | riglab/api.py | Turn the RGB lights off |
| `fans_state` | read | `get_fan_setup` | no | riglab/api.py | See your fans |
| `fans_set_curve` | action | `set_fan_curve` | yes | riglab/api.py | Set a custom fan curve |
| `fans_preset` | action | `apply_fan_preset` | yes | riglab/api.py | Change how fast your fans spin |
| `fans_remove` | action | `hand_fans_back` | yes | riglab/api.py | Hand one fan back to the motherboard |
| `fans_enable` | action | `hand_fans_back` | yes | riglab/api.py | Let the motherboard control the fans |
| `fans_manual` | action | `set_fan_speed` | yes | riglab/api.py | Hold a fan at one speed |
| `tweaks_state` | read | `get_startup_programs` | no | riglab/api.py | See what opens when Windows starts |
| `tweak_set` | action | `set_windows_tweak` | yes | riglab/api.py | Change a Windows game setting |
| `tweaks_recommended` | action | `make_games_smoother` | yes | riglab/api.py | Set Windows up for games |
| `restore_point` | action | `create_restore_point` | yes | riglab/api.py | Make a safety backup |
| `restore_prepare` | internal |  | no | riglab/api.py | The restore-point rule itself - the registry calls it before Medium/High actions |
| `restore_enable` | action | `enable_restore_points` | yes | riglab/api.py | Turn on restore points |
| `set_power_plan` | action | `set_power_plan` | yes | riglab/api.py | Change the power plan |
| `add_ultimate` | action | `add_ultimate_power_plan` | yes | riglab/api.py | Add the Ultimate Performance plan |
| `set_gpu_power` | action | `set_gpu_power_limit` | yes | riglab/api.py | Change the graphics card's power limit |
| `startup_set` | action | `set_startup_program` | yes | riglab/api.py | Stop an app opening with Windows |
| `junk` | action | `clean_temp_files` | yes | riglab/api.py | Clear temporary files |
| `preset_state` | read | `get_profiles` | no | riglab/api.py | See the presets |
| `preset_preview` | read | `get_profiles` | no | riglab/api.py | What a preset would change |
| `preset_apply` | action | `apply_profile` | yes | riglab/api.py | Use a preset |
| `health_last` | read | `get_health_check_results` | no | riglab/api.py | See the Health Check results |
| `health_start` | action | `run_health_check` | yes | riglab/api.py | Check my PC |
| `health_status` | read | `get_health_check_results` | no | riglab/api.py | Health Check progress |
| `health_cancel` | ui-only |  | no | riglab/api.py | Cancel a running check |
| `health_quick` | internal |  | no | riglab/api.py | Weekly background check |
| `health_fix` | action | `run_health_fix` | yes | riglab/api.py | Run a Health Check repair |
| `health_history` | read | `get_health_check_results` | no | riglab/api.py | Score history |
| `health_save_text` | ui-only |  | no | riglab/api.py | Save the report as text |
| `explain_pc` | read | `get_system_overview` | no | riglab/api.py | Plain-English PC summary |
| `storage_state` | read | `get_disk_health` | no | riglab/api.py | Check your drives |
| `storage_big_start` | ui-only |  | no | riglab/api.py | Find big files - personal files, the assistant doesn't look at them |
| `storage_big_status` | internal |  | no | riglab/api.py | Big files progress |
| `storage_recycle` | ui-only |  | yes | riglab/api.py | Delete one of YOUR files - never offered by the assistant |
| `storage_show` | ui-only |  | no | riglab/api.py | Show a file in Explorer |
| `storage_clean_updates` | action | `clean_windows_update_files` | yes | riglab/api.py | Clear old Windows Update files |
| `netspeed_start` | action | `run_speed_test` | yes | riglab/api.py | Test the internet speed |
| `netspeed_status` | internal |  | no | riglab/api.py | Speed test progress |
| `netspeed_cancel` | ui-only |  | no | riglab/api.py | Cancel speed test |
| `netspeed_history` | read | `get_benchmark_history` | no | riglab/api.py | Past speed tests |
| `autostart_state` | read | `get_windows_tweaks` | no | riglab/api.py | Start with Windows on/off |
| `autostart_set` | action | `set_start_with_windows` | yes | riglab/api.py | Start RigLab with Windows |
| `autostart_first_run` | internal |  | no | riglab/api.py | First-run default |
| `weekly_state` | read | `get_health_check_results` | no | riglab/api.py | Weekly check on/off |
| `weekly_set` | action | `set_weekly_check` | yes | riglab/api.py | Weekly Health Check |
| `changes_list` | read | `get_change_history` | no | riglab/api.py | See what RigLab changed |
| `monthly_summary` | read | `get_change_history` | no | riglab/api.py | Your month card |
| `changes_summary` | read | `get_change_history` | no | riglab/api.py | Undo button |
| `change_undo` | action | `undo_change` | yes | riglab/api.py | Undo a change |
| `settings` | ui-only |  | no | riglab/api.py | Settings page values |
| `save_settings` | ui-only |  | no | riglab/api.py | Settings page (alerts, logging, sensor refresh) |
| `log_toggle` | ui-only |  | no | riglab/api.py | Sensor logging on/off |
| `open_folder` | ui-only |  | no | riglab/api.py | Open a RigLab folder |
| `open_url` | ui-only |  | no | riglab/api.py | Open a web link |
| `pawnio_status` | read | `get_system_overview` | no | riglab/api.py | Sensor driver installed? |
| `pawnio_install` | action | `install_sensor_driver` | yes | riglab/api.py | Install the sensor driver |
| `pawnio_remove` | ui-only |  | yes | riglab/api.py | Remove the sensor driver (Settings) |
| `rig_hardware` | read | `get_system_overview` | no | riglab/api.py | 3D preview hardware |
| `storage_free` | read | `get_disk_health` | no | riglab/api.py | Home free-space line |
| `game_fullscreen` | internal |  | no | riglab/api.py | 3D preview pause |
| `capabilities` | read | `get_system_overview` | no | riglab/api.py | What this PC supports (the registry uses its own hardware checks) |
| `update_check` | ui-only |  | no | riglab/api.py | RigLab updates |
| `update_later` | ui-only |  | no | riglab/api.py | RigLab updates |
| `update_download` | ui-only |  | no | riglab/api.py | RigLab updates |
| `update_status` | internal |  | no | riglab/api.py | RigLab updates |
| `update_install` | ui-only |  | no | riglab/api.py | RigLab updates |
| `diagnostics_copy` | ui-only |  | no | riglab/api.py | Copy diagnostic info |
| `feedback_send` | ui-only |  | yes | riglab/api.py | Send feedback |
| `privacy_list` | ui-only |  | no | riglab/api.py | Privacy page |
| `license_status` | ui-only |  | no | riglab/api.py | Plan & licence - the person's own account |
| `license_activate` | ui-only |  | no | riglab/api.py | Plan & licence - the person's own account |
| `license_trial` | ui-only |  | no | riglab/api.py | Plan & licence - the person's own account |
| `license_restore` | ui-only |  | no | riglab/api.py | Plan & licence - the person's own account |
| `license_refresh` | ui-only |  | no | riglab/api.py | Plan & licence - the person's own account |
| `license_deactivate` | ui-only |  | no | riglab/api.py | Plan & licence - the person's own account |
| `license_devices` | ui-only |  | no | riglab/api.py | Plan & licence - the person's own account |
| `license_buy` | ui-only |  | no | riglab/api.py | Plan & licence - the person's own account |
| `license_manage` | ui-only |  | no | riglab/api.py | Plan & licence - the person's own account |
| `license_recheck_if_due` | ui-only |  | no | riglab/api.py | Plan & licence - the person's own account |
| `is_windows` | internal |  | no | riglab/assistant/api_part.py | Registry hardware check |
| `history_summary` | read | `get_sensor_history` | no | riglab/assistant/api_part.py | 30-minute summary |
| `sensor_history` | read | `get_sensor_history` | no | riglab/assistant/api_part.py | 30-minute buffer |
| `top_processes` | read | `get_top_processes` | no | riglab/assistant/api_part.py | Busy programs |
| `restore_points` | read | `get_restore_points` | no | riglab/assistant/api_part.py | Safety backups |
| `windows_update_info` | read | `get_windows_update_status` | no | riglab/assistant/api_part.py | Last Windows update |
| `open_windows_setting` | action | `open_windows_setting` | yes | riglab/assistant/api_part.py | Open a Windows settings page |
| `health_rules` | read | `get_health_check_results` | no | riglab/assistant/api_part.py | Offline rules |
| `health_rule_items` | read | `get_health_check_results` | no | riglab/assistant/api_part.py | Rules as report cards |
| `tool_list` | internal |  | no | riglab/assistant/api_part.py | Registry for the screens |
| `tool_preview` | internal |  | no | riglab/assistant/api_part.py | Action card details |
| `tool_run` | internal |  | no | riglab/assistant/api_part.py | Runs a registry tool after a click |
| `game_session_start` | action | `run_game_check` | yes | riglab/assistant/api_part.py | Game Doctor |
| `game_session_status` | read | `get_game_session` | no | riglab/assistant/api_part.py | Game Doctor results |
| `game_session_stop` | ui-only |  | no | riglab/assistant/api_part.py | Stop Game Doctor |
| `assistant_report` | action | `make_pc_report` | yes | riglab/assistant/api_part.py | Shareable report |
| `assistant_status` | assistant |  | no | riglab/assistant/api_part.py | RigLab Assistant chat |
| `assistant_settings` | assistant |  | no | riglab/assistant/api_part.py | RigLab Assistant chat |
| `assistant_start` | assistant |  | no | riglab/assistant/api_part.py | RigLab Assistant chat |
| `assistant_send` | assistant |  | no | riglab/assistant/api_part.py | RigLab Assistant chat |
| `assistant_poll` | assistant |  | no | riglab/assistant/api_part.py | RigLab Assistant chat |
| `assistant_decide` | assistant |  | no | riglab/assistant/api_part.py | RigLab Assistant chat |
| `assistant_keep` | assistant |  | no | riglab/assistant/api_part.py | RigLab Assistant chat |
| `assistant_stop` | assistant |  | no | riglab/assistant/api_part.py | RigLab Assistant chat |
| `assistant_last_sent` | assistant |  | no | riglab/assistant/api_part.py | RigLab Assistant chat |
| `assistant_history` | assistant |  | no | riglab/assistant/api_part.py | RigLab Assistant chat |
| `assistant_history_clear` | assistant |  | no | riglab/assistant/api_part.py | RigLab Assistant chat |
| `assistant_quota` | assistant |  | no | riglab/assistant/api_part.py | RigLab Assistant chat |

## Known gaps (and why)
- **save_profile**: RigLab has fixed presets (Gaming, Balanced, Quiet, Power Saver), not saved profiles, so there's
  nothing to save. `apply_profile` applies a preset.
- **CPU voltage / BIOS overclocking**: RigLab never changes processor voltages; its overclock guide walks the person
  through the BIOS. `apply_overclock` only does small graphics card tuning, Advanced view only, Pro, with hard limits.
- **Deleting personal files** (`storage_recycle`): only the person, on the Storage screen.
