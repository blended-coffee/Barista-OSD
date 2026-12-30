# Barista OSD

Order status display for customers: which order numbers are being prepared, and which are ready. It goes with
Barista KDS and gets its orders from `barista_app` on an ERPNext site.

**Status: early.** Real orders need `barista_app` on the ERPNext site and a Barista POS with **Setup > Kitchen
display** turned on, which also prints the order number on the receipt. See the [API contract](docs/api.md). It has
been tested with ERPNext 16, the only version supported. It is meant for a Windows PC, but has only been run on macOS so far.

## What it shows

- **Preparing:** orders the kitchen is working on, oldest first.
- **Now serving:** orders every team has completed, latest first. A new one is highlighted for 20 seconds, with
  a sound. It leaves when staff press **Served** in Barista KDS, or after 20 minutes.

To Go and dine in orders are both shown, by number only. Names never reach this computer. If there are more
than fit, the pages take turns. A screen turned on its side shows the two lists above each other.

If the connection drops, the numbers stay for a minute. Then the screen asks customers to speak to the staff,
because the numbers may be wrong. It recovers by itself. The reason is shown in Setup.

## Run

```
uv venv --python 3.12 .venv
uv pip install --python .venv/bin/python -e ".[dev]"
.venv/bin/barista-osd --demo      # made-up orders, in a window
.venv/bin/barista-osd             # full screen once it is set up; add --window to avoid that
```

On Windows the commands are in `.venv\Scripts\`.

If the Barista KDS demo is open on the same computer, the OSD demo shows its orders: complete one there and it
moves to *Now serving* here.

## Set up

The first start opens Setup. Enter the site address, API key and secret of a user made for this display, press
**Connect**, and choose which POS Profiles to show. The secret is stored in the operating system's password store.

Later, open Setup with `F2`, or move the mouse and press the **Setup** button that appears. `F11` switches full
screen, `Esc` leaves it.

### On the Windows PC

- **Start by itself:** press `Win+R`, enter `shell:startup`, and put a shortcut to `BaristaOSD.exe` in that
  folder. Set Windows to sign in automatically if the PC should recover from a power cut alone.
- **Screen:** the app asks Windows to keep the screen on. Also turn off the TV's own sleep timer.

## Build

Run this on Windows to get `dist\BaristaOSD`, a folder that runs without Python. Copy the whole folder to the PC.

```
uv pip install --python .venv\Scripts\python.exe -e ".[build]"
.venv\Scripts\pyinstaller packaging\barista-osd.spec
```

## Test

```
.venv/bin/python -m pytest
.venv/bin/python tests/screenshots.py some-folder
```

## License

[MIT](LICENSE). The libraries it uses keep their own licenses: Qt and PySide6 are LGPL, and the Inter font is
under the SIL Open Font License.
