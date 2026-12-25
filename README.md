# Axolotl Games

Small axolotl-themed arcade games made with pygame: Snake, Minesweeper and Pinball.

**[Play in your browser](https://ds.mattlichti.com/axolotl-games/)** on a computer, tablet or phone

## Run on your computer

With [uv](https://docs.astral.sh/uv/) installed:

```bash
uv run main.py
```

Press C in the menu for Christmas mode, F for full screen, or Escape to go back.

You can also go straight to a game, with optional `--christmas` and `--fullscreen` flags:

```bash
uv run main.py snake --christmas
```

## Test

```bash
uv run pytest
```

## Publish the browser version

The browser version is built with [pygbag](https://pygame-web.github.io/), which runs the same
code through WebAssembly.

```bash
web/build.sh    # Build it into build/site
web/publish.sh  # Build it and publish it to GitHub Pages
```

## Credits

The font is [Nunito](https://github.com/googlefonts/nunito), under the SIL Open Font License.
