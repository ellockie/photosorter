# Photo & Video Archive Standard

**v1.8 — settled. Partially enforced by the restructure tool.**

The target structure of the photo + video archive on disk. It exists to (a) drive
the redesign of the **already-archived** material and (b) serve as the contract
that Photosorter and any third-party tool — group renamers, viewers, dedupers —
implement against. A tool that reads this file and follows §1–§7 will produce
folders and names the rest of the archive can join.

This document is the rules and nothing else. Two companions carry the rest:

- [`docs/ARCHIVE_STANDARD_STATUS.md`](docs/ARCHIVE_STANDARD_STATUS.md) — what this repo
  enforces today, rule family by rule family, and where each definition lives.
  Existing tools are **not** otherwise assumed compliant.
- [`docs/ARCHIVE_STANDARD_RATIONALE.md`](docs/ARCHIVE_STANDARD_RATIONALE.md) — why
  rules are the way they are, the questions v1.0 settled, and every amendment since.

**What v1.0 means, and what it does not.** Every rule here is decided: a tool
implementing one is implementing its final form, not a proposal that may move
underneath it. It does not mean the archive complies, and it does not mean this
repo implements all of it. The maintenance checker and prompted fixer in §7
are implemented; report-only findings still require human decisions. The status
document says what is enforced today; the rest is a contract waiting for its tool.

**Conformance:** MUST / SHOULD / MAY as in RFC 2119. Every rule has a stable ID
(`P1`, `N3`, …); cite the ID when reporting a violation. §8 is the normative
machine-readable form of everything above it — parse that, not the prose.

**Terms.** The rules use these words in one sense each.

| Term | Meaning |
| --- | --- |
| media | An image or a video, by the extension lists of §8 (`lossy_images`, `other_images`, `raw_images`, `videos`). Nothing else is media — not a preview, not recognised text, not an extracted motion clip. |
| shot | One exposure. It may exist as several files: a camera JPEG, its RAW, an edit, a resize. |
| representative | The one file of a shot that sits at the top level of its dated folder (F5). |
| subject | The media file a companion is named after (X1). |
| companion | Any file named after a subject and travelling with it: a `._exif` sidecar, a preview (X6), recognised text (X15), an extracted motion clip (X16). |
| sidecar | Strictly, a `._exif` companion — the sense §8 `sidecars.extensions` and the counts `e`/`c` use. X6, X15 and T9 also say "sidecar" of the other companion kinds; where the difference matters a rule names the extension. |
| unit | A subject together with all its companions; what moves when a shot moves (X5, K9). |
| dated folder | A folder whose name opens with the §2 prefix. |
| leaf | A dated folder holding no dated child. "Event folder" means the same thing. |
| group | A dated folder holding dated children and no media (§3). |
| taxonomy subfolder | One of the closed `__` set of §4, inside a leaf. |
| parking area | `__EMPTY_SUBFOLDERS` or `__ORPHANS` (§4.1), beside dated folders, never inside a leaf. |
| legacy container | A `##   …   ##` folder the old CLI wrote (§4.2). |

**Rule index.** Every rule ID opens with the letter of its family. Read this, then
the section you are about to touch — not the whole document.

| IDs | Section | Governs |
| --- | --- | --- |
| `P1`–`P6` | §1 | The path: root, year, month, and what may sit at each level |
| `J1`–`J4` | §0.3 | `__LOGS`: where run journals go and why every walk skips them |
| `D1`–`D5` | §0.1 | Derivatives in the root `__PROCESSED` and how they rejoin their shot |
| `G1`–`G4` | §0.2 | Other people's media: opt-in, per batch, marked with an author |
| `N1`–`N13` | §2 | Dated folder names: prefix, weekday, time, day boundary, tails, count bracket |
| `C1`–`C16` | §3 | Groups: marker, description, span, count, contents, and every legacy spelling |
| `S1`–`S8` | §4 | The closed set of `__` subfolders inside a leaf, and where duplicates park |
| `H1`–`H11` | §4.1 | Parking areas: `__EMPTY_SUBFOLDERS` and `__ORPHANS` |
| `L1`–`L5` | §4.2 | Legacy `##   …   ##` containers: read, migrated, never written |
| `F1`–`F7` | §5 | File names: leading stamp, RAW marker, suffixes, collisions, one representative per shot |
| `V1`–`V12` | §5.1 | Videos: placement, undatable ones (`__TO_RENAME__`), legacy `__VIDEOS` |
| `F9`–`F9e` | §5.1a | Two shots in one second: sub-second evidence, ordinal fallback |
| `F10`–`F10e` | §5.1b | `_LOWRES`: a claim about pixels, not bytes |
| `F8`–`F8e` | §5.2 | Author markers |
| `K1`–`K11` | §5.3 | Capture time: camera clocks, trips, re-dating |
| `X1`–`X16b` | §6 | Companions: naming, placement, previews, OCR text, motion-photo clips, orphans |
| `M1`–`M9` | §6.1 | Hash manifests |
| `T1`–`T9` | §7 | What any tool writing to the archive must and must not do |

**The rules the rest lean on.** A change that breaks one of these is wrong whatever
else it gets right:

- **T1, T2, T3** — never delete, never replace, report before writing.
- **N6, V4** — a date or a capture time is never invented or derived from contents.
- **F1** — the leading stamp is the join key; every companion finds its subject by it.
- **X5, X10** — a companion travels with its subject and sits one level below it.
- **C3, S1** — a group holds no media; the subfolder set is closed.
- **N7** — a capture at or before the day boundary belongs to the previous day.
- **T7** — a description a person wrote is never rewritten.
- **T8** — one definition per rule; read it from §8 or a central module.

---

## 0. Scope — what is governed, and what is not

Only `<YYYY>` trees are governed. A conforming tool MUST NOT descend into any
other root entry or report its contents. Present at the root today:

| Entry | What it is | Fate |
| --- | --- | --- |
| `____INGEST_PIPELINE` | Pipeline working folder (`INBOX`, `READY`, `.TMP`) | Transient |
| `____TO_SORT` | Legacy working folder | Transient |
| `__PROCESSED` | Edits and derivatives made outside the pipeline | **Migration source** — see §0.1 |
| `__LOGS` | Rename/restructure run journals (`_rename_journal_*.jsonl`, `_restructure_journal_*.jsonl`) for a run targeting the root itself. A run on a year tree journals under **that year** instead (J1) | Tool bookkeeping — see §0.3 |
| `_Innych` | Media from other people, e.g. a second photographer at the same event | **Opt-in ingest source** — see §0.2 |

### 0.1 `__PROCESSED` — derivatives to be reunited

Its contents are derivatives of shots that live in the archive, so they belong in
their subject's `__EDITED` (or `__EXPORTED`, `__RESIZED`). Matching is by the
leading stamp, like everything else. The problem is that editing tools rewrite
names and metadata, so some files arrive with no stamp at all and nothing to key
on.

| ID | Rule |
| --- | --- |
| D1 | A derivative SHOULD carry its subject's leading stamp, which is what keys it to the shot. One that does is filed under that shot's event folder automatically. |
| D2 | **A derivative with no usable stamp is never given an invented one** — the same rule as V4, for the same reason. It is not renamed from a neighbour, a folder name, or a file time. |
| D3 | Instead, **the dated folder supplies the date the filename lacks**: an unkeyed derivative MUST still come to rest inside the `__EDITED` of the event folder it belongs to, and its own name is kept byte for byte. The folder is then the only claim being made, and it is one a person made. That folder is a **leaf** (§3) — not because leaves are more precise but because a group may hold no `__EDITED` at all (C3), so there is no other legal resting place. |
| D3a | **"Somewhere in the trip" is not an attribution.** A person who can name the group but not the day has not finished D4, and no rule here finishes it for them: the file stays in `__PROCESSED` and is reported every run until someone picks a leaf. Reporting the same file indefinitely is the intended behaviour, not a defect — it is the archive saying a decision is outstanding. |
| D4 | Attributing an unkeyed derivative to an event is a **human decision**, not a tool's. Until someone makes it, the file stays in `__PROCESSED` and is reported. A tool MUST NOT distribute unkeyed derivatives by guesswork. |
| D5 | D3 is the **second exemption from F1** (after V10; F1 lists all three): a file inside `__EDITED` may open with something other than a stamp. A compliance checker reports it as unkeyed, not as malformed. |

### 0.2 `_Innych` — other people's media

Photos from someone else at the same event — a partner's camera, a friend's
phone. Wanted in the archive sometimes, for a fuller picture of the day; never
processed behind your back.

| ID | Rule |
| --- | --- |
| G1 | A foreign-origin folder is **never** ingested automatically. No run touches it, and nothing in it is renamed, moved or reported as a violation. |
| G2 | Merging is **opt-in and per-batch**: a person points a run at it deliberately. There is no configuration that turns it on for good. |
| G3 | Once merged, the files are ordinary archive media — renamed, stamped and sorted by the normal rules, so they interleave with the event's own shots by capture time, which is the point of merging them at all. |
| G4 | A merged file **carries an author marker** (F8). The camera symbol names the device, not the person: two people shooting the same model are indistinguishable by it, which is exactly the case merging creates. |

### 0.3 `__LOGS` — run journals

`tools/restructure_archive.py` and `tools/canonicalise_timestamp_names.py` each
append-only journal what an applied run did, so the run can be replayed
backwards (`--undo`) or audited afterwards. A journal belongs **with the tree it
describes**: it is written to `__LOGS` directly under whatever `target` the run
was given, so a year tree's journals sit under that year and are found by
looking where the work happened rather than one level out.

That makes `__LOGS` the one child a year folder may have besides its month
folders and `__DUPLICATES` (P6). It is admissible only because **every walk
skips it by name** (J2) — skipped by name and not by path, because a dry run
writes no journal and so has no path to skip, and would otherwise walk straight
into the journals earlier runs left. Without that skip a journal that outlives
its run would be renamed, parked, counted or reported on every subsequent pass.

| ID | Rule |
| --- | --- |
| J1 | A journal's default location is `__LOGS` **directly under the run's `target`** — `<YYYY>\__LOGS` for a year tree. Journals are never pooled across year trees: two years sharing one `__LOGS` would interleave in the same second (the stamp resolves no finer), and `--undo` would then replay one year's renames while reverting another's. |
| J2 | `__LOGS` is **tool bookkeeping only**: no rule in §1–§7 governs its contents, a conforming tool MUST NOT report it or what is in it as a violation, and every traversal MUST skip it **by name**. |
| J3 | An explicit `--journal <path>` overrides the default outright; that path is used exactly as given, `__LOGS` or not. |
| J4 | **A `__LOGS` sits directly under a year folder and nowhere else.** J2's exemption is for the folder journals go in, which is the run's `target` and a year tree (J1); one further down — under a month folder, inside a dated folder — is a folder in the archive like any other, and is reported. It is still never walked into: what is inside a `__LOGS` is unread and unreported wherever it sits, so J2's second half holds even for one J4 names. Nothing moves it: where a stray journal belongs, and whether it is still wanted at all, is a person's decision (L5). |

---

## 1. Path — `P`

```text
<ROOT>/<YYYY>/<NN>. <Month>/<dated folder>[/<dated folder>…][/<__SUBFOLDER>]
<ROOT>/<YYYY>/__DUPLICATES                    <- legacy year-level pool (S7b); written only as a last resort
<ROOT>/<YYYY>/__LOGS                          <- year-level subfolder (§0.3), never walked
```

| ID | Rule |
| --- | --- |
| P1 | `<ROOT>` is configured per run. Only its four-digit `<YYYY>` children are in scope; every other root entry is a working area and MUST be left alone (see §0). |
| P2 | Year folder name is exactly four digits. Nothing else at that level. |
| P3 | Month folder is `NN. Month` — zero-padded number, dot, space, **fixed English** month name (`01. January` … `12. December`). Never locale-derived. |
| P4 | **Directly under a month folder**, every entry MUST be a dated folder (§2) — leaf or group (§3) — or a parking area (§4.1); no loose file, and no taxonomy subfolder, which belongs inside a dated folder (§4). **Deeper**, every directory MUST be a dated folder, a parking area where H2 allows one, or an allowed subfolder (§4) inside a leaf. There is no fourth kind. |
| P5 | The year and month a folder sits under MUST match the date in its own name, after the N7 day shift. A folder that does not is **moved to the year and month its own name states** — the leaf case of what C12 does for a group, and asked the same way: only under `--apply`, and only after the move has been reported in full and confirmed. One confirmation covers the run, not one per folder: a run is one year tree, and a question asked sixty times is a question that stops being read. The date is never invented (N6) — a name nobody can parse is reported and left where it is, and the year folder a move needs is created if it is not there. |
| P6 | Directly under a year folder sit its **month folders**, optionally **one `__DUPLICATES`** (S7b — the legacy pool, still read), and optionally **one `__LOGS`** (§0.3). There is no fourth kind. A tool MUST NOT read either as a month folder, and MUST NOT walk into either looking for dated folders: what is in `__DUPLICATES` lost a name collision and is waiting for a person, not for the next pass, and `__LOGS` is tool bookkeeping no rule governs (J2). |

---

## 2. Dated folder names — `N`

```text
<prefix>[<tail>]

prefix:  YYYY-MM-DD_(Ddd)__HH.MM.SS      canonical — DOUBLE underscore before time
         YYYY-MM-DD_(Ddd)                date-only; legal, not preferred
```

| ID | Rule |
| --- | --- |
| N1 | Weekday is the fixed English set `Mon Tue Wed Thu Fri Sat Sun`. Never `strftime("%a")` — a Polish-locale host must not write `(pt)`. |
| N2 | The weekday is **decorative**. A wrong or stale one MUST NOT invalidate a folder; correct it, never reject it. |
| N3 | The time is the capture time of the folder's earliest file: earliest media where there is any, otherwise earliest `._exif` sidecar. **Earliest is taken over the whole subtree, not the top level** — a RAW in `__RAW` or a video in a subfolder dates the day as well as a representative does — and it is read off each file's **leading stamp** (F1), so a file without one (a `__TO_RENAME__` video, an unkeyed derivative) is ignored, never guessed at. For a group (§3) it is the earliest file in its whole subtree, and the group also carries the latest (C8). |
| N3a | **N3 is an equality, not a default.** A prefix whose time disagrees with the folder's earliest file is **corrected**, not left standing — a folder stamped before a later pass moved its early shots into a sibling names a photograph that is no longer in it. Only the time moves (N6), and T7 does not shield it: a labelled folder is retimed and its description kept. Two folders are never retimed this way: a group, whose two stamps are maintained together (C11), and a folder whose earliest file falls outside the pair of days N7 allows it — that one is reported as `MISTIMED`, because one misfiled stray must not rewrite the name of a day that was right. |
| N4 | Two folders in one month folder MUST NOT share a name. The time is what separates two events on one day — which is why date-only is legal but discouraged. |
| N5 | Historical prefixes `YYYY-MM-DD_(Ddd)_HH.MM.SS` (single underscore) and `YYYY-MM-DD__HH.MM.SS` (no weekday) MUST still be **read**. They MUST NOT be newly **written**. |
| N6 | Only the **time** half of a prefix may ever be derived from folder contents. The **date** MUST NOT — rewriting it would move the folder out from under its month folder. A date that cannot exist (`2026-02-31`) is reported, never invented. A group's start date is not derived from contents in this sense: it is read off the **names** of the dated folders beneath it (C5), each a claim somebody already made about a day. |
| N7 | **Day boundary.** A capture at or before `04.44.44` (configurable) belongs to the **previous** day's folder. A night running past midnight is one event. Consequence: a folder's date may legitimately be one day earlier than some of its files. |

### Tails

A leaf's tail says where it stands in review. Exactly one applies at a time:

| Tail | Meaning | Written by | Replaced when |
| --- | --- | --- | --- |
| none (bare prefix) | Legal, says nothing | anything that creates a dated folder | a tool marks it or a person names it |
| ` - __TO_SPLIT__(<counts>)` (N10) | A day not yet split into sub-events; the counts are the review job | intake and the canonicaliser, counts rebuilt every run | the grouper splits it or a person names it |
| ` - __TO_SPLIT__(…EMPTY)` (N10a) | No file anywhere beneath it | the canonicaliser, which then parks it (H4) | never — it is a record |
| ` - __TO_LABEL__` (N11) | Split or gathered, still unnamed | C4's migration; C16 for a group | a person names it |
| ` - <description>` (N8) | Named by a person — finished (T7) | a person | only by a person |

A folder that gains a dated child stops being a leaf and takes N9 instead (C1, C2).

| ID | Tail | Meaning |
| --- | --- | --- |
| N8 | ` - <description>` | Named by a human. **Finished** — no tool rewrites the tail. |
| N9 | `___GROUP___[ <description> ][___<end>][_(n=N)]` | Holds dated child folders and nothing else. Joined straight onto the start stamp — no space anywhere in it but the padding inside the brackets, and none outside them. The start stamp opens the name and the span end closes it. The description slot may hold N11 instead of a name. See §3. |
| N10 | ` - __TO_SPLIT__(<counts>)` | Day still to be split into sub-events. |
| N10a | ` - __TO_SPLIT__([f=N_]EMPTY)[_<n>]` | Holds no files anywhere in its subtree. The counts it carried go — there is nothing left to count. `f` states how many hollow subfolders still stand. |
| N10b | An `EMPTY` folder with no time takes `00.00.00`, so it still satisfies the full prefix of N1 rather than falling back to date-only. A folder emptied after it was named keeps its real time — N6 still forbids revising one. |
| N11 | ` - __TO_LABEL__` | Still to be described. On a day, the whole tail. On a group, the description slot inside the brackets (`…___GROUP___[ __TO_LABEL__ ]___2026-07-15_(Wed)__16.20.31_(n=3)`), which is where C1 puts a description whether or not there is one. It is a **question addressed to a person, not a description**: a tool reading a name must not treat it as one, or T7 would protect the one word meant to be replaced. Written by C16; removed the moment anything answers it. |
| N12 | ` - 1. ######` | Legacy placeholder. Read and converted to N10; never newly written. |
| N13 | ` - ____GROUP____[(d=N)][ - <description>]`, ` - __CONTAINER__[…]` | Legacy spellings of N9, with the span welded to the prefix instead of closing the name. Read and converted; never newly written. See C15, C15a. v1.2's ` __GROUP[ … ] ___<end>` — N9 with a space before the marker and before the end — is legacy too (C15b). |

**Count bracket** (N9/N10): letters in the fixed order `n i v e c s w f`, joined by `_`.

| Letter | Counts | Written when |
| --- | --- | --- |
| `n` | nested dated child folders | the folder is a group |
| `i` | top-level images | there are any |
| `v` | top-level videos | there are any |
| `e` | distinct **subjects** the subtree's `._exif` files name | the count ≠ media count in that subtree |
| `c` | `._exif` files beyond the first for any one subject | there are any |
| `s` | non-sidecar files below the top level | there are any |
| `w` | videos in `__VIDEOS_TO_RENAME` awaiting a name (V8) | there are any |
| `f` | subfolders in the whole subtree | the folder is `EMPTY` and has any |

`i`/`v` are the review job — they state what a grouper GUI will show.
`e`/`c`/`s`/`w` are audit markers: something the folder holds that `i`/`v` do not
account for. `w` differs from the others in that it is addressed to a tool, not
only to a reader — see V9.

**Discriminator.** `EMPTY` discards what told two emptied folders on one day
apart, so the second and later carry `_2`, `_3` … appended after the bracket, in
name order. This is the only place a conforming tool may resolve a name clash by
renaming rather than reporting it; N4 still holds, and everywhere else two
folders claiming one name is an anomaly to surface, not to paper over.

---

## 3. Groups — `C`

A **group** is a dated folder whose contents are other dated folders. It is the
archive's only nesting device, and it is one device, not two: a day split into
sub-events and a two-week trip to Norway are the same shape, differing only in
how far the span runs. Nesting is unlimited; two levels (trip → day, or day →
sub-event) is the norm.

A group holds **no media of its own** — that is what separates it from a leaf
dated folder, and it is what the marker announces. A person who opens one is
looking at structure, never at photographs; a tool that meets one knows there is
nothing in it to review, rate, stamp or de-duplicate at this level.

A group's name is four parts, and only one of them is a person's:

```text
2026-08-14_(Fri)__09.31.29___GROUP___[ Polska ]___2026-08-20_(Thu)__11.06.58_(n=31)
└──── start stamp ───────┘└── marker and ──┘└─────── span end ────────┘└ count ┘
                          └   description   ┘
```

The start opens the name so alphabetical order stays chronological (C10); the
description sits where a reader looks next, in brackets padded a space each
side; and the two things rebuilt from the subtree on every run — the far end of
the span and the count — close it, together, out of the way, divided from each
other by the `_` the stamps already use between their own parts (C6a). The three
parts are joined by the same `___` both times (C6), with no space: the name is
one token in a listing, and the only air in it is the padding around the one
part a person wrote.

| ID | Rule |
| --- | --- |
| C1 | A dated folder holding ≥1 dated child folder MUST carry `___GROUP___[ <description> ]` **directly after its start stamp**, with no space between them, so it is distinguishable from a leaf at a glance and by regex: `2026-08-20_(Thu)__09.14.02___GROUP___[ Norway ]___2026-08-27_(Thu)__18.31.50_(n=7)`. The brackets are always written and always padded a space each side; an unnamed group carries N11 inside them rather than emptying them (C16). |
| C1a | **An undated folder holding dated child folders is a group nobody stamped** — `Powrot\` beside a trip's days. Below month level, a conforming tool gives it the start stamp, marker and span its subtree states (C5–C9) and keeps its whole name as the description, verbatim (T7): `Powrot` → `2026-09-24_(Thu)__01.02.44___GROUP___[ Powrot ]___2026-09-24_(Thu)__02.01.41_(n=2)`. **Special folders are never promoted**: anything `_`-prefixed (the taxonomy of §4, parking areas, `___OTHER`, the working folders of §0), and the legacy containers of §4 — they are structure, not events, and nothing beneath one is looked at. The year and month levels are structure too. If the start lands in another month, C12 applies. |
| C2 | A leaf dated folder MUST NOT carry the marker. Adding or removing the last dated child flips it; a conforming tool maintains it. |
| C3 | **A group's contents are closed.** Exactly four kinds may sit in one: dated leaf folders, dated groups, at most one parking area of each kind (§4.1) — the `__EMPTY_SUBFOLDERS` holding the children it has emptied, the `__ORPHANS` holding companions whose subjects have gone — and at most one `__GEOLOCATIONS` (C3a). No media, no loose files of any kind, and no other taxonomy subfolder (§4) — a group has no files for an `__EXIF` or a `__RAW` to be about. |
| C3a | **`__GEOLOCATIONS` is the one taxonomy subfolder a group may hold.** A track covering a fortnight in Norway is about the *group*, the way a sidecar is about one shot: filing it under the day it happens to start says something false, and cutting it into seven daily fragments edits a recording to fit the folders. So it is admitted here, and narrowly — geodata only (§8 `extensions.geodata`), never media, never a further subfolder — which leaves C3's real claim standing: a person or a tool that opens a group still finds nothing in it to review, rate, stamp or de-duplicate. A `.gpx` whose span fits inside one dated child belongs in **that child's** `__GEOLOCATIONS`; this one is for the tracks no single child can hold. It is *hand* in the sense of S3: recognised and preserved, never auto-populated — deciding a track spans a whole group is a reading of the track. Its contents are **excluded from the group's span and from its counts**, exactly as a parking area's are (H5, C14): a group states the extent of the photography it holds, and a track is a record of the trip, not a shot taken during it. |
| C4 | Loose media met in a group is **moved down, never deleted and never renamed**: the shots are gathered into a dated child folder of their own by the ordinary rules — day boundary per N7, time per N3, tail ` - __TO_LABEL__` because no person has named them yet — and their sidecars and companions travel with them (X10), which carries the taxonomy subfolders holding those companions down one level too. A tool MAY perform this: the child it creates invents no date (N7 fixes the day, N3 the time) and no name (`__TO_LABEL__` is precisely the refusal to name one), which is what separates it from the inventions N6, D4 and V4 refuse. It writes only under `--apply`, and only after naming the group, the shots and the child it proposes, and getting a yes — the way step 2 prompts. Without `--apply` it reports. This is a **migration action**; after it, nothing ever writes media into a group again. |
| C5 | A group uses the **same prefix convention** as any dated folder (§2). Its start **date** is the date of the earliest dated folder anywhere in its subtree — a day boundary already applied (N7) — and its start **time** the capture time of the earliest file in its **whole subtree** (N3). The date comes off folder names rather than file stamps on purpose: a day folder is a claim about a day, and one misfiled stray must not drag a trip back a year. A subtree whose earliest file predates every dated folder in it is reported, and the group left as it is. The group's own date is not consulted: a group whose earliest child is from the day before now says the day before. |
| C6 | **A group states both ends of its span, always** — `___<end>` closing the name, straight after the description's closing bracket and before the count. The name therefore carries an initial timestamp and a final one, and the range between them is exactly the extent of what the group holds. Three underscores, the same run that opens the marker: the name's three parts are joined the same way both times, by a run one longer than the `__` a stamp uses between its own date and time, so a join between parts cannot be misread for a stamp's own separator. |
| C6a | The count is written **`_(n=N)`**, divided from the span end by an underscore. A bracket opening straight off the seconds — `…11.06.58(n=31)` — reads as part of the time, and the underscore is the same divider the stamp uses between its own parts, so the name breaks where a reader already expects it to. The separator belongs to the bracket: a folder with no dated children writes neither, never a trailing `_`. Read-old/write-new reaches it too — a name written without the separator still states its count. |
| C7 | The end is **always the whole canonical stamp** of N1, weekday included — `___2026-08-27_(Thu)__18.31.50` — whether the span crosses a day or closes on the day it opened. There is no abbreviation: a time-only end (`___17.47.04`, v1.5 and earlier) made a reader work out which day was meant, and a fragment like `#27` made them carry the start's year and month across the separator. The time-only and abbreviated forms are read (C15c) and never written. |
| C8 | The end **time** is the capture time of the latest file in the subtree, in the same `HH.MM.SS` form as the start, and is always written. A cross-day end is therefore literally `format_stamp` of that instant: one grammar at both ends of the name, so a reader meets the same shape twice rather than a stamp and an abbreviation of one. |
| C9 | A single-day group still states its end, with its date — `…__11.03.27___GROUP___[ pier ]___2026-07-18_(Sat)__22.14.09_(n=2)`. The claim is the same as a cross-day group's and so is the spelling: both ends of every group are full stamps. A parser still tries the time-only shape **first** when reading a legacy end: offered to the date branch, `___17.47.04` matches the 17th and leaves `.47.04` standing, silently reading a time as a day of the month. |
| C10 | The **start** keeps the full canonical prefix (C5) and leads the name, so alphabetical order stays chronological and every parser still reads the start date and time unchanged. |
| C11 | **Both ends are tool-maintained, date and time.** Any run that adds, removes or retimes anything in the subtree recomputes the pair and renames the group — its start date included, which moves back or forward to wherever C5 now puts it. T7 — a folder named by a human is finished — protects the **description** in the tail, never the stamp. |
| C12 | A group sits under the month folder of its **start** (P5). If the start moves (C5, C11) into another month or year, the group is renamed where it stands and then moves with it — but never silently: a folder holding a fortnight of someone's life changing month is too large a surprise for a batch pass, so a tool moves it only under `--apply` and only after naming the group, the month folder it is in and the one it is bound for, and getting a yes. One prompt per group; a run that is refused reports and moves on, and P5 stands violated until a person says yes or moves it by hand. The date is still never invented (N6); it is read off the contents, which is the one thing a group's own name is made of. |
| C13 | A child's date MUST fall within the group's span ±1 day. A sub-event split near the day boundary can land on the neighbouring date; anything further is a violation. |
| C14 | Of the count letters (§2) only `n` — nested dated children — is ever written on a group. `i`/`v` cannot occur, C3 having removed them; `e`/`c`/`s`/`w` describe files a group does not hold. The one thing it may hold, a trip-wide track in `__GEOLOCATIONS` (C3a), is **not counted**: it would show up as `s`, and `s` exists to warn that files are hiding below the top level where a reviewer will not meet them. A track is not hiding. It is filed. |
| C15 | `__CONTAINER__` is the **oldest legacy spelling** of this marker. No tool ever wrote one — §3 proposed it and nothing implemented it — so the rename costs no folder on disk anything; a folder carries one only because a person typed it, or because a third party read this document at v0.8. It MUST still be **read** and converted; it MUST NOT be newly **written**, the same read-old/write-new rule as N5 and S5. |
| C15a | **Everything the pre-v1.2 name was** is a legacy spelling — read-old/write-new, the same rule as N5 and C15. All of it MUST still parse and none of it is written again: the `#` opener and the span welded to the start stamp (`…__09.14.02#2026-08-27…`); the `____GROUP____` marker opening a ` - ` tail with the description after it; `(d=N)` for the count; and the abbreviated ends `#27`, `#09-11` and `#2027-01-03`, with or without a `__HH.MM.SS` after them. A name is read in whichever shape it arrives and written back in the current one, which is the whole of the migration — there is nothing to convert but the names, and the run that touches a subtree rewrites them anyway (C11). |
| C15b | **v1.2's spaced spelling** is legacy too — ` __GROUP[ <description> ] ___<end>_(n=N)`, today's four parts with a space before the marker and another before the end. Read-old/write-new: it MUST still parse, either space alone included, and it is never written again. The two differ in nothing but the spaces, so a name converts by losing them the next time a run touches its subtree (C11); a group's order among its siblings does not change, because the start stamp in front of it is fixed-width. |
| C15c | **v1.3–v1.5's spelling** is legacy too — `___GROUP_[ <description> ]` (one underscore short of today's marker) and a **time-only** end `___HH.MM.SS` on a single-day group. Read-old/write-new: both MUST still parse and are never written again; the next run that touches the subtree (C11) rewrites the name with `___GROUP___` and the full end. |
| C16 | **A group nobody has named says so.** Its description comes from one of three places, in this order: a person (the group's own description, or the label it carried before it had children — never re-derived, T7); **agreement among its children**, when every direct dated child carries the same description, which invents nothing and is adopted verbatim; or, failing both, N11's `__TO_LABEL__` in the description slot. Anything short of unanimity — one child unnamed, or two disagreeing — is a name the tool would be making up, and N6's refusal to derive a date from contents is the same refusal one step over. The marker is deliberately **not sticky**: it is re-asked on every run, so a group picks up a name the moment its children agree on one or a person types one in. |

```text
2026\
  07. July\
    2026-07-15_(Wed)__08.14.02___GROUP___[ Sopot weekend ]___2026-07-16_(Thu)__21.40.55_(n=3)\
        2026-07-15_(Wed)__08.14.02 - morning beach\
            2026-07-15_(Wed)__08.14.02__f1.7__T1_180__L23.0.eq__I12__SG23U_HAS_RAW.jpg
            __EXIF\                          <- sidecar for the .jpg above it (X10)
            __RAW\
                2026-07-15_(Wed)__08.14.02__RAW__f1.7__…__SG23U.ARW
                __EXIF\                      <- sidecar for the RAW beside it (X11)
        2026-07-15_(Wed)__14.31.09___GROUP___[ pier ]___2026-07-15_(Wed)__16.20.31_(n=1)\
            2026-07-15_(Wed)__14.31.09 - the gulls\
        2026-07-16_(Thu)__09.10.44 - __TO_LABEL__\
            __GEOLOCATIONS\                  <- the day's track, inside the day (§4)
        __EMPTY_SUBFOLDERS\                  <- sub-events this group has emptied (H2)
            2026-07-17_(Fri)__00.00.00 - __TO_SPLIT__(EMPTY)
    2026-07-18_(Sat)__11.03.27 - __TO_SPLIT__(i=79_v=2_w=1)\
        2026-07-18_(Sat)__11.03.27__fNA__T---__LNA__I---s__SG23U.mp4
        __EXIF\                              <- stills and videos share it (V3)
        __VIDEOS_TO_RENAME\
            __TO_RENAME__VID_0034.mp4
            __EXIF\                          <- travels with the video (V8c)
    __EMPTY_SUBFOLDERS\                      <- days this MONTH has emptied (H2)
  08. August\                               <- a group sits under the month of its start (C12)
    2026-08-20_(Thu)__09.14.02___GROUP___[ Norway ]___2026-08-27_(Thu)__18.31.50_(n=7)\
        2026-08-20_(Thu)__09.14.02 - flight and Bergen
        2026-08-21_(Fri)__07.30.11___GROUP___[ the fjords ]___2026-08-23_(Sun)__19.02.44_(n=3)\
            2026-08-21_(Fri)__07.30.11 - Nærøyfjord
            2026-08-22_(Sat)__06.55.02 - Flåm
            2026-08-23_(Sun)__08.11.19 - the drive north
        2026-08-27_(Thu)__11.02.09 - going home
        …                                  <- four more days
        __GEOLOCATIONS\                    <- the whole trip's track (C3a)
```

---

## 4. Subfolders — `S`

Inside a dated folder, exactly these are permitted. All optional.

| Folder | Holds | Written by |
| --- | --- | --- |
| `__TO_SHARE` | Queued for sharing — not yet sent | hand |
| `__3D` | Stereo / 3D captures (MPO etc.) | hand |
| `___OTHER` | Fits nowhere else — **three** leading underscores | hand |
| `__DUPLICATES` | Burst discards, unused brackets, accidental duplicates a person put here, and the **byte-identical** collision losers a tool parks — S7. Never a `_DIFF` pair (F4c). A year-level one is still **read**, and written only as the last resort S7b names | tool |
| `__EDITED` | Non-destructive edits and masters — `.xmp`, `.psd`, high-bit `.tif` | tool |
| `__EXIF` | `._exif` sidecars, JSON camera logs | tool |
| `__EXPORTED` | Full-resolution exports for print/archive | tool |
| `__GEOLOCATIONS` | `.gpx` tracks and other event geodata | tool (a group's own is *hand* — C3a) |
| `__HASHES` | Content hashes / integrity records — the folder's one hash manifest, `manifest.tsv`. See M1–M9 | tool |
| `__NAS_DUPLICATES` | Files proved byte-identical to a copy already held in the permanent archive on the NAS — S8. Not a collision loser (that is `__DUPLICATES`, S7): the twin is elsewhere, not beside it | tool |
| `__OCR` | Text recognised out of an image — `.OCR.txt`. See X15 | tool |
| `__PANORAMAS` | Panorama sources and stitches | hand |
| `__PEOPLE` | Per-person crops / selections | hand |
| `__PREVIEWS` | Camera thumbnails and low-res proxies — `.thm`, `.lrv`, `.THM.jpg`, `.PREVIEW.jpg`. See X6 | tool |
| `__PROCESSED` | Edits and derivatives of this event's shots, made outside the pipeline. Same contents as the root folder of that name (§0.1), already attributed to one event | hand |
| `__RAW` | RAW originals, untouched | tool |
| `__RAW_EXTRACTED_JPGS` | JPEGs extracted from a RAW for a shot that already has a camera JPEG | tool |
| `__RESIZED` | Downscaled derivatives for web, social, email | tool |
| `__SHARED` | Already shared | hand |
| `__VIDEOS_EXTRACTED` | The video a motion photo carries, lifted out of it — `shot.jpg.MOTION.mp4`. A companion of the still, not a representative. See X16 | tool |
| `__VIDEOS_TO_RENAME` | Videos that could not be dated — tagged `__TO_RENAME__` (V8) | tool |

| ID | Rule |
| --- | --- |
| S1 | The set is **closed**. Any other subfolder is a violation — except a dated child folder (§3), which is structure, not a violation. |
| S2 | Subfolders MUST NOT nest inside each other, with one exception: a folder holding media may hold its subjects' sidecar folders, `__EXIF`, `__PREVIEWS`, `__OCR` and `__VIDEOS_EXTRACTED` (X10–X16). So `__RAW\__EXIF\` is legal and `__RAW\__EDITED\` is not. |
| S3 | Folders marked *hand* are recognised and preserved but MUST NEVER be populated automatically. |
| S4 | A tool MUST read these names from §8, not restate them as literals. |
| S5 | **No video folder in the ordinary case.** A datable video is a representative at the top level (V1). `__VIDEOS` and `__EXTRACTED_VIDEOS` were an earlier arrangement: they are **read** — recognised case-insensitively as taxonomy folders so an existing Windows archive is not reported as malformed and its companions can still be reunited — and **never written**, the same read-old/write-new rule N5 applies to timestamps. The restructure migration drains `__VIDEOS` per V12; `__EXTRACTED_VIDEOS` remains only recognised. Two renamed folders are read the same way and never written: `__EXTRACTED` (now `__RAW_EXTRACTED_JPGS`) and `__2_SHARE` (now `__TO_SHARE`). |
| S6 | `__PROCESSED` inside a dated folder is the **resting place a person chose** for derivatives the root `__PROCESSED` held (§0.1). It is recognised and preserved and, being *hand* (S3), never written to: D3 still routes what a tool can key automatically into `__EDITED`. Its files travel with their subject like any other subfolder's when an event is split. |
| S7 | **A collision loser is parked in the `__DUPLICATES` of the dated folder its subject sits in** (F4, L3, and the placement rules of §6). **A loser here means a file proved to be a byte-identical copy of another** — a `_DUPE`, or a companion that lost its place to an identical one. A pair whose bytes differ is not parked (F4c): it is a question about the event, and it is asked where the event is looked at — the timestamped event folder, never a group and never the year. A loser parked beside the file whose name it lost stays with its own event: it travels when that event is moved, renamed or regrouped; it is reviewed alongside the shots it belongs to; and it survives the year tree being reorganised around it. It shares the folder with what the table describes — burst discards and unused brackets a person put there — because both are the same thing to a reviewer: a file from this event that is not the representative. |
| S7a | **A group never holds one.** C3 allows a group no files but geodata, so a tool resolving where to park climbs past a group to the dated folder below it. |
| S7b | **`<YYYY>\__DUPLICATES` is read, and written only as a last resort.** The one loser a tool still parks there is one whose subject sits in **no dated folder at all**, so there is no event to park it beside (S7); nothing else is ever added to it. Earlier versions pooled a whole year's losers there, and an existing archive still has one; it is recognised as a legal year child (P6) and MUST NOT be reported as malformed. Nothing drains it automatically — where each of those files belongs is a decision for a person (L5). The pooling was reversed because it optimised the wrong thing: counting a year's losers got easier, and putting any one of them back got impossible, since two folder levels from its event nothing but the file's own name says where it came from. |
| S8 | **`__NAS_DUPLICATES` holds a file proved byte-identical to a copy that is already in the permanent archive** — equal size and equal digest, confirmed by the archive index at the moment of parking, which also checks that the twin is still on disk (M7). It is parked in the dated folder its subject sits in, the placement S7 gives a collision loser and for the same reason: it stays with its event. It is a separate folder from `__DUPLICATES` because the two answer different questions: a `__DUPLICATES` file has its twin beside it, a `__NAS_DUPLICATES` file has its twin on another machine, and a reviewer must be able to tell which. Parked, never deleted (T1). Excluded from the manifest and from the archive index (M2), or a parked file would make its own twin look already safe. |

### 4.1 Parking areas — `H`

A **parking area** is a named folder that sits **where dated folders sit** —
directly under a month folder, or inside a group beside its dated children —
and holds what has been taken out of circulation rather than media of its own.
It is a sibling of what it takes, which is the whole of its placement rule: a
day emptied out of a month folder is parked in that month folder, a sub-event
emptied out of a group is parked in that group, and neither leaves the level it
was on.

It is not a taxonomy subfolder: those live *inside* an event folder and hold
that event's files. It is not a group either: a group is dated, described and
full of live events (§3), where a parking area is undated, machine-named, and
the place things go to stop being offered for review.

| ID | Rule |
| --- | --- |
| H1 | A parking area MUST carry no dated prefix, so a scan looking for dated folders neither matches it nor mistakes it for an event. A restructuring tool MUST NOT descend into one after it has normalized the parking areas: parked folders are records, not live events. |
| H2 | A parking area MAY appear at any level where a **dated folder** may appear — as a direct child of a month folder, or of a group (§3) — at most one of each kind per level (H4), created on first use. It MUST NOT appear anywhere else, and in particular never inside a **leaf** dated folder or inside a taxonomy subfolder: those hold one event's files, and a parked folder is not one of them. |
| H3 | `__EMPTY_SUBFOLDERS` holds **dated folders**, which keep their own names and go on obeying §2, plus legacy-container folders verified absolutely empty under L4. Moving a folder into one does not otherwise rename it. |
| H4 | The set is closed, as §4's is. Today there are exactly two: `__EMPTY_SUBFOLDERS`, for day folders emptied of every file — parked rather than offered to a grouper — and `__ORPHANS` (H9). |
| H5 | `__EMPTY_SUBFOLDERS` contains no loose files of its own, and no parking area is ever treated as a dated group. A parking area's dated children are excluded from grouping, companion reconciliation and group-span calculation — so a group's span (C6) is computed as though its parking area were not there, and parking a folder never restates the span. |
| H6 | A parking area found where H2 does not allow one — inside a leaf dated folder, inside a taxonomy subfolder — is **hoisted to the nearest level above it that does**: the first month folder or group on the way up. Its entries are merged into the parking area **of the same name** at that level — the two kinds are never pooled — a name already taken gaining `_2`, `_3` … (a file, H10's prefix) rather than being overwritten. Once every entry has moved and the shell is verified to hold nothing at all, the shell is removed (T1). An unreadable or non-empty shell is left exactly where it is and reported. |
| H7 | A parking area **above** the level it should be on — directly under a year folder, say — is reported and never moved. Pushing one down would mean deciding which month each folder in it belongs to, which is a different question from hoisting and nobody has asked it. |
| H8 | Parking the last dated child out of a group makes that group a leaf (C2), which makes its parking area misplaced under H2. The next run strips the marker and hoists the area; the two rules settle in that order, and a run that finds the intermediate state has not found a violation to be alarmed about. |
| H9 | **`__ORPHANS` holds companions whose subject is nowhere in the archive** (X4), and nothing else: files only, no directories, no media. It is a parking area in every other respect — H1, H2, H6 and H7 apply to it word for word — and it is the one whose contents are loose files, which is what H5 exempts it from. Placement is H2's rule and no other: the `__ORPHANS` on the nearest level at or above the orphan that may hold a parking area. |
| H10 | **A name already taken in `__ORPHANS` gains a numeric prefix** — `_2_shot.jpg._exif`, `_3_shot.jpg._exif` — never a suffix, and nothing is overwritten. A companion is recognised by its trailing extension and by nothing else (X2), so `shot.jpg._exif_2` would stop reading as a sidecar; the end of the name is the part that must survive being parked. Two events can each strand a sidecar of the same name and both belong in the record. |
| H11 | An orphan is **moved, never deleted**, and a parking area is never walked into again (H1) — so a second run over the same archive parks nothing twice, and one already parked is not re-offered as a companion looking for a subject. Where an orphan has no level above it allowed to hold a parking area (H2), it is left exactly where it is and reported. |

**Empty means no files**, at any depth; subfolders below it are not files and
do not keep a folder out — they travel with it, which is what `f=N` in the
name is still counting after the move. **Every dated folder is a candidate**,
whatever it is called: marked, placeholdered, or named by a person. H4 is about
what a folder holds, and H3 parks it under its own name, so nothing a name
recorded is lost by moving it. Emptiness is re-read off the disk before
anything moves, never taken from the `EMPTY` bracket, and a name already taken
in the parking area gains N10a’s discriminator. A folder still holding a dated
child is left for the next run, which is H8.

### 4.2 Legacy containers — read, migrated, never written

Before every subfolder gained its `__` prefix the legacy CLI wrote a different
set, and an archive this old is still full of them. They are **recognised** so a
walk does not report them as unknown folders, and **migrated** where a modern
folder corresponds:

| Legacy container | Becomes | |
| --- | --- | --- |
| `##   RAWs   ##` | `__RAW` | migrated |
| `##   EXIFs   ##` | `__EXIF` | migrated |
| `old_EXIF` | — | reported; the sidecars in it were already judged stale |
| `##   UNSUPPORTED EXTENSIONS   ##` | — | reported |
| `##   EMPTY FILES   ##` | — | reported |
| `##   NOT_ENOUGH_INFO FILES   ##` | — | reported |
| `##   DUPLICATE_FILE_NAMES FILES   ##` | — | reported |

| ID | Rule |
| --- | --- |
| L1 | A legacy container MUST NOT be newly written. Same read-old/write-new rule as N5 and S5. |
| L2 | Migration is a **rename** where the modern folder does not exist, so it cannot half-finish; a **file-by-file move** where it does. |
| L3 | A name collision during the move is settled by **checksum**, never by overwriting: identical is parked `_DUPE_`, different is marked `_DIFF_` (F4). |
| L4 | A container left **absolutely empty** — no file anywhere beneath it, checked and not assumed — is parked in the parking area **beside the dated folder it sat in** (H2: the nearest month folder or group above it), numbered `_2`, `_3` … when that name is taken. One still holding anything is left where it is and reported. |
| L5 | A container with **no modern equivalent** is never emptied automatically. Where its contents belong is a decision for a person. |

---

## 5. Files — `F`

```text
YYYY-MM-DD_(Ddd)__HH.MM.SS[.<sss>][__RAW]__f<ap>__T<exp>__L<focal>__I<iso>__<CAM>[__@<AUTHOR>][_<n>][_HAS_RAW|_FROM_RAW][_HAS_EDIT].<ext>

2026-08-14_(Fri)__15.32.01__f1.7__T1_180__L23.0.eq__I12__SG23U.jpg
2026-08-14_(Fri)__15.32.01__RAW__f8.0__T1_250__L50__I100__6D.CR2
2026-08-21_(Fri)__20.43.52.433__f2.4__T1_50__L69.0.eq__I100__SG23U.jpg   two shots in
2026-08-21_(Fri)__20.43.52.633__f2.4__T1_50__L69.0.eq__I100__SG23U.jpg   one second (F9)
```

| ID | Rule |
| --- | --- |
| F1 | The **leading timestamp** follows §2 exactly — same canonical form written, same historical forms read. It is the archive's join key: sidecars, RAWs and videos find their representative by it. A tool that renames files MUST preserve or correctly rewrite it. **Three kinds of file are exempt**, and §8 `files.leading_stamp_exemptions` is the list: a `__TO_RENAME__`-tagged file (V10), an unkeyed derivative in `__EDITED` (D5) and a hash manifest (M9). A parked orphan is not a fourth: H10's numeric prefix sits in front of a stamp that is still there. |
| F2 | `RAW__` after the timestamp marks a RAW file. RAW extensions are **uppercase**; lossy extensions **lowercase**. |
| F3 | Semantic suffixes announce how the shot was taken and what else exists, in this fixed order: `_HAS_RAW` **or** `_FROM_RAW`, then `_HAS_EDIT`. Extension follows all of them. `_HAS_*` names a sibling elsewhere; `_FROM_*` names this file's own provenance. |
| F3a | The two RAW suffixes are **mutually exclusive**: `_FROM_RAW` already says a RAW exists, so it never carries `_HAS_RAW` as well. |
| F3b | Earlier names `_RAW` (has raw), `_EXT` (extracted) and `_EDT` (has edit) MUST still be **read** and MUST NOT be newly written — the N5 rule again. `_RAW` was the ambiguous one: on a camera JPEG it read as *this is a RAW*, the sense `RAW__` carries inside a filename, when it meant *a RAW exists*. |
| F4 | Collision suffixes: `_DUPE_<md5>_<n>`, `_DIFF_<md5>_<n>`, `_LOWRES_<md5>_<n>`. `_DUPE` is a byte-identical loser; `_DIFF` marks a file that claimed the same name with **different** bytes, which is a defect a person has to settle; `_LOWRES` is a smaller *rendering* of the shot that kept the name (F10). All three are written by companion placement (§6), by the rename stage, and by the legacy-container migration when it meets the same collision (L3). A `_DUPE` loser is parked in the `__DUPLICATES` of its own **dated folder** (S7); a `_DIFF` pair is not parked at all (F4c). |
| F4a | **`_DUPE` is a claim about the other file, and it is only true when the two match.** A file whose bytes differ is a `_DIFF` or a `_LOWRES`, never a `_DUPE` — the checksum written into one name is evidence about a pair, and naming a byte-different file a duplicate makes the archive assert something it can disprove. Two files that share a name are not even a collision when they are two exposures: that is F9, and it is settled before any of these suffixes is considered. |
| F4b | **`_LOWRES` is a claim about resolution, and only the pixel count can support it** — F10. A file that is merely lighter is not a lower resolution of anything. |
| F4c | **A `_DIFF` is worn by both files, and neither keeps the uncontested name.** Two files whose bytes differ have no loser to name: one of them is wrong and which is precisely what nothing here knows, so **both** are renamed `<name>_DIFF_<own md5>_<n>` and **both** stay at the top level, where a representative goes. A tool MUST NOT choose between them on file dates or byte sizes — a modification time is when a copy was written, not when a shutter opened, and a smaller file is a differently compressed one, not a worse one. Ranking on those put one of two unexamined images at the top level wearing the archive's canonical name for that shot, which is an answer the archive cannot support (V4). A **person** may still name a winner, and only a person: that is a judgement about pictures, which is the decision these marks exist to reserve. |
| F4c-0 | **F4c is about media, not companions.** A `._exif` or a preview is named *after its subject* (X1), so a sidecar wearing `_DIFF` would name a subject that does not exist and be reported as an orphan the next pass. A companion that loses its place to a byte-different one therefore still goes to `__DUPLICATES` — it is the one thing in that folder that is not a proved copy, and it is there because there is nowhere else a companion can legally be. |
| F4c-i | **It follows that the uncontested name is free, and must stay free.** A tool looking for the file already holding a shot's name MUST also look for the `_DIFF` family made from it — asking only "is this name taken?" files a third copy under a name the pair has already vacated, and leaves the folder showing one confident representative beside two files marked as questions. This is F9c-ii's rule applied to a second way the same name can be spelled. |
| F4c-ii | **`_DIFFERS_<md5>_<n>` was the earlier spelling of `_DIFF`** and MUST still be **read** — the N5 rule again — and MUST NOT be newly written. A repair pass cannot fix a name it cannot parse. |
| F5 | **One representative per shot at the top level, at most.** Every other version of the shot goes in a subfolder. |
| F6 | A camera-produced image is the preferred representative. For a RAW-only shot one selected extraction may stand in; the others go to `__RAW_EXTRACTED_JPGS`. |
| F7 | RAW originals, sidecars, edits, exports, resizes and duplicates MUST NOT sit at the top level. *Why:* the top level is what a grouper GUI shows and what `i`/`v` count. A file in a subfolder is a file the reviewer never sees — which is what `s` exists to announce. |

### 5.1 Videos — `V`

A video is media, not a companion. Where its own metadata can date it, it is
named and placed exactly like a still and needs no rules of its own; §5.1 exists
for the case a still almost never hits — a container format that carries no usable
capture time.

```text
2026-07-15_(Wed)__14.22.30__fNA__T---__LNA__I---s__SG23U.mp4   dated from its own metadata
__TO_RENAME__VID_20150612_004411.mp4                           undatable; tagged, in __VIDEOS_TO_RENAME
```

| ID | Rule |
| --- | --- |
| V1 | A video whose capture time is readable from its own metadata is a **representative** (F5). It sits at the **top level beside the images**, named by the F-grammar, and MUST NOT be routed into a subfolder. It counts into `v`. |
| V2 | Fields the format does not carry take the placeholder tokens the grammar already defines — `fNA`, `T---`, `LNA`, `I---s`, `NOID` — rather than being omitted. The token count is what keeps the name parseable by position. |
| V3 | **A video's sidecar is not segregated by media kind.** A top-level video sits in the dated folder, so by X10 its sidecar goes in that folder's `__EXIF`, beside the images' — named per X1 (`clip.mp4._exif`). A tool MUST NOT create a video-only sidecar folder alongside it. |
| V4 | **A capture time is never invented.** A video whose own metadata gives no usable one is not dated from its neighbours, its position, or its file times. A stamp in the canonical form is a claim that the camera recorded that moment; a derived one is indistinguishable from a read one once written, and the archive would carry a fact it never had. |
| V5 | Such a video is **tagged and moved** instead (V8) and left for a person. Interpolating from the surrounding stills is a reasonable idea and may come back — see the reserved `__EST__` marker below — but not as an automatic rewrite of a name that is meant to be evidence. |
| V8 | A video with no usable capture time of its own MUST NOT be guessed at. It is **tagged and moved**: the name becomes `__TO_RENAME__<original name>` and the file goes to **`__VIDEOS_TO_RENAME`**. The run **warns**, and the folder carries `w=N` in its count bracket so the backlog is visible in Explorer without opening anything. |
| V8a | The tag is a **prefix**, and the original name follows it **byte for byte** — that name is the only remaining evidence of the file's identity, and often holds the real time in a form nothing could parse. Stripping a known prefix recovers it exactly; no other part of the name is touched. |
| V8b | Tag **and** folder, not either alone. The folder is positional and is lost the moment the file is dragged elsewhere; the tag travels with the file and says what is wrong with it wherever it ends up. A tool finding a `__TO_RENAME__` file outside `__VIDEOS_TO_RENAME` MUST report it rather than assume it was resolved. |
| V8c | A tagged video's sidecar and previews travel **with it**, landing in `__VIDEOS_TO_RENAME\__EXIF\` and `__VIDEOS_TO_RENAME\__PREVIEWS\` per X10 and renamed per X1 (`__TO_RENAME__VID_0034.mp4._exif`). This is X10 applied, not an exception to it: the sidecar follows its subject's folder, so the unresolved unit stays together for the tool that will resolve it instead of leaving a stamp-less sidecar among stamped ones upstairs. |
| V9 | `w=N` is a **standing request for the cleanup tool** (§7), not a transient log line. It is cleared only when the videos are named, and only by a tool that had the user in the loop. |
| V10 | A `__TO_RENAME__` name is **exempt from F1** (the first of the three F1 lists) — it deliberately does not open with a stamp, because there is no stamp to write and a guessed one would be indistinguishable from a read one. A compliance checker MUST recognise the tag rather than report the missing stamp. |
| V11 | Resolving a tagged video means: write the real stamp, drop `__TO_RENAME__`, move it back to the top level **with its sidecar and previews following it into the top-level `__EXIF`/`__PREVIEWS` (X10)**, and decrement `w`. All of it together — a tool that renames without moving, or moves the video without its companions, leaves the archive lying about itself. |
| V12 | **Legacy `__VIDEOS` migration.** The restructure tool treats the folder name case-insensitively. A video whose filename already opens with a readable stamp moves one level up unchanged. Otherwise only intrinsic camera/container fields (`Date/Time Original`, `Media Create Date`, `Track Create Date`, `Create Date`) may supply the F-grammar timestamp; filesystem create/modify/access times never may (V4). If ExifTool cannot inspect the file, it is left and reported — failure to read is not proof that no timestamp exists. If inspection succeeds but yields no intrinsic capture time, V8 applies. Sidecars and previews move and are renamed with their subject (X5/X6). Once the legacy folder contains no file anywhere beneath it, it is parked in the `__EMPTY_SUBFOLDERS` beside the dated folder it sat in (L4/H2), preserving any empty directory structure. |

**Matching the tag, not the folder.** The file tag `__TO_RENAME__` and the folder
`__VIDEOS_TO_RENAME` share a substring, so a naive search for `TO_RENAME` hits
both. They are still unambiguous: the tag is bounded by double underscores on both
sides **and** anchored to the start of a file name, the folder is a directory name
beginning `__VIDEOS_`. Match the tag as `^__TO_RENAME__` and the folder by exact
name — never by substring.

**Reserved: `__EST__`.** If interpolating a time from the surrounding stills is
ever adopted, the result must be marked `<stamp>__EST__<original stem>.<ext>` so
a derived time is never mistaken for a read one, must not feed N3 folder timing
while any read stamp exists in the folder, and must be replaced the moment a real
capture time is recovered. The marker is reserved for that; **nothing writes it
today** and a conforming tool must not.

Deciding *which* neighbours to interpolate between is the unsolved half. Ordering
by original name holds for one camera writing one sequence, but a device that
numbers video separately from stills (`VID_0034` beside `IMG_0033`) interleaves
wrongly, and a mixed-source day breaks it outright. Until that is settled, V4
stands: no invented times.

### 5.1a Two shots in one second — `F9`

A name built from the second, the camera and the four exposure settings gives a
burst, a bracket, or two taps of the shutter inside one second **one name** for
two photographs. That is not a collision — both files are representatives (F5),
both belong at the top level, and neither is a defect — so it is not settled
with a collision suffix. It is settled by making the stamp say what the camera
already recorded: which fraction of the second each shutter opened in.

The fraction is written **only where a second holds more than one shot**. It is
not a finer timestamp the archive keeps as a matter of course; it is the thing
that tells siblings apart, and on a lone shot there is nothing to tell apart. A
second that holds one file therefore carries the plain form, and one that comes
to hold one again has the fraction taken back off.

```text
2026-08-21_(Fri)__20.43.52.433__f2.4__T1_50__L69.0.eq__I100__SG23U.jpg
2026-08-21_(Fri)__20.43.52.633__f2.4__T1_50__L69.0.eq__I100__SG23U.jpg
```

| ID | Rule |
| --- | --- |
| F9 | **Siblings are separated by the sub-second the camera recorded**, written onto the time half of the stamp as `HH.MM.SS.<sss>` — exactly the digits `SubSecTimeOriginal` holds. It beats a counter on two counts: it is **true** (V4 — the number came off the camera, and no other number could be), and it **sorts into capture order**, which a counter assigned by discovery order does not. |
| F9a | **Only two differing fractions prove two exposures.** Both files record a `SubSecTimeOriginal` and the two differ — that is the whole test, and it outranks the `_LOWRES` size heuristic it is applied ahead of. Where **neither** records one, a burst and one photo saved twice are indistinguishable, and the pair is reported for a person rather than guessed at either way (V4, F8d, L5). Where **one** records one and the other does not, there is nothing to compare. Where both record the **same** fraction, it is one instant saved twice — F4's question. |
| F9a-i | **The fraction is read from the file, never from its sidecar.** A `._exif` is a copy of what the file said when metadata was last extracted, and a copy can end up describing a *different* file: an archive was found holding a shot whose `__EXIF` entry carried the fraction and shutter count of the other exposure in that second, left behind when the file at that name changed. F9a then compared a fraction against itself, concluded "one instant saved twice", and marked two genuine exposures as a collision. A collision is rare, so the cost of reading the bytes is paid only when one is being settled. The sidecar remains the fallback for the one case it is safe in: the file's own report carries **no capture time at all**, so it has said nothing about when the shutter opened — which is not the same as a camera stating it recorded no fraction, and that statement is final. |
| F9b | **A person may answer what F9a cannot prove.** Told that a reported pair is two different shots, the tool separates them with an ordinal `_<n>` written after the camera symbol and any author marker (F8), before the representative suffixes (F3). Numbering starts at **2**, so the ordinary case — one shot in a second — is never renumbered into `_1`, and the file already holding the name keeps it. |
| F9c | **A fraction is written where, and only where, a second holds more than one shot.** It exists to tell siblings apart, so on a lone shot it separates nothing and MUST NOT be written; on a shot that has one, every member of that second states the fraction its own camera recorded. A name that carries one where the second turns out to hold a single shot is **corrected** — the fraction comes off — exactly as N3 corrects a folder time that no longer matches its contents. |
| F9c-i | **Which second is crowded is a fact about a folder, not about a file**, so it is decided by whatever can see the whole second's worth of files at once — the rename stage over its batch and the folder it writes into, the fixing tool over an event folder. A name builder handed one file cannot decide it and MUST NOT try. |
| F9c-ii | It follows that a tool looking for the file already holding a shot's name MUST look for **both forms**, fractioned and plain: a second's membership changes as files arrive, so the same shot can be filed under either. Missing that files a re-ingested copy of an archived photo a second time, under a name nothing in the folder answers to. |
| F9c-iii | **Only a fraction EXIF actually records may be written** (`SubSecTimeOriginal`, F9). None is derived from arrival order, file times, or the neighbouring sibling's — V4's rule that a capture time is never invented applies to the fraction exactly as it applies to the second. A camera that recorded none leaves the name plain, and the pair is settled by F4 or by a person (F9b). |
| F9d | **The join key survives the fraction.** A stamp reader stops at the seconds, so a file carrying `.633` answers to the same `YYYYMMDDHHMMSS` as one without — which is what lets a sidecar or a RAW that records only the second still find its subject (F1, X1). |
| F9e | **Folders never carry a fraction.** N3 dates a folder from its earliest file, and a fraction of a second is not a fact about an event. §2's prefix grammar is unchanged. |

### 5.1b Lower resolution, not merely lighter — `F10`

`_LOWRES` says one file is a **downscaled rendering** of the file that kept the
name. That is a claim about pixels, and it was reached from bytes: anything
under half the weight of what it collided with was called low-resolution. Two
exposures of one scene differ by far more than half on JPEG compressibility
alone — a plain sky against a crowded railway carriage — so the archive filed
a photograph as a low-resolution copy of a *different* photograph, both
4000x3000.

| ID | Rule |
| --- | --- |
| F10 | **`_LOWRES` requires strictly smaller pixel dimensions.** Neither axis larger, at least one smaller. The byte ratio stays as a first filter — a downscale is always much lighter — but it decides nothing on its own. |
| F10a | **Equal dimensions are never a downscale**, whatever the file sizes say. The same picture re-saved at a lower quality is not a lower resolution of anything, and two exposures at one resolution are not versions of each other at all. |
| F10b | **Unknown is not smaller.** A file whose dimensions cannot be read is not demoted on a guess; it stays F4's question for a person. One axis larger and the other smaller is a **crop or a rotation**, not a downscale, and which it is is not decidable by a tool. |
| F10c | **The smaller file carries the suffix**, whichever side of the collision it arrived on. Naming the *incoming* file regardless is how a 7.4 MB original came to be labelled a low-resolution copy of a 2.0 MB one. |
| F10d | **A downscale is a derivative, not a representative**: it lives in `__RESIZED` (§4), never at the top level, and its sidecar goes to that folder's own `__EXIF` (X10). This is F7 applied to the one case that used to escape it. |
| F10e | Dimensions are read from the subject's sidecar, and the **group heading decides which pair is the picture's**: a JPEG carries its embedded thumbnail's dimensions in `IFD1`, and reading those would call a full-resolution file a downscale of itself. The thumbnail IFDs are refused; `Composite`, `File` and the EXIF groups are consulted in that order. |

### 5.2 Author markers — `F8`

The camera symbol says **what** took a shot. When an archive holds media from
more than one person — a partner's camera at the same event (§0.2) — it also has
to say **who**, because two people shooting the same model are indistinguishable
by the device alone.

```text
2026-05-14_(Thu)__10.30.00__f2.8__T1_250__L50.0__I200__C6D.jpg        the owner's — no marker
2026-05-14_(Thu)__10.30.00__f2.8__T1_250__L50.0__I200__C6D__@AK.jpg   someone else's
```

| ID | Rule |
| --- | --- |
| F8 | An author marker is `__@<SYMBOL>`, written **immediately after the camera symbol**, before any sibling ordinal (F9b) and any representative suffix (F3). Camera and author together are the file's provenance and belong side by side. |
| F8a | **The archive owner carries no marker.** Absent means "mine". Marking the owner too would mean renaming every file already in the archive to state what its absence already states. |
| F8b | The `@` sigil makes the token **self-identifying**: a tool can tell an author from a camera symbol without consulting a table. That matters for a convention other people's tools have to implement. |
| F8c | Symbols come from a table keyed by person, the same shape as the camera-symbol table — `author_symbols` in config, name → short symbol. Unlike camera models there is **no built-in table**: models are universal, the people in one person's archive are not. |
| F8d | A name the table does not know resolves to **nothing at all**, and no marker is written. Falling back to the owner would file someone else's photo as theirs, which is the one outcome the marker exists to prevent. Such a file is reported for a person to map. |
| F8e | Authorship is taken from where a batch was ingested (§0.2), or from EXIF `Artist` where the camera recorded it — the only claim a file can make about itself. Both resolve through the one table. |

### 5.3 Capture time and camera clocks — `K`

A camera clock is a wall clock that knows nothing about where it is. It misses
DST changes, is not reset when its owner flies, and drifts. Phones keep their
own time right; cameras do not. A folder sorted by name is only in time order
if every camera's stamp means the same thing, so the stamp a file is named by
is the **local time the shot was taken**, worked out from what the camera read
and a record of what its clock was doing.

| ID | Rule |
| --- | --- |
| K1 | **The leading stamp (F1) is local wall time** where the shot was taken: the zone of the trip in force at the true instant, otherwise home. Home is a country, and its DST is the zone's own, never typed. |
| K2 | **The camera's reading is never modified.** A tool MUST NOT write the capture time in a media file's EXIF. The `._exif` sidecar keeps `Date/Time Original` as the camera wrote it, and every stamp is derived from that reading plus the clock record — so re-deriving is idempotent, and removing a record entry and re-running reverses it. |
| K2a | **Here the sidecar is the source, not the file** — the opposite of F9a-i and X16b, and on purpose: re-dating reads every shot in a tree, and opening tens of thousands of media files over a network on each run is not practical where reading their sidecars is. The cost is F9a-i's hazard: a sidecar left describing a different file yields a wrong stamp. It is bounded, not removed, by K9's confirmation per folder and by every re-date being reversible (K2). |
| K3 | **The clock record is one file for every photo root**: `timezone.json` beside the configuration, never inside an archive. It holds `home`, `mobiles`, `trips` (country, local `from`/`to`), `camera_clocks` (per camera: the first reading *after* an adjustment, and what the clock then followed — `home`, `local`, `home-winter`, `home-summer`, a zone, or a fixed offset) `calibrations` (a reading against the true local time) and `order_accepted` (folders whose out-of-order names are expected, K8). |
| K4 | **Corrections are whole seconds.** A calibration's remainder is rounded half away from zero. The sub-second a camera recorded (F9) is kept exactly as written, so a shot's second and its fraction still belong together. |
| K5 | **Defaults shift nothing that was not recorded**, with one exception that is the point of the rule: outside every trip, a camera with no record is taken as right; **inside a trip**, a camera with no record is taken as still on **home** time, and its shots are shifted — reported as *assumed* wherever they are shown. A calibration's error applies constantly across its clock segment, back to the camera's first shot for the first one. |
| K6 | **A mobile's clock is never corrected.** A camera listed in `mobiles` is taken to show local time; a record of a clock or a calibration naming one is an error. |
| K7 | **A declared offset is evidence, never input.** `Offset Time Original` says what a camera's zone *setting* was; the zone setting and the clock are set independently, so nothing derives a stamp from it. Tools MAY report it. |
| K8 | **Name order may differ from time order, and that is reported, never fixed.** Local time repeats at a westward seam and in a DST fall-back hour. A tool MUST NOT bend a stamp to keep names in order; it reports the folder and the shots. Where the order is expected — a phone that switched to local time on landing — a person lists the folder in `order_accepted`, matched on its date and description (not its time, which re-dating may change, and not its root), and it is no longer reported. |
| K9 | **Re-dating a sorted shot is a move of its unit** (X10): the stamp in the subject's name and in every companion named after it is replaced and nothing after the stamp changes. A shot whose day changes (N7 on the new stamp) goes to the sibling dated folder with the same description, created in the month its date belongs to (P5); a folder's own date is never rewritten (N6). A taken name goes through F9; anything F9 cannot settle is an F4 question, reported and left. Re-dating requires `--apply` and a confirmation **per folder** — yes, yes to all remaining folders, or no. |
| K10 | **Evidence is reported, never applied.** A reading that goes backwards while the shutter counter goes forwards, a camera's declared offset changing, a phone's offset changing: each is printed with a ready-to-paste record line for a person to confirm. |
| K11 | **A video's reading is QuickTime time plus the offset its device recorded.** QuickTime `Create Date` is UTC by the format's definition; the device's wall-clock reading — the counterpart of a still's `Date/Time Original` — is that UTC plus `Android Time Zone` (Samsung) or `Time Zone` (Sony), or the wall time of a `Creation Date` / `Creation Date Value` carrying its own offset (Apple, Sony). The offset is used only to undo the device's own conversion, not as a statement of where it was (K7). With no offset recorded: from a mobile the UTC time is the true instant; from a camera it is taken as the camera's clock, since most write local time there. The device is named by `Camera Model Name`, else `Device Model Name`, else `Author` when that is a known camera; a name an earlier run filed under the unknown symbol (`NOID`) is corrected by re-dating once the device is known. A file's own times are never a capture time (V4). |

---

## 6. Sidecars — `X`

**Placement, in one line: a sidecar lives in `__EXIF` directly inside the folder
that holds its subject** — always exactly one level below the file it describes,
wherever that file has ended up. X10–X13 spell out what follows from that.

| ID | Rule |
| --- | --- |
| X1 | A sidecar keeps its subject's **full** name and appends its own extension: `shot.jpg._exif`, `clip.mp4._exif`. |
| X1a | Historical `._exif` names that omit the subject's extension (`shot._exif`) or differ only in extension case MUST still be **read**. They are matched case-insensitively by stem and rewritten to X1 using the subject's actual full name. If a JPEG and RAW share the stem, X10 location disambiguates them; more than one candidate at that location is reported, never guessed. |
| X2 | Therefore `Path.suffix` of a sidecar is `._exif`, never the media extension. That is what keeps sidecars out of media counts — match on the trailing extension, not by stripping it. |
| X3 | Therefore a sidecar carries its subject's capture time in its own name. A folder emptied of media can still be dated from what it left behind (N3). |
| X4 | **One sidecar per media file is the norm.** Any other ratio means a sidecar was orphaned when its image moved, or an image arrived without one — this is what `e` reports. A companion whose subject is **nowhere in the archive** is never deleted: it is the last record that the subject existed (X3), and it is parked in the `__ORPHANS` on the nearest level a parking area may sit on (H9), where it stops claiming a file that is not there. The archive is what "nowhere" is measured against — a pass over one folder must leave it alone, because there "nowhere" may mean one directory away. |
| X5 | A tool renaming or moving media MUST carry its sidecars with it, renaming them per X1. Orphaning a sidecar is a defect, not a side effect. |
| X6 | **Thumbnails and previews are sidecars** — a camera `.thm`, a GoPro `.lrv` proxy, any generated preview. They follow X1 (`clip.mp4.thm`, `clip.mp4.lrv`), travel with their subject (X5), and live in **`__PREVIEWS`**. |
| X6a | A preview a tool **generates** rather than lifts off a camera is a JPEG, and names itself with a **compound suffix** — `clip.mp4.THM.jpg` for a thumbnail, `clip.mp4.PREVIEW.jpg` for a full-size one. The compound is what makes it self-identifying: `Path.suffix` alone reads `.jpg` and would count the file as media, which X7 forbids, so previews are matched on the **longest** trailing extension and the compound forms are tested before the plain ones. |
| X7 | A preview is **never** a representative and **never** counted as media: not at the top level, not in `i`/`v`. It is one more file below the top level, so it counts into `s` like any other. |
| X8 | A preview is **not** counted in `e`. `e` compares `._exif` sidecars against media (X4); folding previews in would break a ratio that is only meaningful one-to-one. |
| X9 | A subject may have several previews of different kinds. They are distinguished by their own extensions, never by mangling the subject name. |
| X10 | **A sidecar sits in `__EXIF` directly inside the folder holding its subject** — one level below the subject, never two, never in an `__EXIF` further up. Top-level media (stills and videos alike, V1) therefore share the dated folder's own `__EXIF`; media parked in a subfolder uses that subfolder's `__EXIF`. |
| X11 | It follows that **any folder holding media may hold an `__EXIF`** — `__RAW\__EXIF\`, `__VIDEOS_TO_RENAME\__EXIF\`. This is the exception to S2 — shared by the other sidecar folders, `__PREVIEWS`, `__OCR` and `__VIDEOS_EXTRACTED` (X13, X15, X16) — and it exists so that moving a folder carries its sidecars with it instead of stranding them: locality is what makes the move atomic. |
| X12 | The exception is **one level and sidecar folders only**. `__EXIF` holds nothing but sidecars — no media, no further subfolders — and no other subfolder may nest in any other. `__RAW\__EDITED\` stays a violation. |
| X13 | `__PREVIEWS` follows X10–X12 exactly: previews sit beside their subject's `__EXIF`, one level below the subject (`__VIDEOS_TO_RENAME\__PREVIEWS\`). |
| X14 | After X1/X1a reconciliation, a restructuring run MUST generate a sidecar for every RAW still lacking one, using the RAW's own metadata through the configured ExifTool. It writes the canonical X1 name and places it per X10. Generation obeys T2/T3: dry run reports it, and an existing destination is never overwritten. A RAW ExifTool cannot read is left unchanged and reported. |
| X15 | **Recognised text is a sidecar** and lives in **`__OCR`**, by X10's rule exactly — one level below its subject, in the folder that holds it. It follows X1 (`shot.png.OCR.txt`), travels with its subject (X5), and counts into `s`, never into `i`/`v` or `e`. It is not filed in `__EXIF`: that folder holds what a *camera* recorded, where OCR text is a later reading of the picture, regenerable and revisable as engines improve. Keeping the two apart means a stale `__OCR` can be discarded wholesale without touching a single piece of capture metadata. |
| X16 | **A video extracted from a motion photo is a companion of the still** and lives in **`__VIDEOS_EXTRACTED`**, by X10's rule exactly — one level below its subject, in the folder that holds it. It follows X1 with a compound suffix, `shot.jpg.MOTION.mp4`, for X6a's reason: `.mp4` alone would make it media. It travels with its still (X5), counts into `s`, never into `i`/`v` or `e`, is never a representative, and carries no `._exif` of its own — what the camera recorded about the moment is the still's sidecar. |
| X16a | **A still carrying an embedded video MUST have its extraction.** The embedded copy is left where the phone put it: the still is never rewritten, and extraction only adds a file, never over one already there (T2). A dry run reports each still missing one; `--apply` extracts it. |
| X16b | **Presence is read from the file, never from its sidecar** (F9a-i's reason): a `._exif` written by an older ExifTool may not know the tag. Samsung's `EmbeddedVideoFile` is extracted first — it is the bare MP4 — then Google's `MotionPhotoVideo`, then, for the older Google `MicroVideo` format, the bytes its `MicroVideoOffset` points at, and only when they open as an MP4. An extraction that does not open as an MP4 is kept (T1) and reported. |

**X10 reaches further than videos — universal, and applied.** The rule governs
`__RAW` too: a RAW original lives in `__RAW`, so its sidecar is in
`__RAW\__EXIF\`, not the dated folder's own `__EXIF`. Same for `__EDITED`,
`__EXPORTED`, `__RESIZED` — any subfolder holding media.

A preview arrives in **camera form** — the subject's *stem* plus its own
extension, `GX010042.LRV` beside `GX010042.MP4` — because nothing has ever
renamed one. X6 requires previews to follow X1, and once a preview is in
`__PREVIEWS` the stem is all that would be left to pair it by, so a camera-form
preview is **renamed onto X1 as it moves**: `GX010042.LRV` becomes
`GX010042.MP4.lrv`. The extension is lower-cased, following the convention for
every other non-RAW extension. A stem shared by two subjects is not knowable
from the name, so that preview is left where it is and reported.

### 6.1 Hash manifests — `M`

A **manifest** is one file per dated folder recording what every file in it was
when a tool last read it: its size, its modification time and its content hash.
It exists so that a second tool — an archive index, a verifier — can learn the
hashes of a folder without reading a single photograph. It is not a sidecar: it
is named after no subject, pairs with nothing (X-rules do not apply) and is
never media.

| ID | Rule |
| --- | --- |
| M1 | **One manifest per dated leaf folder**, at `<dated folder>\__HASHES\manifest.tsv`. A group (§3) carries none: it holds only geodata (C3), which an index reads for itself. |
| M2 | **It covers every file below the dated folder, at any depth** — the taxonomy subfolders included (`__RAW\IMG_1.CR2`, `__EXIF\IMG_1.jpg._exif`) — **except** `__HASHES` itself, `__DUPLICATES` and `__NAS_DUPLICATES`. A file parked as a duplicate is not a copy worth finding, and listing it would let it vouch for its own twin. Paths are relative to the dated folder, with `/` as the separator. |
| M3 | **Format.** UTF-8, LF line ends, tab-separated. The first line is `# archive-manifest v1`, the second the column names `path`, `size`, `mtime_ns`, `algo`, `digest`. One row per file, sorted by path in ordinal order, so two runs over unchanged files write identical bytes. |
| M4 | **`algo` is `md5` today**, the digest lower-case hex — the one hash the archive already writes into `_DUPE_` names (F4a). A reader meeting an `algo` it does not know ignores that row and hashes the file itself; it never fails the folder. |
| M5 | **A row is advisory.** It says what the file was, not what it is. A reader trusts a row only when the file's size is equal and its modification time is equal **at whole-second resolution** (filesystems and copy tools differ below that); anything else is re-hashed. A row for a file that is gone is dropped; a file with no row is hashed. A mismatch is never an error. |
| M6 | **Only a tool writes it, only under `--apply` (T3), and it is regenerable.** Because its content is derived from the files and losing the old one loses nothing, M6 is the one place a tool may **replace** a file: write `manifest.tsv.tmp` beside it, then replace. This is a stated exception to T2, which guards content that cannot be regenerated. Nothing is ever deleted (T1). |
| M7 | **A reader never writes into the archive.** An index mounts it read-only, keeps the hashes of manifest-less folders in its own store, and answers "is this file present?" only after checking that the file it names still exists with that size. A stale index may miss a duplicate; it must never claim a copy that is gone. A manifest is written for a folder only by a tool run on purpose (a *seal*), never as a side effect of reading. |
| M8 | **A manifest travels with its folder.** Moving or renaming a dated folder moves its `__HASHES`, and nothing in it names the folder, so nothing is rewritten. Renaming a file inside invalidates that row (M5), not the manifest. |
| M9 | **It carries no leading stamp** and is exempt from F-naming (F1). It is not offered to a grouper or counted as a file of the event (N10a). |

---

## 7. Tool obligations — `T`

Any tool writing to the archive, first-party or third-party:

| ID | Rule |
| --- | --- |
| T1 | **No file and no non-empty directory is deleted.** Move, rename, report. A structural directory verified empty MAY be removed where a rule explicitly calls for it (H6); it carries no archive content to lose. |
| T2 | **Rename, never replace.** A move or rename MUST fail when its destination exists — an unexpected collision must fail loudly, not destroy the file it lands on. The rule is the **no-replace property**, not a function name: on Windows `os.rename` has it and `os.replace` does not, but on POSIX `os.rename` replaces silently, so a tool running there needs `renameat2(RENAME_NOREPLACE)`, a hard link followed by an unlink, or an exclusive create. |
| T3 | **Report before writing.** Default run is a report; changes require an explicit `--apply`; every applied change is journalled so it can be replayed backwards. |
| T4 | **Never follow reparse points** — junctions, symlinks, mount points. Refuse and report each. |
| T5 | **Resolve a mapped drive to its UNC once, up front.** A drive letter is a per-session alias that can be remapped between check and write. |
| T6 | **Long paths.** Windows syscalls cap at `MAX_PATH`; a deep tree needs the `\\?\` prefix or a walk silently comes back short. |
| T7 | **A folder named by a human is finished** (N8). Its tail is never rewritten. |
| T8 | **One definition per rule.** Read names, markers and patterns from §8 or from the project's central modules — never restate them inline. A convention defined twice drifts, and half the pipeline ends up writing names the other half cannot parse. |
| T9 | **Count what you hand to another program, and count it again when it comes back.** A tool that opens a folder in a program it does not control — the grouper GUI — counts that folder's **parent** before the window opens and again after it closes, journals both, and **stops the run** if any of four totals came back lower: **files**, **media**, **sidecars** (X6, so previews and OCR count) and **bytes**. Four, because none subsumes another: a sidecar lost while a state file arrives leaves the file count level, and a file overwritten in place leaves every count level and moves only the byte total. A sidecar is not a lesser file — X3 makes a stranded companion the only surviving evidence its subject existed. The parent, because splitting a day may legitimately consume the folder itself. T1 and T2 bind this project's own tools; a third-party one can only be watched, and a loss noticed on the next window is a loss noticed too late. |

### The fixing tool

Reports, does not fix, by default (T3). Reports every directory below a month
folder that is neither a dated folder nor an allowed subfolder — including
anything nested inside a subfolder except a sidecar folder (S2, X11). Does not
flag dated children (S1).
Maintains the `___GROUP___` marker (C2) and the two span stamps (C11), and converts
every earlier spelling wherever it meets one (C15, C15a, C15b, C15c). Stays out of §0
roots. Exit codes `0` nothing to do, `1` changes pending or failures, `2` error
— matching `tools/canonicalise_timestamp_names.py`.

---

## 8. Machine-readable definitions

**Normative, and in its own file: [`archive_standard.yaml`](archive_standard.yaml)**, beside
this document. A conforming tool parses that file rather than the prose above; the repo's
central modules (listed in the status document) mirror it, and `tests/test_standard_yaml_matches_code.py` fails when
the two disagree. Regexes are Python flavour, matching against a single path component.

Its top-level keys: `path`, `stamp`, `folder_tail`, `group`, `parking_areas`, `manifests`,
`subfolders`, `files`, `videos`, `sidecars`, `capture_time`, `extensions`,
`tool_obligations`. Wherever this document says "§8", it means that file.

---

## 9. Amending

The names and the taxonomy are load-bearing — hundreds of thousands of files are
already on disk in this shape. An amendment is a change to this document **and** a
migration for the existing archive, together, never one alone. Bump `version` in
§8 with any normative change.

v1.0 closed the last of the open questions. From here a change is an
**amendment** — a decision being revisited, with a migration attached — not a
decision that was still pending. A rule that turns out to be wrong is amended in
the open, with the reasoning kept in `docs/ARCHIVE_STANDARD_RATIONALE.md`: a rule
whose argument has been deleted is one that gets re-argued from scratch in a year.
Every amendment since v1.0 is recorded there, newest first, each with its migration.
What a change did to the code goes in `docs/ARCHIVE_STANDARD_STATUS.md`.
