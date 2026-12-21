# sn00py

Merged AltStore-style app repository, refreshed by GitHub Actions every 20 minutes.

## Metadata
- Name: sn00py
- Description: Largest repository for all signers. Automatically updated via GitHub. Assets belong to respective owners.
- Icon: https://qu.ax/x/wL3MZ.png

## Install
1. Create a GitHub repository named `sn00py` and upload these files to its root.
2. In Settings → Actions → General, enable read/write access for workflow permissions.
3. Run Actions → Update sn00py repository → Run workflow.
4. Enable GitHub Pages from `main` / root, or use the raw URL:
   `https://raw.githubusercontent.com/USERNAME/sn00py/main/output/apps.json`

## Details
- Source URLs are in `config/repositories.txt`.
- Supports common AltStore/SideStore/ESign JSON shapes and follows redirects.
- For simple HTML landing pages, attempts to locate linked JSON feeds.
- Failed feeds are skipped and recorded in `output/update-log.json`.
- Apps are deduplicated by normalized app/tweak name rather than bundle ID alone.
- Highest numeric version is chosen for app metadata; unique release downloads are retained.
- The first successful build creates the actual merged feed. The included `apps.json` is an empty starter file.

## Notes
This is best-effort aggregation. Some feeds may be offline, HTML-only, private, malformed, or use unsupported schemas. Similar names can occasionally refer to unrelated apps, and vendor-specific version formats may not sort perfectly. Review the update log and generated output before distributing. Aggregation does not verify third-party IPA safety, ownership, compatibility, or licensing.
