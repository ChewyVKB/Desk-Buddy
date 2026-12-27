# Where we are, 27 December 2026

The design is finished on the computer. Nobody has built or measured one yet.

## Settled

* **Look:** white rounded head, 16:9 black glass front with an even 1.2 mm of white around it, camera hidden behind the glass, round base with a light ring. No OLED.
* **Screen:** Waveshare 5.5 inch touch screen, 1440 × 2560, used on its side.
* **Movement:** turns ±150°, tilts −15° to +35°, follows whoever is talking.
* **Later:** a helping hand. The base has the threads and a spare plug for it; the arm itself is not designed.
* **Cost:** $751 for everything, $666 without the extras, tools about $130 on top.

## Solve before it runs alone, worst first

None of this is in the design yet.

1. **Ordinary PETG burns**, and it surrounds electronics that can draw up to 27 W. Idea: flame-retardant (V-0) filament for floor, base body, shell, frame and neck.
2. **Nothing cuts the power** if it overheats or if the 5 V regulator lets 12 V through, and the light ring has no fuse. Idea: a 3 A fuse and a 70 to 75 °C cut-out in the grey 12 V wire after the USB-C power board, an overvoltage clamp of about 6 V on the 5 V side, a resettable fuse of about 0.5 A in wire B15.
3. **The ten neck wires could rub through**, and the 5 V pair has no fuse. Idea: smooth edges, a slippery sleeve, a fuse of about 4 A before the neck, and a test of 1,000 turns. If that fails: turn only ±90°, or use a slip ring.
4. **The heat test may fail the first time.** The top of the base is estimated at 60 to 65 °C under full load; the limit is 60 °C.

Also open: drinks spilled into the vents, and lifting it by the head. This list can miss things. Someone qualified should check the design before use.

## Next steps

1. Decide on the protection above **before ordering parts**. It changes the wiring, solder boards, parts list, guide and some prints together.
2. Try the program on a PC: `Start Desk Buddy.cmd`, then with voice. Not tested yet: the first-time setup on a fresh PC, and voice with a real microphone.
3. Tune the screen design after trying it.
4. Order parts, then measure the ones marked "Assumed" in the blueprints before printing.
5. Bring the software in line with [software-changes.md](making/prod/electronics/software-changes.md), sections 5 and 6.
6. Design the helping hand. It needs its own power, fuse and tipping check.

## Before this repository goes public

* Choose a licence. Without one, nobody else may legally use the files.
* Check that the voices, sounds and pictures in `simulator/` may be passed on.

## Pages on claude.ai (private until shared)

[Build kit](https://claude.ai/artifact/BnCFcfgSy9iVFbSC33dzer) · [Simulator](https://claude.ai/artifact/UwKPv7rJ9oL9hyTZwx82jY) · [3D model](https://claude.ai/artifact/Gw2LM2VEkDNMKmpsgH72G2)
