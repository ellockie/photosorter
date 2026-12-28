"""The dashboard's own window: where it opens, what closing it means, and what happens without it."""

import threading
import time
from types import SimpleNamespace

import pytest

from src import main as entry
from src import native_window, server

SCREEN = SimpleNamespace(x=0, y=0, width=1920, height=1080)


class FakeServer:
    """Serves until told to stop, like uvicorn.Server."""

    def __init__(self, starts=True):
        self.starts = starts
        self.started = False
        self.should_exit = False
        self.stopped = threading.Event()

    def run(self):
        if self.starts:
            self.started = True
            while not self.should_exit:
                time.sleep(0.01)
        self.stopped.set()


def app_with(question=None):
    return SimpleNamespace(state=SimpleNamespace(close_question=lambda: question))


def test_geometry_survives_a_round_trip(tmp_path):
    path = tmp_path / "new" / "window.json"
    geometry = {"width": 1200, "height": 700, "x": 40, "y": 30, "maximized": True}
    native_window.save_geometry(path, geometry)
    assert native_window.load_geometry(path) == geometry


@pytest.mark.parametrize("text", ["", "[1]", "{broken"])
def test_an_unreadable_geometry_counts_as_none(tmp_path, text):
    path = tmp_path / "window.json"
    path.write_text(text, encoding="utf-8")
    assert native_window.load_geometry(path) == {}


def test_values_of_the_wrong_type_are_dropped(tmp_path):
    path = tmp_path / "window.json"
    path.write_text('{"width": "wide", "height": 700, "x": null, "maximized": 1}', encoding="utf-8")
    assert native_window.load_geometry(path) == {"height": 700, "maximized": False}


def test_a_window_on_a_screen_opens_where_it_was():
    saved = {"width": 1200, "height": 700, "x": 100, "y": 50}
    assert native_window.placement(saved, [SCREEN]) == saved


def test_a_window_on_an_unplugged_screen_keeps_only_its_size():
    saved = {"width": 1200, "height": 700, "x": 2500, "y": 50}
    assert native_window.placement(saved, [SCREEN]) == {"width": 1200, "height": 700}


def test_the_size_never_drops_below_the_minimum():
    width, height = native_window.MIN_SIZE
    assert native_window.placement({"width": 10, "height": 10}, []) == {"width": width, "height": height}


def test_the_icon_exists():
    assert native_window.ICON.is_file()


def test_closing_the_window_stops_the_server(monkeypatch):
    fake = FakeServer()
    monkeypatch.setattr(native_window, "show", lambda *args: None)
    server._serve_in_window(app_with(), fake, "http://x/")
    assert fake.stopped.is_set()


def test_stopping_the_server_closes_the_window(monkeypatch):
    fake = FakeServer()
    closed = threading.Event()

    def show(url, close_question, on_open):
        threading.Thread(target=on_open, args=(closed.set,), daemon=True).start()
        assert not closed.wait(0.1)
        fake.should_exit = True
        assert closed.wait(5)

    monkeypatch.setattr(native_window, "show", show)
    server._serve_in_window(app_with(), fake, "http://x/")


def test_without_a_native_window_the_browser_opens_and_the_server_keeps_serving(monkeypatch):
    fake = FakeServer()
    opened = []

    def unavailable(*args):
        raise native_window.WindowUnavailable("no WebView2")

    def open_browser(url):
        opened.append((url, fake.stopped.is_set()))
        threading.Timer(0.1, setattr, (fake, "should_exit", True)).start()

    monkeypatch.setattr(native_window, "show", unavailable)
    monkeypatch.setattr(server, "_open_browser", open_browser)
    server._serve_in_window(app_with(), fake, "http://x/")
    assert opened == [("http://x/", False)]


def test_a_server_that_cannot_start_opens_no_window(monkeypatch):
    monkeypatch.setattr(native_window, "show", lambda *args: pytest.fail("opened"))
    with pytest.raises(RuntimeError, match="could not start"):
        server._serve_in_window(app_with(), FakeServer(starts=False), "http://x/")


def test_a_second_launch_raises_the_open_window(monkeypatch):
    monkeypatch.setattr(native_window, "raise_existing", lambda: True)
    monkeypatch.setattr(native_window, "show", lambda *args: pytest.fail("opened a second window"))
    server._show_running_dashboard("http://x/")


def test_closing_asks_only_while_work_is_running():
    alive = SimpleNamespace(is_alive=lambda: True)
    runtime = server.PipelineRuntime.__new__(server.PipelineRuntime)
    runtime.thread = runtime.grouper_thread = None
    assert runtime.close_question() is None
    runtime.thread = alive
    assert "pipeline is still running" in runtime.close_question()
    runtime.grouper_thread = alive
    assert "grouper is still open" in runtime.close_question()


def test_window_belongs_to_the_ui_mode():
    assert entry.parse_args(["--ui", "--window"]).window
    assert entry.parse_args(["--ui"]).window is None  # run_server: the window
    assert entry.parse_args(["--ui", "--browser"]).window is False
    for wrong in (["--cli", "--window"], ["--cli", "--browser"], ["--ui", "--window", "--browser"]):
        with pytest.raises(SystemExit):
            entry.parse_args(wrong)
