# Wish Atlas Export 3.0.0 RC — Windows x64

This is the source and audited build recipe for the **separate offline exporter**, not the Wish Atlas website, game or downloader.

### What works today
* Convert a user-selected existing Wish Atlas / UIGF JSON history into a normalized export and save it to a **new** file (or explicitly copy it for the user).
* Optional bridge for someone who already has a trusted older Atlas program. The user selects their own executable, explicitly confirms launching it, and performs sync in that program. The exporter does **not** bundle or silently start the old program. Reading the local JSON result also takes a separate explicit consent. This route is experimental: the old program's live game connectivity, its safety, and direct HoYoverse history acquisition have **not** been verified in this RC.
* An offline mock demonstrates pagination/deduplication with clearly marked synthetic wishes. It never produces or mixes real history.

**No direct live Genshin acquisition has been validated.** If neither an authorized legacy application nor a valid local JSON exists, this release cannot get history from an empty game profile. See [HELPER_FLOW_RU.md](HELPER_FLOW_RU.md) for precise Russian steps and limitations.

### Privacy and data flow
The supplied Python exporter reads only explicit user-selected JSON/results. The experimental bridge launches only the user's chosen executable after consent; its network activity belongs to that independently supplied app, not this exporter. The exporter itself contains no telemetry, embedded game credentials or native direct game API client; no automatic upload or server request. A normalized export contains wish UID, wish IDs, names, dates, rarity and banner identifiers needed for analysis; it can contain personal game history. Keep it private. A website import or cloud sync is a separate deliberate action, governed by that site's privacy controls. Do not use a JSON or executable from an untrusted source, do not paste authentication links/tokens, and never disable Windows protections to run this tool.

### Download verification
Use **GitHub Releases** for the portable binary, never binaries committed into Git history. Match the version, file size and SHA-256 in the published manifest and `SHA256SUMS.txt`. Windows PowerShell: `Get-FileHash -Algorithm SHA256 .\WishAtlasExport.exe`. It is **unsigned**. A digest identifies the expected downloadable bytes, not publisher identity or proof of harmlessness. If Windows warns or blocks it, keep protections enabled; you can inspect and build the source instead. No installer or administrator privileges required.

### Build yourself (Windows x64)
* Exact build runtime: CPython x64 3.12.10 with Tkinter. Build-only dependencies are in `requirements-build.txt`. In a fresh virtual environment, explicitly install them: `python -m pip install -r requirements-build.txt`. For this source tree, `build.cmd` runs the three synthetic unit suites, then the pinned PyInstaller single-file build and packaged tests. Optional `python -B check_hidden_gui.py` exercises source GUI with fixtures only; no game, real legacy app or user history.
* Build command: `python -m PyInstaller --noconfirm --onefile --windowed --noupx --name WishAtlasExport --distpath . --workpath _build --specpath _build-spec wish_atlas_export.py`.
* This is a repeatable build recipe, not a claim of byte-for-byte reproducibility across Windows builds/toolchains. Verify the pinned distributed binary's digest separately; a rebuild may differ even with the same source. The public CI builds a fresh unsigned candidate and publishes only a temporary workflow artifact for comparison, never a release automatically.
* See `release-manifest.json` for exact original RC hash and tests. Tests are synthetic; no working live-game API is claimed.

### Source availability
Code and build inputs are supplied so any visitor can inspect what the helper does. No extra redistribution license is asserted in this draft. See THIRD_PARTY_NOTICES.txt and the separate THIRD_PARTY_NOTICES.zip Release attachment for exact bundled/build dependency notices. Python/PyInstaller and bundled components retain their individual upstream license terms; no artwork, website code, game files, user histories, credentials, legacy app or third-party proprietary binary source is included. This is an independent unofficial tool, not affiliated with HoYoverse.

[Русская инструкция по экспорту](HELPER_FLOW_RU.md)
