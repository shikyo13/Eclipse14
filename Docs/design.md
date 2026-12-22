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

The arm bends 1.8 mm at most. Solved as a solid, that stresses it to 18 N/mm², and a 40 N shove against the stop to 29 N/mm². PLA breaks at around 50. The side of the nose that meets the stop is upright, so a shove presses it against the wall instead of up a slope. The arms bend in the plane of the printed layers, which is the strong way.

An arm has room to bend 0.5 mm further than the crest asks. That covers a drawer pushed to one side, and one that prints 0.1 mm fat on every surface. The wall between a spring and its compartment is solid. Past the spring's free end it runs back out at 45 degrees, so a fingertip reaches every corner.

Force scales with the arm's height, which changes neither the bend nor the stress. That is why the three test drawers differ only in height.

## The frame

The frame prints on its side, with the drawers' sliding direction upright. Then both faces of each shelf are vertical walls, which print flat and true, and the lines of plastic in the columns run the whole height of the tower. Printed upright, the shelves would be 36 mm bridges, and every layer would be a place to snap.

Three things make that possible without supports:

- The shelves end in facets that climb at about 40 degrees from the bed instead of in arcs. The drawers have the same facets.
- The columns' outer corners carry on those facets, so every line of a column starts on a shelf. The only bridges are 21 mm long and 1.4 mm wide, between shelves.
- The foot and cap are separate, because full circles cannot lie on the bed without support.

Day side goes down. The pads of the cover's click then grow from the wall instead of starting in the air.

## The joints

The foot and the cap push on and click. The frame's end is a plain faceted block with a groove on two sides. In the socket, thin ribs crush by 0.12 mm so nothing can rock, and two bars, each with a bump in its middle, bow 0.5 mm to let the block past. The bumps then drop into the grooves and pull the shoulder tight. The bars stretch by 1.0 % on the way. By calculation a straight pull of about 70 N takes the foot off and 26 N the cap, before the grip of the ribs.

The bars print as bridges 27 to 30 mm long, and the first layers of a bridge sag. Nothing relies on them: each bump starts higher up the bar.

The cap's wall can only be as thick as the valleys of its ridges allow. That is why its block is narrower than the shelf below. A slot in the block and a tongue in the cap let it on one way round only, since the cover would not pass a cap turned half a turn.

The crown locks into the cover with an eighth of a turn, under a 45 degree edge. It turns freely until the last 9 degrees, where the back of each lug presses past a small rib. Making it a separate part means the cover needs no bridged roof, and the second colour needs no filament changes.

## The cover

The cover rides down seven ridges on the frame that climb at 3.3 degrees per millimetre, steep enough to glide under its own weight. One of the seven valleys is filled at the cap, and the matching ridge is missing in the cover, so it starts one way only and the windows always land on the drawers.

The closing click copies the Helix 7 pill tower, measured from its model: two rounded pads press 0.744 mm past a thin edge into recesses. The channel below each recess follows the ridges to the cover's rim, so nothing touches until the last 2.5 mm.

A closed cover blocks every drawer before its compartments open.
