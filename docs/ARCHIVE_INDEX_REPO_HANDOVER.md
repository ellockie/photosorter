# archive-index — handover for building the on-NAS indexer (new repo)

**Written:** 2026-11-08 · **For:** a fresh session started in a **new, empty folder**
**Read first, from the Photosorter repo** (path below, copy them in as `docs/vendor/`):

- `docs/NAS_ARCHIVE_INDEX_DESIGN.md` — the whole design
- `ARCHIVE_STANDARD.md` §6.1 (M1–M9), §4 rule S8, and the `manifests:` block in §8
- `docs/NAS_ARCHIVE_INDEX_HANDOVER.md` — decisions and gotchas

Photosorter lives at
`C:\Users\luxxa\Dropbox\____Scripts\___Python\__Image_photo_video_processing_sorting_analysis\__Photosorter`.

## Where to put the new repo

A new folder **outside Dropbox** (suggestion: `C:\dev\archive-index`). Dropbox
conflicts have hit `.git` in Photosorter before and stranded commits. This repo ships to
the NAS as a Docker image, so it does not need Dropbox to travel anywhere.

## What exists on the Photosorter side

- Spec: committed in `f554610` (M1–M9, S8, `manifests:` YAML). This is the contract.
- Manifest **writer**: built by a parallel session, **uncommitted** at the time of writing
  (`src/pipeline_stages/hash_manifest.py`, `tools/write_hash_manifests.py`,
  `tests/test_hash_manifest.py`; 29 tests pass). Its CLI is dry-run by default;
  `--apply` hashes and writes `__HASHES/manifest.tsv`.
- Not built anywhere: the index, the lookup API, the `check` command, the PC stage.

The indexer must **not import Photosorter code** (separate repo, Linux container). It
implements the format from the spec. Photosorter's `hash_manifest.parse`/`render` is the
reference behaviour to test against.

## Job of this repo

A Docker service on the Synology (Container Manager is installed) that:

1. **Scans** the archive (mounted read-only) and keeps a SQLite index.
2. **Answers lookups** from the PC: which of these `(size, algo, digest)` exist?
3. **Checks a folder** on demand and writes `DUPLICATE_REPORT.txt` into it.

Never writes into the archive (M7). Never deletes anything.

## Index schema (suggested)

```
files(id, path, size, mtime_ns, algo, digest NULL, source,   -- source: 'manifest' | 'hashed'
      folder_id, seen_at)
folders(id, path, manifest_mtime_ns NULL, scanned_at)
```

- Key lookups by `(size, algo, digest)`; index `size` alone (lazy hashing prefilter).
- `digest` NULL = size indexed, not hashed yet. Hash on demand when a lookup or check
  finds a size match, then store it.
- Path is an attribute, not an identity: same digest at a new path is a **move** (update
  the path, re-hash nothing).

## Scan rules

For each dated leaf folder (a dated name with no dated child; skip any name opening `__`
at the walk level — the exclusion list lives in the standard's §8 `manifests.excluded`
and `subfolders` blocks, **read it from the vendored YAML, do not restate it**):

| Situation | Action |
|---|---|
| Manifest present | Parse it; trust a row only if size equal and mtime equal **at whole-second resolution** (M5). Index trusted rows with no file read. |
| Row untrusted, or file has no row | Hash only that file (lazy; skip if no other file shares its size and nobody asked) |
| Row's file is gone | Drop the row |
| Unknown `algo` | Ignore the row, hash the file yourself (M4) |
| No manifest | Index from the walk; hashes stay in the DB only (M7) |

Exclude `__HASHES`, `__DUPLICATES`, `__NAS_DUPLICATES` (M2) **and** top-level `__DONT_MOVE`
from the index, so a parked file never vouches for its own twin. Never follow symlinks.

## Lookup API (draft)

`POST /v1/lookup` with `{"items":[{"size":N,"algo":"md5","digest":"…"}]}` →
`{"results":[{"found":true,"path":"…"},{"found":false}]}`; `GET /v1/health` → index age,
file count. **Before answering `found:true`, stat the claimed path and confirm the size**
(M7). Publish the schema as an OpenAPI file; Photosorter will vendor it and run contract
checks against recorded fixtures.

## Check command

`archive-index check <folder>`: hash the folder's files (size-first), compare to the
index, write `<folder>/DUPLICATE_REPORT.txt` with unique/duplicate counts and, for each
duplicate, the existing archive path. The report is the one file the service may write,
and only into a folder the user pointed it at — so that folder needs a **writable**
mount even though the archive is read-only. Decide how (second bind mount for an
"incoming" area is the likely answer) and write it down.

## Tests and the contract

- Fixture manifests: generate them with Photosorter's
  `tools/write_hash_manifests.py --apply <scratch tree>`, commit a small set under
  `tests/fixtures/`, and test your parser against them.
- Hand-write edge fixtures too: unknown algo, tab in a name, stale mtime (sub-second
  difference must still be trusted), missing file, CRLF manifest.
- Keep the fixtures the shared contract. Pact is not wanted.

## Deployment

- `Dockerfile` + `compose.yaml`: archive volume bind-mounted `:ro`, DB on a separate
  writable volume **outside the archive tree**, never opened from the PC over SMB.
- Verify first (the user has not): can Container Manager give a read-only mount of the
  photo volume plus a writable DB folder? DSM permissions per volume.
- Nightly SQLite online backup to a third folder. The DB is rebuildable from manifests.
- Suggested stack: Python 3.12, stdlib `sqlite3`, FastAPI + uvicorn (gives the OpenAPI
  file for free). Change it if the Synology's CPU argues for less.

## Open items

- Archive size and file count are unmeasured (`du -sh /volume1/photo`;
  `find /volume1/photo -type f | wc -l`). It decides how long the first scan takes.
- Is the DSM VM's volume fast enough (disk passthrough vs a virtual disk)?
- Does the user's usual copy method keep mtime to the second? If not, rows verify on size
  alone and more files re-hash.

## Suggested opening prompt

> Read `docs/vendor/ARCHIVE_INDEX_REPO_HANDOVER.md` and the vendored design doc and
> standard sections. Scaffold the repo (pyproject, Dockerfile, compose, tests/fixtures),
> then implement the manifest parser and the scanner against fixtures first. Ask me
> before choosing the web framework or the write-access layout for `check`.
