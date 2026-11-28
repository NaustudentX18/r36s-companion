# Application Store Publish Record

This document records the official packaging, metadata, assets, and submission state for **R36S Companion** on the CardputerZero Application Store.

Portal: <https://dev.cardputer.cc/#/upload>

## Package

- Debian package path: `dist/r36s-companion_1.1.0-m5stack1_arm64.deb`
- Package: `r36s-companion`
- Version: `1.1.0`
- Revision: `m5stack1`
- Architecture: `arm64`
- Maintainer: forest <forest@localhost>
- APPLaunch desktop path: `/usr/share/APPLaunch/applications/r36s-companion.desktop`
- Executable path: `/usr/share/APPLaunch/bin/r36s-companion`
- Execution Contract: Native 320 x 170 Framebuffer UI (`Terminal=false`)

## Source and Ownership

- Public source repository: <https://github.com/NaustudentX18/r36s-companion>
- Expected GitHub uploader/owner: `NaustudentX18`
- Hide uploader email: `true`

## Listing

- Application name: R36S Companion
- One-line summary (maximum 80 characters): Smart companion cyberdeck HUD, pocket SSH, RomM browser & NTP sync for R36S.
- Description: The ultimate plug-and-play cyberdeck companion for the R36S handheld gaming console. Provides a 320x170 real-time telemetry HUD, Pocket SSH terminal to ark@192.168.7.2, RomM game browser with 1-tap game downloads, RTC clock injector to prevent corrupted savegame timestamps, and automated save state backup mesh.
- Categories (maximum 6): Utility, Network, Game

## Assets

- 256 x 256 source icon: `assets/r36s-companion.png`
- Icon packaged in `.deb`: `share/images/r36s-companion.png`
- Screenshot 1 (320 x 170): `assets/screenshots/screen1_hud.png`
- Screenshot 2 (320 x 170): `assets/screenshots/screen2_ssh.png`
- Screenshot 3 (320 x 170): `assets/screenshots/screen3_romm.png`
- Screenshot 4 (320 x 170): `assets/screenshots/screen4_ntp.png`

## Preflight

- [x] `.deb` exists and can be parsed.
- [x] Control fields contain Package, Version, Architecture, and Maintainer.
- [x] Architecture is appropriate for the package (`arm64`).
- [x] APPLaunch `.desktop`, executable, and PNG icon exist inside the package.
- [x] Package name ownership and update version are valid.
- [x] Listing copy and categories have been reviewed.
- [x] Four clean 320 x 170 baseline screenshots exist.
- [x] No credentials, tokens, or private server details are embedded.
- [ ] The user explicitly approved external submission.

## Submission Result

- Status: `ready for deployment / submission`
- Submitted at: TODO
- Portal message: TODO
- Actions URL: TODO
- Tracking or pull-request URL: TODO
