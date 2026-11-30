# Email to PawnIO's author (asking to bundle the installer)

**To:** admin@namazso.eu
**Subject:** Permission to bundle the signed PawnIO installer with RigLab

Hi,

I'm Eden, a solo developer in Australia. I'm making RigLab, a Windows app for PC health, fan control and RGB
lighting (https://github.com/edenmichaels/riglab). It will be sold, with a free version. RigLab uses
LibreHardwareMonitor and OpenRGB, which both need PawnIO, so PawnIO matters a lot to it - thank you for it.

I'd like the RigLab installer to include the official signed `PawnIO_setup.exe` (2.2.0, unchanged) and run it with
`-install -silent`, so people don't have to install a second thing themselves. RigLab would:

* ask first ("Install the sensor driver?"), with PawnIO named and credited, and a link to pawnio.eu
* never reinstall or downgrade an existing PawnIO, and on uninstall only offer to remove it if RigLab installed it
  (default: keep)
* include the GPL-2.0 licence and a link to the source, and never modify the installer or the driver
* never talk to PawnIO directly - only LibreHardwareMonitor and OpenRGB do

The PawnIO.Setup repository doesn't state a licence for the installer, so I didn't want to assume. Is bundling it
like this OK with you? If you'd rather I took a commercial licence, or if you have any conditions (wording,
credits, a specific version, a fee), I'm happy to follow them.

Until I hear back, the RigLab installer downloads `PawnIO_setup.exe` from your GitHub releases at install time.

Thanks very much,
Eden
[your email / website]
