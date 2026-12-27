# Release procedure (staged; no external publication has occurred)

Proposed public repository: **greekgodenjoyer/wish-atlas-exporter**. Source visibility is for transparency. The repository name, authenticated owner, publication scope and independent source/binary review must be checked immediately before creating anything.

1. Review ONLY this directory's exact files and `source-sha256.txt`. Run tests on synthetic data. In the Git UI use an explicit file list; do not add the parent working directory. Do not copy the previous old Atlas EXE, website, private histories, logs, screenshots, config credentials, or build caches.
2. In a new separate repository, create the audited source commit. The intended tag is `v3.0.0-rc.1`. Confirm that the tag points to the reviewed commit. Do not attach binary to Git commit or use Git LFS.
3. Re-check the separate frozen binary `WishAtlasExport.exe` against `release-manifest.json` and `SHA256SUMS.txt`. The original artifact is not this directory's build candidate.
4. In GitHub Releases create a draft prerelease from `v3.0.0-rc.1` and attach these four reviewed artifacts: original EXE, release-manifest.json, SHA256SUMS.txt, THIRD_PARTY_NOTICES.zip. Use release notes: "Unsigned Windows x64 offline JSON exporter. Native direct game acquisition unavailable/unverified; optional explicit legacy handoff; 50 source/20 package synthetic tests and hidden source GUI check. No automatic upload. See README for limitations and SHA-256."
5. Confirm the draft source commit, release attachment name, bytes, digest and visibility. Publish only upon final authorized approval after independent audit. Verify public source and public Release download hash without any user histories. Never change a published release's bytes silently; use a new release/version.

If using GitHub CLI later, first verify logged-in account and permissions. No credentials belong here. The separate GitHub Release is the transparency path; the website can also mirror the pinned binary while its own publication gate checks matching metadata. Keep both byte-for-byte identical to this receipt.

No standard open-source license has been declared here; don't claim one or add an arbitrary license without ownership/rights confirmation.
