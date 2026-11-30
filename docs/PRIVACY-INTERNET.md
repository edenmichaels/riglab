# What in RigLab uses the internet

RigLab works offline. Nothing below runs unless you click it or turn it on. No ads, no tracking, no analytics.
The same list is in the app: **Settings → General → About → What uses the internet**
(source: `riglab/core/privacy.py`; a test checks every web address in the code is on it).

| What | When | What is sent | Where |
|---|---|---|---|
| Internet speed test | When you click Start on Speed Test | Test data only | speed.cloudflare.com, ping to 1.1.1.1 |
| Sensor reader download (LibreHardwareMonitor) | When you click Install in RigLab setup, if it's missing | A normal download request | api.github.com, github.com, nightly.link |
| Sensor driver (PawnIO) | While RigLab installs (if ticked) or when you click Install the sensor driver - only if its installer isn't already in RigLab's folder | A normal download request | github.com (PawnIO's official releases) |
| Frame-time tool (PresentMon) | When a GPU validation run needs it | A normal download request | api.github.com, github.com |
| Graphics driver check | When you open Graphics Tuning setup | Your graphics card model | nvidia.com / geforce.com / amd.com / intel.com |
| Crash analysis symbols | When you click Analyse on a crash | Names of Windows files in the crash | msdl.microsoft.com |
| Tool installs via winget | Only when you click an Install button | A normal winget install | Microsoft winget |
| Licence activation, trial, restore, weekly re-check | Plan & licence buttons; re-check weekly only with a subscription | Licence key or email, a one-way PC code, the PC's name | RigLab licence server |
| Buying and billing | Get Pro / Buy Lifetime / Billing | Opens Stripe checkout in your browser | checkout.stripe.com, billing.stripe.com |
| Update check | Only if "Check for updates" is on (off by default), or Check now | Nothing about you | github.com |
| Crash reports | Only if "Send crash reports" is on (off by default) | Version, Windows version, the error (names removed) | RigLab licence server |
| Send feedback | When you click Send | Your message (+ diagnostic info only if ticked) | RigLab licence server or your email app |
| Health check online tests | When a check needs Windows Update or Defender | Windows asks Microsoft as usual | Microsoft |

The lighting service (OpenRGB) that comes with RigLab only listens on 127.0.0.1 (this PC). The RigLab installer
adds a Windows Firewall rule that blocks any other computer from reaching it, so it never asks for network access.
