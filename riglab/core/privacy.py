"""Everything in RigLab that can use the internet - shown in Settings → About and docs/PRIVACY-INTERNET.md.
Each one only runs when the user clicks something, or when they turned the setting on. No ads, no tracking,
no analytics. (tests/test_launch.py checks that every web address in the code is on this list.)"""

INTERNET_USES = [
    # (what, when, what is sent, where)
    ("Internet speed test", "When you click Start on Speed Test", "Test data only (no personal info)",
     "speed.cloudflare.com, ping to 1.1.1.1"),
    ("Sensor reader download (LibreHardwareMonitor)", "When you click Install in RigLab setup, if it's missing",
     "A normal download request", "api.github.com, github.com, nightly.link"),
    ("Sensor driver (PawnIO)", "While RigLab installs (if ticked), or when you click Install the sensor driver - "
     "only if its installer isn't already in RigLab's folder", "A normal download request",
     "github.com (PawnIO's official releases)"),
    ("Frame-time tool (PresentMon)", "When you start a GPU validation run that needs it", "A normal download request",
     "api.github.com, github.com"),
    ("Graphics driver check", "When you open Graphics Tuning setup", "Your graphics card model, to look up its driver",
     "nvidia.com / geforce.com / amd.com / intel.com"),
    ("Crash analysis symbols", "When you click Analyse on a crash", "Names of Windows files in the crash (no personal data)",
     "msdl.microsoft.com"),
    ("Tool installs via winget", "Only when you click an Install button", "A normal winget install", "Microsoft's winget"),
    ("Licence activation, trial, restore, re-check", "When you click a Plan & licence button, and a quiet re-check about "
     "once a week if you have a subscription", "Your licence key or email, a one-way code for this PC, the PC's name",
     "RigLab licence server (riglab-licences on Cloudflare workers.dev)"),
    ("Buying and billing", "When you click Get Pro, Buy Lifetime or Billing", "Opens Stripe's secure checkout in your browser",
     "checkout.stripe.com, billing.stripe.com"),
    ("Update check", "Only if you turn on 'Check for updates' (off by default), or click Check now",
     "Nothing about you - it just downloads the latest version number", "github.com"),
    ("Crash reports", "Only if you turn on 'Send crash reports' (off by default)",
     "RigLab's version, Windows version and the error - user names and PC names are removed", "RigLab licence server"),
    ("Send feedback", "When you click Send in Send feedback", "Your message, and diagnostic info only if you tick the box",
     "RigLab licence server, or your email app"),
    ("RigLab Assistant (AI chat)", "Only when you send a chat message, after you agreed on the first-use screen",
     "Your PC's parts, readings, crash codes, Health Check results and your message - names, PC name, e-mails, serial "
     "numbers, network addresses and paths with your name are removed first ('See what's sent' shows it)",
     "RigLab licence server, which passes it to Anthropic's Claude AI (only counts and timings are kept)"),
    ("Assistant chats left this month", "When the chat opens", "A one-way code for this PC (and your licence, if you have one)",
     "RigLab licence server"),
    ("Health check 'online' tests", "When a check needs Windows Update or Defender", "Windows asks Microsoft, as it normally does",
     "Microsoft"),
]
