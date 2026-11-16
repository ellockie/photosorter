"""The parts of ``tools/restructure_archive.py``, one module per concern.

Run the tool through ``tools/restructure_archive.py``; that file is the front
door, and re-exports every name defined here. Modules import each other in one
direction only: base -> console -> issues -> targets -> journal -> the steps
-> runner.
"""
