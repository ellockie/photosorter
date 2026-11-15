# Photo & Video Archive Standard

**v1.8 — settled. Partially enforced by the restructure tool.**

The target structure of the photo + video archive on disk. It exists to (a) drive
the redesign of the **already-archived** material and (b) serve as the contract
that Photosorter and any third-party tool — group renamers, viewers, dedupers —
implement against. A tool that reads this file and follows §1–§7 will produce
folders and names the rest of the archive can join.

Only the sections explicitly marked implemented are enforced. Existing tools
are **not** otherwise assumed compliant.

**What v1.0 means, and what it does not.** Every rule here is decided: a tool
implementing one is implementing its final form, not a proposal that may move
underneath it. It does not mean the archive complies, and it does not mean this
repo implements all of it. The maintenance checker and prompted fixer in §7
are implemented; report-only findings still require human decisions. The sections
marked *Implemented* say what is enforced today; the rest is a contract waiting
for its tool.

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

**Settled — v1.0.** This section used to ask whether event-level attribution
was enough, or whether D3 should demand the sub-event folder. C3 answers it:
the only dated folder that may hold an `__EDITED` is a leaf, so "the event
folder" can only ever have meant the leaf, and the question was really about
what happens to a derivative nobody can place that precisely. D3a says: nothing
happens to it. It waits in `__PROCESSED`, reported, which is where D4 already
put it.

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

**Implemented** — `log_directory` in `tools/canonicalise_timestamp_names.py` is
the one definition (T8) of where a journal goes, and `is_log_folder` beside it
the one definition of what skips it; `tools/restructure_archive.py` calls both
rather than restating the rule, `walk_bottom_up` skips the folder for every
traversal built on it, and `tools/archive_compliance.py` exempts a year's own
from P6 and reports any other under J4.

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
| N4 | Two folders in one month folder MUST NOT share a name. The time is what separates two events on one day — which is why date-only is legal but discouraged. |
| N5 | Historical prefixes `YYYY-MM-DD_(Ddd)_HH.MM.SS` (single underscore) and `YYYY-MM-DD__HH.MM.SS` (no weekday) MUST still be **read**. They MUST NOT be newly **written**. |
| N6 | Only the **time** half of a prefix may ever be derived from folder contents. The **date** MUST NOT — rewriting it would move the folder out from under its month folder. A date that cannot exist (`2026-02-31`) is reported, never invented. A group's start date is not derived from contents in this sense: it is read off the **names** of the dated folders beneath it (C5), each a claim somebody already made about a day. |
| N7 | **Day boundary.** A capture at or before `04.44.44` (configurable) belongs to the **previous** day's folder. A night running past midnight is one event. Consequence: a folder's date may legitimately be one day earlier than some of its files. |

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

`d` is the **legacy spelling of `n`** (C15a): read forever, written never. It
was the wrong letter, because it read as "days" and a group's children are as
often sub-events of one day as they are days of a trip — `(d=4)` on a Saturday
split into four hours claimed four days. `n` claims only that four nested dated
folders are in there, which is all a group ever counted.

`i`/`v` are the review job — they state what a grouper GUI will show.
`e`/`c`/`s`/`w` are audit markers: something the folder holds that `i`/`v` do not
account for. `w` differs from the others in that it is addressed to a tool, not
only to a reader — see V9.

**`e` counts subjects, not files, and `c` is why.** One sidecar per media file is
the norm (X4), so the useful question is how many media are *covered*, not how
many `._exif` are lying about. Counting files let one fault mask another: two
sidecars naming the JPG and none naming the RAW totalled two against two media
and reported nothing at all. Split in two, that folder reads `e=1_c=1` — one
subject covered, one file too many — and both faults are visible.

In a folder in order, every subject is covered, so `e` is silent and `c` absent.
`c` is what companion placement (§6) settles: it compares the clashing files by
checksum and parks the loser, after which `c` goes and `e` matches.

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
part a person wrote. Up to v1.0 the
same four parts were written the other way round,
`…__09.31.29#2026-08-20_(Thu)__11.06.58 - ____GROUP____(d=31) - Polska`, which
put the longest run of digits in the name where the eye lands first and pushed
the one word anybody scans for off the end of the column. v1.2 wrote today's
order with a space before the marker and another before the end —
`…__09.31.29 __GROUP[ Polska ] ___2026-08-20…` — which split one name into
three words a narrow Explorer column wraps between (C15b).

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

### Implemented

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

**Why the span is written out and not computed.** Every other derived field in
this document is written into the name too — the counts, the weekday, the
group marker — for one reason: the archive is browsed by people in Explorer
and by tools that have not walked the subtree. A trip's dates are the first
thing a person wants from a folder they are looking at rather than opening, and
the second thing a checker wants before it decides whether to descend at all.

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

### Implemented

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

**Implemented** — `migrate_legacy_containers` in `companion_matching.py`, run by
the restructure tool. The names are read through `legacy_container_targets` in
`taxonomy.py`, which honours `config.json`'s `legacy.subfolders` (T8/S4). An
emptied container is parked only after a recursive file check returns empty.

### 4.3 Settled — v1.0

The questions this section carried are answered, and each answer is a rule
above rather than a note here. They keep the numbers they were asked under, so
the gaps are real: 4 and 5 below were 4 and 5 in the draft, and 2 and 3 were
settled in earlier versions and struck then.

- **Q1 — where does a collision loser go?** In the `__DUPLICATES` of its own
  **dated folder** — S7. *This reverses the v1.0 answer*, which pooled a year's
  losers at the year level on the reasoning that a single folder is a review
  somebody can sit down and do. That held only until the first one had to be
  put back: two levels above its event, nothing but the file's own name says
  where it came from, and the pooled folder survives no reorganisation of the
  year around it. Parked beside the file whose name it lost, a loser travels
  with its event and is reviewed with the shots it belongs to. The year-level
  folder is kept readable, and is written only for a loser that has no dated
  folder to be parked in (S7b).
- **Q4 — where does a whole trip's `.gpx` go?** In the group's own
  `__GEOLOCATIONS` — C3a. It is the single exception to "a group holds no
  files", and it is drawn narrowly: geodata only, excluded from the span and
  the counts, never auto-populated. What made a group cheap to walk was that
  there is nothing in it to review, and a track does not change that. The
  alternatives both damaged something real — filing a fortnight under the day
  it started says something false, splitting it per day edits the recording to
  fit the folders.
- **Q5 — may the tool create the `__TO_LABEL__` child C4 calls for?** Yes — C4 —
  under `--apply` and after a prompt. What N6, D4 and V4 refuse is *invention*:
  a date deduced from a filename, a name deduced from contents. This child
  invents neither. Its day comes from N7 and its time from N3, and
  `__TO_LABEL__` is the refusal to name it. Prompting is what keeps a
  mechanical move from being a silent one.
- **Q6 — what happens when C12 moves a group across a month folder?** It moves —
  C12 — under `--apply` and after a prompt, one per group. P5 is kept, which
  the report-only alternative gave up on, and no fortnight of someone's life
  changes month unannounced, which is what made moving it automatically the
  wrong answer.
- **Q6a — and a leaf under the wrong month?** It moves too — P5, v1.1 — under
  `--apply` and after one confirmation for the whole run. The report-only
  answer was the wrong one for the same reason it was wrong for a group: a
  finding that is correct, mechanical and repeated on every run is a finding
  people learn to scroll past, and the folder stays in the wrong month for
  years. A leaf is a smaller surprise than a fortnight, so the prompt is
  smaller too — one for the run rather than one per folder — but it is still
  asked, because a day changing month is still somebody's day moving.

Settling is not implementing. Q1 is what the placement pass already does; Q4 is
a folder a person files into; Q5 and Q6 are implemented by step 8's
prompted migrations. Unknown or ambiguous attribution is still reported.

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

**Implemented** (openspec change `camera-time-correction`): the intake stage
`timezone-and-travel` asks per proposed folder; restructure **step 0** re-dates
sorted folders; `tools/clock_evidence_report.py` (K10),
`tools/timezone_visualiser.py` and `tools/time_calculator.html` are read-only
aids. The engine is `src/pipeline_stages/timezone_engine.py`.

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

The gain is that a sidecar moves when its folder moves, so a `__RAW` dragged
anywhere arrives intact — the class of bug `companion_reconciliation.py` exists
to repair. The cost is a migration of the sidecars already in the archive, which
the fixing tool reports and moves.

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

A preview arrives in **camera form** — the subject's *stem* plus its own
extension, `GX010042.LRV` beside `GX010042.MP4` — because nothing has ever
renamed one. X6 requires previews to follow X1, and once a preview is in
`__PREVIEWS` the stem is all that would be left to pair it by, so a camera-form
preview is **renamed onto X1 as it moves**: `GX010042.LRV` becomes
`GX010042.MP4.lrv`. The extension is lower-cased, following the convention for
every other non-RAW extension. A stem shared by two subjects is not knowable
from the name, so that preview is left where it is and reported.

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

The one thing X6a settles that the camera forms did not: a generated preview is
a JPEG, so `Path.suffix` reads `.jpg` and the X2 rule — match on the trailing
extension — would count it as media. Matching the *longest* trailing extension,
compound forms first, is what keeps X7 true for a file the standard now expects
tools to write.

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
| Extensions, day boundary, collision suffixes, paths | `config.json` / `src/core.py` `default_config()` |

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

### The fixing tool (implemented maintenance steps 7 and 8)

Reports, does not fix, by default (T3). Reports every directory below a month
folder that is neither a dated folder nor an allowed subfolder — including
anything nested inside a subfolder except a sidecar folder (S2, X11). Does not
flag dated children (S1).
Maintains the `___GROUP___` marker (C2) and the two span stamps (C11), and converts
every earlier spelling wherever it meets one (C15, C15a, C15b, C15c). Stays out of §0
roots. Exit codes `0` nothing to do, `1` changes pending or failures, `2` error
— matching `tools/canonicalise_timestamp_names.py`.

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

---

## 8. Machine-readable definitions

**Normative.** A conforming tool parses this block rather than the prose above;
the repo's central modules (§7) mirror it. Regexes are Python flavour, matching
against a single path component.

```yaml
standard: photo-archive
version: 1.8
status: settled

path:
  levels: [root, year, month, dated_folder, "dated_folder*", subfolder]
  year: '^\d{4}$'
  year_level_entries: [month_folder, "__DUPLICATES", "__LOGS"]  # P6/S7/0.3 - no fourth kind
  year_level_duplicates_are_walked: false              # P6 - not a month folder, not descended into
  year_level_logs_are_walked: false                    # J2 - skipped by name, never reported
  logs_below_year_level: report_never_walk             # J4 - a __LOGS is a year's or nobody's
  misplaced_dated_folder:               # P5
    action: move_to_the_year_month_its_name_states
    date_from: folder_name_only         # N6 - never inferred from contents
    performed_by_tool: true
    requires_apply: true
    prompts_per_run: true               # one confirmation, all folders listed first
    creates_missing_year_and_month: true
    otherwise: report                   # a refusal, or a name that cannot be parsed
  month: '^(0[1-9]|1[0-2])\. (January|February|March|April|May|June|July|August|September|October|November|December)$'
  month_names:
    "01": "01. January"
    "02": "02. February"
    "03": "03. March"
    "04": "04. April"
    "05": "05. May"
    "06": "06. June"
    "07": "07. July"
    "08": "08. August"
    "09": "09. September"
    "10": "10. October"
    "11": "11. November"
    "12": "12. December"
  out_of_scope_root_entries: ["____INGEST_PIPELINE", "____TO_SORT", "__PROCESSED", "_Innych", "__LOGS"]
  migration_sources: {"__PROCESSED": derivatives}       # section 0.1
  opt_in_ingest_sources: {"_Innych": foreign_origin}    # section 0.2, never automatic
  tool_bookkeeping: {"__LOGS": run_journals}            # section 0.3, never reported as a violation
                                                        # J1: also at <YYYY>/__LOGS, per year tree

stamp:
  weekdays: [Mon, Tue, Wed, Thu, Fri, Sat, Sun]
  descriptor: "YYYY-MM-DD_(Ddd)__HH.MM.SS"
  strftime_write: "%Y-%m-%d_({weekday})__%H.%M.%S"
  date: '\d{4}-\d{2}-\d{2}'
  time: '\d{2}\.\d{2}\.\d{2}'
  # canonical form — the only one that may be WRITTEN
  write: '^(\d{4})-(\d{2})-(\d{2})_\((?:Mon|Tue|Wed|Thu|Fri|Sat|Sun)\)__(\d{2})\.(\d{2})\.(\d{2})'
  # every form that must be READ; groups = y,m,d,H,M,S
  read: '^(\d{4})-(\d{2})-(\d{2})(?:[ _]+\([A-Za-z]{3}\))?[ _]+(\d{2})\.(\d{2})\.(\d{2})'
  # folder prefixes only: the time half is optional. The "#" span end is the
  # pre-v1.2 position, welded to the prefix - read here, never written (C15a).
  read_folder_prefix: '^(\d{4}-\d{2}-\d{2})(?:[ _]+\([A-Za-z]{3}\))?(?:[ _]+(\d{2}\.\d{2}\.\d{2}))?(?:(#(?:(\d{2}\.\d{2}\.\d{2})|(?:(?:(\d{4})-)?(\d{2})-)?(\d{2})(?:(?:[ _]+\([A-Za-z]{3}\))?[ _]+(\d{2}\.\d{2}\.\d{2}))?)))?'
  # C6-C10: the span end. WRITTEN as a full stamp only (C7); the time-only and
  # abbreviated ends, and both older openers, are read (C15a-C15c)
  range_end_separator: '___'          # C6 - the only one written
  legacy_range_end_separator: '#'     # C15a - read forever, written never
  legacy_spaced_range_end_separator: ' ___'   # C15b - v1.2; read forever, written never
  range_end: '(?: ___|___|#)(?:(\d{2}\.\d{2}\.\d{2})|(?:(?:(\d{4})-)?(\d{2})-)?(\d{2})(?:(?:[ _]+\([A-Za-z]{3}\))?[ _]+(\d{2}\.\d{2}\.\d{2}))?)'
  range_end_position: closes_the_name          # C6 - after the description, before the count
  legacy_range_end_position: welded_to_prefix  # C15a
  range_end_forms: ["___YYYY-MM-DD_(Ddd)__HH.MM.SS"]   # C7 - the only one written
  legacy_range_end_forms: ["___HH.MM.SS", " ___HH.MM.SS", " ___YYYY-MM-DD_(Ddd)__HH.MM.SS", "#HH.MM.SS", "#YYYY-MM-DD_(Ddd)__HH.MM.SS", "#DD__HH.MM.SS", "#MM-DD__HH.MM.SS", "#YYYY-MM-DD__HH.MM.SS"]
  # date fields omitted from the end are taken from the start; the time is never omitted
  range_end_applies_to: group_only
  range_end_required: true            # C6/C9 - on every group, single-day span included, always a full stamp
  range_end_carries_weekday: true     # C7 - always the full stamp, same-day included
  range_end_write_definitions: group  # group.span_end_cross_day; span_end_same_day is read only (C15c)
  weekday_is_decorative: true
  day_boundary: "04.44.44"          # capture <= this belongs to the previous day
  day_boundary_config_key: day_boundary_time   # top level; "legacy" block still read
  derivable_from_contents: [time]   # never [date]

folder_tail:
  named:      ' - (?P<description>.+)$'
  # C1/C6/C14 - matched against the WHOLE folder name, not a tail: since v1.2
  # the description sits between the two stamps rather than after them.
  # The v1.2 spaced spelling (C15b) is read by the same pattern.
  group:      '^(?P<base>.*?)(?P<marker>___GROUP___|___GROUP_| __GROUP)\[ (?P<description>.*?) \](?P<range_end>(?: ___|___|#)(?:\d{2}\.\d{2}\.\d{2}|(?:(?:\d{4}-)?\d{2}-)?\d{2}(?:(?:[ _]+\([A-Za-z]{3}\))?[ _]+\d{2}\.\d{2}\.\d{2})?))?(?:_?\((?P<counts>[nd]=\d+)\))?$'
  legacy_group: ' - (?:____GROUP____|__CONTAINER__)(?:\((?P<counts>[nd]=\d+)\))?(?: - (?P<description>.+))?$'
  to_split:   ' - __TO_SPLIT__\((?:(?P<counts>[nivecswfd]=\d+(?:_[nivecswfd]=\d+)*)|(?:(?P<empty_counts>[nivecswfd]=\d+(?:_[nivecswfd]=\d+)*)_)?(?P<empty>EMPTY))\)(?:_(?P<discriminator>\d+))?$'
  to_label:   ' - __TO_LABEL__$'
  legacy_placeholder: ' - 1\. ######$'
  markers: ["___GROUP___", "__TO_SPLIT__", "__TO_LABEL__"]
  legacy_markers: ["___GROUP_", " __GROUP", "____GROUP____", "__CONTAINER__"]  # C15/C15a/C15b/N13: read, converted, never written
  group_description_open: "[ "        # C1 - padded a space each side, always written
  group_description_close: " ]"
  group_count_separator: "_"          # C6a - written; optional to read
  count_letters: [n, i, v, e, c, s, w, f]   # fixed order, joined by "_"
  legacy_count_letters: [d]           # C15a - "d" is the pre-v1.2 spelling of "n"
  count_meaning:
    n: nested dated child folders
    d: nested dated child folders (pre-v1.2 spelling of "n")
    i: top-level images
    v: top-level videos
    e: distinct subjects named by the subtree's sidecars, written only when != media count in subtree
    c: sidecars beyond the first for any one subject; written whenever there are any
    s: non-sidecar files below the top level
    w: videos in __VIDEOS_TO_RENAME awaiting a name; a request to the cleanup tool
    f: subfolders in subtree, written only alongside EMPTY
  empty_marker: EMPTY               # holds no files anywhere; replaces the counts
  empty_time: "00.00.00"            # stands in when an EMPTY folder has no time
  discriminator: '_<n>'             # _2, _3 ... only on EMPTY names, only to keep N4

group:
  marker: "___GROUP___"
  legacy_markers: ["___GROUP_", " __GROUP", "____GROUP____", "__CONTAINER__"]   # C15, C15a, C15b
  name_shape: "<start stamp>___GROUP___[ <description> ]___<end>_(n=N)"   # C1/C6/C6a/C14
  legacy_name_shapes:
    - "<start stamp>#<end> - ____GROUP____(d=N) - <description>"   # C15a
    - "<start stamp> __GROUP[ <description> ] ___<end>_(n=N)"      # C15b
    - "<start stamp>___GROUP_[ <description> ]___<end>_(n=N)"      # C15c - <end> may be time-only
  required_when: has_dated_child
  undated_parent_of_dated_is_group: true      # C1a - stamped, name kept as description
  never_promoted: ["_*", parking_areas, legacy_containers]   # C1a
  marker_position: directly_after_start_stamp   # no space between them
  description_position: in_brackets_after_marker
  description_brackets_always_written: true   # C1/C16 - N11 goes inside them
  child_date_tolerance_days: 1        # C13, measured against the whole span
  start_date_from: whole_subtree_earliest_dated_folder   # C5 - a name, never a file stamp
  start_time_from: whole_subtree_earliest_file    # C5
  start_date_maintained_by_tool: true             # C11 - moves back or forward; C12 if the month changes
  end_time_from: whole_subtree_latest_file        # C8
  span_required: true                 # C6
  span_end_position: closes_the_name                          # C6
  span_end_same_day:  '___(?P<time>\d{2}\.\d{2}\.\d{2})'      # C15c - v1.5 time-only, read never written; matched FIRST
  span_end_cross_day: '___(?P<date>\d{4}-\d{2}-\d{2})_\((?P<weekday>[A-Za-z]{3})\)__(?P<time>\d{2}\.\d{2}\.\d{2})'   # C7
  span_end_legacy: ['___HH.MM.SS', ' ___HH.MM.SS', ' ___YYYY-MM-DD_(Ddd)__HH.MM.SS', '#HH.MM.SS', '#YYYY-MM-DD_(Ddd)__HH.MM.SS', '#DD', '#MM-DD', '#YYYY-MM-DD', "#<any of those>__HH.MM.SS"]   # C15a, C15b, C15c - read, never written
  span_maintained_by_tool: true       # C11 - recomputed on every run that touches the subtree
  description_from: [person, unanimous_child_description, "__TO_LABEL__"]   # C16, in order
  description_marker_is_not_a_name: "__TO_LABEL__"   # C16/N11 - re-asked every run, never protected by T7
  human_owns: [description]           # C11/T7 - the tail description, never the stamps
  month_folder_from: start            # C12
  month_folder_move:                  # C12 - settled v1.0
    performed_by_tool: true
    requires_apply: true
    prompts_per_group: true
    otherwise: report                 # P5 stands violated until a person acts
  count_letters_allowed: [n]          # C14 - "d" read, never written (C15a)
  count_separator: "_"                # C6a - "_(n=N)"; comes with the bracket
  count_omitted_when: no_dated_children   # C6a - neither bracket nor separator
  contents:                           # C3 - closed set
    allowed: [dated_folder, group]
    media: false
    loose_files: false
    taxonomy_subfolders: ["__GEOLOCATIONS"]  # C3a - the only one, geodata only
    max_parking_areas: 1_per_kind            # C3/H4 - one __EMPTY_SUBFOLDERS, one __ORPHANS
    max_geolocations: 1                      # C3a
  geolocations:                       # C3a
    holds: geodata                    # extensions.geodata; never media, never a subfolder
    auto_populated: false             # S3 - recognised and preserved, never written
    excluded_from: [span, counts]     # C14 - a track is filed, not hiding
    belongs_here_when: span_exceeds_any_single_dated_child
  loose_media_migration:              # C4 - migration only, runs once
    action: move_into_new_dated_child
    child_tail: " - __TO_LABEL__"
    child_day_from: day_boundary      # N7
    child_time_from: earliest_file    # N3
    companions_travel_with_media: true    # X10
    performed_by_tool: true           # C4 - settled v1.0
    requires_apply: true
    prompts_before_moving: true       # one prompt per group; refusal is reported
    otherwise: report

parking_areas:                        # section 4.1
  closed_set: ["__EMPTY_SUBFOLDERS", "__ORPHANS"]           # H4
  dated_prefix: false                 # H1
  holds: [dated_folder, absolutely_empty_legacy_container]  # H3 / L4 - __EMPTY_SUBFOLDERS
  may_appear: any_level_a_dated_folder_may                  # H2
  may_appear_under: [month_folder, group]                   # H2 - and nowhere else
  max_per_level: 1                                          # H2 - one of each kind
  traversal_boundary: true                                  # H1/H5
  excluded_from: [grouping, reconciliation, group_span]     # H5
  misplaced_migration:                                      # H6
    when: parent_is_neither_month_folder_nor_group
    action: merge_entries_into_nearest_allowed_level_above
    into_area_of_the_same_name: true                        # H9 - never pooled
    recursive: true
    collision: append_discriminator
    remove_source_when_verified_empty: true                 # T1
  above_its_level: report_never_move                        # H7 - e.g. under a year
  discriminator: '_<n>'               # L4
  orphans:                            # H9-H11
    folder: "__ORPHANS"
    holds: [companion]                # files only; no directories, no media
    loose_files: true                 # the H5 exemption
    placement: nearest_allowed_level_at_or_above_the_orphan  # H2
    collision: prepend_discriminator  # H10 - the trailing extension must survive (X2)
    discriminator: '_<n>_'            # H10 - in front of the name, not behind it
    subject_searched_in: whole_archive    # X4 - never one folder
    performed_by_tool: true           # section 7, steps 7/8
    requires_apply: true
    delete: never                     # H11 / T1
    no_allowed_level_above: report_and_leave                # H11

manifests:                            # section 6.1
  folder: "__HASHES"
  file: "manifest.tsv"
  written_at: dated_leaf_folder_only            # M1 - a group carries none
  header: "# archive-manifest v1"
  columns: [path, size, mtime_ns, algo, digest] # M3
  separator: tab
  encoding: utf-8
  line_end: lf
  path_separator: "/"                           # M2 - relative to the dated folder
  covers: every_file_below_the_dated_folder     # M2 - taxonomy subfolders included
  excluded: ["__HASHES", "__DUPLICATES", "__NAS_DUPLICATES"]   # M2
  sorted_by: path_ordinal                       # M3
  algo_written: md5                             # M4
  digest_case: lower
  unknown_algo: ignore_row_and_rehash           # M4
  row_is: advisory                              # M5
  mtime_compared_at: whole_seconds              # M5
  replace: write_temp_then_replace              # M6 - the one stated exception to T2
  requires_apply: true                          # M6 / T3
  delete: never                                 # T1
  reader_writes_to_archive: never               # M7
  carries_leading_stamp: false                  # M9

subfolders:
  closed_set: true
  also_allowed: dated_child_folder
  year_level_allowed: ["__DUPLICATES", "__LOGS"]   # S7b/P6 - the legacy pool of collision losers; run journals (0.3)
  year_level_migrates_to_event_level: false   # S7b - nothing drains the year-level pool automatically (L5)
  may_nest: false
  may_nest_exception: ["__EXIF", "__PREVIEWS", "__OCR", "__VIDEOS_EXTRACTED"]   # S2 / X11: sidecar folders, one level
  tool_written:
    - "__DUPLICATES"
    - "__EDITED"
    - "__EXIF"
    - "__EXPORTED"
    - "__GEOLOCATIONS"
    - "__HASHES"
    - "__NAS_DUPLICATES"            # S8 - twin held in the permanent archive
    - "__OCR"
    - "__PREVIEWS"
    - "__RAW"
    - "__RAW_EXTRACTED_JPGS"
    - "__RESIZED"
    - "__VIDEOS_EXTRACTED"
    - "__VIDEOS_TO_RENAME"          # purpose fixed by V8
  legacy:                           # S5: recognised when read, never written
    - "__VIDEOS"
    - "__EXTRACTED_VIDEOS"
    - "__EXTRACTED"                 # renamed to __RAW_EXTRACTED_JPGS
    - "__2_SHARE"                   # renamed to __TO_SHARE
  hand_curated:                     # recognised, never auto-populated
    - "__TO_SHARE"
    - "__3D"
    - "___OTHER"
    - "__PANORAMAS"
    - "__PEOPLE"
    - "__PROCESSED"                 # S6; the root folder of that name is §0.1
    - "__SHARED"

files:
  leading_stamp_required: true
  leading_stamp_exemptions: ["^__TO_RENAME__", "unkeyed derivative in __EDITED", "manifest in __HASHES"]  # V10, D5, M9
  markers:                            # in-name markers, distinct from folder_tail.markers
    raw: "RAW__"                      # F2
    to_rename: "__TO_RENAME__"       # V8; a prefix, anchor it to ^
    author: "@"                       # F8; sigil opening the author token
    estimated_stamp_reserved: "__EST__"   # V5: reserved, nothing writes it today
  grammar: "<stamp>[.<sss>][__RAW]__f<ap>__T<exp>__L<focal>__I<iso>__<CAM>[__@<AUTHOR>][_<n>][_HAS_RAW|_FROM_RAW][_HAS_EDIT].<ext>"
  raw_marker: "RAW__"
  raw_extension_case: upper
  lossy_extension_case: lower
  author_marker:                      # F8 -- who took it, vs <CAM> = what took it
    token: "__@<SYMBOL>"
    position: after_camera_symbol_before_representative_suffixes
    owner_symbol: ""                  # F8a: the archive owner carries no marker
    table: author_symbols             # config; name -> symbol, no built-in list
    unknown_name: write_nothing_and_report          # F8d: never fall back to the owner
    sources: [ingest_batch, exif_artist]            # F8e, both through the one table
  representative_suffixes: ["_HAS_RAW", "_FROM_RAW", "_HAS_EDIT"]   # fixed order
  representative_suffixes_exclusive: ["_HAS_RAW", "_FROM_RAW"]      # F3a
  legacy_representative_suffixes: ["_RAW", "_EXT", "_EDT"]          # F3b: read, never written
  collision_suffixes:
    duplicate: "_DUPE_<md5>_<n>"      # F4a: byte-identical ONLY
    differing: "_DIFF_<md5>_<n>"
    differing_legacy: "_DIFFERS_<md5>_<n>"     # F4c-ii: read, never written
    differing_worn_by: both_members            # F4c: neither keeps the plain name
    differing_placement: event_folder_top_level        # F4c: never parked
    differing_never_ranked_by: [modification_time, file_size]   # F4c
    low_resolution: "_LOWRES_<md5>_<n>"   # F4
    parked_in: "<dated folder>/__DUPLICATES"   # S7 - byte-identical losers only
    parked_in_legacy: "<YYYY>/__DUPLICATES"    # S7b - read; written only when the subject sits in no dated folder
    occupant_lookup_includes_diff_family: true # F4c-i
    low_resolution_requires: strictly_smaller_pixel_dimensions   # F10
    low_resolution_placement: "__RESIZED"      # F10d - never the top level
  siblings:                           # F9 - two exposures inside one second
    evidence: exif_subsectimeoriginal_present_on_both_and_differing   # F9a
    read_from: media_file_not_sidecar          # F9a-i
    sidecar_fallback_when: report_has_no_capture_time      # F9a-i
    subsecond_token: ".<sss>"         # on the time half of the stamp
    subsecond_source: "SubSecTimeOriginal"     # never SubSecTime/Digitized
    ordinal_token: "_<n>"             # F9b - only when a person says so
    ordinal_position: after_author_marker_before_representative_suffixes
    ordinal_starts_at: 2              # the first sibling keeps the bare name
    written_when: second_holds_more_than_one_shot    # F9c
    removed_when: second_holds_one_shot              # F9c
    decided_by: folder_not_file                      # F9c-i
    collision_lookup_tries_both_forms: true          # F9c-ii
    source: exif_only                                # F9c-iii - never derived
    folders_carry_one: false          # F9e
    join_key_unchanged: true          # F9d - readers stop at the seconds
  top_level: representatives_only
  max_representatives_per_shot: 1
  absent_field_placeholders:          # V2: written, never omitted
    aperture: "fNA"
    exposure: "T---"
    focal_length: "LNA"
    iso: "I---s"
    camera: "NOID"

videos:
  placement: top_level_beside_images  # V1 — a video is media, not a companion
  sidecars_share_image_exif_dir: true # V3 — one __EXIF per dated folder
  counts_as: v
  estimated_stamp_reserved:          # V5: reserved, NOT implemented
    marker: "__EST__"
    written_today: false
    open_question: which neighbours to interpolate between
  unresolvable:                       # V8 — tagged AND moved, never one alone
    tag: "__TO_RENAME__"
    tag_position: prefix
    name: "__TO_RENAME__<original name>"
    keep_original_name: byte_for_byte
    subfolder: "__VIDEOS_TO_RENAME"
    companions_travel_with_it: true   # V8c — the one exception to sidecars_share_image_exif_dir
    exempt_from_leading_stamp: true   # V10
    warn: true
    folder_count_letter: w
    resolved_by: [write_real_stamp, drop_tag, move_to_top_level, decrement_w]  # V11
    cleared_by: interactive_cleanup_tool   # V9: restructure step 8
  legacy_videos_migration:            # V12
    source_folder: "__VIDEOS"
    source_folder_match: case_insensitive
    stamped_name: move_one_level_up_unchanged
    unstamped_name_time_from: [Date/Time Original, Media Create Date, Track Create Date, Create Date]
    filesystem_times_allowed: false
    metadata_reader_failure: leave_and_report
    no_intrinsic_time: tag_and_move_per_V8
    companions_travel_with_it: true
    empty_source: park_below_month_per_L4

sidecars:
  extensions: ["._exif"]
  naming: "<full media filename><sidecar extension>"
  historical_naming_read: ["<media stem><sidecar extension>", "extension case variant"]  # X1a
  historical_match: case_insensitive_stem_then_x10_location
  historical_write: canonical_x1
  match_by: trailing_extension        # not by stripping the media extension
  expected_ratio: one_per_media_file
  travels_with_media: true
  placement:                          # X10-X13
    subfolder: "__EXIF"
    relative_to: folder_holding_the_subject
    depth_below_subject: 1
    segregated_by_media_kind: false   # stills and videos share one __EXIF per folder
    nests_inside_other_subfolders: true    # the S2 exception; sidecar folders only
    may_contain: [sidecars]           # never media, never further subfolders
  previews:                           # X6-X9; placed by the same rule
    subfolder: "__PREVIEWS"
    extensions: [".THM.jpg", ".PREVIEW.jpg", ".thm", ".lrv"]   # X6a: longest match first
    camera_extensions: [".thm", ".lrv"]        # lifted off the device
    generated_extensions: [".THM.jpg", ".PREVIEW.jpg"]   # X6a: compound, tool-written
    match_by: longest_trailing_extension       # X6a: ".jpg" alone would read as media
    naming: "<full media filename><preview extension>"
    counts_as: s                      # never i/v, never e
    may_be_representative: false
  ocr:                                # X15
    subfolder: "__OCR"
    extensions: [".OCR.txt", ".OCR.layout.txt"]
    naming: "<full media filename><ocr extension>"
    match_by: longest_trailing_extension
    counts_as: s                      # never i/v, never e
    may_be_representative: false
    separate_from_exif: true          # __EXIF is what a camera recorded
  extracted_videos:                   # X16
    subfolder: "__VIDEOS_EXTRACTED"
    extensions: [".MOTION.mp4"]
    naming: "<full media filename><extracted video extension>"
    match_by: longest_trailing_extension       # X6a: ".mp4" alone would read as media
    counts_as: s                      # never i/v, never e
    may_be_representative: false
    own_sidecar: false                # the still's ._exif describes the moment
    required_when: still_carries_embedded_video   # X16a
    source_rewritten: false           # the embedded copy stays in the still
    presence_read_from: media_file_not_sidecar    # X16b
    tags_in_order: ["EmbeddedVideoFile", "MotionPhotoVideo", "MicroVideoOffset"]
    overwrite: false
    dry_run_reports_only: true
  orphaned:                           # X4 - the subject is nowhere in the archive
    action: park_in_orphans           # H9; see parking_areas.orphans
    delete: never                     # X3 - the last record that it existed
    searched_in: whole_archive        # a single-folder pass leaves it alone
  missing_raw:                        # X14
    generated_by: configured_exiftool
    metadata_source: raw_itself
    naming: canonical_x1
    placement: x10
    overwrite: false
    dry_run_reports_only: true

capture_time:                           # 5.3
  stamp_is: local_wall_time             # K1 - trip zone at the true instant, else home
  exif_written: false                   # K2 - the reading is never modified
  derived_from: sidecar_date_time_original
  record: timezone.json                 # K3 - beside the configuration, one for every root
  record_keys: [home, mobiles, trips, camera_clocks, calibrations, order_accepted]
  clock_states: [home, local, home-winter, home-summer, "<country or IANA zone>", "<+HH:MM fixed offset>"]
  adjustment_reading: first_reading_after_adjustment
  correction_resolution: whole_seconds  # K4 - rounded half away from zero
  default_outside_trips: no_shift       # K5
  default_inside_trip: home_time_assumed
  first_segment_error: constant_back_to_first_shot
  mobiles_corrected: false              # K6
  declared_offset_is_input: false       # K7 - evidence only
  name_order_vs_time_order: report_only # K8
  order_accepted_matched_on: [date, description]  # K8 - muted, not fixed
  redate:                               # K9
    moves_unit: true
    day_folder: sibling_with_same_description
    creates_missing_month: true
    rewrites_folder_date: false
    collision: [F9, F4_report]
    requires_apply: true
    confirmation: per_folder            # yes / yes to all remaining / no
  evidence: report_with_paste_lines     # K10
  video_reading:                        # K11
    utc_fields: [Create Date, Media Create Date, Track Create Date]
    offset_fields: [Android Time Zone, Time Zone]
    wall_with_offset_fields: [Creation Date, Creation Date Value]
    without_offset: {mobile: utc_is_true_instant, camera: taken_as_camera_clock}
    device_fields: [Camera Model Name, Device Model Name, Author, Android Model]
    file_times_used: false              # V4

extensions:
  lossy_images: [".jpg", ".jpeg"]
  other_images: [".png", ".gif", ".bmp", ".tif", ".tiff", ".webp", ".heic", ".heif"]
  raw_images:   [".arw", ".cr2", ".crw", ".dng", ".mpo", ".rw2"]
  videos:       [".mp4", ".mov", ".avi"]
  previews:     [".THM.jpg", ".PREVIEW.jpg", ".thm", ".lrv"]   # sidecars, not media — X6/X6a
  ocr:          [".OCR.txt", ".OCR.layout.txt"]   # sidecars, not media — X15
  extracted_videos: [".MOTION.mp4"]   # companions, not media — X16
  geodata:      [".gpx"]

tool_obligations:
  never_delete_files_or_nonempty_directories: true
  may_remove_verified_empty_structural_directories: [nested_parking_area]
  rename_not_replace: true
  dry_run_default: true
  journal_applied_changes: true
  follow_reparse_points: false
  resolve_mapped_drive_to_unc: true
  long_path_prefix: '\\?\'
  human_named_folder_is_final: true
  # T9 - a program this project does not control is watched, not trusted.
  census_around_external_tool:
    scope: parent_of_the_folder_handed_over   # a split may consume the folder
    counts: [files, media, sidecars, bytes]   # sidecars per X6; bytes catch an
                                              # overwrite in place, which moves
                                              # none of the other three
    journal: [before, after]
    on_decrease: stop_the_run
  prompts_before: [group_loose_media_migration, group_month_folder_move, misplaced_dated_folder_move]  # C4/C12/P5
  exit_codes: {clean: 0, pending_or_failed: 1, error: 2}
```

---

## 9. Amending

The names and the taxonomy are load-bearing — hundreds of thousands of files are
already on disk in this shape. An amendment is a change to this document **and** a
migration for the existing archive, together, never one alone. Bump `version` in
§8 with any normative change.

v1.0 closed the last of the open questions. From here a change is an
**amendment** — a decision being revisited, with a migration attached — not a
decision that was still pending. A rule that turns out to be wrong is amended in
the open, with the reasoning kept the way the *Settled* notes in §0.1 and §4
keep theirs: a rule whose argument has been deleted is one that gets re-argued
from scratch in a year.

### v1.8 — a folder's hashes are written down, and a file the NAS already holds is parked

One new section, 6.1 (M1-M9), and one new subfolder, `__NAS_DUPLICATES` (S8).

The archive had a place for hashes (`__HASHES`) and nothing in it, so the only
way to learn whether a photograph was already held was to read it. A permanent
archive on a NAS cannot be asked that cheaply from a PC, and a second copy of a
folder nobody could tell was a copy is exactly what T1 makes expensive to
undo. The manifest is the answer that needs no server: one tab-separated file
per dated folder, written once, travelling with the folder, advisory enough
(M5) that a stale one costs a re-hash and never a wrong answer. An index built
over the archive is then a cache of manifests, rebuildable from them (M7).

`__NAS_DUPLICATES` is parked in the event like `__DUPLICATES` (S7) and for the
same reason, but is not pooled with it: a collision loser has its twin beside
it, this one has its twin on another machine, and a person emptying either
folder needs to know which they are looking at.

**The migration is nothing yet**: no existing folder is renamed, and no manifest
exists until a tool is run on purpose with `--apply`. M6 is a stated exception
to T2 (a regenerable file may be replaced), not a loosening of it.

### v1.7 — a file's stamp is the local time it was taken

One new section, 5.3 (K1-K11). Until now the leading stamp was whatever the
camera's clock said, and a camera's clock is wrong more often than right: it
misses DST, is not reset on a trip, and drifts. Two cameras at one event then
interleave out of order however carefully the folder is sorted. The stamp is
now the local time the shot was taken, derived -- never written into EXIF --
from the camera's untouched reading and one record of what its clock was
doing (`timezone.json`). Phones are taken as right; a camera nobody recorded
anything about is taken as right at home and as still on home time abroad.

**The migration is restructure step 0**, folder by folder, each one asked
about. It is reversible by editing the record and running it again, because
every stamp is worked out from the reading rather than from the name.

### v1.6 — a group's name, shortened and made whole

Two amendments, to C1/N9 and to C7/C9, with C15c to carry the old spellings:
the marker is `___GROUP___` — three underscores each side, so it joins the
start stamp and the description's bracket the same way the span end does — and
the span end is **always the full stamp**, date included, even on a group that
closes the day it opened.

    2026-09-15_(Tue)__04.44.37___GROUP_[ Hiszpania ]___2026-09-24_(Thu)__02.01.41_(n=13)
    2026-09-15_(Tue)__04.44.37___GROUP___[ Hiszpania ]___2026-09-24_(Thu)__02.01.41_(n=13)

One shape for the end means a reader and a parser never ask which of two forms
a name is in. **The migration is the rename itself**: C15c keeps `___GROUP_[`
and the time-only end readable, and C11 rewrites a group whenever a run touches
its subtree.

### v1.5 — a motion photo's video is extracted

One new rule, X16, and `__VIDEOS_EXTRACTED` moved from reserved to written.

A motion photo keeps a few seconds of video inside the still, after the JPEG's
end-of-image marker, where nothing but the phone's own gallery plays it back.
Left there, the clip is as good as lost. It is now lifted out, and filed as
a **companion** of the still rather than as a video in its own right: named
after the still (X1), sitting one level below
it (X10), never counted as media. That is what makes an extraction travel when
its still is regrouped, renamed or moved into `__RESIZED` — the engine that
already carries sidecars, previews and OCR text carries it too — and what keeps
it from being offered as a second representative of the same moment.

Why not the top level, as V1 does for a video: V1's video *is* the shot. An
extracted motion clip is part of a shot whose representative is the still,
and two representatives for one moment is exactly what F5 exists to prevent.

`__EXTRACTED_VIDEOS` stays what S5 made it — read, never written. The name the
standard reserved is the one written.

The migration is pass 7 of reconciliation: every existing motion photo has its
video extracted under `--apply`. Nothing already on disk is renamed.

### v1.4 — a group's start follows its earliest day

Two amendments, to C5/C11 and a new C1a, each implemented in step 6.

**The start date is maintained, not frozen.** C5 read the start off the
earliest file but step 6 refused to write any date other than the one the folder
already had, so a group whose earliest child turned out to be from the evening
before — `…2026-09-19_(Sat)__11.34.52 - Dolina Torla-Ordesa` holding
`2026-09-18_(Fri)__21.30.31 - …` — was reported on every run and fixed by
none. And the opposite case went unnoticed: `Dzien 2`, dated 09-22, holding only
days of 09-23, was given 09-22 with a 09-23 time. The date now comes off the
earliest dated folder beneath, which is a name somebody already gave a day —
not off a file, so a stray cannot move it — and C12 finally has a way to be
reached: a start that crosses a month is written where the group stands, and
step 8 offers the move.

**Undated grouping folders are stamped (C1a).** A folder called `Powrot`
holding the last two days of a trip was reported as an unrecognised directory
(S1) and nothing more. It is a group in every respect but its name, and the name
it has is what a person called it, so it becomes the description.

The migration is, again, the rename itself.

### v1.3 — a group's name, joined up

One amendment, to C1, C6 and N9, with C15b to carry the old spelling: the space
before the marker and the space before the span end go, and the marker gains a
third leading underscore and a trailing one.

    2026-09-15_(Tue)__04.44.37 __GROUP[ Hiszpania ] ___2026-09-24_(Thu)__02.01.41_(n=101)
    2026-09-15_(Tue)__04.44.37___GROUP_[ Hiszpania ]___2026-09-24_(Thu)__02.01.41_(n=101)

What was wrong with the first: the spaces made one name read as three words,
and Explorer wraps a long name at a space — so a narrow column broke a group
between its marker and its span, the one place a name should never be cut. And
the marker's two underscores against the end's three made the name's two joins
look like different things when they are the same thing. Now both are `___`,
the machinery carries no space at all, and the padding inside the brackets is
the only air left, around the one part a person wrote.

**The migration is the rename itself**, as it was for v1.2: C15b keeps the
spaced spelling readable, and C11 rewrites a group whenever a run touches its
subtree. Sibling order does not move — the start stamp in front of the change
is fixed-width.

### v1.2 — a group's name, rearranged

One amendment, to C1 and C6–C9: the span end moves off the start stamp and onto
the end of the name, the marker loses its four-underscore spelling, the
description moves into padded brackets between the two, and the count letter
`d` becomes `n` behind an underscore of its own (C6a).

    2026-08-14_(Fri)__09.31.29#2026-08-20_(Thu)__11.06.58 - ____GROUP____(d=31) - Polska
    2026-08-14_(Fri)__09.31.29 __GROUP[ Polska ] ___2026-08-20_(Thu)__11.06.58_(n=31)

What was wrong with the first: everything a tool maintains sat in front of
everything a person wrote, so the longest run of digits in the name landed where
the eye does and "Polska" fell off the end of the column. And `d` read as
"days", which a group's children need not be — a Saturday split into four hours
carried `(d=4)`, claiming four days that did not exist.

**The migration is the rename itself.** No folder needs converting ahead of
time: every earlier shape still parses (C15a), and C11 already has any run that
touches a subtree rewriting the group above it, in the current convention. An
archive converts as it is worked on, and a name in the old shape is correct
until then.

### v1.1 — three findings that could only ever be reported

Each of these was a rule the checker could state and the fixer could not act
on, so it was restated on every run until people stopped reading it. The
amendment in each case is the migration, and each is implemented in the same
change.

- **P5 — a dated leaf under the wrong month is moved**, as C12 already moved a
  group (Q6a). One confirmation for the run; the date comes from the folder's
  own name and nowhere else (N6).
- **X4/H9 — an orphaned companion is parked in `__ORPHANS`** instead of being
  left in place. The old answer kept the record (X3) at the cost of leaving
  the archive permanently non-compliant where it sat: a sidecar naming a file
  directly above it that was not there. `__ORPHANS` is a parking area by H2's
  location rule, joining `__EMPTY_SUBFOLDERS` in H4's now two-member set, and
  the migration is "run steps 7,8 with `--apply`" — nothing is deleted, and a
  parking area is never walked into twice.
- **J4 — a `__LOGS` belongs directly under a year folder**, which is where J1
  already put one. The exemption in J2 was written without a level attached,
  so a `__LOGS` anywhere in a tree was invisible. It is now reported where J1
  does not put it, and still never walked into, so no journal's contents are
  read either way. There is no migration: where a stray journal belongs is a
  person's decision (L5).
