"""What separating Camera Uploads needs, readable without ``PHOTO_BASE_FOLDER`` (T8).

A **leaf module**: it imports only the standard library. The pipeline's
``move_other_images`` stage and the legacy CLI both need these three values, and
the legacy constants module refuses to load unless the environment variable is
set -- so the shared module could not be imported without the legacy CLI's
configuration. ``src/legacy_cli/constants.py`` re-exports them under their old
names.
"""

import os

CAMERA_UPLOADS_PATH = os.path.normpath("c:/Users/luxxa/Dropbox/Camera Uploads")
SUBROUTINE_LOG_INDENTATION = " " * 20

MY_CAMERA_SYMBOLS = [
    "Canon PowerShot G6",
    "FC7303",
    "Galaxy S23 Ultra",
    "ILCE-5000",
    "ILCE-7RM2",
    "ILCE-7RM5",
    "SM-G965F",
    "SM-S9080",
]
