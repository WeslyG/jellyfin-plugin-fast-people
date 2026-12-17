"""Smoke-test a release ZIP on a disposable, offline Jellyfin server (Python 3.10+)."""

import argparse
import hashlib
import json
import secrets
import subprocess
import tempfile
import time
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DLL = "Jellyfin.Plugin.FastPeople.dll"
MANIFESTS = {"10.11.11": "manifest-10.11.json", "12.4.0": "manifest.json"}


def docker(*args, data=None, timeout=30):
    result = subprocess.run(
        ["docker", *args], input=data, stdout=subprocess.PIPE, check=True, timeout=timeout
    )
    return result.stdout.decode().rstrip()


def package(version):
    entry, = json.loads((ROOT / MANIFESTS[version]).read_text(encoding="utf-8"))
    release = entry["versions"][0]
    assert release["targetAbi"] == version + ".0"
    archive = ROOT / "out" / "packages" / ("FastPeople-Jellyfin-" + version + ".zip")
    assert release["sourceUrl"].endswith("/" + archive.name)
    checksum = (archive.parent / (archive.name + ".sha256")).read_text().split()[0]
    assert hashlib.sha256(archive.read_bytes()).hexdigest() == checksum
    with zipfile.ZipFile(archive) as z:
        assert z.namelist() == [DLL]
        return release["version"], z.read(DLL)


def exercise(cid, version, plugin_version):
    def inside(*args, data=None):
        return docker("exec", "-i", cid, *args, data=data)

    def api(path, token="", body=None, expected=200):
        auth = 'MediaBrowser Client="Smoke", Device="Test", DeviceId="fixture", Version="1"'
        if token:
            auth += f', Token="{token}"'
        config = ["header = " + json.dumps("Authorization: " + auth)]
        if body is not None:
            config += ['header = "Content-Type: application/json"', "data = " + json.dumps(json.dumps(body))]
        output = inside("curl", "-s", "--max-time", "15", "-K", "-", "-w", "\\n%{http_code}",
                        "http://127.0.0.1:8096/" + path, data="\n".join(config).encode())
        raw, status = output.rsplit("\n", 1)
        assert int(status) == expected, (path.split("?")[0], status, expected)
        return json.loads(raw) if status == "200" and raw else None

    for _ in range(50):
        try:
            info = api("System/Info/Public")
            if not info or not info.get("Version"):
                time.sleep(0.5)
                continue
            break
        except (subprocess.CalledProcessError, AssertionError):
            if docker("inspect", "--format", "{{.State.Running}}", cid) != "true":
                raise RuntimeError("Jellyfin exited. Check the image architecture and entry point.")
            time.sleep(0.5)
    else:
        raise RuntimeError("Jellyfin did not start")
    assert info["Version"] == version and not info["StartupWizardCompleted"]

    def login(name, route):
        password = secrets.token_urlsafe(24)
        api(route, admin, {"Name": name, "Password": password}, 204 if route == "Startup/User" else 200)
        if route == "Startup/User":
            api("Startup/Complete", body={}, expected=204)
        session = api("Users/AuthenticateByName", body={"Username": name, "Pw": password})
        return session["AccessToken"], session["User"]["Id"]

    admin = ""
    api("Startup/User")
    admin, owner = login("FixtureAdmin", "Startup/User")
    plugin = next(p for p in api("Plugins", admin) if p["Name"] == "Fast People")
    assert plugin["Version"] == plugin_version and plugin["Status"] == "Active", plugin["Status"]
    print(version, plugin_version, "Active", flush=True)
    inside("mkdir", "-p", "/tmp/movies")
    inside("/usr/lib/jellyfin-ffmpeg/ffmpeg", "-v", "error", "-f", "lavfi", "-i",
           "color=size=64x64:duration=1", "-c:v", "mpeg4", "/tmp/movies/Fixture.mp4")
    inside("sh", "-c", "cat > /tmp/movies/Fixture.nfo",
           data=b"<movie><title>Fixture</title><actor><name>Test Actor</name></actor></movie>")
    api("Library/VirtualFolders?name=Demo&collectionType=movies&paths=%2Ftmp%2Fmovies&refreshLibrary=true",
        admin, {}, 204)
    for _ in range(35):
        items = api("Items?Recursive=true&IncludeItemTypes=Movie&Fields=People", admin)["Items"]
        if items and items[0].get("People"):
            break
        time.sleep(0.5)
    else:
        raise RuntimeError("Fixture actor missing")

    movie = api("Items/" + items[0]["Id"], admin)
    assert movie["Type"] == "Movie"
    actor = next(p for p in movie["People"] if p["Name"] == "Test Actor")
    route = "Items/" + actor["Id"]
    viewer, user_id = login("FixtureViewer", "Users/New")
    api(route, expected=401)
    api(route + "?userId=" + owner, viewer, expected=403)
    for path in (route, "Users/" + user_id + "/" + route):
        card = api(path, viewer)
        assert card["Type"] == "Person" and card["Id"] == actor["Id"]
        assert card["MovieCount"] == 1 and not card.get("CanDelete")
    api("Users/" + user_id + "/FavoriteItems/" + actor["Id"], viewer, {})
    assert api(route, viewer)["UserData"]["IsFavorite"]
    assert not api(route, admin)["UserData"]["IsFavorite"]
    print("OK: movie, person, legacy route, 401/403 and separate favorites")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("version", choices=MANIFESTS)
    parser.add_argument("image", help="Local official Jellyfin image tag or ID")
    args = parser.parse_args()
    plugin_version, binary = package(args.version)
    cid = docker("create", "--pull=never", "--network=none", "--no-healthcheck", "--cpus=2",
                 "--memory=2g", "--pids-limit=256", "--entrypoint=/bin/sh", args.image, "-c",
                 "mkdir -p /config/plugins/FastPeople && "
                 f"cp /tmp/candidate.dll /config/plugins/FastPeople/{DLL} && exec /jellyfin/jellyfin")
    try:
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / DLL
            path.write_bytes(binary)
            docker("cp", str(path), cid + ":/tmp/candidate.dll")
        docker("start", cid)
        exercise(cid, args.version, plugin_version)
    finally:
        docker("rm", "-f", "-v", cid)


if __name__ == "__main__":
    main()
