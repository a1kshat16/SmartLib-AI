# Mobile access (Android and iPhone)

## Start on the laptop
1. Run setup.ps1 first if this is a fresh extracted folder.
2. Connect the laptop and phone to the same trusted private Wi-Fi.
3. Stop any existing SmartLib process with Ctrl+C.
4. Run `.\start.ps1 -Mobile`. Use the displayed LAN URL, not localhost, on both devices.
5. Open /login and use either account, then enter its Mailpit OTP. The appropriate dashboard opens automatically. Use /register for new student accounts.
6. For institution-managed use, provide a trusted HTTPS key/certificate with a matching IP SAN. See the HTTPS example in README.md. The launcher binds only the selected private IPv4, not all interfaces, and uses the same URL in email links. External SMTP and cloud AI are disabled in mobile HTTP demo mode.

## Scan a page
- From the user portal open AI Study Studio → Scan a page.
- Tap Take photo to invoke the supporting browser/OS camera picker with a preference for the rear camera. A native picker can work in an HTTP context; if capture is unavailable, use the phone's camera app and Upload photo. Live camera preview requires a secure origin.
- Fit a single legible textbook page into the image; avoid two-page spreads and glare.
- Confirm the single-page checkbox and tap Analyze single page.
- Review summary, Q&A, key points and extracted text; Ask this page starts page-scoped chat. The server still needs OCR and a model.
- The browser resizes large photos and encodes them as JPEG. If your device gives an unsupported file, export a JPEG first.

## Validate
- Phone browser width 320–430 px: login forms, dashboards and navigation menus should fit; wide data tables may scroll horizontally inside their own containers.
- Test separate admin/student accounts and role restrictions.
- Test native photo selection; review the submitted photograph on the preview before analysis.
- Test actual model and camera on your phone. Browser automation can verify the file-picker interface and mocked upload flow but cannot verify every handset's native camera integration.
- On trusted HTTPS, test live preview and camera permission.
- Test email verification/reset on the phone with the proper active URL. The demo inbox remains laptop-only.
- For real users: use trusted HTTPS, approved credentials and deployment security, not demo HTTP; do not port-forward the laptop or expose the service publicly.

The phone is a browser client and must remain connected to the laptop or a properly deployed backend. No separate phone-side Python/Docker/Ollama installation is needed.
