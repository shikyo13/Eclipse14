# How it works

Forces and stresses here are calculated, not measured on a print. They assume PLA with a stiffness of 2800 N/mm² and friction of 0.3 unless a range is given.

## The drawer's springs

![The drawer and columns cut at spring height: home, sliding and open](images/drawer-springs.png)

Each drawer has one bending arm on each side. The two are the same arm turned half a turn, so they push equally in opposite directions and the drawer never rubs on a column. Each arm ends in a round nose that runs in a track cut into the column. The track's shape decides how the drawer feels:

| Where | What the track does | At the hand |
|-|-|-|
| Home | A notch with 40 degree sides. The nose is still bent 0.3 mm, so it stays pressed into the notch | No rattle. 7.3 N to push out of the notch |
| First 2 mm either side of home | The notch's side pushes the nose back down | Pulls itself home with up to 2.1 N |
| Next 8 mm | A 14 degree ramp down to clear air | Easy to push shut: 3.8 N at most |
| Between | The nose touches nothing | No drag |
| Last 3 mm | A small rib, then a stop wall | Soft click at 1.0 N, then held open against the stop |

Why the sides are 40 degrees and the arms come in pairs: a nose on a slope pulls a drawer home only if the slope beats friction. With one arm, the drawer is also pressed against the far column, and that extra rubbing uses up the pull. At a friction of 0.3 and a 32 degree slope, one arm gives no pull at all. Two arms at 40 degrees still pull with 1.6 N at a friction of 0.4.

The arm bends 1.8 mm at most. Solved as a solid, that stresses it to 18 N/mm², and a 40 N shove against the stop to 29 N/mm². PLA breaks at around 50. The side of the nose that meets the stop is upright, so pushing harder cannot make it climb over. The arms bend in the plane of the printed layers, which is the strong way.

The wall between a spring and its compartment is solid. Past the spring's free end it runs back out at 45 degrees, so a fingertip reaches every corner.

Force scales with the arm's height, which changes neither the bend nor the stress. That is why the three test drawers differ only in height.

## The frame

The frame prints on its side, with the drawers' sliding direction upright. Then both faces of each shelf are vertical walls, which print flat and true, and the lines of plastic in the columns run the whole height of the tower. Printed upright, the shelves would be 36 mm bridges, and every layer would be a place to snap.

Three things make that possible without supports:

- The shelves end in facets that climb at about 40 degrees from the bed instead of in arcs. The drawers have the same facets.
- The columns' outer corners carry on those facets, so every line of a column starts on a shelf. The only bridges are 21 mm long and 1.4 mm wide, between shelves.
- The foot and cap are separate, because full circles cannot lie on the bed without support.

Day side goes down. The pads of the cover's click then grow from the wall instead of starting in the air.

## The joints

The foot and the cap push on and click. The frame's end is a plain faceted block with a rigid nub on two sides. In the socket, thin ribs crush by 0.12 mm so nothing can rock, and two straight bars bow over the nubs and drop behind them.

The crown locks into the cover with an eighth of a turn, under a 45 degree edge, past a small click. Making it a separate part means the cover needs no bridged roof, and the second colour needs no filament changes.

## The cover

The cover rides down seven ridges on the frame that climb at 3.3 degrees per millimetre, steep enough to glide under its own weight. One of the seven valleys is filled at the cap, and the matching ridge is missing in the cover, so it starts one way only and the windows always land on the drawers.

The closing click copies the Helix 7 pill tower, measured from its model: two rounded pads press 0.744 mm past a thin edge into recesses. The channel below each recess follows the ridges to the cover's rim, so nothing touches until the last 2.5 mm.

A closed cover blocks every drawer before its compartments open.
