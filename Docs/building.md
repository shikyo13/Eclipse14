# Building and changing it

## Commands

| Command | Result |
|-|-|
| `python scripts/build.py [--size week\|fit-test]` | STL files in `build/<size>`, and a Bambu Studio project if `ECLIPSE_TEMPLATE` is set |
| `... --slice FOLDER` | Also slices it with Bambu Studio and prints time, weight and warnings |
| `... --filaments FILE.json` | Uses your own spools: a list of two entries, body then accent, each with `preset`, `colour` and `changes` |
| `python scripts/check_slice.py FOLDER [--size week\|fit-test]` | Reads the sliced G-code back and checks springs, tracks, shelves, the walls of the foot and cap, windows, supports and filament |
| `python scripts/check_stiffness.py` | Solves a spring arm for stiffness and stress |
| `python scripts/render.py FOLDER --views pair side plates` | Pictures, with Blender |
| `python scripts/draw_mechanism.py FILE.png` | The spring drawing in these documents |
| `python -m eclipse14.detent` (with `src` on `PYTHONPATH`) | The feel for soft, middle and firm springs at three levels of friction |
| `python -m pytest` | Fit, motion, feel and printability |

`ECLIPSE_TEMPLATE` is any X1 Carbon project saved from Bambu Studio. It supplies the printer profile. `ECLIPSE_PRESETS` is a folder of your own filament presets, needed only if `--filaments` names one.

## From numbers to a print

```text
dimensions.py ----> detent.py (track outline, force curve)
      |                 |
      v                 v
  solids.py ----> drawer.py  frame.py  foot.py  cap.py  cover.py  crown.py
  screw.py            |          |        \      /         |        |
  joint.py            |          |        joint.py    cover_click.py
  lettering.py        +----------+-----------+-------------+--------+
                                 |
                                 v
                         scripts/build.py ----> STL files
                                 |
                                 v
             bambu_settings.py + bambu_project.py ----> 3MF ----> slicer ----> toolpaths.py, check_slice.py
```

## Where things are

| File in `src/eclipse14` | Holds |
|-|-|
| `dimensions.py` | Every size that parts share. Start here to change something |
| `detent.py` | The track in the columns and the force curve worked out from the same outline |
| `drawer.py`, `frame.py`, `foot.py`, `cap.py`, `cover.py`, `crown.py` | One printed part each |
| `joint.py` | The push-and-click joint shared by foot and cap |
| `screw.py` | The ridges the cover glides on, and the key |
| `cover_click.py`, `helix_click_measured.json` | The closing click and the measurements it copies |
| `lettering.py` | Words, icons and engraving |
| `solids.py`, `stl.py` | Basic shapes on manifold3d, and STL output |
| `printability.py` | Finds anything that starts in mid-air, sticks out too far or is too thin, layer by layer |
| `bambu_settings.py`, `bambu_project.py`, `plate_picture.py` | Presets, plate layout, the 3MF file and its thumbnails |
| `toolpaths.py` | Reads G-code back as printed lines |

## Dependencies

manifold3d does the geometry, numpy the arrays, matplotlib the letter shapes and the spring drawing, Pillow the thumbnails. pytest runs the tests and scipy the stress solve. Bambu Studio and Blender are optional.

## Changing it safely

Run the tests after any change to a dimension. They move the drawers through their whole travel in every corner of their play, close and lift the cover, try every wrong start, push the joints home, try the cap the wrong way round, bend the springs in a drawer that prints fat, and check each part layer by layer in the way it prints. After changing a print setting, slice and run `check_slice.py`.

If the slicer reports a floating cantilever on the frame, look for a corner in the middle of a bridge between two shelves. It reads a corner there as a loose end.
