# Code signing RigLab

**Why:** unsigned installers get Windows SmartScreen's "Windows protected your PC" box and some antivirus
warnings. A signature proves the file came from you and wasn't changed.

## Which certificate

| Option | Cost (approx.) | Works for you? |
|---|---|---|
| Microsoft Artifact Signing (was "Trusted Signing") | ~US$10/month | Not yet - individuals outside the US/Canada can't sign up. Check again later; it's the cheapest. |
| **OV code-signing certificate** (SSL.com, Certum, Sectigo resellers) | ~A$300-A$700/year | **Yes - recommended.** Validates you as an individual/sole trader (ABN helps). |
| EV certificate | ~A$600-A$1,000+/year | Works, but since 2024 EV no longer skips SmartScreen's reputation check, so it's not worth the extra. |
| Microsoft Store | Free | Microsoft signs Store packages. Only covers the Store version. |

Since June 2023 all of these keep the private key in **hardware** (a USB token or the seller's cloud HSM). For
GitHub Actions you want the **cloud** kind (e.g. SSL.com eSigner, Certum SimplySign, DigiCert KeyLocker), because a
USB token can't be plugged into GitHub's servers.

## Set it up (once you have a certificate)

The build (`installer/build.py`) signs **RigLab.exe, the installer and the uninstaller** whenever one of these is set:

* `SIGN_COMMAND` - a command line with `{file}` where the file goes. Example for SSL.com eSigner CodeSignTool:
  `CodeSignTool.bat sign -username=YOU -password=PASS -totp_secret=SECRET -input_file_path={file} -override`
  (the provider's docs give the exact command).
* or `SIGN_PFX` + `SIGN_PFX_PASSWORD` - an old-style `.pfx` file (only if your provider still gives one).

In GitHub: repo → **Settings → Secrets and variables → Actions → New repository secret**:
* `SIGN_COMMAND` (cloud signing), **or**
* `WINDOWS_CERT_PFX_BASE64` (the .pfx as base64: in PowerShell
  `[Convert]::ToBase64String([IO.File]::ReadAllBytes("cert.pfx")) | Set-Clipboard`) and `WINDOWS_CERT_PASSWORD`.

The Release workflow passes them to the build. Every signature is **timestamped** (DigiCert's free timestamp
server), so signed files stay valid after the certificate expires.

## Check it worked

Right-click `RigLab-Setup-x.y.z.exe` → Properties → **Digital Signatures** tab → your name is listed → Details
says "This digital signature is OK". Do the same for `C:\Program Files\RigLab\RigLab.exe` after installing.

## SmartScreen reputation

Even signed, a brand-new certificate may show "Windows protected your PC" until enough people install it
(usually a few hundred downloads or a few weeks). Tell early users: **More info → Run anyway**. Submitting the
installer to Microsoft (https://www.microsoft.com/wdsi/filesubmission, "software developer") can speed it up, and
also clears false antivirus detections.
