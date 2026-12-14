# spice2x button presets for popnio-ts2ppm

Button binding presets for spicecfg (Pop'n Music), plus a script that installs them into the spice2x user preset file.

## Files

| File | Contents |
|---|---|
| `popnio-ts2ppm_presets.xml` | Two preset templates for the game "Pop'n Music" |
| `install_preset.ps1` | Merges the templates into the spice2x user preset file |
| `install_preset.bat` | Runs the PowerShell script (double-click) and waits for a key |

## Presets

Both presets bind 14 buttons: Button 1-9, Test, Service, Coin Mech, Red Pop-Kun, Blue Pop-Kun.

| Preset | For | Binding |
|---|---|---|
| `popnio-ts2ppm (HID)` | HID mode | Gamepad buttons 1-14 of the device `popnio-ts2ppm` (1-9 buttons, 10 Test, 11 Service, 12 coin, 13 red pop-kun, 14 blue pop-kun) |
| `popnio-ts2ppm (Keyboard)` | Keyboard mode (switch at KBD) | Keys Z S X D C F V G B for buttons 1-9, F1 Test, F2 Service, F3 coin, Q red pop-kun, T blue pop-kun. No device to choose |

The button numbers and keys match the firmware (`firmware/src/popnio-ts2ppm/`).

## What the installer does

- Target file: `%APPDATA%\spice2x\spicetools_presets.xml`. If that does not exist but the older location `%APPDATA%\spicetools_presets.xml` does, the older file is used.
- An existing file is copied to `<name>.bak` first. Templates whose name starts with `popnio-ts2ppm` are replaced; all other templates are kept.
- If there is no preset file yet, one is created.

## Use

1. Run `install_preset.bat`.
2. In spicecfg: Pop'n Music, Buttons, Presets, choose `popnio-ts2ppm (HID)`, select the popnio-ts2ppm device on the `popnio-ts2ppm` row, Apply. For keyboard mode choose `popnio-ts2ppm (Keyboard)` instead.
3. Lights are not part of the preset: Lights, "Auto Match Lights". They bind by name.

The messages printed by the script are in Korean.
