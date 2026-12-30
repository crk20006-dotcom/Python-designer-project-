# PlateSketch

Draw a rectangular plate with a bolt circle or a four-hole pattern from a small JSON file. One geometry calculation drives the drawing, CAD exchange file and hole table. Runs locally with Python 3.10+ and its standard library.

![180 by 120 mm example with six holes and a centre bore](examples/flange.svg)

## Try the two examples

Run from the repository root. On Windows, substitute `py` for `python` if necessary.

```sh
python plate.py examples/flange.json --out out/flange
python plate.py examples/bracket.json --out out/bracket
```

Open `out/flange/preview.svg` in a browser. The example contains six 8 mm holes, a 44 mm centre bore and a minimum gap of about 17.895 mm. The program refuses to overwrite a directory. Give each revision a new name.

| Generated file | Use |
| --- | --- |
| `preview.svg` | Dimensioned illustration and clearance summary |
| `outline.svg` | Geometry only, sized in millimetres. Use path centrelines. |
| `plate.dxf` | ASCII DXF R12 with four lines and circular holes on separate layers. **Choose millimetres on import.** |
| `holes.csv` | Hole ID, X, Y and diameter in mm. The optional centre bore is B. |
| `design.json` | Input values for the next revision |

## Change a dimension

Copy [flange.json](examples/flange.json) or [bracket.json](examples/bracket.json). All lengths are millimetres with up to three decimals. Edit `width`, `height`, hole diameter `hole`, centre diameter `bore` (0 omits it) and required material gap `gap`. The origin is the bottom-left corner. X increases rightwards and Y upwards.

- **circle** uses pitch circle diameter `pcd`, integer `count` from 2 to 48, and starting `angle` in degrees counterclockwise from +X. Holes follow that direction.
- **corners** uses distances between centres `pitch_x` and `pitch_y`. Numbering starts at bottom left and proceeds counterclockwise.

The tool checks every pair of cutouts and each hole against all four edges. For a pair, clearance equals the centre distance minus both radii. Touching and overlapping outlines are rejected even with zero gap. Changing the example bore to 84 mm illustrates a failed clearance check. Coordinates are rounded to six decimal places.

## Scope and verification

This is a 2D layout aid. It cannot account for load, tolerances, fit, material, fastener heads or manufacturing constraints. Verify units and dimensions in your CAD system before using a drawing. The preview adapts to the frame and has no fixed print scale.

```sh
python -m unittest discover -s tests -v
```

The tests compare the drawing with the coordinate table, reproduce the sample image and exercise invalid inputs. No CAD application or network access is needed.

## License

[MIT](LICENSE).
