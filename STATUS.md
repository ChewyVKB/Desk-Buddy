# Where we are, 27 December 2026

The design is finished on the computer. Nobody has built or measured one yet.

## Settled

* **Look:** white rounded head, 16:9 black glass front with an even 1.2 mm of white around it, camera hidden behind the glass, round base with a light ring. No OLED.
* **Screen:** Waveshare 5.5 inch touch screen, 1440 × 2560, used on its side.
* **Movement:** turns ±150°, tilts −15° to +35°, follows whoever is talking.
* **Later:** a helping hand. The base has the threads and a spare plug for it; the arm itself is not designed.
* **Protection:** three more fuses, a guard against too much voltage, a heat cut-out, flame-retardant plastic, round edges for the neck wires. In the 3D model, wiring, parts list, guide and drawings.
* **Cost:** $830 for everything, $745 without the extras, tools about $130 on top.

## Ready to order

Yes, from [parts-list.xlsx](docs/parts-list.xlsx), in this order:

1. The computer module, the regulator and the screen: hardest to get, and tested first on the bench.
2. The other electronics, the parts under "Protection" included.
3. The plastic: PC FR in white and black, because the printer here is closed. Check first that its nozzle reaches 270 °C, its bed 100 °C, and that the bed is 180 × 180 mm or larger.

Measure the parts marked "Assumed" in the blueprints before printing.

## Only the real robot can show, worst first

Until all of these have passed, it must not run alone or overnight.

1. **The protection has never been tried.** Tests T0a, T0b and T2 in the build guide, before the first power-on.
2. **The heat test may fail the first time.** The top of the base is estimated at 62 to 68 °C under full load; the limit is 60 °C. A hot room could also trip the cut-out.
3. **The head has no cut-out of its own.** The computer slows itself down when it is hot, and fuse F4 covers the wires.
4. **The neck wires could still rub through.** Look at them after a week. If they show wear: turn only ±90°.
5. **5 V creeping up to about 6 V** would not trip the guard and could harm the screen or the computer.
6. **The picture on this screen** through the thin ribbon, and the computer fed through its pins.

Also open: drinks spilled into the vents, and lifting it by the head. This list can miss things. Someone qualified should check the design before use.

## Next steps

1. Order the parts, start with the bench tests in steps 3 to 5 of the guide.
2. Try the program on a PC: `Start Desk Buddy.cmd`, then with voice. Not tested yet: the first-time setup on a fresh PC, and voice with a real microphone.
3. Tune the screen design after trying it.
4. Bring the software in line with [software-changes.md](making/prod/electronics/software-changes.md), sections 5 and 6.
5. Design the helping hand. It needs its own power, fuse and tipping check.

## The website

Ready on the branch `website`: the build kit, the downloads and the simulator, made with [making/website.py](making/website.py). It is **not online yet**. To switch it on:

1. Choose a licence. Without one, nobody else may legally use the files. Suggestion: MIT for the software, CC BY 4.0 for the design and the papers.
2. On GitHub: Settings, General, Danger Zone, make the repository public. On a paid plan it can stay private; the website is public either way.
3. Settings, Pages, deploy from a branch: `website`, folder `/ (root)`. The address becomes https://chewyvkb.github.io/Desk-Buddy/

Public means everything: also the older drafts, the sketches, and the names in the list of changes. The pictures, music and sounds were made for this project. The voice was made with Supertonic 3; whether its clips may be used commercially is not settled.

After a change: `python making/build.py --go`, then `python making/website.py --branch`, then push both branches.

## Pages on claude.ai (private until shared)

[Build kit](https://claude.ai/artifact/BnCFcfgSy9iVFbSC33dzer) · [Simulator](https://claude.ai/artifact/UwKPv7rJ9oL9hyTZwx82jY) · [3D model](https://claude.ai/artifact/Gw2LM2VEkDNMKmpsgH72G2)
