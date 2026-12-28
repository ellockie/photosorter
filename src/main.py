import argparse
import os
import sys

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from src.utils.colorise import Colorise

print(Colorise.blue(f"\n Python executable used:  {sys.executable}"))
print(Colorise.blue(f" Current python version:  {sys.version}\n"))
assert sys.version.startswith("3."), "Error: Python 3 is required!"


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description="photosorter pipeline runner")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--ui",
        action="store_true",
        help="start the local dashboard-backed pipeline runner",
    )
    mode.add_argument(
        "--cli",
        action="store_true",
        help="run the legacy command-line pipeline",
    )
    view = parser.add_mutually_exclusive_group()
    view.add_argument(
        "--window",
        action="store_true",
        default=None,
        help="with --ui: show the dashboard in its own window (the default)",
    )
    view.add_argument(
        "--browser",
        action="store_false",
        dest="window",
        help="with --ui: open the dashboard in the browser instead",
    )
    parser.add_argument(
        "--port",
        type=int,
        default=None,
        help="dashboard port, defaults to config.json or 8000",
    )
    parser.add_argument(
        "--config",
        default=None,
        help="path to config.json",
    )
    parser.add_argument(
        "--base-folder",
        default=None,
        help="photo archive base folder; overrides root_folder from config.json. "
             "Without it, --ui picks the photo root whose INBOX has media, asking "
             "when several do",
    )
    args = parser.parse_args(argv)
    if args.window is not None and not args.ui:
        parser.error("--window and --browser need --ui")
    return args


def main(argv=None):
    args = parse_args(argv)
    if args.ui and not args.base_folder:
        # The INBOX is the pipeline's; the legacy CLI reads ____TO_SORT instead.
        from src.photo_roots import choose_root, survey_roots
        root = choose_root(survey_roots(args.config))
        if root is None:
            print("No photo root chosen - nothing was run.")
            return
        args.base_folder = str(root)
    if args.base_folder:
        # The legacy CLI reads PHOTO_BASE_FOLDER; the new pipeline reads it as
        # a config fallback, so the override works for both modes.
        os.environ["PHOTO_BASE_FOLDER"] = args.base_folder
    if args.ui:
        from src.server import run_server
        run_server(config_path=args.config, port=args.port, base_folder=args.base_folder,
                   window=args.window)
        return

    from src.legacy_cli.cli import legacy_main
    legacy_main()


if __name__ == "__main__":
    main()
    print(Colorise.yellow("\n\n\tTODO: Zaimplementowac licznik nienazwanych folderow i nowych, moze starych?"))
