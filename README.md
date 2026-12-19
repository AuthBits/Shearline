# Shearline

A lockpicking minigame for Windows and a USB DualSense. Tilt the **left stick** to hold tension, slide the rake with **L2**, and lift each pin with **R2**. A tick in your left hand tells you when you reach a pin. A click in your right hand tells you when to release.

[**Download Shearline for Windows x64**](https://github.com/AuthBits/Shearline/releases/latest/download/Shearline.exe) · [Release notes](https://github.com/AuthBits/Shearline/releases/latest)

![Shearline in Guided view, with the rake lifting pin 3 and pin 1 already set](docs/shearline.png)

## Play

The standalone Windows build runs without a Python installation. Keyboard controls are available if you want to try the puzzle without a controller.

1. Connect the DualSense with a USB data cable. Open `Shearline.exe` and look for the green DualSense / USB indicator.
2. Tilt the left stick about halfway in any direction. Keep the tension meter inside the lit band.
3. Squeeze L2 to slide the rake in from the right. Pin 1 is closest to the opening. In Guided view, the gold mark below the lock shows where to stop.
4. Keep the stick tilted and lift slowly with R2. L2 stiffens as the tip enters the slot. When you feel the brief click in the right grip, let R2 out fully.
5. Once the tip clears, L2 goes light again. Squeeze L2 to go deeper or ease off to pull back. Repeat until the cylinder turns, then press Cross for the next lock.

**How far can you press?** Each pin clicks at a different height. After the click, Practice gives you another 17% of R2 travel before the pin jams. Workshop gives you 14% and Master gives you 11%. You can hold still in that range as long as you like.

**If a pin jams**, release R2 and ease the stick toward center. Centering it completely lets the pins fall one by one.

## Controls

| Action | DualSense | Keyboard |
| --- | --- | --- |
| Tension | Tilt the left stick in any direction | Hold Space |
| Lift and lower | R2 | Hold and release Up or W |
| Rake depth | Squeeze or release L2 | Left and Right or A and D |
| Cycle Guided, Cutaway and Blind | Triangle | V |
| Retry this layout | Square | R |
| Next lock or select | Cross | Enter |
| Pause or resume | Options, touchpad click or Circle | Esc |
| Fullscreen | Pause menu | F11 |

Guided marks the next pin and shows its full stopping range. Cutaway lets you see the pins without the solution markers. Blind hides the mechanism and target bands. The spring force stays steady across the click. The brief rumble comes from the right grip.

In the pause menu, move up or down to select a row. Move left or right to adjust it. On New lock, choose a difficulty and press Cross. Trigger resistance and grip effects are separate. The sound switch affects speaker sound only. Settings apply to the current session.

## Controller notes

L2 has two resistance levels. It stays light while the rake slides under the pins and stays firm while the tip is inside a slot, regardless of lift height. The rake cannot slide to a different pin during a lift. Once you lower it, it follows the current L2 position again.

The game can switch to keyboard controls and reconnect while running. If the device disconnects, the game pauses. If the controller is present but another program is controlling it, close any conflicting controller remapper and reconnect the pad. Keep the game window focused.

Auto grip effects use the four-channel controller playback endpoint when available. The pause menu shows HD HAPTICS when it opens. If you feel resistance but no grip taps, try Rumble under Grip effects. No changes to Windows audio settings are made. The game requests both trigger effects off on pause, normal exit and after an interruption in frame updates. If another program terminates the entire process while the triggers are active, disconnect and reconnect the USB cable.

## Inside the game

- [mechanism.py](mechanism.py) models the pin springs, binding order, tension, and oversetting. The game uses trigger travel as a proxy for pressure.
- [dualsense.py](dualsense.py) reads USB input and sends a ten-zone resistance profile to each trigger through SDL HIDAPI.
- [feel.py](feel.py) synthesizes the mechanical sounds and grip vibrations. A 22 ms pulse in the left grip marks each pin. The 35 ms click in the right grip leaves R2 resistance steady.
- [forge.py](forge.py) generates the brushed brass, steel, and shadows procedurally. [view.py](view.py) draws the moving parts, including the spring coils, at runtime.

## Run from source

Clone the repository or extract the source archive. The artwork is included. From the project directory in a Windows Python 3.12 environment, run the following commands.

    python -m pip install -r requirements.txt
    python shearline.py

To run the software-only checks, use the following commands.

    python test_shearline.py
    python shearline.py --self-test

The optional hardware check exercises the actual connected controller briefly. It checks for both HID traffic and an available four-channel controller endpoint.

    python shearline.py --check-usb

## Build

To regenerate the artwork in `parts/`, install NumPy and run `python forge.py`. This step is optional.

To build the Windows executable, install PyInstaller in the same environment as pygame and run the following command.

    python -m PyInstaller --onefile --windowed --name Shearline --icon game.ico --add-data "parts:parts" --exclude-module numpy shearline.py

## Implementation references

The USB layout and trigger encoding were checked against [SDL's DualSense driver](https://github.com/libsdl-org/SDL/blob/main/src/joystick/hidapi/SDL_hidapi_ps5.c) and [dualsensectl](https://github.com/nowrep/dualsensectl/blob/main/main.c). The grip pulses use [the controller's rear audio channels](https://github.com/Jellybit/DualSense-Haptic-Designer). All game sounds, haptic envelopes, graphics and lock logic are generated by the included code.

The Windows build uses [Python 3.12.3](https://www.python.org/downloads/release/python-3123/), [pygame 2.5.2](https://github.com/pygame/pygame/tree/2.5.2) and [SDL 2](https://github.com/libsdl-org/SDL/tree/SDL2).
