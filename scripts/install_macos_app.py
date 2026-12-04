"""Build a macOS app bundle for Ottolingo with a generated icon.

The bundle uses an AppleScript stub instead of a raw shell executable: macOS
expects a GUI app to finish launching, which a long-running shell script never
does, so a script-only bundle bounces in the Dock forever. The stub starts the
Streamlit server in the background, finishes launching, and stops the server
when the app is quit.
"""

import argparse
import plistlib
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


ROOT = Path(__file__).parents[1]
APP_NAME = "Ottolingo"
BUNDLE_IDENTIFIER = "com.operdeck.ottolingo"
DEFAULT_APP_PATH = Path.home() / "Applications" / f"{APP_NAME}.app"
# 8501 is Streamlit's default and 8600 belongs to Chrono Groove, so take 8601.
DEFAULT_APP_PORT = 8601
LOG_PATH = "/tmp/ottolingo.log"
ERROR_PATH = "/tmp/ottolingo-error.txt"
PORT_ENV = "OTTOLINGO_APP_PORT"
HEADLESS_ENV = "OTTOLINGO_APP_HEADLESS"
# First hiragana; swap for another Japanese or Arabic character if you like.
ICON_GLYPH = "あ"
ICON_FONTS = (
    Path("/System/Library/Fonts/Supplemental/Arial Unicode.ttf"),
    Path("/System/Library/Fonts/Hiragino Sans GB.ttc"),
)
CREAM = (246, 241, 232, 255)
ORANGE = (249, 115, 22, 255)
ICONSET_SIZES = (16, 32, 128, 256, 512)


def icon_font() -> Path:
    """Return the first installed font that can render the icon glyph."""
    for font in ICON_FONTS:
        if font.exists():
            return font
    tried = ", ".join(str(font) for font in ICON_FONTS)
    raise SystemExit(f"Missing icon font: tried {tried}")


def render_icon(path: Path) -> None:
    """Render a 1024px teal tile with a cream hiragana and an orange timeline."""
    size = 1024
    background = Image.new("RGBA", (size, size))
    pixels = background.load()
    top = (13, 43, 45)
    bottom = (15, 118, 110)
    for y in range(size):
        ratio = y / (size - 1)
        color = tuple(round(top[index] + (bottom[index] - top[index]) * ratio) for index in range(3)) + (255,)
        for x in range(size):
            pixels[x, y] = color

    mask = Image.new("L", (size, size), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, size, size], radius=225, fill=255)
    icon = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    icon.paste(background, (0, 0), mask)

    draw = ImageDraw.Draw(icon)
    draw.rounded_rectangle([26, 26, size - 26, size - 26], radius=205, outline=(255, 253, 248, 48), width=7)

    bar_y = 742
    draw.rounded_rectangle([160, bar_y - 11, size - 160, bar_y + 11], radius=11, fill=CREAM)
    for x in (278, 512, 746):
        draw.ellipse([x - 34, bar_y - 34, x + 34, bar_y + 34], fill=ORANGE)

    font = ImageFont.truetype(str(icon_font()), 600)
    left, glyph_top, right, glyph_bottom = draw.textbbox((0, 0), ICON_GLYPH, font=font)
    draw.text(
        ((size - (right - left)) / 2 - left, 420 - (glyph_top + glyph_bottom) / 2),
        ICON_GLYPH,
        font=font,
        fill=CREAM,
    )
    icon.save(path)


def build_icns(source_png: Path, output: Path, iconset_name: str = "Ottolingo.iconset") -> None:
    """Convert a 1024px PNG into an .icns through iconutil."""
    with tempfile.TemporaryDirectory() as directory:
        iconset = Path(directory) / iconset_name
        iconset.mkdir()
        for size in ICONSET_SIZES:
            subprocess.run(
                ["sips", "-z", str(size), str(size), str(source_png), "--out", str(iconset / f"icon_{size}x{size}.png")],
                check=True,
                capture_output=True,
            )
            double = size * 2
            subprocess.run(
                [
                    "sips",
                    "-z",
                    str(double),
                    str(double),
                    str(source_png),
                    "--out",
                    str(iconset / f"icon_{size}x{size}@2x.png"),
                ],
                check=True,
                capture_output=True,
            )
        subprocess.run(["iconutil", "-c", "icns", str(iconset), "-o", str(output)], check=True)


def applescript_source(repo: Path, port: int = DEFAULT_APP_PORT) -> str:
    """Return the stay-open stub that starts Streamlit and stops it on quit."""
    return f'''property serverPID : missing value

on run
  set repoPath to "{repo}"
  set portOption to " --server.port {port}"
  set testPort to system attribute "{PORT_ENV}"
  if testPort is not "" then set portOption to " --server.port " & testPort
  set headlessOption to ""
  if (system attribute "{HEADLESS_ENV}") is "1" then set headlessOption to " --server.headless true"
  set launchCommand to "cd " & quoted form of repoPath & " || exit 1; export PATH=$HOME/.local/bin:/opt/homebrew/bin:/usr/local/bin:$PATH; ( if [ -x .venv/bin/python ]; then exec .venv/bin/python -m streamlit run app.py" & portOption & headlessOption & "; else exec uv run streamlit run app.py" & portOption & headlessOption & "; fi ) >> " & quoted form of "{LOG_PATH}" & " 2>&1 & echo $!"
  try
    set serverPID to (do shell script launchCommand) as integer
  on error errMsg
    try
      do shell script "echo " & quoted form of errMsg & " > {ERROR_PATH}"
    end try
    display alert "{APP_NAME}" message "Could not start the app: " & errMsg
  end try
end run

on quit
  if serverPID is not missing value then
    try
      do shell script "( sleep 0.5; kill " & serverPID & " ) >/dev/null 2>&1 &"
    end try
  end if
  continue quit
end quit
'''


def build_app(app_path: Path, repo: Path, *, port: int = DEFAULT_APP_PORT, force: bool = False) -> None:
    """Create the .app bundle, icon, launcher stub, and ad-hoc signature."""
    if sys.platform != "darwin":
        raise SystemExit("The macOS app bundle can only be built on macOS")
    if app_path.exists():
        if not force:
            raise SystemExit(f"{app_path} already exists; pass --force to rebuild it")
        shutil.rmtree(app_path)

    with tempfile.TemporaryDirectory() as directory:
        temp = Path(directory)
        script_path = temp / "launcher.applescript"
        script_path.write_text(applescript_source(repo, port), encoding="utf-8")
        subprocess.run(["osacompile", "-s", "-o", str(app_path), str(script_path)], check=True, capture_output=True)

        icon_png = temp / "icon.png"
        render_icon(icon_png)
        icns = temp / "AppIcon.icns"
        build_icns(icon_png, icns)
        resources = app_path / "Contents" / "Resources"
        # AppleScript apps ship a default applet icon and asset catalog that win
        # over a separately named icon. Keep applet.rsrc (runner resources), replace
        # the icon, and drop the asset catalog so the custom .icns is used.
        shutil.copyfile(icns, resources / "applet.icns")
        (resources / "Assets.car").unlink(missing_ok=True)

    info_path = app_path / "Contents" / "Info.plist"
    with info_path.open("rb") as handle:
        info = plistlib.load(handle)
    info.update(
        {
            "CFBundleDisplayName": APP_NAME,
            "CFBundleName": APP_NAME,
            "CFBundleIdentifier": BUNDLE_IDENTIFIER,
            "CFBundleShortVersionString": "0.2.0",
            "CFBundleVersion": "1",
            "CFBundleIconFile": "applet",
            "LSApplicationCategoryType": "public.app-category.education",
            "NSHighResolutionCapable": True,
        }
    )
    with info_path.open("wb") as handle:
        plistlib.dump(info, handle)

    subprocess.run(["codesign", "--force", "--deep", "--sign", "-", str(app_path)], check=False, capture_output=True)
    subprocess.run(["touch", str(app_path)], check=True)
    register = Path(
        "/System/Library/Frameworks/CoreServices.framework/Frameworks/LaunchServices.framework/Support/lsregister"
    )
    if register.exists():
        subprocess.run([str(register), "-f", str(app_path)], check=False, capture_output=True)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=f"Build the {APP_NAME} macOS app bundle.")
    parser.add_argument("--app-path", type=Path, default=DEFAULT_APP_PATH)
    parser.add_argument("--repo", type=Path, default=ROOT)
    parser.add_argument("--port", type=int, default=DEFAULT_APP_PORT, help="local port for the app (default: 8601)")
    parser.add_argument("--force", action="store_true", help="replace an existing app bundle")
    args = parser.parse_args(argv)
    if not 1024 <= args.port <= 65535:
        parser.error("--port must be between 1024 and 65535")

    for tool in ("osacompile", "sips", "iconutil"):
        if shutil.which(tool) is None:
            raise SystemExit(f"Missing macOS tool: {tool}")

    build_app(args.app_path, args.repo, port=args.port, force=args.force)
    print(f"Built {args.app_path}")
    print(f"The app serves on http://localhost:{args.port}; change it with --port.")
    print("Drag the app to the Dock. Quit from its Dock menu stops the server.")
    print(f"Server log: {LOG_PATH}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
