# Eclipse 14

| Design | Wells | Closed height | Rigid parts | Magnets |
|---|---:|---:|---:|---:|
| V5 Premium | 14 | 175.0 mm | 9 | 0 |
| [V5 Botanical Luxe](#v5-botanical-luxe) | 14 | 175.0 mm | 12 | 16 |
| Travel V1 Day | 2 | 34.4 mm | 3 | 0 |
| Travel V1 Week | 14 | 138.8 mm | 9 | 0 |

The rigid cases are 59.6 mm across. The full-size models share the 21 mm drawer spacing. Print each mechanism as a set. Their drawer retention and guides differ.

## Eclipse 14 V5 Premium

The fluted grip is part of the frame, so it cannot rock on a joint. Each drawer has a spring behind a sealed-off wall. Its nose rides up a ramp near center and drops into a notch. The click should be localized, with less pull from a distance than the magnetic edition. The opposite guide limits travel. One raised bar marks day, two mark night. Rounded corners help empty the wells. The moon phases, flush lettering and twist cover remain. An engraved crescent replaces the removable top disc.

Print plate 1 in black PLA, plate 2 in violet PLA and plate 3 with both colors for the crown and flush inlay. The accent is a conservative Generic PLA profile capped at 6 mm³/s. Both colors use 220 °C on a 60 °C smooth high-temperature plate. Check your material and surface before slicing. For a first test, print the frame and just one drawer before committing to the cover or the remaining drawers. Follow steps 1–3 below, then center the drawers and twist the cover on using the arrows. Premium needs no boot.

Use the [Python environment below](#build-from-source) and set ECLIPSE_TEMPLATE for packaging. Run `python premium.py` to generate build/premium or `python premium.py --slice C:/scratch/eclipse-premium` to slice as well. The STEP solids precede the mesh-level click features. Use the 3MF for printing.

## Eclipse 14 Travel V1

Day doubles as a fit test for Week. Both cases accept a removable ridged boot that adds 1.4 mm below the foot. The shorter Travel drawers hold an estimated 9.0 to 9.5 mL per well to the rim. Usable capacity depends on shape and headroom.

### Quality settings

After generating the original Premium project, run `python premium.py --retune balanced --slice C:/scratch/premium-balanced` for the faster three-plate project. This preserves the existing geometry, paint and filament profiles. The project uses 0.16 mm layers and 15% zig-zag infill. The frame, drawers and cover have outer wall speed limits of 90, 65 and 70 mm/s respectively. The drawers keep four wall loops around the wells and springs wherever space permits. The frame and cover use three. Use `--retune solid` with a separate empty slice directory to compare 100% infill with the same settings.

The original Premium and Travel V1 projects use a 0.4 mm X1 Carbon nozzle, 0.20 mm first layer, 0.12 mm rigid layers, four wall loops, 22% gyroid infill, 35 mm/s external walls and 28 mm/s top surfaces. The frame prints tilted on a raft. Keep support paint and orientations intact. These are prototype settings. Check spring return, wear and layer bonding with the actual spool.

### Print a first Travel set

Use the Day project first. Print the frame, drawer and cover together in PETG HF. The Week project splits the frame, drawers and cover across three plates. The example palette uses teal for the housing and orange for the weekly drawers. Each plate uses one color. Keep the support paint and orientation intact. The weekly frame needs the manual tree settings to keep branches out of the drawer openings.

The optional boot uses Generic TPU at 0.16 mm and 2.8 mm³/s on a separate plate from the external spool. Use a compatible surface and release layer for the selected material. Check the project presets, bed and actual spools before printing. Confirm the actual TPU grade and temperature range. The boot is a mechanical restraint. There is no rated dust, water, heat or child protection.

1. Remove the frame raft and supports. Clear the drawer channels. Check for strings through the spring slot. The outer spring must flex freely while the inner wall stays intact.
2. Insert each drawer moon first from the side where the lower lug groove opens. Point the two projecting stops into the grooved column, with the spring facing the opposite column. On Week, put SUN at the top through SAT at the bottom.
3. Press the moon end to expose the day well or the sun end for night. One ridge marks day and two mark night. Push back to the center click. Verify both stops and check that the other well stays covered.
4. Center the drawers. Align the cover and frame arrows and twist the cover to its seated click. The base and cover slots should line up. Slide the boot on from underneath with its two inside ribs in the slots until its lip seats against the foot. Peel down to remove before twisting open.

**Test with inert contents only.** Before considering travel, check repeated closing, spring return, resistance to unintentional twisting and whether small dummy pieces migrate after shaking. Inspect for cracks or permanent deformation. The models are untested prints. Medication contact, cleaning, retention and safe storage temperatures have not been established. A more heat-resistant case cannot keep its contents cool.

### Generate Travel

Use the [Python environment below](#build-from-source). Run `python travel.py` to generate both variants under build/travel. Use `--days 1` or `--days 7` for one size. Supply an X1C project as ECLIPSE_TEMPLATE for Bambu Studio packaging. To slice locally run `python travel.py --slice C:/scratch/travel-test` with a new output folder. The generator checks seating, stop contact, spring relief, slide and twist positions, and nominal boot engagement. STEP solids precede the mesh-level cover click details. Use the 3MF for printing. The separate check_slice.py script targets V5 Botanical Luxe.

## V5 Botanical Luxe

Botanical Luxe V5 is a seven-drawer day and night organizer. Push the moon end to open the day well, or the sun end to open the night well. A keyed twist cover follows the eclipse windows down the stack.

**Prototype for empty fit tests.** The design uses 16 removable 9.6 × 3.18 mm N52 discs. Keep every magnet away from children. Swallowed magnets can cause severe injuries. See the [CPSC magnet warning](https://www.cpsc.gov/Safety-Education/Safety-Education-Centers/Magnets). This print has no child-resistant or medication-contact certification. Test with inert objects only. Stop if a magnet can escape, a latch cracks or the grip backs off.

## Upgrade from V4

Replace the frame, spine and knurled grip together. Keep the seven drawers, cover and crescent medallion. The upgrade project contains just the three replacement parts.

- Both shelf ends follow the same 25.4 mm radius. The frame prints at 45° about the drawer travel axis, so both ends build up from the lower column. The cap stays round.
- The 4 mm spine seats each disc 3.40 mm deep. A 0.60 mm backing surrounds each push hole. Two small catches hold the T-shaped foot in place and a cross-hole gives a positive pull.
- Five lugs carry the grip. The T-shaped foot prevents it twisting off. Nominal axial play drops from 0.45 to 0.21 mm, including the collar gap. The key has 0.15 mm side clearance in the grip. Use no glue.

## Print and fit

The X1 Carbon layout uses a 0.4 mm nozzle, 0.20 mm layers and a 65 °C G10 setup. Slot 1 is purple Silk+ PLA and slot 2 is green Matte PLA. Verify the actual plate and filament mappings. Preserve the project orientations, seam and support painting.

1. Print the green frame and flat spine. Peel the raft and tree supports off the frame. Check the bays, tunnel, entry slots and cap holes for debris.
2. Print the purple grip. The full build adds the drawers and medallion on this plate and a third plate for the two-color cover.
3. Dry-fit without magnets. Looking at the bottom, align the five entry slots, seat the grip and rotate it clockwise 24° until the keyway lines up with the spine tunnel. Insert the spine tapered end first with the sockets facing the drawers. Check that the T seats and blocks rotation. Practice removal before loading magnets.
4. Fit the frame cap disc through the side slot before inserting the top drawer. Match the attracting face to the disc under the medallion. Turn the medallion clockwise 36° viewed from above to lock it into the cover.
5. Check one drawer and spine pair for attraction. Seat seven discs in the spine in the same orientation. Confirm all sit below the rim, then slide the spine in. Fit the seven matching drawer discs. With the snap bump toward the catch column, insert drawers moon first, SUN at the top through SAT at the bottom. Check travel and centering both ways. Align the cover marks and check the closing click without forcing the key.

## Recover the magnets

Work over a tray. Remove the cover and empty the drawers. Move the drawers to their stops and hold them there to offset their magnets from the spine. Support the grip.

With the foot clear, push the long end of a straight 2.5 mm hex key through the 3.4 mm hole in the top of the frame. Move the spine down about 12 mm until the 3.6 mm eye above its T is clear. Pass the same key sideways through the eye and pull straight out. Push each disc through its rear opening. Turn the grip back to its entry slots to remove it.

The drawer discs push up from underneath. A thin pin through the side opposite the cap slot pushes the cap disc out. Unlock the medallion counterclockwise and use a side recess to lift its disc.

## Build from source

Tested with Python 3.12 on Windows. In a virtual environment run

```sh
python -m pip install cadquery==2.8.0 trimesh==4.12.2 manifold3d==3.5.2 shapely==2.1.2 numpy==2.5.2 pillow==12.3.0 scipy networkx rtree
python eclipse.py
```

The generator checks the loaded spine, service tool clearance and grip engagement, then writes to build/CAD. STEP files describe the underlying solids. The mesh stage adds details including click features, knurling and color separation. Use the packaged projects for printing.

For optional Bambu projects, set ECLIPSE_TEMPLATE to an absolute path to a local Bambu Studio X1C 0.20 mm Standard project with two filament slots and a smooth high-temperature plate. The executable and system preset paths in print_setup.py assume the default Windows installation. Use a fresh scratch directory for each slice.

```sh
python eclipse.py --slice C:/scratch/eclipse-v5
python check_slice.py C:/scratch/eclipse-v5
```

The checker reads the full three-plate G-code. A passing slice cannot establish physical friction, retention force, wear or surface finish. Keep builds, local profiles and machine files out of Git.
