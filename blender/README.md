# Bozo's world in Blender

`bozo_world.blend` is the whole 3D world as one Blender project, for editing by hand.
It was built by `tools/world_model.py` from the numbers in `web/world.js`, so it matches the
3D page. It does not change the game: the page still uses its own code and the three `.glb`
models in `web/models/`.

## Open it

Double-click `bozo_world.blend`, or in Blender use File > Open. It was saved with Blender 5.3 (about 2 MB).
If your Blender is older and can't open it, rebuild it in your own version (about a minute):

    /Applications/Blender.app/Contents/MacOS/Blender --background --factory-startup \
        --python tools/world_model.py -- blender/bozo_world.blend

Add `--previews blender/previews` to also render the preview pictures.

## What's where

1 unit = 1 metre. Bozo is about 2.6 m tall. The warehouse door faces the yard (Blender's -Y).

| Collection | What's in it |
|---|---|
| Ground & Sky | Dunes (400 m square), Rocks, Earth and the sun in the sky |
| Warehouse | Shell (walls, roof, beams, door, sign, console lights), Lamps (with lights), Racks A-D, Work Spots (easel, terminal, computer desk, charging dock, crates), Research Rack |
| Outside Base | Solar panel, antenna, workbench with spare parts, hoard shelf |
| Belongings (granted wishes) | Panel cover, big battery, parts box, oil can, radio, puppet, telescope, dictionary, second bench, bigger shelf, work lamp. In the game each only shows once he owns it. |
| Tim Bolts Kiosk | The kiosk model plus its sign, menu board, open light and serving arm |
| Greenhouse | The life-support facility: arched glass hull on steel ribs, airlock, grow beds and hydroponic channels, grow lights, oxygen maker and tanks, water recovery, air handler and duct, battery bank, heater, nutrient doser and pump, console, solar array and ice drill outside, six pots (sizes from `web/gh_layout.js`) |
| Fix-It Booth | Sprocket's booth, spinning wrench sign, repair arm, sign |
| Weather Station | Nimbus's hut, mast and anemometer, instrument box |
| Characters | Bozo (every part separate and named), Pip, Nimbus, a frostbot |
| Game Spots | Arrows where Bozo goes for each action (not rendered) |
| Cameras & Lights | The sun and eight cameras, Cam 1 to Cam 8 (Cam 8 is inside the greenhouse) |

## Editing tips

- Every building or prop has an Empty (crossed arrows) at its foot, like `Greenhouse (life-support facility)` or
  `BOZO (move me)`. Select it and move (G) or rotate (R) to move the whole thing.
- Materials are shared and named for what they are (`Warehouse Wall`, `Kiosk Teal`, ...).
  Change one and every part using it changes.
- Click the eye in the Outliner to hide an area while you work on another.
- The antenna has 16 segments; only the first 4 are shown. Unhide the rest in the Outliner
  to see it full height.
- To look through a camera: select it, then View > Cameras > Set Active Object as Camera
  (Ctrl+Numpad 0). F12 renders (Cycles).
- Signs are real text objects: select one, press Tab and type to change the words.

## Near-realistic surfaces

Every plain material wears a procedural surface from `tools/realism.py` (sand with ripples and
pebbles, corrugated steel with rust streaks, concrete, rock, wood, grime and chipped paint on the
rest). Look in the Shader Editor: the material's own colour is still the input, so changing it works
as before. Render with Cycles (F12) to see them best; Eevee shows them too. Build the old flat
look with `--plain`.

The page uses the same recipes baked into small seamless textures in `web/textures/`. Rebake them
after changing a recipe (under a minute):

    /Applications/Blender.app/Contents/MacOS/Blender --background --factory-startup \
        --python tools/realism.py -- web/textures
