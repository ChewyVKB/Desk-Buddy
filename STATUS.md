# Project status, 27 December 2026

The design is finished on the computer. No robot has been built or measured yet.

## Settled

* **Look:** white rounded head, 16:9 black glass front with an even 1.2 mm of white around it, camera hidden behind the glass, round base with a light ring.
* **Screen:** Waveshare 5.5 inch IPS touch screen, 1440 × 2560, used on its side. No OLED, because the robot is meant to stay on around the clock.
* **Movement:** turns ±150°, tilts −15° to +35°, follows whoever is talking.
* **Protection:** five fuses, a guard against too much voltage, a heat cut-out, flame-retardant plastic, round edges for the neck wires.
* **Cost:** $830 for everything, $745 without the extras, about $130 more for tools.

## Ordering parts

The [parts list](docs/parts-list.xlsx) is ready to order from. Suggested order:

1. The computer module, the regulator and the screen: hardest to get, and tested first on the bench.
2. The other electronics, including everything under "Protection".
3. The plastic. A closed printer takes PC FR in white and black, and needs a nozzle that reaches 270 °C, a bed that reaches 100 °C, and 180 × 180 mm of space. An open printer takes flame-retardant PETG.

The parts marked "Assumed" in the blueprints should be measured before printing.

## Known risks, worst first

Only a real robot can settle these. Until all of them have passed their tests, it must not run alone or overnight.

1. **The protection has never been tried.** Tests T0a, T0b and T2 in the build guide come before the first power-on.
2. **The heat test may fail the first time.** The top of the base is estimated at 62 to 68 °C under full load; the limit is 60 °C. A hot room could also trip the cut-out.
3. **The head has no cut-out of its own.** The computer slows itself down when it is hot, and fuse F4 covers the wires.
4. **The neck wires could still rub through.** They need a look after a week. If they show wear, the turn can be limited to ±90°.
5. **5 V creeping up to about 6 V** would not trip the guard and could harm the screen or the computer.
6. **The picture on this screen** through the thin ribbon, and the computer fed through its pins, are unproven.

Also open: drinks spilled into the vents, and lifting the robot by its head. This list can miss things. Someone qualified should check the design before use.

## Next steps

1. Bench tests with real parts: steps 3 to 5 of the build guide.
2. First-time setup of the PC program on a fresh PC, and voice with a real microphone.
3. Fine-tuning of the screen design.
4. Software changes for the final wiring: [software-changes.md](making/prod/electronics/software-changes.md), sections 5 and 6.
5. A helping hand. The base has the threads and a spare plug for one; the arm itself is not designed. It needs its own power, fuse and tipping check.

Results from other builds are welcome under [Issues](https://github.com/ChewyVKB/Desk-Buddy/issues).
