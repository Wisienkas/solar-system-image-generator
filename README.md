# Solar System Image Generator

Generate a PNG of a fictional solar system as a tilted retro radar chart. The built-in Vesper Reach system has six planets, two derelict ships, an asteroid belt, and two asteroid clusters.

[View the 1920 × 1080 Vesper Reach sample](vesper-reach.png)

## Setup

Install Python 3.9 or later and Go Task 3.44 or later. [Go Task installation](https://taskfile.dev/docs/installation)

```sh
task setup
task help
```

`task setup` creates a local `.venv` and installs Pillow. The render tasks use that environment directly. With no arguments, `task` shows the same help as `task help`.

## Presets

Each task renders a 1920 × 1080 PNG to `out/<preset>.png` using the seed saved in its JSON config. Rerunning a task replaces the previous render at that path. The `out/` directory is ignored by Git.

| Task | Layout | Config |
| --- | --- | --- |
| `ashen-verge` | Five planets and two asteroid belts | [JSON](presets/ashen-verge.json) |
| `blue-meridian` | Seven planets around a blue primary | [JSON](presets/blue-meridian.json) |
| `ghost-passage` | Three planets and five derelict ships | [JSON](presets/ghost-passage.json) |
| `jade-expanse` | Six planets and five asteroid clusters | [JSON](presets/jade-expanse.json) |
| `outer-silence` | Two planets and one distant derelict | [JSON](presets/outer-silence.json) |

```sh
task all
task all SEED=1283
task ghost-passage SEED=1283
task ghost-passage -- --seed 1283 --width 2560 --height 1440 -o out/ghost-passage-1283.png
task ghost-passage -- --help
```

`SEED` overrides the preset seed for every task in the invocation. Arguments after `--` are passed to the renderer. If you also pass `--seed`, the renderer uses that value. Use `-o` with an individual preset to save a variant alongside the default render.

## Run Python directly

Use the project environment for custom renders. On macOS and Linux, its interpreter is `.venv/bin/python`. On Windows, use `.venv/Scripts/python.exe`. If you are working without Task, install Pillow into your Python environment with `python -m pip install -r requirements.txt`.

Run the renderer without a seed or config to recreate the standalone Vesper Reach sample.

```sh
.venv/bin/python solar_radar.py --width 1920 --height 1080 -o vesper-reach.png
```

## Generate a system from a seed

```sh
.venv/bin/python solar_radar.py --seed 123 --width 2560 --height 1440 -o my-system.png
```

Different seeds can change the number and placement of objects, their names and appearance, the camera angle, and the radar textures. The same seed, settings, and image dimensions reproduce the same image. Run without a config or seed to render Vesper Reach.

## Set generation ranges

Save a file such as `rules.json` and pass it with `--config rules.json --seed 123`.

```json
{
  "generation": {
    "planets": [4, 8],
    "ships": 2,
    "belts": [0, 2],
    "clusters": [1, 3],
    "orbit_range": [110, 640],
    "names": ["Vesper", "Cinder", "Pelagos", "Orison", "Kestrel"]
  },
  "tilt": 17
}
```

For object counts, use a number for an exact count or `[min, max]` for an inclusive range. Set the count to `0` to disable that object type. `orbit_range` sets the inner and outer bounds for generated orbits and belts. The optional `names` list is shuffled and used first for the star, planets, and ships. The built-in pool combines name stems and endings to provide hundreds of unique names. Set a top-level `seed` to make a config reproducible on its own. `--seed` overrides the config seed, and a config with `generation` uses seed `41` if neither is set.

## Place objects by hand

```sh
.venv/bin/python solar_radar.py --seed 123 --print-config > my-system.json
.venv/bin/python solar_radar.py --config my-system.json --seed 123 --width 2560 --height 1440 -o my-system.png
```

The exported JSON captures the whole layout. Edit it to place or remove objects. In partial configs, top-level fields override their generated values when using a seed or `generation`, and override the built-in example otherwise. An explicit object array replaces the whole list for that type. An empty array removes that type entirely. Run `--print-config` without arguments to export Vesper Reach.

| Field | What it controls |
| --- | --- |
| `name`, `sector` | Chart title and sector identifier |
| `tilt`, `flattening` | Screen rotation in degrees and viewing angle. At `flattening: 1` the view is directly overhead. Lower values make the view shallower and enlarge the near side of the orbits |
| `star` | Name, size, and color of the central star |
| `planets` | Give each planet a name, `orbit`, `angle` in degrees, `size`, and `color`. Choose `rocky` or `gas` for `style` and set `rings` to `true` for rings |
| `ships` | Give each derelict a name, `orbit`, `angle`, and optional screen `heading` in degrees |
| `belts` | Set `inner` and `outer` orbit radii and an asteroid `count` for each belt |
| `clusters` | Set `orbit` and `angle` for the center, `spread` for the scatter, and an asteroid `count` |

Orbit, size, and spread are chart units. An angle of `0` points along the right-hand orbit axis before rotation. Positive angles travel clockwise around the chart.

## License

Licensed under the [Apache License 2.0](LICENSE).
