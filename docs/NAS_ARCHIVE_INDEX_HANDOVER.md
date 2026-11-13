# NAS archive index — handover to the implementing session

**Written:** 2026-11-08 · **From:** the design/interview session · **To:** a fresh session

Read this first, then `docs/NAS_ARCHIVE_INDEX_DESIGN.md` (the design) and
`ARCHIVE_STANDARD.md` §6.1 (rules M1–M9) and §4 rule S8. Everything decided is in
those files; this note only says where things stand and what to do next.

## Goal in one paragraph

The permanent photo archive is on a Synology NAS (DSM runs as a Proxmox VM) and is
not indexed. Wanted: (1) the PC pipeline can ask "is this file already on the NAS?"
and park hits in `__NAS_DUPLICATES`; (2) a NAS-side check of a pointed-at folder that
writes a duplicate report into that folder. Duplicate means **byte-identical** (size +
MD5), for stills, videos and sidecars alike. Nothing is ever deleted.

## State at handover

Committed on `master`:

- `06b24f8` — `docs/NAS_ARCHIVE_INDEX_DESIGN.md`
- `f554610` — `ARCHIVE_STANDARD.md` v1.8 (M1–M9, S8, §8 YAML `manifests:` block, §9
  note) and `"nas_duplicates": "__NAS_DUPLICATES"` in `src/pipeline_stages/taxonomy.py`

Full suite passed (901 tests) after the amendment. **Nothing is implemented**: no
manifest writer, no index, no lookup API, no PC stage. The only code change is the
taxonomy name, which keeps the T8 test (`tests/test_taxonomy_single_source.py`) green.

## Decisions (do not re-litigate; they came from the user)

| Topic | Decision |
|---|---|
| Duplicate | Byte-identical only; derivatives count only if bytes match |
| Hash | MD5 + size (`src/utils/checksums.py:file_md5`, T8); `algo` column allows migration |
| Source of truth | Per-folder manifest `__HASHES/manifest.tsv`; the DB is a rebuildable index |
| Hosting | Docker container on the NAS (Container Manager is installed), archive bind-mounted `:ro`, DB on a separate writable volume outside the archive tree. Proxmox LXC is the fallback |
| PC ↔ NAS | Batch lookup API (`POST /v1/lookup` of `(size, algo, digest)`); offline = skip with a warning. A PC-side hash-set snapshot is optional, later |
| On a hit | Park in `__NAS_DUPLICATES` of the dated folder the subject sits in (S8) |
| NAS-side check | Manual: the user points it at a folder; it writes a report file into that folder |
| Repo split | Indexer in a **separate repo** (`archive-index`); Photosorter gets two stages. Contract = ARCHIVE_STANDARD manifest rules + a small OpenAPI/JSON Schema with shared fixtures. **No Pact** |
| Out of scope | Thematic folders, perceptual duplicates, any deletion, derivative-of-original links |

User's assumption to keep: the archive volume (read-only) and the DB volume (writable)
can have different permissions in DSM — not yet verified.

## What to build next (design doc §13 order)

1. **Manifest writer stage in this repo** — writes M1–M9 manifests for dated leaf
   folders under `--apply`. Start here: it is the contract everything else reads, it
   needs no NAS, and it is testable on a scratch folder.
2. `archive-index` repo: scanner + SQLite schema, rebuild from manifests.
3. Lookup API with the stat-verify rule (M7) and contract fixtures.
4. PC `nas-duplicate-check` stage + `__NAS_DUPLICATES` parking.
5. `check` CLI + report file; `seal` command.
6. Optional: offline snapshot.

## Things the next session must read before coding

I did **not** read the stage framework while designing. Before writing the stage, read:

- `src/core.py` — `PipelineStage` (every stage needs a `description`;
  `tests/test_stage_insights.py` fails otherwise), the safety snapshot, `extend_snapshot`
- `AGENTS.md` and `src/AGENTS.md` — conventions (T8 one definition per rule, explicit
  multi-line imports, `full_path_of` over `os.path.join`, no new bare `except:`)
- `src/pipeline_stages/taxonomy.py` — the one taxonomy definition; a stage must never
  hardcode a folder name (`test_no_stage_hardcodes_a_taxonomy_folder_name`)
- `src/utils/checksums.py` — the one hash definition
- `tools/restructure_archive.py` — how a maintenance step is dry-run-by-default and
  journalled (T3); the manifest writer may belong as a step or a standalone tool

## Gotchas

- **Repo is inside Dropbox** — conflicts hit `.git`. See the user's memory notes; never
  `git gc` after a conflict.
- **The user commits concurrently** from their own terminal; HEAD and the index can move
  mid-session. Never `git stash` to test a pre-existing failure.
- **SQLite must live on the same machine as the process opening it.** Never open the
  DB file from the PC over SMB.
- **M6 is a stated exception to T2** (a manifest may be replaced via temp file); it does
  not loosen T2 for anything else.
- Manifest mtime comparison is at **whole-second** resolution (M5) — copy tools differ
  below that. Verify against the user's real copy method on the NAS.

## Open items

- Archive size and file count (the user hasn't measured): `du -sh /volume1/photo` and
  `find /volume1/photo -type f | wc -l`.
- Does a Container Manager container get a read-only bind mount of the photo volume plus
  a writable DB folder? Verify once.
- Is first-scan speed acceptable (disk passthrough vs virtual disk on Proxmox)?
- The PC stage must run after folder sorting, or park by destination folder.
- GitHub issues: the user was offered `PS-<n>` issues for the build-order steps and has
  not answered. Ask before creating any.

## Suggested opening prompt for the new session

> Read `docs/NAS_ARCHIVE_INDEX_HANDOVER.md`, then the design doc and ARCHIVE_STANDARD
> §6.1/S8. Implement step 1: the manifest writer (M1–M9) for dated leaf folders, with
> tests on a scratch tree. Follow the repo conventions in AGENTS.md. Start by reading
> `src/core.py` and `tools/restructure_archive.py` and tell me where it should live.
