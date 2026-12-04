"""Tests for the macOS app builder's platform-independent parts."""

from pathlib import Path

import pytest
from PIL import Image

from scripts.install_macos_app import (
    DEFAULT_APP_PATH,
    DEFAULT_APP_PORT,
    HEADLESS_ENV,
    ICON_FONTS,
    ICON_GLYPH,
    LOG_PATH,
    PORT_ENV,
    applescript_source,
    render_icon,
)

requires_icon_fonts = pytest.mark.skipif(
    not any(font.exists() for font in ICON_FONTS),
    reason="the icon fonts only exist on macOS",
)


def test_applescript_starts_the_server_in_background_and_stops_it_on_quit():
    repo = Path("/Users/example/ottolingo")

    source = applescript_source(repo)

    assert DEFAULT_APP_PORT == 8601
    assert 'set repoPath to "/Users/example/ottolingo"' in source
    assert "quoted form of repoPath" in source
    assert "|| exit 1; export PATH=" in source
    assert "exec .venv/bin/python -m streamlit run app.py" in source
    assert "exec uv run streamlit run app.py" in source
    assert "2>&1 & echo $!" in source
    assert "&& ( if" not in source
    assert "--server.port 8601" in source
    assert applescript_source(repo, port=8700).count("--server.port 8700") == 1
    assert "on quit" in source
    assert "( sleep 0.5; kill " in source
    assert PORT_ENV in source
    assert HEADLESS_ENV in source
    assert LOG_PATH in source


def test_default_app_path_lives_in_the_user_applications_folder():
    assert DEFAULT_APP_PATH.name == "Ottolingo.app"
    assert DEFAULT_APP_PATH.parent.name == "Applications"


@requires_icon_fonts
def test_icon_is_a_rounded_tile(tmp_path):
    png = tmp_path / "icon.png"

    render_icon(png)

    with Image.open(png) as icon:
        assert icon.size == (1024, 1024)
        assert icon.mode == "RGBA"
        assert icon.getpixel((0, 0))[3] == 0  # rounded corner stays transparent
        assert icon.getpixel((512, 512))[3] == 255  # tile centre is opaque


def test_icon_glyph_is_a_single_character():
    assert len(ICON_GLYPH) == 1
