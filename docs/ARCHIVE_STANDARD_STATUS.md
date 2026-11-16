# Archive Standard — implementation status

What this repository enforces of [`ARCHIVE_STANDARD.md`](../ARCHIVE_STANDARD.md), and
where each definition lives. The standard is the rules; this is the record of what
has been built against them. Update it in the same change that implements a rule.

**Settled is not implemented.** A rule with no entry here is decided and unbuilt —
do not treat it as licence to "fix" a live archive in passing.

## Summary

| Area | Rules | Status | Where | Tests |
| --- | --- | --- | --- | --- |
| Run journals | J1–J4 | Enforced | `tools/canonicalise_timestamp_names.py` (`log_directory`, `is_log_folder`), `tools/archive_compliance.py` | `test_canonicalise_timestamp_names.py`, `test_archive_compliance.py` |
| Derivatives from `__PROCESSED` | D1–D5 | **Not built.** The checker recognises D5 and reports it as permitted | `tools/archive_compliance.py` | — |
| Other people's media, author markers | G1–G4, F8 | No implementation note was ever written; verify before relying on it | — | — |
| Path | P2–P6 | Checked by step 7; P5 moved by step 8 after a prompt | `tools/archive_compliance.py` | `test_archive_compliance.py` |
| Folder names and tails | N1–N13 | Enforced by steps 1 and 5 | `src/pipeline_stages/stamps.py`, `grouping_names.py`, `tools/canonicalise_timestamp_names.py` | `test_stamps.py`, `test_canonicalise_timestamp_names.py` |
| Groups | C1, C1a, C2, C5–C11, C14, C16 | Maintained by step 6 | `grouping_names.py`, `tools/restructure/group_markers.py` | `test_group_names.py`, `test_restructure_group_markers.py` |
| Groups | C3 | Reported, never fixed | step 6 | `test_restructure_group_markers.py` |
| Groups | C4, C12 | Step 8, under `--apply` and a prompt | `tools/archive_compliance.py` | `test_archive_compliance.py` |
| Subfolders | S1–S7b | Enforced | `src/pipeline_stages/taxonomy.py`, `duplicates_folder` in `tools/restructure_archive.py` | `test_taxonomy_single_source.py` |
| Subfolders | S8 `__NAS_DUPLICATES` | **Not built** — only the name exists | `docs/NAS_ARCHIVE_INDEX_DESIGN.md` | — |
| Parking areas | H1–H11 | Enforced | `src/pipeline_stages/parking.py` | `test_restructure_empty_folders.py` |
| Legacy containers | L1–L5 | Enforced | `migrate_legacy_containers` in `companion_matching.py` | `test_legacy_container_migration.py` |
| Videos | V1–V12 | Enforced; `__EST__` is reserved and nothing writes it | `folder_sorting.py`, `legacy_videos.py`, step 8 | `test_restructure_reconcile_step.py`, `test_e2e_pipeline.py` |
| Siblings, low resolution | F9, F10 | Enforced; mismarked pairs repaired by step 8 | `siblings.py`, `src/utils/dimensions.py` | `test_siblings.py`, `test_archive_compliance.py` |
| Capture time | K1–K11 | Enforced | `timezone_engine.py`, `retime_plan.py`, restructure step 0 | `tests/fixtures/time_vectors.json` and the timezone tests |
| Sidecars and companions | X1–X16 | Enforced by the restructure tool; nothing writes a preview during a live ingest yet | `companion_matching.py`, `embedded_videos.py` | `test_sidecar_placement.py`, `test_companion_reconciliation.py`, `test_embedded_videos.py` |
| Hash manifests | M1–M9 | Writer built; not yet a pipeline stage or a restructure step. The archive index is not built | `hash_manifest.py`, `tools/write_hash_manifests.py` | `test_hash_manifest.py` |
| One definition per rule | T8 | Held by tests | see "§7 One definition per rule" below | `test_t8_single_definition.py`, `test_taxonomy_single_source.py`, `test_standard_yaml_matches_code.py` |
| Census around an external tool | T9 | Enforced | `src/pipeline_stages/grouper_launch.py` | `test_screenshot_grouping.py` |

The sections below are the notes each rule family carried inside the standard up to
v1.8, moved here unchanged. Section numbers are the standard's.

## §0.3 Run journals — J1–J4

**Implemented** — `log_directory` in `tools/canonicalise_timestamp_names.py` is
the one definition (T8) of where a journal goes, and `is_log_folder` beside it
the one definition of what skips it; `tools/restructure_archive.py` calls both
rather than restating the rule, `walk_bottom_up` skips the folder for every
traversal built on it, and `tools/archive_compliance.py` exempts a year's own
from P6 and reports any other under J4.

## §2 Folder time — N3, N3a

**Implemented (N3)** — `with_corrected_time` in `grouping_names.py`, applied to
every event folder by `tools/canonicalise_timestamp_names.py`. N3 is an
equality, not a default: a prefix whose time disagrees with the folder's
earliest file is **corrected**, not left standing, since a folder stamped
before a later pass moved its early shots into a sibling names a photograph
that is no longer in it. Only the time moves (N6), and T7 does not shield it —
a labelled folder is retimed and its description kept (C11 says the same for a
group). Two folders are never retimed this way: a group, whose prefix carries a
span maintained at both ends together (C11), and one whose earliest file is
outside the pair of days N7 allows it — that one is reported as `MISTIMED`,
because one misfiled stray must not rewrite the name of a day that was right.
`--keep-times` restores the older behaviour of filling a blank only.

## §3 Groups — C1–C16

Step 6 of `tools/restructure_archive.py` — "Mark and time the groups". It
maintains C1, C1a, C2, C5–C11, C14 and C16: the marker, the two stamps — the
start date included — the promotion of undated grouping folders, the `n`
count and the description, rebuilt from the subtree on every run and renamed
where they disagree with it. `GROUP_MARKER`, the name grammar, the `n` bracket
and the three readings C16 rests on — `folder_description`,
`shared_child_description` and `awaits_label` — live in
`src/pipeline_stages/grouping_names.py`; the `___` span end and its time live
in `src/pipeline_stages/stamps.py` (T8). `split_group_name` reads both
conventions and reports which one arrived, and every write is in the current
one, so a name converts itself the first time a run touches its subtree. The step reports what it named from
agreement and lists every group left carrying `__TO_LABEL__`, which is a
request to a person rather than a violation: a group with no name is a
conforming group.

C3 is **reported, never fixed**: media, loose files and taxonomy subfolders
inside a group are named with the rule they break and left where they are.
Moving them down is C4 and moving a group between month folders is C12.
Step 6 reports them; step 8 now implements both under `--apply` and a prompt. The same goes for a day
that carries `__TO_SPLIT__` *and* has dated children *and* still has shots at
its top level: it is a group by C1 and a day awaiting the grouper at once, and
dropping either half would strand something.

## §4 Subfolders — S1–S8

`src/pipeline_stages/taxonomy.py` is the single definition (T8/S4).
`default_config()` writes no `taxonomy` block, so there is nothing to keep in
step with it; `LEGACY_TAXONOMY` in the same module carries the four retired names
of S5 (§8 `subfolders.legacy`). Videos are routed to the top level by `folder_sorting.py`.

S7 is implemented: `duplicates_folder` in `tools/restructure_archive.py` answers
"where does a collision loser go" with the `__DUPLICATES` of the **dated folder
the subject sits in**, climbing past a group to the dated leaf (S7a) and falling
back to the year folder only where there is no dated folder at all — which is
also where an archive written before this rule already has one (S7b). Both
callers that can meet a collision take it as a parameter — companion placement
(§6) and the legacy-container migration (L3) — so there is one answer, not two.
A `__DUPLICATES` is excluded from the next run's index wherever it sits, or its
contents would be re-reported as orphans forever.

## §4.1 Parking areas — H1–H11

**Implemented** — `hoist_parking_areas` in `parking.py`, run before each
reconciliation pass by `tools/restructure_archive.py`. The same module owns
`parking_area_for`, the one answer to "where does this go", used by the grouper
stage, the legacy-container migration and the orphan parking alike (T8) — one
walk up to the nearest allowed level, with the area's name as its argument, so
H2 is stated once for both members of H4's set. A hoisted area merges into one
of its own kind: an `__ORPHANS` inside a leaf goes to the month's `__ORPHANS`,
never into its `__EMPTY_SUBFOLDERS`.

**`__ORPHANS` — v1.1, implemented in the fixing tool.** Until it existed, a
sidecar whose subject had gone was left where it was and counted, which left
the archive permanently non-compliant at that spot: the sidecar sat in an
`__EXIF` naming a file directly above it that was not there (X1), and every
run reported it again. Parking answers the question the report never could.
`place_companions` in `companion_matching.py` moves it, but only when its
caller passes the destination — the engine is then looking at every year tree
at once, so "the subject is nowhere" means the archive and not one folder. A
pass over a single folder is given no destination and still leaves the file
alone, because there "nowhere" could mean one directory away.

H4's own case — a day folder emptied of every file — is applied by
`park_empty_dated_folders` in `tools/restructure_archive.py`, in the same step
that marks it: the canonicaliser is what establishes that a folder holds no
file anywhere (N10a), so the folder is parked there and then rather than left
in the month for every later run to notice again.

## §4.2 Legacy containers — L1–L5

**Implemented** — `migrate_legacy_containers` in `companion_matching.py`, run by
the restructure tool. The names are read through `legacy_container_targets` in
`taxonomy.py`, which honours `config.json`'s `legacy.subfolders` (T8/S4). An
emptied container is parked only after a recursive file check returns empty.

## §5.1 Videos — V1–V12

**Implemented — video cleanup in step 8.** The canonicaliser writes `w=N`
for tagged videos (V9). An applied interactive run shows each waiting video
and its dated anchors and accepts a real local capture time, or blank to defer.
For repeatable runs, `--video-times decisions.json` reads explicit human
capture-time decisions; it never derives a time from neighbouring shots.
The JSON maps a video path relative to the run target (forward slashes) to an
ISO local datetime such as `2026-07-15T12:00:00`. `--yes` only confirms supplied
decisions; it never supplies missing times. A time belonging to another event
day, a collision, an ambiguous companion or an unreadable path stays pending.
The complete video/companion move is displayed before confirmation, journalled,
and rolled back on a move failure when the filesystem allows it. Counts are
refreshed after all decisions in an event have been applied.

**Legacy migration is implemented.** `legacy_videos.py`, called by reconciliation
in `tools/restructure_archive.py`, applies V12 before general companion placement.
It reads metadata through the shared `exiftool_sidecars.py` helper and uses the
same archive move, checksum, dry-run and journal boundaries as the other passes.

## §5.1a, §5.1b Siblings and low resolution — F9, F10

**Implemented** — `src/utils/dimensions.py` is the one definition, in `utils`
rather than a stage because the collision resolver in `core` needs the same
answer and cannot import a stage. Step 8 of `tools/restructure_archive.py`
repairs a `_LOWRES` that the pixels disprove — renaming it `_DIFF`, which is
all that can be said once resolution is ruled out — and moves a genuine one
into `__RESIZED`.

**Implemented** — `siblings.family_counts` gathers a second's files under their
shared plain name and is what answers "is this second crowded?" (F9c-i);
`RenameAndSortStage` asks it once per run, over its whole batch and the folder
it writes into, before anything moves. `stamps.apply_subsecond` is the one place
the form is written or removed, and `siblings.occupant_names` the one place both
forms are looked for (F9c-ii). Step 8 of `tools/restructure_archive.py` strips a
fraction that separates nothing. `src/pipeline_stages/siblings.py` is the one
definition of F9a/F9b. Both the rename stage and
folder sorting settle a sibling pair before the collision resolver is consulted,
and step 8 of `tools/restructure_archive.py` repairs pairs an earlier version
mismarked (PS-10), under `--apply` and after a prompt. That prompt is asked
**once per run**, which is once per year tree — `--year ALL` is one `Run` each
— rather than once per pair. It is the same judgement the network confirmation
one level up already makes: a question met seventy times in a row is one
somebody stops reading, and a confirmation trained out of a person protects
nothing. Every pair is still reported in full, move by move, before it is
asked.

## §5.3 Capture time — K1–K11

**Implemented** (openspec change `camera-time-correction`): the intake stage
`timezone-and-travel` asks per proposed folder; restructure **step 0** re-dates
sorted folders; `tools/clock_evidence_report.py` (K10),
`tools/timezone_visualiser.py` and `tools/time_calculator.html` are read-only
aids. The engine is `src/pipeline_stages/timezone_engine.py`.

## §6 Sidecars — X1–X13

**Implemented.** `folder_sorting.py` places each sidecar relative to where its
subject landed (`sidecar_subdir` in `taxonomy.py`), and
`companion_reconciliation.py` preserves a companion's path *depth* when it
follows a representative into a sub-event, so `__RAW/__EXIF/x._exif` arrives at
`<sub>/__RAW/__EXIF/x._exif` rather than being flattened. This supersedes the
OpenSpec `pipeline-core` scenario that puts every `._exif` under the event
folder's own `__EXIF`.
The folder is `__PREVIEWS` — settled. It holds both a 40×30 `.thm` and a
four-minute `.lrv` proxy, which is why it is not `__THUMBNAILS`. **Routing is
implemented** — `place_companions` in `companion_matching.py`, run by the
restructure tool — though nothing *writes* a preview there during a live
ingest yet.

**`.thm` and `.lrv` are previews, not media — applied.** `.thm` used to sit in
`extensions.lossy_images`, so a camera thumbnail counted into `i` and could be
selected as the representative for a shot whose real image was absent. Both now
live in `extensions.previews` and are neither media nor `._exif` sidecars: they
count into `s` (X7), never into `i`/`v` or `e` (X8). This reclassifies `.thm`
files already in the archive — their `i` counts fall on the next tool run.

**Routing them is implemented — applied.** `place_companions` places a preview
in the `__PREVIEWS` directly inside the folder holding its subject (X13), in the
same pass that places `._exif` sidecars in `__EXIF` (X10).

## §6 Sidecars — X1a, X14, X15, X16

**Historical EXIF matching and RAW repair are implemented.**
`place_companions` reads stem-form and case-variant `._exif` names under X1a,
uses their X10 location to distinguish a same-stem JPEG from its RAW, and
renames the sidecar onto X1. The reconciliation passes in
`tools/restructure_archive.py` then generate any genuinely missing RAW
sidecars through ExifTool and place them in the RAW folder's own `__EXIF`.

**Motion-photo extraction (X16) — v1.5, implemented.** `embedded_videos.py`
finds and extracts, and two callers run it: the `embedded-video-extraction`
pipeline stage, right after folder sorting has given each still its final name
and place, and pass 7 of reconciliation in `tools/restructure_archive.py`,
after placement has brought any stranded extraction home. Step 7 reports a
still that is missing one as X16. The travelling needs nothing new:
`__VIDEOS_EXTRACTED` is one more companion kind, so `reconcile_folder` and
`place_companions` carry the extraction after its still, and step 8's renames
carry every companion kind, not only `._exif`.

**`__OCR` and generated previews — v0.13, migration in Screenshot Grouper.**
X6a and X15 were added for the tool that actually writes these files: the
screenshot grouper generates `.THM.jpg` / `.PREVIEW.jpg` frame caches for videos
and `.OCR.txt` for images, and had been writing all three beside their subject
in stem form, against F7 and X1. It now names them per X1, reads the historical
stem form under X1a, and places them per X10 — previews in `__PREVIEWS`, OCR
text in `__OCR`. Existing files are converted as they are next moved rather than
in a sweep, so an archive migrates under ordinary use; nothing is rewritten
merely to rename a regenerable cache.

## §6.1 Hash manifests — M1–M9, S8

**Built:** the writer, M1–M9 — `src/pipeline_stages/hash_manifest.py` (engine) and
`tools/write_hash_manifests.py` (dry run by default, `--apply` writes). **Not built:** S8's
parking, the archive index and the PC stage that parks a file; they are specified in
`docs/NAS_ARCHIVE_INDEX_DESIGN.md`.

**M9's second half is implemented.** `BOOKKEEPING_KEYS` in `taxonomy.py` is the one
definition (T8) of the folders whose files are records about an event rather than files of
it — today `__HASHES` alone. The count bracket and the `EMPTY` name
(`tools/canonicalise_timestamp_names.py`), the parking of an empty folder
(`tools/restructure_archive.py`) and the grouper stage's emptiness test all read it: a
manifest is not counted into `s`, and a folder holding nothing else reads `(f=1_EMPTY)` and is
parked with its `__HASHES` inside it. T9's census still counts every file, the manifest
included — it measures loss, not review work.

## §7 One definition per rule — T8

### Where the definitions live in this repo

| Concept | Home |
| --- | --- |
| Subfolder set | `src/pipeline_stages/taxonomy.py` — `DEFAULT_TAXONOMY` |
| Timestamp grammar | `src/pipeline_stages/stamps.py` |
| Folder-tail grammar, count bracket | `src/pipeline_stages/grouping_names.py` |
| Parking-area names and where one goes | `src/pipeline_stages/parking.py` — `PARKING_AREAS`, `parking_area_for` |
| Month names | `src/constants/months.py` — `MONTH_FOLDERS` (re-exported by the legacy modules) |
| File checksum | `src/utils/checksums.py` — `file_md5` (a leaf: standard library only) |
| Camera clocks, trips, calibrations → local stamp (5.3) | `src/pipeline_stages/timezone_engine.py`; the record is `timezone.json` |
| Camera model → camera symbol | `src/constants/camera_symbols.py` (a leaf) |
| Extensions, day boundary, collision suffixes, paths | `config.json` / `src/core/config.py` `default_config()` |

`stamps.py` and `grouping_names.py` are deliberately **leaf modules** importing
nothing from the project, so a maintenance tool can load one by file path without
dragging exiftool, the dashboard and the converters in behind it.

### Defined more than once — fixed

1. ~~**Taxonomy, twice**~~ — the literal in `core.py`'s `default_config()` is
   gone; `taxonomy.py` is the only definition, and `default_config()` writes no
   `taxonomy` block at all, so `save_config()` cannot bake a stale copy into a
   config file. `tests/test_taxonomy_single_source.py` holds it against this
   document and fails if any stage carries a folder name as a literal.
2. ~~**`taxonomy_dir_names()`, twice**~~ — the same function was defined
   identically in `companion_reconciliation.py` and `grouping_review.py`. One
   copy now, in `taxonomy.py`.

3. ~~**`retime_archive.py`'s event-folder regex**~~ — folded into
   `stamps.split_dated_folder()`. It demanded the weekday and then either
   `` - <description>`` or the end of the name, so a folder carrying the
   canonical time never matched and the tool skipped it — and the canonicaliser
   has been converging the archive onto exactly that form. Consolidating fixed
   the blindness; `tests/test_stamps.py` covers it.

4. ~~**`MONTH_FOLDERS`, twice**~~ — consolidated in
   `src/constants/months.py`, a dependency-free leaf module. Both the legacy
   CLI and the pipeline re-export that one mapping; parking lookup uses it too.

5. ~~**`file_md5`, four times**~~ — `core.py`, `common/common.py`,
   `companion_matching.default_checksum` and `legacy_videos._default_checksum`.
   One algorithm, three different chunk sizes: the harmless-looking kind of
   drift, where nothing breaks until one copy is changed and the others are
   not. `src/utils/checksums.py` holds the definition — a leaf importing only
   the standard library, so `companion_matching` can take it and stay the
   dependency-free module its docstring promises — and the other four names
   are aliases for it. `tests/test_t8_single_definition.py` asserts they are
   the same object, that the legacy CLI's spelling resolves to the same source
   file, and that nothing else under `src/` or `tools/` hashes a file of its
   own.

### Deliberately *not* consolidated

Three date regexes remain outside `stamps.py`. Each parses something `stamps`
does not, so folding them in would widen a grammar rather than share one:

1. **`provenance.py:9`** parses **foreign** folder names at intake —
   `2024.01.15-Trip`, `2024-01-15_18.30 Party` — with separators the archive
   never writes. `stamps` is the grammar of names *we* produce; conflating them
   would let intake spellings into the archive's own parser.
2. **`organise_date_folders.py:24`** asserts that an already-extracted string
   *is* a date. It validates a value, where `stamps` matches a prefix inside a
   name — a different question.
3. **`folder_sorter.py:29`** belongs to the legacy CLI, which works in
   `____TO_SORT` — out of scope by §0 — and already accepts the forms it meets.

A fourth duplication is deliberate and is not a date regex. `grouping_names.py`
spells out the three stamp fragments `stamps.py` defines rather than importing
them, because it imports nothing from the project at all — which is what lets a
maintenance tool load it by file path, and importing `stamps` would pull the
package `__init__` in behind it. An accepted exception nobody was testing is
just drift with a docstring, so `tests/test_t8_single_definition.py` holds the
two spellings equal character for character, checks they read a table of sample
names identically, and fails if either module ever grows a project import —
that being the only thing making the copy legitimate.

## §7 The fixing tool — steps 7 and 8

**Two obligations arrived with v1.0**, and each writes only under `--apply`, and
only after a prompt naming exactly what it is about to move and taking a yes:
gathering loose media out of a group into a `__TO_LABEL__` child (C4), and
moving a group whose start has crossed into another month folder (C12). One
prompt per group in both cases; a refusal is reported, not retried. It also
recognises the two placements v1.0 settled and **creates neither**: a group's
`__GEOLOCATIONS` (C3a), because which tracks span a whole group is a reading of
the tracks, and a `__DUPLICATES` (S7), which belongs to the placement pass that
parks collision losers in it.

**Two more arrived with v1.1**, and they close the two findings the tool used
to be able to state and never act on. A **dated leaf under the wrong month**
moves to the year and month its own name states (P5) — the leaf half of C12,
confirmed once for the whole run rather than once per folder. An **orphaned
companion** — one whose subject is nowhere in any tree the run was given — is
parked in the `__ORPHANS` of the nearest level a parking area may sit on
(X4/H9), keeping the record while stopping it from claiming a file that is not
there. Both write only under `--apply`. Neither deletes anything.

**Implementation and use.** `tools/archive_compliance.py` implements the
inspection and migration plans; `tools/restructure_archive.py` supplies the
existing path guards, prompts, name grammars, movers and journal. Run a report:

```powershell
_restructure_archive.bat "D:\__PHOTOS_BACKUP" --steps 7,8
```

Add `--apply` to execute the repairs. C4 and C12 each display their source and
destination and request confirmation. C4 groups loose stamped media by the
configured N7 boundary and carries attributable taxonomy and companions with
it. An unkeyed or ambiguous companion prevents that group's migration. C12
moves the group to the year/month of its **stated** start: N6 still forbids
inventing a replacement date from a stray capture. P5 does the same for a
leaf, before anything else moves — its own confirmation lists every folder and
its destination, and a leaf that crosses into a year the run was not given
adds that year to the run so the passes after it see the folder where it
landed. The existing canonicaliser and marker engine refresh leaf counts/times
and group names after migration. A final scan determines which findings
remain. `0` means clean, `1` means pending findings or failed repairs, and `2`
means the check could not run.

The checker covers active structure (P3–P6, J4, S1/S2, H2/H7), dated prefixes
and leaf counts/times, group names and contents (C1–C3a/C11/C12), companion
location and folder contents (X1/X10/X12), representative placement (F1/F7),
and video waiting state (V8–V11). Step 8 also reruns the shared
companion-placement engine after moving subjects (X5/X10), with deletion
disabled, and that is the pass that parks an orphan (X4/H9): it holds every
tree of the run at once, which is the only view under which "the subject is
nowhere" is a fact rather than a guess. The existing reconciliation passes
remain responsible for legacy migration and missing RAW sidecars. Unknown structure, invalid dates and matters requiring
attribution remain reports; a successful repair does not guess their answers.
Root working areas and parked records remain outside this check (P1/H1/P6).
