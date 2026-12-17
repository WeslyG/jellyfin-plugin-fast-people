"""Build a deterministic Jellyfin archive and verify the matching catalog entry."""

import argparse
import hashlib
import json
import re
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DLL = "Jellyfin.Plugin.FastPeople.dll"
CATALOGS = {"10.11.11": "manifest-10.11.json", "12.4.0": "manifest.json"}
RELEASES = "https://github.com/WeslyG/jellyfin-plugin-fast-people/releases/download"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("version", choices=CATALOGS, help="Jellyfin Server version")
    parser.add_argument("--tag", help="Require this release tag")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--update", action="store_true", help="Write checksum and URL for a new tag")
    mode.add_argument("--snapshot", action="store_true", help="Build a local test ZIP without updating the catalog")
    args = parser.parse_args()
    if args.update and not args.tag:
        parser.error("--update requires --tag")
    if args.tag and (args.snapshot or not re.fullmatch(r"v\d+\.\d+\.\d+", args.tag)):
        parser.error("Use a vX.Y.Z release tag without --snapshot")

    version = args.version
    manifest = ROOT / CATALOGS[version]
    entry, = json.loads(manifest.read_text(encoding="utf-8"))
    release = entry["versions"][0]
    if release["targetAbi"] != version + ".0":
        raise SystemExit("Jellyfin ABI mismatch")
    src = ROOT / "out" / version
    deps, = src.glob("*.deps.json")
    project = json.loads(deps.read_text(encoding="utf-8"))
    package = DLL.removesuffix(".dll") + "/" + release["version"]
    if package not in project["libraries"]:
        raise SystemExit(f"Plugin version mismatch, expected {package}")
    runtime = project["runtimeTarget"]["name"]
    if runtime != {"12.4.0": ".NETCoreApp,Version=v10.0", "10.11.11": ".NETCoreApp,Version=v9.0"}[version]:
        raise SystemExit(f"Unexpected runtime {runtime}")
    plugin_id = entry["guid"]
    if f'new("{plugin_id}")' not in (ROOT / "src" / "Plugin.cs").read_text(encoding="utf-8"):
        raise SystemExit("Plugin GUID mismatch")

    out = ROOT / "out" / "packages"
    out.mkdir(exist_ok=True, parents=True)
    archive = out / f"FastPeople-Jellyfin-{version}.zip"
    # No file paths, filesystem attributes or build timestamps from the runner.
    info = zipfile.ZipInfo(DLL, date_time=(1980, 1, 1, 0, 0, 0))
    info.create_system = 3
    info.external_attr = 0o100644 << 16
    with zipfile.ZipFile(archive, "w") as dest:
        dest.writestr(info, (src / DLL).read_bytes())
    data = archive.read_bytes()
    md5 = hashlib.md5(data, usedforsecurity=False).hexdigest()  # Required by the Jellyfin catalog.
    sha = hashlib.sha256(data).hexdigest()
    print(archive.name, sha)
    if args.update:
        release.update(sourceUrl=f"{RELEASES}/{args.tag}/{archive.name}", checksum=md5)
        manifest.write_text(json.dumps([entry], indent=2, ensure_ascii=False) + "\n",
                            encoding="utf-8", newline="\n")
    (out / (archive.name + ".sha256")).write_text(f"{sha}  {archive.name}\n", encoding="ascii", newline="\n")
    if args.snapshot:
        return
    if md5 != release["checksum"]:
        raise SystemExit("Archive differs from catalog. Review the build and prepare a new release.")
    if args.tag and release["sourceUrl"] != f"{RELEASES}/{args.tag}/{archive.name}":
        raise SystemExit("Release tag differs from catalog")
    (out / manifest.name).write_bytes(manifest.read_bytes())


if __name__ == "__main__":
    main()
