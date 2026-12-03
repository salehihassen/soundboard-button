# Soundboard button enclosure

The 110 × 110 × 70.25 mm enclosure has an 8 mm corner radius, a 51.05 mm upper shell
and a 19.2 mm tray. The button and forward-facing grille are centered. The tray
recesses USB-C on the left and microSD on the right toward the back. A fitted
lip registers the two halves. Four screws open from underneath and four
recessed rubber feet hold the inlets below U2 and U3 clear of the desk. The stock color is
Grey PLA.

[Exploded view](renders/exploded.png) · [Assembled](renders/assembled.png) ·
[Left USB-C](renders/usb-c-left.png) · [Right microSD](renders/microsd-right.png)

## Check your hardware before printing

The default is a **60 mm dome cap with a 28.6 mm mounting hole**, a 2.8 mm
panel, and space for a 52.5 mm deep × 46 mm wide wired mechanism and nut.
The cap size and the threaded body size are separate dimensions. A representative
28 mm-body dome specifies a 28–30 mm mounting hole. The 52.5 mm depth comes
from a comparable 60 mm button with its microswitch installed. The same family
includes M24 stems, so check the actual part.
[28 mm-body dome](https://www.arcadexpress.com/en/arcade-pushbuttons/276-551-rounded-convex-led-illuminated-arcade-button-60mm.html) ·
[52.5 mm button and M24 drawing](https://www.adafruit.com/product/1193)

1. Measure the button's thread or clip diameter, usable thread or clip depth,
   nut diameter and complete below-panel depth **with the switch, lamp and
   terminals installed**. Measure from the finished exterior face. Point the
   switch and lamp terminals toward the front. The clearance model reserves up
   to 8 mm toward the back from the button center for its metal parts.
2. Set the button preset or overrides in [parameters.toml](parameters.toml).
   The `arcade24` and `arcade30` presets have 24.4 and 30.4 mm print bores for
   nominal 24 and 30 mm hardware. Both start at 2.8 mm panel thickness. Enter
   the measured key width, depth and angle for a keyed button. The shell height
   grows automatically if a longer mechanism needs clearance.
   [24 mm screw-in example](https://focusattack.com/sanwa-obsn-24mm-screwbutton-green/) ·
   [30 mm snap-in example](https://www.adafruit.com/product/471)
3. Print the [button test coupon](out/button-test-coupon.stl) for the chosen
   parameters first. Fit and tighten the actual button in it. For an unkeyed
   screw-in button, hold the bezel still and hand-tighten the nut until it
   resists turning. A thin rubber washer can add grip if the usable thread
   allows it. The coupon duplicates the printed bore, key and panel thickness.
4. Measure the speaker frame OD, thickness at the clamp, basket diameter under
   the rim and depth including the magnet and lead tabs. The preset assumes a
   round Ø40 mm rim, a 2.8 mm flange, a 35.4 mm basket at the flange, and 20 mm
   depth. The Ø35 mm gasket opening surrounds the grille. Use the measured
   values if the speaker differs. Check that wire tabs and quick-disconnects
   fit the measured depth and clear the clamp. Check the insert manufacturer's
   pilot size and the USB-C cable's molded tip against the 12.5 × 7 mm opening.

The shell, speaker and off-board button have been checked in CAD. Physical
fit and acoustics still need the owner's first assembly.

## Files and print setup

| File | Orientation on the bed |
| --- | --- |
| [Full MK4 plate](out/mk4-single-set.stl) | Four solids already placed and oriented |
| [Top shell STL](out/top-shell.stl) · [STEP](out/top-shell.step) | Exterior roof flat on bed, open end up |
| [Base tray STL](out/base-tray.stl) · [STEP](out/base-tray.step) | Bottom and rubber-foot recesses on bed |
| [Speaker clamp STL](out/speaker-clamp.stl) · [STEP](out/speaker-clamp.step) | Ring flat on bed |
| [Button coupon STL](out/button-test-coupon.stl) · [STEP](out/button-test-coupon.step) | Flat on bed |
| [Optional D2 light pipe STL](out/d2-light-pipe.stl) · [STEP](out/d2-light-pipe.step) | Vertical, flange on bed, 5 mm brim |

All print files use millimeters. The plate is 228 × 166 × 51.05 mm and fits
**one enclosure set** on the MK4. It includes the shell, tray, clamp and coupon.
The single-part files allow a coupon request or a replacement. The optional
light pipe uses clear PLA, which is outside the library's listed colors.
Set `light_pipe.enabled = true` and regenerate the tray before fitting the rod.
Its flange stops against the left wall and the 45° tip faces down above D2.
Print that rod separately in clear material.

Use the Original Prusa MK4 0.4 mm nozzle, 0.20 mm layers, three perimeters,
18% infill and supports off. The exported plate already has 8 mm between its
parts. The shell's front perforations are diamonds, and the USB-C roof
narrows to a short bridge over the full plug opening. The tray's SD notch
reaches the card through the 0.8 mm push stroke and leaves the card free to
travel the 4 mm ejection stroke. Unplug USB power before changing the card.

### Print estimates

PrusaSlicer 2.9.7 used the Original Prusa MK4/0.4 nozzle, 0.20 mm Quality and
Prusament PLA @PG presets, with 18% infill, three perimeters and supports off.
The combined plate and each separate part generated G-code with no support
extrusions or print-stability warnings. PrusaSlicer retried its Voronoi
calculation automatically on the shell and completed both affected jobs.

| Job | PLA | Estimated time | At $0.05/g |
| --- | ---: | ---: | ---: |
| **One combined plate** | **164.24 g** | **11 h 56 min** | **$8.21** |
| Top shell | 96.49 g | 6 h 56 min | $4.82 |
| Base tray | 61.32 g | 4 h 28 min | $3.07 |
| Speaker clamp | 2.66 g | 14 min | $0.13 |
| Coupon alone | 3.35 g | 14 min | $0.17 |
| Clear light pipe with brim | 0.48 g | 6 min | $0.02 equivalent |

The separate jobs include their own startup material and travel. The library
charges from its own filament estimate and confirms the pickup schedule.

### Library request note

> Please print one copy of mk4-single-set.stl on the Prusa MK4 in Grey PLA.
> The file is in millimeters and contains four separate pieces already
> arranged with their print faces on the bed. Please keep the scale and
> orientation as supplied. If available, use the 0.4 mm nozzle, 0.20 mm layers,
> three perimeters, 18% infill and no supports. Thank you.

For the fit check, attach only `button-test-coupon.stl` and replace the first
two sentences with “Please print one copy of button-test-coupon.stl on the
Prusa MK4 in Grey PLA. The file is in millimeters and lies flat.”

### Library requirements verified on November 28, 2026

Arlington Public Library Central Library's The Shop lists the Prusa MK4 for
filament printing. Staff handle slicing and printers. Filament prints use PLA
at **$0.05 per gram**. Listed colors are red, yellow, green, orange, blue,
purple, grey, white and black. Accepted filament formats are STL, STP and
OBJ. The Shop describes about 15% infill for visual parts and higher
densities for end-use parts. It permits **one active submission per patron**
until pickup and payment, discards prints after three months and may decline
harmful or dangerous designs. The separate Form 4 resin service limits prints
to 3 inches per dimension. [The Shop 3D printing service](https://library.arlingtonva.libguides.com/theshop/3DPrinting)

Prusa specifies a 250 × 210 × 220 mm build volume for the Original MK4.
[Prusa's MK4 announcement and specifications](https://blog.prusa3d.com/announcing-original-prusa-mk4_76585/)

## Hardware per enclosure

| Qty. | Item |
| --- | --- |
| 1 | Soundboard PCB, populated |
| 1 | Lit arcade button, with nut or clips, normally open switch, and a 5 V lamp |
| 1 | Round 40 mm, 4 Ω, 3 W speaker with a rear clampable rim |
| 1 | Thin closed-cell foam gasket, approx. Ø40 OD × Ø35 ID, ~0.8 mm compressed |
| 4 | M3 × 5 mm machine screws for PCB |
| 4 | M3 × 20 mm button-head machine screws for closing the tray, head Ø6.4 mm max |
| 8 | M3 × 4 mm brass heat-set inserts, nominal Ø4.6 mm OD |
| 2 | Ø2.5 × 8 mm pan-head self-tapping screws for the speaker clamp |
| 4 | Adhesive round Ø9 × 2.5 mm rubber feet |
| 3 | 2-pin JST-PH mating leads, one twisted pair per load |
| As needed | Insulated quick-disconnects matching the button's switch and lamp tabs |

With `pcb_mount = "self_tap_m25"`, use four Ø2.5 × 6 mm plastic-thread screws
and four washers across the PCB holes. With `self_tap_m3`, use four Ø3 × 6 mm
plastic-thread screws with heads larger than Ø3.2 mm. Either option still
uses four M3 inserts for shell closure. Screw length is measured under the
head. If the speaker flange differs, dry-fit the screw through the clamp and
confirm its tip fits the blind pilot while the clamp can compress the gasket.

## Assembly

1. **Inserts.** With the printed parts cool and flat, heat-set four inserts
   flush into the board standoffs and four flush into the shell bosses from
   the open end. Allow them to cool before threading screws. Skip the standoff
   inserts if the tray uses printed self-tapping pilots.
2. **PCB.** Place it components up, antenna to the rear, J1 left and J2
   right. Lower it squarely onto the four standoffs and start all four screws
   before snugging them. Test the USB-C plug and SD push-to-eject motion with
   power off.
3. **Wiring.** Fit the twisted pairs to J3 (speaker), J4 (COM/NO switch) and
   J5 (lamp, observing polarity if LED). The three front clips hold slack.
   Leave a service loop so the halves can open. Keep the leads, spade tabs
   and any metal hardware away from the rear antenna. J3 drives both speaker
   leads. Fit only the intended lamp-voltage link on the PCB.
4. **Speaker.** Center the foam gasket on the flat land around the front grille.
   Seat the rim cone-forward against the gasket and locating stops. Slip the
   clamp over the basket and start its two screws. Tighten alternately until
   the gasket compresses and the frame does not move.
5. **Button.** Set the button in the top, hold it while tightening the nut,
   then fit the lamp holder and microswitch. Connect the switch and lamp leads.
   Turn the spades toward the front and check that the wires do not touch the
   cone, enter the speaker clamp, or get caught under the button.
6. **Close.** Confirm the locating rim goes fully into the shell and the port
   openings remain clear. Install the four M3 × 20 mm screws from underneath,
   then stick the feet into their recesses. Verify the power plug seats, the
   unpowered card ejects, and the button returns freely.

## Verification and reproduction

The [assembly STEP](out/assembly-reference.step) contains the PCB model from
commit `51f3200`, the three installed printed parts, and a drawing-derived
J1 envelope. The measurements below describe this reference assembly.
The reference frame is +X right, +Y back and +Z up. The nominal board is
80 × 60 × 1.6 mm with 2 mm corners and Ø3.2 mm holes 4 mm from the sides.
The stock STEP's body is 1.51 mm thick with a 1.595 mm component placement
plane. J1 is omitted from that export. Its mouth is 0.65 mm past the left
board edge per KiCad F.Fab and the receptacle is 3.21 mm tall per HRO.
Hirose's drawing locates the card centerline 7.35 mm from the socket's
back-facing side edge. The STEP's internal surfaces give the vertical
center. [HRO mechanical drawing](https://electronilab.co/wp-content/uploads/2021/05/ConectorUSB_C_Korean-Hroparts-Elec-TYPE-C-31-M-12.pdf) ·
[Hirose DM3 catalog, p. 3](https://datasheet.lcsc.com/datasheet/pdf/ed7c38214cbd45158a701879217600e9.pdf?productCode=C114218)

| CAD measurement | Result |
| --- | --- |
| Printed parts against PCB STEP and J1 envelope | 0 mm³ overlap, including the optional light pipe and window tray |
| USB-C opening center, Y/Z | 16.000 / 12.500 mm, offsets 0.000 / 0.000 mm |
| microSD opening center, Y/Z | 19.575 / 11.885 mm, offsets 0.000 / 0.000 mm |
| microSD card tail relative to the +40 mm PCB edge | +0.225 mm locked, −0.575 mm fully pressed, +4.225 mm ejected |
| Room in front of each JST housing | 12 mm verified |
| Clearance below the longest through-hole pins | 3.50 mm |
| Button envelope to highest PCB part / speaker | 2.00 / 8.60 mm |
| Added metal to antenna region, with button terminals facing front | 22.27 mm minimum |
| Sampled shell, base floor and locating lip | 2.6 mm, 4.0 mm and 2.2 mm |
| Largest projected bridge | 9.5 mm at the foot recesses |

The port offsets are model measurements across the full-width portions of the
apertures. The USB-C cutter preserves a 12.5 × 7 mm overmold rectangle, and the
microSD cutter preserves a 12.4 × 2 mm card opening plus the thumb notch.
The button and speaker envelopes use the declared off-board dimensions.

See the [geometry checks](geometry-results.json) and [slicer results](slice-results.json)
for the machine-readable measurements and software diagnostics.

To regenerate against the PCB in your checkout, export its STEP before
running the CAD scripts. The export reads the existing layout.

```sh
mkdir -p manufacturing
nix develop .#hardware -c kicad-cli pcb export step --subst-models --no-dnp \
  -o manufacturing/soundboard.step hardware/soundboard.kicad_pcb

nix develop .#cad
uv venv --python "$(command -v python3.12)" enclosure/.venv
uv pip install --python enclosure/.venv/bin/python -r enclosure/requirements.txt
enclosure/.venv/bin/python enclosure/model.py
enclosure/.venv/bin/python enclosure/verify.py --assembly enclosure/out/assembly-reference.step
enclosure/.venv/bin/python enclosure/slice_check.py /tmp/soundboard-slices
enclosure/.venv/bin/python enclosure/render_meshes.py /tmp/soundboard-render-meshes.json
nix shell nixpkgs#blender -c blender -b -P enclosure/render.py -- \
  /tmp/soundboard-render-meshes.json enclosure/renders
enclosure/.venv/bin/python enclosure/label_exploded.py enclosure/renders/exploded.png
```
