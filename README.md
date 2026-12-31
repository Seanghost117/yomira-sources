# Yomira Sources

Community-maintained Source Definitions and Source Packs for the Yomira iOS app.
Sources are **not bundled with the app** — users add them manually or point the app to this repository.

## App Links

Repository index:

```text
https://raw.githubusercontent.com/Seanghost117/yomira-sources/main/repository.json
```

Canary repository index for the EverythingMoe priority refresh:

```text
https://raw.githubusercontent.com/Seanghost117/yomira-sources/main/repository-canary.json
```

The canary index follows stable when there is no newer preview.
Keep your existing repository and update the packs you use. Each source
shows its own status, so you never need to install a separate recovery pack.
Update the app before removing any older packs to preserve saved source choices.

- **Verify** means the site may require a browser check on this device.
- **Limited** means some chapters work and others may be unavailable.
- **Retesting** means the site recently responded and still needs more checks.
- **Offline** keeps the source identity available for migration. Choose a
  replacement from your library and review the chapter mapping.

A repository refresh does not synchronize databases or restore deleted data.

Internal reader beta candidate: see [release notes and acceptance status](releases/2026.09.07.1/README.md).
`repository-beta.json` uses a separate repository identity and versioned pack
paths. It delivers only the 23-source `yomira-reader-beta` pack in the canary channel.
Device acceptance for the internal beta remains separate.

Use the repository index for updates. Expanded is retired from discovery.
The last [versioned Expanded manifest](releases/2026.10.17.1/keiyoushi-core-expanded/source-pack.json)
remains available for recovery. Keep existing installations and reading data
until any titles still using those IDs have been migrated.

Curated Source Pack:

```text
https://raw.githubusercontent.com/Seanghost117/yomira-sources/main/packs/yomira-curated/source-pack.json
```

NSFW Source Pack:

```text
https://raw.githubusercontent.com/Seanghost117/yomira-sources/main/packs/yomira-nsfw/source-pack.json
```

Novels Source Pack:

```text
https://raw.githubusercontent.com/Seanghost117/yomira-sources/main/packs/yomira-novels/source-pack.json
```

## Structure

```
extensions/
  bases/          # Shared base configs (madara_base, listupd_base)
  sources/        # Individual site configs
  source-master/  # Curated pack inputs
  packs/          # App-installable Source Pack artifacts
```

## Current Packs

- **Manga, Manhwa & Manhua** includes 129 comic sources, including mixed catalogs.
- **NSFW** includes 65 sites dedicated to explicit comics or hentai.
- **Novels** includes 10 text sources, including Chikari Novel.

Of these 204 entries, 138 passed reader checks. The other 66 carry status labels.
The placement list lives in `source-master/catalog-placement.json`. Reader contracts
cover verified definitions. Import validation covers every definition.

## Adding a Source

1. Fork this repo.
2. Copy an existing config from `sources/` as a template
3. If the site uses the Madara WordPress theme, use `"extends": "madara"` — you only need to provide `id`, `name`, `base_url`, and any overrides
4. Open a PR with your new file

## Source Definition Contracts

Curated sources can declare a backward-compatible `capabilities` object for
search, browse listings, detail, chapter, page, filter, pagination, content
output, and Browser Verification support. Existing definitions without this
object continue to use runtime inference.

Source Repository pull requests run structure, checksum, App Store lane, and
version-bump checks without private-repository access. The Yomira monorepo runs
app-import and static capability checks against pinned source/tool revisions.
Bounded live contracts run there on a schedule or by manual workflow dispatch.
Browser Verification is reported as a separate expected recovery state rather
than selector failure.

## Schema Fields

| Field | Required | Description |
|-------|----------|-------------|
| `id` | ✅ | Unique snake_case identifier |
| `name` | ✅ | Human-readable display name |
| `version` | ✅ | Semver string |
| `base_url` | ✅ | Site root URL |
| `language` | ✅ | ISO 639-1 language code |
| `nsfw` | ✅ | Whether adult content is expected |
| `extends` | — | Base config to inherit (e.g. `"madara"`) |
| `description` | — | Short blurb shown in the UI |
| `tags` | — | Array of category tags |
| `flags.uses_cloudflare` | — | Set `true` if Cloudflare challenge expected |
| `flags.is_madara` | — | Auto-set when using `extends: "madara"` |
| `selectors` | — | CSS selector overrides (only needed if site deviates from base) |
| `headers` | — | Extra HTTP headers (e.g., Referer) |

## License

Source definitions are MIT licensed. Manga content belongs to its respective rights holders.
