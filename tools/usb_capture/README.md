# Recording a device's USB traffic (for writing RigLab's own drivers clean-room)

This is a **developer** step, done once per device on Eden's PC - users never do this. It records what the
maker's own app (SteelSeries GG, Corsair iCUE, Logitech G HUB) sends to the device, so the driver is based on
our own observation instead of anyone else's code.

## One-time setup
1. Install **Wireshark** (wireshark.org) and tick **USBPcap** in its installer. Restart the PC.
2. Install the maker's app for the device (SteelSeries GG for the Apex 3, iCUE for the Lighting Node Pro).

## Make a recording (about 5 minutes per device)
1. Close RigLab completely (tray icon → Quit).
2. Open Wireshark as administrator → pick the **USBPcap** interface that has the device on it (if unsure, start
   one, wiggle the device, see if packets appear) → start capturing.
3. In the maker's app, do these slowly, waiting ~3 seconds between each, and write down the time:
   * set the whole device to **solid red** (255,0,0), then **solid green**, then **solid blue**, then **white**
   * set **only one zone / one fan** to red (everything else off)
   * set brightness to 50 %, then 100 %
   * turn lighting **off**
4. Stop the capture → File → Save As → `apex3.pcapng` (or `nodepro.pcapng`).
5. Run `python tools/usb_capture/analyse.py apex3.pcapng` and send the file **and** the output.

The analyser shows every message the app sent, groups identical ones, and highlights the bytes that change
when only the colour changes - that's where the colour goes. The driver is then written from these notes and
recorded in `docs/DEVICES.md`.
