# Eclipse 14

A pill organizer for one week, with a day and a night compartment for each day. Push a drawer from one end and the other end comes out. A twist-on cover with seven eclipse windows closes over the tower and locks every drawer.

![The closed organizer, and the tower with Tuesday's day drawer open](Docs/images/closed-and-open.png)

| | |
|-|-|
| Compartments | 14, about 11.5 mL each |
| Size, closed | 59.6 mm across, 184.7 mm tall |
| Printed parts | 12: frame, cover, crown, foot, cap and seven drawers |
| Hardware, glue, supports | None |
| Filament | 2 colours, one per plate, about 277 g |
| Slicer's estimate, 0.16 mm layers on an X1 Carbon | 6 h 48 min and 5 h 14 min |

## Print it

The parts are sized for a 0.4 mm nozzle and PLA. Print every part the way the project turns it. The frame lies on its side, which is what lets it print without supports.

1. **Try the fit first.** `fit-test` is a one-day organizer. Its first plate has the frame, foot, cap and three drawers marked SOFT, MID and FIRM, so you can pick the click you like best. Its second plate has a short cover and crown, to try the closing click and the crown's lock.
2. **Print the full set.** Plate 1 is the frame and cover. Plate 2 is everything in the second colour. Every frame takes all three spring strengths, so a softer or firmer drawer never needs a new frame. To change them all, set `ARM_HEIGHT` in [dimensions.py](src/eclipse14/dimensions.py) to 6, 8 or 10.
3. Peel the thin brim off the frame.

![Plate 1 with the frame on its side and the cover, plate 2 with the drawers, crown, foot and cap](Docs/images/print-plates.png)

## Put it together

1. Push the foot onto the longer end of the frame until it clicks. The shape allows it on two ways round, and both work.
2. Push the cap onto the other end until it clicks. It fits one way round only. If it stops well short, turn it half a turn.
3. Slide each drawer in from either side until it snaps into the middle. SUN goes at the top, SAT at the bottom. The cap has a sun at one edge and a moon at the other: point each drawer's sun the same way as the cap's.
4. Drop the crown into the top of the cover and turn it clockwise until it clicks.
5. Line up the arrow on the cover's rim with the arrow on the cap, and let the cover turn down onto the foot. Twist it the last few millimetres until it clicks.

## Use it

- Push the night end (moon, two raised bars) to open the day side. Push the day end (sun, one raised bar) to open the night side. A drawer stays open until you push it back, and pulls itself in over the last two millimetres.
- To take a drawer out for washing, open it fully and face it. Press the spring on its left side toward the drawer, close to the tower, and pull. The spring on the right holds nothing.
- The foot and cap are meant to stay on. A hard straight pull takes them off.

## Build it from source

```sh
python -m pip install -r requirements.txt
python scripts/build.py                     # STL files for the full set, in build/week
python scripts/build.py --size fit-test     # the one-day test
python -m pytest
```

To get a Bambu Studio project as well, set `ECLIPSE_TEMPLATE` to any X1 Carbon project saved from Bambu Studio. [Building and changing it](Docs/building.md) has the rest. [How it works](Docs/design.md) explains the design and the numbers behind it.

The two earlier editions, one with magnets and one for travel, are in the [history](https://github.com/shikyo13/Eclipse14/tree/6ac6f597bfb7505c7bcf032e1f467d3a92b0e02f).
