# Conflicts with FACTS.md and things that could stop a build

Checked 27 December 2026. Most important first.

## Could stop a build
1. **Computer module CM5104000 is hard to get.** Out of stock at PiShop.us and SparkFun ($105.00). Seeed says in stock at $115.50, one per account. Search results for Mouser (140 in stock) and Newark (195 in stock, or back-order 9 weeks) contradict each other and I couldn't open those pages. Order it first.
2. **Servos: robotis.us is uncertain.** Search results say sold out, back-order and in stock; the page refused to load. Generation Robots in France shows 146 in stock at EUR 33.50 without VAT (page read today), though an earlier search result spoke of late January.
3. **M2 x 8 self-tapping screws (2) have no shop.** Generation Robots lists 10 in each servo box. The M2 x 3 screws are designed out, so they are off the list.

## FACTS.md is wrong or needs a change
4. **The Raspberry Pi cooler for the CM5 has NO fan.** It is a plain heatsink. For a closed head that runs all day I picked Waveshare CM5-FAN-3007-B-5V: 55 x 40 x 13.0 high instead of 56 x 41 x 12.7. The stack grows by 0.3 and the fan needs open slots in the side wall next to it.
5. **Film thickness is unknown.** FACTS.md wants 0.2 or thinner. The shop doesn't state it; another shop gives 0.23 for a similar Supershieldz film, perhaps counting the backing sheets. Allow up to 0.25 or measure.
6. **M3 inserts are 4.6 across outside**, 5.7 long (Prusa / CNC Kitchen). The old list said 4 across.
7. **CM5-NANO-B:** the page text says 55 x 41, the drawing 56 x 41. Keep 56 x 41 and measure.
8. **reSpeaker round microphone board has 3 holes for M3**, 73 across. The old list planned 4 screws and nuts there.
9. **Foam tape is 0.8 thick**, not 1.
10. **Switch:** the in-stock one (Adafruit 3220) is the same kind, DPDT ON-ON for a 6 mm hole, 33.0 x 13.1 x 12.6 overall. Its page doesn't call it MTS-202, so check it against the model.

## Test early, on the bench
11. **Picture at full resolution.** Waveshare says the screen supports the Pi 5 and CM5, but gives settings only for the Pi 4 (1440 x 2560, 50 Hz, upright picture). No page states a limit for the ribbon parts. Turning the picture and the touch to landscape is done in software.
12. **How far the plugs stick out** is computed, not published (see cables.md).
13. **Camera.** Free cable is only about 60 long (measured from a photo). Field of view is not stated. Autofocus only shows above 1280 x 1024 (or 1600 x 1200, depending on the method). The sensor can pass 70 C.
14. **Screen screws:** in the box, size not stated.

## Wiring notes for the electronics job
15. HUSB238 comes set to 5 V. Cut that jumper and bridge the 12 V one.
    Its second link sets the current: cut 1A, bridge 2A. Adafruit's pages describe both sets of links today.
16. **The hub cable can't be a ready-made one.** Its USB-A plug is too long for the 14 mm at the computer. Solder the Adafruit 1827 plug to the hub's USBHOST holes instead (see cables.md).
17. The resistor kit has all four values of the new design: 330, 1 k, 10 k, 22 k.
18. Adafruit 1536 is the wrong buzzer (it beeps by itself). Use Adafruit 160.

## From the finished wiring design
19. **Fuse F2 is taller than the base board allows.** Standing up, the Bourns MF-R110 is 14.0 high (8.9 across, 3.0 thick); the board has about 12. Lay it flat. The Littelfuse RXEF110 is bigger still (12.8 across, 17.5 high).
20. **Two USB-C plugs were missing** from the electronics job's list: microphone board and camera board. Added: Adafruit 5978, two pieces.
21. **Do the microphone and camera boards notice the computer without 5 V on the USB plug?** Some USB boards check that wire first. No page I read says so for these two. Test it on the bench early, because the privacy switch depends on this.
22. **2 x 10 plug: 26 AWG wires, not 22.** Pololu says thick 22 AWG insulation is hard to fit in these contacts. Ready-crimped 26 AWG wires need no pliers and lose only about 0.02 V over 90 mm at 1.3 A (calculated). Please confirm with the electronics job.
23. **XH plugs need crimp pliers** ($49.95) and two kinds of contact, because 30 AWG is too thin for the normal one. JST's limits for the insulation thickness are not checked. Way round it: a kit with ready-crimped wires (Keszoox, $25.99, search result; page not read), spliced to the neck wires.
24. **Wire colours:** the 30 AWG kit has no grey, so use yellow. Adafruit has no brown in 26 AWG, so use white. The wiring drawing and wire list should say the same.
25. **Buzzer:** the shop gives 3 to 30 V peak-to-peak. A 3.3 V pin is at the bottom of that range, so expect a quiet beep.
26. **Light strip:** 70 lights are 437.5 mm. One 1 m pack (160 lights) is enough.
27. **Pin strip:** comes loose in the CM5-NANO-B box as 2 x 20; cut it to 2 x 10.

## Out of stock today
Computer module (PiShop.us, SparkFun), official Raspberry Pi memory cards (PiShop.us, SparkFun), Adafruit 550 rubber feet, 1787 level shifter, 777 red LEDs, 4255 inserts, 2822 pin strip, and 2 m rolls of red wire (1877, 2001) and yellow (2004). Low: orange 26 AWG wire, 10 left. The list uses another part for all of these except the rubber feet: any 8 mm stick-on foot will do.

## How sure the prices are
- "shop page" = I read it on the shop's own page today (the U2D2 page carried the date 24 December).
- "search result, shop page not read" = the figure came from a search result, because the shop refused automated reading or I didn't open it. **These can be out of date.** Three times today a search result said "in stock" and the page said sold out: the rubber feet, the 64 GB Raspberry Pi card and the Adafruit 2822 pin strip.
- This is a third value next to the two you asked for ("shop page", "not found"), so that no unchecked price looks checked.
- Waveshare pages show no stock figure at all, only "add to cart".
- Weights: one box holds 360 pieces of 5 g. How many are used is for the 3D model to decide; the piece size isn't stated.
- Screw counts come from the old list. Update them when the new model is final.
