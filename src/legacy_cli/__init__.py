"""The legacy command-line pipeline (``python src/main.py --cli``).

The older sequential script: ``cli.py`` holds its ``_TASK_*`` functions, ``common/``
its helpers and counters, ``constants.py`` its paths. It works in ``____TO_SORT`` and
is kept running, not extended -- the pipeline (``src/core``, ``src/pipeline_stages``)
is the current program. Nothing in the pipeline imports this package; the two modules
both programs use, ``src/move_other_images.py`` and ``src/other_image_classifier.py``,
stay one level up.
"""
