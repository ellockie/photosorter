"""``archive_standard.yaml`` says what the code does -- and this holds it to that.

The file is section 8 of ARCHIVE_STANDARD.md and calls itself normative: a
third-party tool parses it instead of the prose. Until it had a test, only two
of its fields were ever read by anything, and the rest drifted -- a count-letter
class that rejected ``n``, a marker list still spelling ``___GROUP_``, a
time-only span end listed as current. Each assertion here is one definition the
YAML and a central module (T8) must agree on.

The subfolder lists are held by ``test_taxonomy_single_source.py``.
"""

import datetime
import re

import pytest

from src.constants.months import MONTH_FOLDERS
from src.core import default_config
from src.pipeline_stages import grouping_names as grouping
from src.pipeline_stages import hash_manifest
from src.pipeline_stages import parking
from src.pipeline_stages import stamps
from src.pipeline_stages.taxonomy import sidecar_dir_names, taxonomy_folder
from tests.standard_yaml import REPO_ROOT, load

STANDARD = load()


# --------------------------------------------------------------------------
# The file itself
# --------------------------------------------------------------------------

def test_the_yaml_and_the_document_state_one_version():
    prose = (REPO_ROOT / "ARCHIVE_STANDARD.md").read_text(encoding="utf-8")
    stated = re.search(r"^\*\*v(\d+\.\d+) ", prose, re.M)
    assert stated, "ARCHIVE_STANDARD.md no longer opens with its version"
    assert str(STANDARD["version"]) == stated.group(1)


def test_the_document_no_longer_carries_a_second_copy():
    prose = (REPO_ROOT / "ARCHIVE_STANDARD.md").read_text(encoding="utf-8")
    assert "```yaml" not in prose


# --------------------------------------------------------------------------
# Stamps (section 2)
# --------------------------------------------------------------------------

def test_stamp_constants():
    stamp = STANDARD["stamp"]
    assert tuple(stamp["weekdays"]) == stamps.WEEKDAY_ABBR
    assert stamp["descriptor"] == stamps.STAMP_FORMAT_DESCRIPTOR
    assert stamp["date"] == stamps.DATE_PATTERN
    assert stamp["time"] == stamps.TIME_PATTERN
    assert stamp["range_end_separator"] == stamps.RANGE_END_SEPARATOR
    assert stamp["legacy_range_end_separator"] == stamps.LEGACY_RANGE_END_SEPARATOR
    assert stamp["legacy_spaced_range_end_separator"] == stamps.LEGACY_SPACED_RANGE_END_SEPARATOR


def test_the_day_boundary_is_the_configured_default():
    stamp = STANDARD["stamp"]
    assert default_config()[stamp["day_boundary_config_key"]] == stamp["day_boundary"]


def test_the_write_pattern_accepts_exactly_what_the_code_writes():
    written = stamps.format_stamp(datetime.datetime(2026, 8, 14, 15, 32, 1))
    assert written == "2026-08-14_(Fri)__15.32.01"
    assert re.match(STANDARD["stamp"]["write"], written)
    # ...and not the historical forms, which are read only (N5).
    assert not re.match(STANDARD["stamp"]["write"], "2026-08-14_(Fri)_15.32.01")
    assert not re.match(STANDARD["stamp"]["write"], "2026-08-14__15.32.01")


@pytest.mark.parametrize("name", [
    "2026-08-14_(Fri)__15.32.01",
    "2026-08-14_(Fri)_15.32.01",
    "2026-08-14__15.32.01",
    "2026-08-14 15.32.01",
    "2026-08-14_(Fri)",
    "IMG_0042.jpg",
    "__TO_RENAME__VID_0034.mp4",
])
def test_the_read_pattern_and_the_code_read_the_same_names(name):
    documented = re.match(STANDARD["stamp"]["read"], name)
    coded = stamps.LEADING_STAMP_RE.match(name)
    assert bool(documented) == bool(coded)
    if documented:
        assert documented.groups() == coded.groups()


# --------------------------------------------------------------------------
# Path (section 1)
# --------------------------------------------------------------------------

def test_month_folders():
    path = STANDARD["path"]
    assert path["month_names"] == MONTH_FOLDERS
    for name in MONTH_FOLDERS.values():
        assert re.match(path["month"], name)
    assert not re.match(path["month"], "9. September")
    assert not re.match(path["month"], "09. Wrzesien")


# --------------------------------------------------------------------------
# Folder tails and groups (sections 2 and 3)
# --------------------------------------------------------------------------

def test_markers():
    tail, group = STANDARD["folder_tail"], STANDARD["group"]
    assert tail["markers"] == [
        grouping.GROUP_MARKER, grouping.TO_SPLIT_MARKER, grouping.TO_LABEL_MARKER]
    assert group["marker"] == grouping.GROUP_MARKER
    legacy = {grouping.LEGACY_SHORT_GROUP_MARKER, grouping.LEGACY_SPACED_GROUP_MARKER,
              *grouping.LEGACY_GROUP_MARKERS}
    assert set(tail["legacy_markers"]) == legacy
    assert set(group["legacy_markers"]) == legacy
    assert grouping.GROUP_MARKER not in legacy
    assert tail["group_description_open"] == grouping.GROUP_DESCRIPTION_OPEN
    assert tail["group_description_close"] == grouping.GROUP_DESCRIPTION_CLOSE
    assert tail["group_count_separator"] == grouping.GROUP_COUNT_SEPARATOR
    assert group["count_separator"] == grouping.GROUP_COUNT_SEPARATOR


def test_count_letters():
    tail = STANDARD["folder_tail"]
    assert tuple(tail["count_letters"]) == grouping.COUNT_LETTERS
    assert tuple(tail["legacy_count_letters"]) == grouping.LEGACY_COUNT_LETTERS
    assert set(tail["count_meaning"]) == set(
        grouping.COUNT_LETTERS + grouping.LEGACY_COUNT_LETTERS)
    assert STANDARD["group"]["count_letters_allowed"] == [grouping.COUNT_LETTERS[0]]
    assert tail["empty_marker"] == grouping.EMPTY_MARKER
    assert tail["empty_time"] == grouping.EMPTY_TIME


START = "2026-08-14_(Fri)__09.31.29"
END = "2026-08-20_(Thu)__11.06.58"

GROUP_NAMES = [
    f"{START}___GROUP___[ Polska ]___{END}_(n=31)",          # current
    f"{START}___GROUP___[ __TO_LABEL__ ]___{END}_(n=3)",      # unnamed (C16)
    f"{START}___GROUP___[ pier ]",                            # typed by hand: no end, no count
    f"{START}___GROUP_[ Polska ]___11.06.58_(n=2)",           # v1.3-v1.5 (C15c)
    f"{START} __GROUP[ Polska ] ___{END}_(n=31)",             # v1.2 (C15b)
    f"{START}___GROUP___[ Polska ]___{END}(d=4)",             # no separator, legacy letter
    f"{START} - Polska",                                      # a leaf
    f"{START} - __TO_SPLIT__(i=79_v=2)",                      # a day
    f"{START}___GROUP___[ Polska ]___{END}_(i=3)",            # a group counts only n
]


@pytest.mark.parametrize("name", GROUP_NAMES)
def test_the_group_pattern_and_the_code_read_the_same_names(name):
    documented = re.match(STANDARD["folder_tail"]["group"], name)
    coded = grouping._GROUP_NAME_RE.match(name)
    assert bool(documented) == bool(coded), name
    if documented:
        for part in ("base", "marker", "description", "range_end", "counts"):
            assert documented.group(part) == coded.group(part), part


TO_SPLIT_TAILS = [
    " - __TO_SPLIT__(i=79_v=2_w=1)",
    " - __TO_SPLIT__(n=2_i=4)",                    # a day that is also a group (section 3)
    " - __TO_SPLIT__(d=2)",                        # the legacy letter is still read
    " - __TO_SPLIT__(EMPTY)",
    " - __TO_SPLIT__(f=3_EMPTY)_2",
    " - __TO_SPLIT__(i=79_v=2_e=80_c=1_s=4)",
]


@pytest.mark.parametrize("tail", TO_SPLIT_TAILS)
def test_the_to_split_pattern_reads_every_bracket_the_code_does(tail):
    name = START + tail
    assert re.search(STANDARD["folder_tail"]["to_split"], name), tail
    split = grouping.split_to_split_name(name)
    assert split is not None and grouping.to_split_tail_is_only_counts(split[1]), tail


def test_the_to_split_pattern_takes_every_count_letter():
    pattern = STANDARD["folder_tail"]["to_split"]
    for letter in grouping.COUNT_LETTERS + grouping.LEGACY_COUNT_LETTERS:
        assert re.search(pattern, f"{START} - __TO_SPLIT__({letter}=1)"), letter


@pytest.mark.parametrize("tail,matches", [
    (" - ____GROUP____(d=31) - Polska", True),
    (" - ____GROUP____", True),
    (" - __CONTAINER__(d=2)", True),
    (" - Polska", False),
])
def test_the_legacy_group_pattern_and_the_code_agree(tail, matches):
    documented = re.search(STANDARD["folder_tail"]["legacy_group"], START + tail)
    coded = grouping._LEGACY_GROUP_TAIL_RE.match(tail)
    assert bool(documented) == bool(coded) == matches
    if matches:
        assert documented.group("description") == coded.group("description")
        assert documented.group("counts") == coded.group("counts")


def test_the_other_tails():
    tail = STANDARD["folder_tail"]
    assert re.search(tail["to_label"], START + grouping.LABEL_SEPARATOR + grouping.TO_LABEL_MARKER)
    assert re.search(tail["legacy_placeholder"], START + grouping.DEFAULT_DATE_FOLDER_SUFFIX)
    named = re.search(tail["named"], START + " - morning beach")
    assert named.group("description") == "morning beach"


# --------------------------------------------------------------------------
# Parking areas, manifests, sidecar folders (sections 4.1, 6, 6.1)
# --------------------------------------------------------------------------

def test_parking_areas():
    assert tuple(STANDARD["parking_areas"]["closed_set"]) == parking.PARKING_AREAS
    assert STANDARD["parking_areas"]["orphans"]["folder"] == grouping.ORPHANS_FOLDER


def test_manifests():
    manifests = STANDARD["manifests"]
    assert manifests["folder"] == taxonomy_folder({}, "hashes")
    assert manifests["file"] == hash_manifest.MANIFEST_NAME
    assert manifests["header"] == hash_manifest.HEADER_LINE
    assert tuple(manifests["columns"]) == hash_manifest.COLUMNS
    assert manifests["algo_written"] == hash_manifest.ALGO
    assert set(manifests["excluded"]) == {
        taxonomy_folder({}, key) for key in hash_manifest.EXCLUDED_KEYS}


def test_sidecar_folders_are_the_ones_that_may_nest():
    assert set(STANDARD["subfolders"]["may_nest_exception"]) == sidecar_dir_names({})
    sidecars = STANDARD["sidecars"]
    assert sidecars["placement"]["subfolder"] == taxonomy_folder({}, "exif")
    assert sidecars["previews"]["subfolder"] == taxonomy_folder({}, "previews")
    assert sidecars["ocr"]["subfolder"] == taxonomy_folder({}, "ocr")
    assert sidecars["extracted_videos"]["subfolder"] == taxonomy_folder({}, "videos_extracted")


# --------------------------------------------------------------------------
# Extensions and file markers (sections 5 and 6)
# --------------------------------------------------------------------------

@pytest.mark.parametrize("key", ["lossy_images", "other_images", "raw_images", "videos"])
def test_extension_lists_are_the_configured_defaults(key):
    # Media only: the companion kinds default in grouping_names, held below.
    assert STANDARD["extensions"][key] == default_config()["extensions"][key]


def test_companion_extensions():
    sidecars = STANDARD["sidecars"]
    assert sidecars["extensions"] == default_config()["extensions"]["sidecars"]
    assert tuple(sidecars["extensions"]) == grouping.DEFAULT_SIDECAR_EXTENSIONS
    assert tuple(sidecars["previews"]["extensions"]) == grouping.DEFAULT_PREVIEW_EXTENSIONS
    assert tuple(sidecars["ocr"]["extensions"]) == grouping.DEFAULT_OCR_EXTENSIONS
    assert tuple(sidecars["extracted_videos"]["extensions"]) == \
        grouping.DEFAULT_EXTRACTED_VIDEO_EXTENSIONS
    # One list per kind, stated twice in the file: the two must not part.
    assert sidecars["previews"]["extensions"] == STANDARD["extensions"]["previews"]
    assert sidecars["ocr"]["extensions"] == STANDARD["extensions"]["ocr"]
    assert sidecars["extracted_videos"]["extensions"] == STANDARD["extensions"]["extracted_videos"]


def test_file_markers_and_collision_suffixes():
    files = STANDARD["files"]
    assert files["markers"]["to_rename"] == grouping.TO_RENAME_PREFIX
    assert STANDARD["videos"]["unresolvable"]["tag"] == grouping.TO_RENAME_PREFIX
    assert STANDARD["videos"]["unresolvable"]["subfolder"] == taxonomy_folder({}, "videos_to_rename")
    collision = default_config()["collision"]
    suffixes = files["collision_suffixes"]
    assert suffixes["duplicate"] == collision["duplicate_suffix"] + "_<md5>_<n>"
    assert suffixes["differing"] == collision["differing_suffix"] + "_<md5>_<n>"
    assert suffixes["low_resolution"] == collision["low_res_suffix"] + "_<md5>_<n>"
