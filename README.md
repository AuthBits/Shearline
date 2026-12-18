# Shearline

A lockpicking minigame for Windows and a USB DualSense. Hold tension with **L2**, feel each pin through **R2**, and release at the brief rumble in your right hand. Push too far and the pin jams.

[**Download Shearline for Windows x64**](https://github.com/AuthBits/Shearline/releases/latest/download/Shearline.exe) · [Release notes](https://github.com/AuthBits/Shearline/releases/latest)

![Shearline in Guided view, with the pick under pin 3 and pin 1 already set](docs/shearline.png)

## Play

The standalone Windows build runs without a Python installation. Keyboard controls are available if you want to try the puzzle without a controller.

1. Plug the controller in with a USB data cable. Open `Shearline.exe`. Look for the green DualSense / USB indicator.
2. Let both triggers out, then hold L2 about halfway. Keep its meter inside the bright band.
3. Press R2 slowly. A small rumble in your right hand signals the start of the lit band. Stop squeezing and let R2 out fully while holding L2 steady. The pin counts when you release.
4. Flick the left stick toward the next indicated pin. Return the stick to center between steps. Repeat until the cylinder turns.
5. Press Cross to continue. Practice has four pins. Workshop and Master generate new five- and six-pin layouts.

Each pin needs a different squeeze. After the click, Practice allows 17% more trigger travel, Workshop allows 14% and Master allows 11%. You can hold in the band as long as you like. Reaching the far edge jams the pin, even on your first squeeze. To clear a jam, let R2 out and ease L2 down. Fully releasing L2 makes held pins fall one by one.

## Controls

| Action | DualSense | Keyboard |
| --- | --- | --- |
| Tension | L2 | Hold Space |
| Lift and lower | R2 | Hold and release Up or W |
| Move one pin | Left stick, D-pad, L1 or R1 | Left and Right or A and D |
| Cycle Guided, Cutaway and Blind | Triangle | V |
| Retry this layout | Square | R |
| Next lock or select | Cross | Enter |
| Pause or resume | Options, touchpad click or Circle | Esc |
| Fullscreen | Pause menu | F11 |

Guided marks the next pin and shows its full stopping range. Cutaway lets you see the pins without the solution markers. Blind hides the mechanism and target bands. The spring force stays steady across the click. The brief rumble comes from the right grip.

In the pause menu, move up or down to select a row. Move left or right to adjust it. On New lock, choose a difficulty and press Cross. Trigger resistance and grip effects are separate. The sound switch affects speaker sound only. Settings apply to the current session.

## Controller notes

The game can switch to keyboard controls and reconnect while running. If the device disconnects, the game pauses. If the controller is present but another program is controlling it, close any conflicting controller remapper and reconnect the pad. Keep the game window focused.

Auto grip effects use the four-channel controller playback endpoint when available. The pause menu shows HD HAPTICS when it opens. If you feel resistance but no grip taps, try Rumble under Grip effects. No changes to Windows audio settings are made. The game requests both trigger effects off on pause, normal exit and after an interruption in frame updates. If another program terminates the entire process while the triggers are active, disconnect and reconnect the USB cable.

## Inside the game

- [mechanism.py](mechanism.py) models the pin springs, binding order, tension, and oversetting. The game uses trigger travel as a proxy for pressure.
- [dualsense.py](dualsense.py) reads USB input and sends a ten-zone resistance profile to each trigger through SDL HIDAPI.
- [feel.py](feel.py) synthesizes the mechanical sounds and grip vibrations. The click is one 35 ms pulse in the right grip. Trigger resistance stays steady through it.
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
