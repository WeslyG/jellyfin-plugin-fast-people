# Fast People maintenance

Keep the Russian and English README files in sync. Preserve the plugin GUID and the per-viewer permission checks. Keep background work bounded. Never commit server addresses, personal media, database exports, tokens, machine paths, build output or ZIP files.

## Build and test

Use Python 3.10+, Docker and the SDK for each row of the [workflow](.github/workflows/build.yml). Run builds sequentially when sharing a checkout. The default is Jellyfin 12.4.0. Set `SERVER=10.11.11` and use SDK 9.0.315 for the older target.

```bash
SERVER=12.4.0
SDK=10.0.405
mkdir -p out
docker run --rm --user "$(id -u):$(id -g)" -e HOME=/tmp -e SERVER="$SERVER" \
  -v "$PWD/src:/src/src" -v "$PWD/tests:/src/tests" \
  -v "$PWD/Directory.Build.props:/src/Directory.Build.props:ro" \
  -v "$PWD/out:/src/out" -w /src "mcr.microsoft.com/dotnet/sdk:$SDK" sh -ec '
    dotnet test tests -c Release -p:JellyfinVersion="$SERVER"
    dotnet publish src -c Release -p:JellyfinVersion="$SERVER" --no-restore -o "out/$SERVER"
  '
python3 scripts/package.py "$SERVER" --snapshot
IMAGE=$(awk -v v="$SERVER" '/server: / { matchVersion = index($0, v) } /image: / && matchVersion {print $2; exit}' .github/workflows/build.yml)
docker pull "$IMAGE"
python3 tests/smoke.py "$SERVER" "$IMAGE"
```

The smoke test creates a disposable server without networking, synthetic media and two users. It checks activation, normal and legacy routes, movie responses, 401/403 and separate favorites. Never point it at a live server. Before adding another target, compare the upstream controller and DTO options and repeat the integration tests.

## Release

1. Set the assembly versions in `Directory.Build.props` and the matching catalog entries. Keep the .NET 9 and .NET 10 catalogs separate. Update both READMEs and add a `## vX.Y.Z` section to `CHANGELOG.md`.
2. Build both targets. For each run `python3 scripts/package.py "$SERVER" --tag vX.Y.Z --update` and repeat the smoke test. Jellyfin uses MD5 for its catalog. Use SHA-256 for review.
3. Scan both public release ZIPs and both DLLs on VirusTotal. Upload only intended public binaries. Wait for completed reports, compare all four SHA-256 values and stop on any detection, missing report or mismatch. Link the reports in the changelog.
4. After review, write `sha256sum out/packages/*.zip out/*/Jellyfin.Plugin.FastPeople.dll > release/SHA256SUMS` in a clean checkout. Verify exactly four entries. Commit source, catalogs, documentation and checksums. Push to main and check both workflow jobs uploaded reviewed artifacts.
5. Tag that commit with `vX.Y.Z` and push the tag. The workflow compares rebuilt bytes against the reviewed hashes and checks catalog URLs and checksums. It publishes both ZIPs and SHA-256 sidecars with the changelog section. Verify the downloads from each catalog against the reviewed files. Never replace a published tag.
