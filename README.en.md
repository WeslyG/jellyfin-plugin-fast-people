# Fast People for Jellyfin

[Русский](README.md) · **English** · [Downloads](https://github.com/WeslyG/jellyfin-plugin-fast-people/releases) · [Changelog and VirusTotal reports](CHANGELOG.md)

[![Build and tests](https://github.com/WeslyG/jellyfin-plugin-fast-people/actions/workflows/build.yml/badge.svg)](https://github.com/WeslyG/jellyfin-plugin-fast-people/actions/workflows/build.yml)

**From 4.2 seconds to 25 ms** for the same actor in a controlled test with a slow metadata provider.

You tap an actor to see what else you've watched them in. Jellyfin already knows their name and which movies they're in. Why does the page take seconds to open? If a portrait or biography is missing, [Jellyfin can wait for an external provider](https://github.com/jellyfin/jellyfin/blob/v12.4/Jellyfin.Api/Controllers/UserLibraryController.cs#L648-L679) during the request.

Fast People returns the saved details for the current viewer immediately. Jellyfin fills in missing information in the background. **Install it once on the server.** Web, mobile and TV clients using the standard endpoints need no changes.

## How long does a request take?

We measured two different people on a live Jellyfin 12.4.0 server before installing the plugin.

| API request | First open | Repeat open |
| --- | ---: | ---: |
| Person A | 3,022 ms | 14 ms |
| Person B | 1,709 ms | 17 ms |

After installation, a **different** person took **25 ms** on first open. Their date of birth appeared in the database later. For a direct comparison we repeated the same request against an isolated copy of the server.

### Controlled test on Jellyfin 12.4.0

We used the same database snapshot, person and `GET /Items/{itemId}` request, with a deliberate four-second connection delay to TMDB.

| Setup | Response time |
| --- | ---: |
| Stock Jellyfin | 4,235 ms |
| With Fast People | **25 ms** |
| After reinstalling Fast People | 26 ms |

The API responded about **169× faster in this test**. Eight subsequent concurrent requests finished in 110 ms total. We observed a single provider connection. Comparing responses for a complete person record and a control movie showed all 49 person fields and all 56 movie fields matched.

These timings cover the API request. Images, search, filmography queries and page rendering have their own costs. Expect little difference for complete records that already load in milliseconds.

## Installation

Choose **one** repository for your server. Both builds were tested in separate Linux containers. Jellyfin 10.11.11 requires a separate .NET 9 DLL. Jellyfin [went directly from 10.11 to 12](https://jellyfin.org/posts/state-of-the-fin-2026-05-24/). Other server versions are untested.

| Jellyfin Server | Fast People | Repository URL |
| --- | --- | --- |
| 12.4.0 | 1.0.0.0 · .NET 10 | `https://raw.githubusercontent.com/WeslyG/jellyfin-plugin-fast-people/main/manifest.json` |
| 10.11.11 | 0.11.1.0 · .NET 9 | `https://raw.githubusercontent.com/WeslyG/jellyfin-plugin-fast-people/main/manifest-10.11.json` |

1. Open **Dashboard → Plugins → Repositories** as an administrator. Add **Fast People** with the URL from the table.
2. Open **Plugins → Catalog**, find **Fast People** and select **Install**.
3. Restart Jellyfin when nobody is streaming. Check the version and status under installed plugins.
4. Open an actor from a movie. Reopen the page later to see any new biography or portrait. Your providers may lack a biography in your language.

### Manual installation and upgrades

Download `FastPeople-Jellyfin-<server version>.zip` and its `.zip.sha256` from [Releases](https://github.com/WeslyG/jellyfin-plugin-fast-people/releases). Compare the SHA-256 using `Get-FileHash .\filename.zip` in PowerShell or run `sha256sum -c filename.zip.sha256` on Linux.

Stop Jellyfin. Extract the single DLL into its own [plugin directory](https://jellyfin.org/docs/general/server/plugins/#manual) and start Jellyfin. For 12.4.0 in the official Docker image, use `/config/plugins/Fast People_1.0.0.0/Jellyfin.Plugin.FastPeople.dll` with a persistent volume for `/config`. Linux packages typically use `/var/lib/jellyfin/plugins`.

When upgrading from 10.11 to 12, remove the older build and change the repository URL. Keep one copy of the DLL. To revert, uninstall the plugin from the dashboard and restart Jellyfin.

## Server behavior

- The filter handles people on `GET /Items/{itemId}` and `GET /Users/{userId}/Items/{itemId}`. Other requests and ambiguous viewer identities fall through to Jellyfin's controller.
- Jellyfin builds the response for each viewer separately. Favorites and permissions stay private to each profile.
- Unlocked records missing a biography or primary image qualify for low-priority refresh after three days. The plugin uses your configured Jellyfin providers and requires no extra keys.
- The server allows one attempt per person every ten minutes and up to 30 attempts per minute across viewers. Tasks are skipped if already queued, in progress or the queue has 32 or more entries.

[Build, test and release](agent.md) · [Source](src) · [Report an issue](https://github.com/WeslyG/jellyfin-plugin-fast-people/issues)
