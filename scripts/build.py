#!/usr/bin/env python3
import json, re, html, hashlib, sys
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.parse import urljoin
from datetime import datetime, timezone
from html.parser import HTMLParser

ROOT = Path(__file__).resolve().parents[1]
MAX_BYTES = 100 * 1024 * 1024
UA = "sn00pyUFX/1.0"

def txt(v):
    return html.unescape(str(v)).strip() if isinstance(v, (str, int, float)) else ""

def first(d, *keys):
    if isinstance(d, dict):
        for k in keys:
            if d.get(k) not in (None, ""): return d[k]
    return None

def parse(raw):
    s = raw.decode("utf-8-sig", "replace").strip()
    s = re.sub(r'^\s*(?:window\.)?[A-Za-z_$][\w$]*\s*=\s*', '', s).rstrip(" ;")
    return json.loads(s)

def fetch(url):
    req = Request(url, headers={"User-Agent": UA, "Accept": "application/json,text/html,*/*"})
    with urlopen(req, timeout=22) as r:
        raw, final = r.read(MAX_BYTES + 1), r.geturl()
    if len(raw) > MAX_BYTES: raise ValueError("response exceeds size limit")
    try: return parse(raw), final
    except Exception:
        page = raw.decode("utf-8", "replace")
        links = re.findall(r"""(?:href|src)\s*=\s*["']([^"']+\.json(?:\?[^"']*)?)["']""", page, re.I)
        for link in links[:8]:
            try:
                with urlopen(Request(urljoin(final, html.unescape(link)), headers={"User-Agent": UA}), timeout=15) as r:
                    return parse(r.read(MAX_BYTES + 1)), r.geturl()
            except Exception: pass
        raise ValueError("not a supported JSON feed")

def entries(payload):
    if isinstance(payload, list): return payload
    if isinstance(payload, dict):
        for k in ("apps", "applications", "items", "ipa", "data"):
            v = payload.get(k)
            if isinstance(v, list): return v
            if isinstance(v, dict):
                for n in ("apps", "applications", "items"):
                    if isinstance(v.get(n), list): return v[n]
    return []

def identity(name):
    s = name.lower()
    s = re.sub(r'\b(?:v(?:ersion)?\s*)?\d+(?:\.\d+){1,4}(?:[-+][\w.-]+)?\b', ' ', s)
    s = re.sub(r'\[[^\]]*(?:ipa|trollstore|esign|sidestore|altstore|signed|unsigned)[^\]]*\]', ' ', s)
    s = re.sub(r'\b(?:trollstore|esign|sidestore|altstore|signed|unsigned|ipa)\b', ' ', s)
    return ' '.join(re.sub(r'[^a-z0-9]+', ' ', s).split())

def vkey(v):
    nums = re.findall(r'\d+', txt(v))
    return tuple(int(x) for x in nums[:8]) if nums else (0,)

def normalize(raw, source, final):
    if not isinstance(raw, dict): return None
    name = txt(first(raw, "name", "title", "appName", "app_name", "label"))
    if not name: return None
    developer = txt(first(raw, "developerName", "developer", "author", "artist")) or "Unknown"
    desc = txt(first(raw, "localizedDescription", "description", "subtitle", "summary"))
    icon = first(raw, "iconURL", "icon_url", "icon", "thumbnail", "image")
    if isinstance(icon, dict): icon = first(icon, "url", "src")
    icon = txt(icon)
    if icon and not icon.startswith(("http://", "https://")): icon = urljoin(final, icon)
    rawvers = raw.get("versions")
    versions = rawvers if isinstance(rawvers, list) else [raw]
    cleanvers = []
    for item in versions:
        if not isinstance(item, dict): continue
        ver = txt(first(item, "version", "versionNumber", "version_name", "shortVersion", "tag_name")) or "0"
        url = first(item, "downloadURL", "downloadUrl", "download_url", "ipa", "ipa_url", "url", "assetURL")
        if isinstance(url, dict): url = first(url, "url", "href")
        url = txt(url)
        if not url: continue
        if not url.startswith(("http://", "https://")): url = urljoin(final, url)
        out = {"version": ver, "downloadURL": url}
        for key, aliases in {
            "buildVersion": ("buildVersion", "build", "build_number", "versionCode"),
            "minOSVersion": ("minOSVersion", "min_os", "minimumOSVersion"),
            "date": ("date", "publishedAt", "releaseDate", "created_at")
        }.items():
            val = txt(first(item, *aliases))
            if val: out[key] = val
        if isinstance(item.get("size"), (int, float)): out["size"] = item["size"]
        cleanvers.append(out)
    if not cleanvers: return None
    bundle = txt(first(raw, "bundleIdentifier", "bundle_id", "bundleId", "identifier", "packageName"))
    if not bundle: bundle = "sn00py.unknown." + hashlib.sha1((source+name).encode()).hexdigest()[:12]
    app = {"name": name, "bundleIdentifier": bundle, "developerName": developer,
           "localizedDescription": desc,
           "versions": sorted(cleanvers, key=lambda x: vkey(x["version"]), reverse=True),
           "_identity": identity(name), "_source": source}
    if icon: app["iconURL"] = icon
    tint = txt(first(raw, "tintColor", "tint_color"))
    if tint: app["tintColor"] = tint
    shots = first(raw, "screenshotURLs", "screenshots", "screenshot_urls")
    if isinstance(shots, list):
        app["screenshotURLs"] = [urljoin(final, txt(x)) for x in shots if txt(x)]
    return app

def flatten(found):
    """One entry per unique download URL, so every build is listed."""
    seen = {}
    for app in found:
        for v in app["versions"]:
            url = v["downloadURL"]
            if url in seen: continue
            entry = {k: app[k] for k in ("name", "bundleIdentifier", "developerName", "iconURL", "tintColor") if k in app}
            entry["localizedDescription"] = app.get("localizedDescription", "")[:300]
            entry["version"] = v["version"]
            entry["downloadURL"] = url
            entry["size"] = v.get("size", 0)
            if v.get("date"): entry["versionDate"] = v["date"]
            entry["versions"] = [v]
            seen[url] = entry
    return sorted(seen.values(), key=lambda a: a["name"].casefold())

def main():
    urls = [x.strip() for x in (ROOT/"config/repositories.txt").read_text().splitlines() if x.strip() and not x.startswith("#")]
    found, ok, failed = [], [], []
    for i, url in enumerate(urls, 1):
        try:
            payload, final = fetch(url)
            count = 0
            for raw in entries(payload):
                app = normalize(raw, url, final)
                if app: found.append(app); count += 1
            ok.append({"url": url, "resolved": final, "apps": count})
            print("[OK] %d/%d %s: %d apps" % (i, len(urls), url, count))
        except Exception as e:
            failed.append({"url": url, "error": str(e)[:200]})
            print("[SKIP] %d/%d %s: %s" % (i, len(urls), url, e))
    if not found:
        print("No compatible apps fetched; refusing to overwrite existing apps.json.")
        return 2
    flat = flatten(found)  # before merging, which edits the grouped records
    groups = {}
    for app in found: groups.setdefault((app["bundleIdentifier"].lower(), app["_identity"]), []).append(app)
    merged = []
    for key, group in groups.items():
        def score(a):
            top = max((vkey(v["version"]) for v in a["versions"]), default=(0,))
            complete = sum(bool(a.get(k)) for k in ("iconURL", "localizedDescription"))
            return top, complete, len(a["versions"])
        winner = dict(max(group, key=score))
        # Keep all unique releases, but the app-level metadata comes from the newest record.
        by_url = {}
        for app in group:
            for v in app["versions"]: by_url.setdefault(v["downloadURL"], v)
        winner["versions"] = sorted(by_url.values(), key=lambda x: vkey(x["version"]), reverse=True)
        winner.pop("_identity", None); winner.pop("_source", None)
        merged.append(winner)
    merged.sort(key=lambda a: a["name"].casefold())
    output = {"name":"sn00py",
      "description":"Largest repository for all signers. Automatically updated via GitHub. Assets belong to respective owners.",
      "iconURL":"https://qu.ax/x/wL3MZ.png", "apps":merged}
    def save(filename, apps):
        data = json.dumps(dict(output, apps=apps), ensure_ascii=False, separators=(",", ":")) + "\n"
        size = len(data.encode("utf-8", "replace"))
        if size > 95 * 1024 * 1024:  # GitHub rejects files over 100 MB
            raise SystemExit("%s is %d MB, too large for GitHub" % (filename, size // 2**20))
        (ROOT/"output"/filename).write_text(data, encoding="utf-8", errors="replace")
    save("apps.json", flat)            # every build
    save("apps-grouped.json", merged)  # one entry per app, with version history
    log = {"updatedAt":datetime.now(timezone.utc).isoformat(), "sourcesTotal":len(urls),
      "sourcesSucceeded":len(ok), "sourcesFailed":len(failed), "appsFetched":len(found),
      "appsPublished":len(flat), "appsGrouped":len(merged), "duplicateGroups":sum(len(g)>1 for g in groups.values()),
      "successfulSources":ok, "failedSources":failed}
    (ROOT/"output/update-log.json").write_text(json.dumps(log, ensure_ascii=False, indent=2)+"\n")
    print("Published %d builds (%d grouped apps) from %d/%d sources." % (len(flat), len(merged), len(ok), len(urls)))
    return 0

if __name__ == "__main__": sys.exit(main())
