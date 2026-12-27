# Picture cable and plugs inside the head

Checked 27 December 2026. All sizes in mm.

- **Published** = on the maker's page or drawing.
- **Computed** = worked out from a maker's drawing. No shop publishes how far a plug sticks out of its socket, so measure the real parts before the 3D model is final.

## 1 Picture cable: mini HDMI (computer) to HDMI (screen)

What it must carry: 1440 x 2560 at 50 Hz, 206 MHz pixel clock (Waveshare's own timing for this screen). That is more than 1080p60 (148.5 MHz) and less than 4K30 (297 MHz).

### Pick: Waveshare DIY HDMI parts, $7.76 with a spare ribbon

| Part | Number | Price | Published size | Sticks out of the socket (computed) |
|---|---|---|---|---|
| HDMI Adapter, Vertical (screen end) | SKU 14527 | $2.79 | board 18.0 x 16.5, 16.5 high with plug | about 7 |
| MINI HDMI Adapter, Vertical (computer end) | SKU 22623 | $2.99 | board 17.5 x 16.0, 12.0 high with plug | about 5.7 |
| 20-pin ribbon, 0.5 pitch, 0.2 m, opposite-side contact | SKU 14721 | $0.99, buy 2 | 200 x 10.7 x 0.5, 100 ohm, shielded | |

Links: https://www.waveshare.com/hdmi-adapter-vertical.htm?sku=14527, https://www.waveshare.com/hdmi-adapter-vertical.htm?sku=22623, https://www.waveshare.com/ffc-20pin-0.5pitch-0.2m-opposite-side-contact.htm

**Which way the boards point.** Both sockets have their wide side away from their circuit board (seen in Waveshare's photos). Both adapter boards leave from the plug's wide side.
- Screen end: the board lies along the inside wall and points to the back of the head.
- Computer end: the board points away from the CM5-NANO-B, on its component side (toward the neck).

**Room needed**
- Screen: 7 of the 13 available, so about 6 is left for the ribbon to turn. Keep free a space 18 wide and 16.5 deep, starting at the socket and going toward the back.
- Computer: 5.7 of the 14 available, so about 8 is left. Keep free 17.5 wide and 16 deep on the component side. The USB-A plug is far enough away.
- Bend radius for the ribbon: not stated. Leave a loose loop; never fold it flat.

**Do not buy "HDMI Adapter Vertical (B)"** (16.0 x 15.0 x 14.3). Its board leaves from the narrow side, toward the glass, and would collide. The Horizontal versions (29.5 and 26.4 long) stick out too far.

**Not stated:** resolution limit and stock (the pages do show "add to cart"). Test the set on the bench at full resolution before closing the head.

### Fallback A, best signal: ADT-Link HAC-MM-20P, type A2-C2, 20 cm, $7.00
http://www.adt.link/product/HAC-MM-20P.html
- One finished flat cable, stated as tested at 4K60, 18 Gbps. Flat cable 13.2 x 1.4.
- Published: HDMI end 18 x 15.14, mini HDMI end 17.5 x 13.2. Computed: sticks out about 5.1 and 3.1 to 4.
- Both boards leave from the wide side, as needed. On A2-C2 the plugs point to opposite faces of the cable; decide A2-C2 or a C3 end with the 3D model.
- The page says it is for product engineers, not for private buyers, with no returns. Ordering is by enquiry; stock not stated.

### Fallback B, easiest to get: Adafruit DIY HDMI parts, $14.95, in stock
- HDMI right angle 3549 (R, 19.0 x 17.0 x 16.5) or 3550 (L, 19.0 x 17.0 x 15.0), $6.50.
- Mini HDMI right angle 3553 (R, 17.3 x 15.0 x 13.5) or 3554 (L, 17.3 x 14.5 x 14.0), $6.50.
- Ribbon 20 cm 3561, $1.95 (10 cm 3560, 30 cm 3562).
- Only shown working at 1080p, and the pages don't say which of L or R leaves from the wide side. Second choice for that reason.
- Its ribbon is 10 wide, Waveshare's is 10.7: don't mix the two makes.

Ordinary cables (the one in the screen's box, SmallRig 3040 and similar) have long straight plugs and don't fit in 13.

## 2 Micro-USB plugs at the screen

### Pick: Adafruit 1826, $0.95, in stock, buy 3
https://www.adafruit.com/product/1826
Published total length with the metal tip: bare connector 14 x 8.5 x 6, with its shell 26 x 10 x 7.

| Socket | Room | How to use it |
|---|---|---|
| Touch (opens sideways) | about 24 | with or without the shell (with: about 19 to 20 sticks out, computed) |
| Power (opens up) | about 13 | WITHOUT the shell: solder the wires, turn them sideways, cover with heat-shrink (about 7 to 8 sticks out, computed) |

### Fallbacks
- Tinkersphere TS2816 right-angle micro-USB solder plug, $2.59, 37 in stock: https://tinkersphere.com/micro-usb/2816-right-angle-microusb-cable-solder-connector.html. Size and bend direction not stated.
- StarTech USBAUB50CMRA right-angle cable, cut to length. Overall 15 wide, 8 high.

Not known: which way up the screen's two micro-USB sockets are. It only matters for right-angle plugs, not for the pick.

## 3 USB-A plug at the computer

### Pick: Adafruit 1827, $0.95, in stock, buy 2
https://www.adafruit.com/product/1827
- Published total length with the metal tip: bare connector 21 x 12 x 4.5, with its shell 30 x 15 x 7.
- Use it without the shell: about 9 sticks out (computed, assuming 12 goes into the socket), of the 14 available.
- Fallback: Tinkersphere 2416, $1.25.

### At the hub (Adafruit 5997)
- Input: one USB-C socket, or four holes marked USBHOST (5V, D+, D-, GND). Outputs: four sets of 5V, D+, D-, GND. No USB-A sockets.
- **Pick:** four wires, about 15 cm, from the Adafruit 1827 plug to the USBHOST holes. Twist D+ with D-.
- A ready-made USB-A to USB-C cable does not fit: its straight USB-A plug is too long for the 14 at the computer. The 15 cm StarTech R2ACR-15C-USB-CABLE ($13.31, search result) angles only the USB-C end. It is fine for tests on the bench.

## 4 USB-C plugs at the microphone and camera boards

The wire list needs two cut USB-C cables (B21 to B23, H22 to H24). Pick: Adafruit 5978, version "Plug", $2.95 each, in stock, 24.1 x 14.3 x 3.1. Solder D+, D- and GND, leave VBUS empty. The 3D model needs room for these two plugs.
https://www.adafruit.com/product/5978
