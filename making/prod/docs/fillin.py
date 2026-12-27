"""model.json + parts list -> finished Markdown, values for the data sheet, extra.json for the parts list. python fillin.py OUT_FOLDER"""
import json,sys,pathlib,re
from collections import Counter
D=pathlib.Path(__file__).parent; OUT=pathlib.Path(sys.argv[1]); M=json.load(open(D.parents[2]/'enclosure/3D source/model.json',encoding='utf8')); C=json.load(open(D/'cost.json'))
o,mv,cl,ba,ti,he,st,ms=(M[k] for k in('overall','movement','clearances','balance','tipping','heat','strength','masses'))
for k in list(M['screws']['other']):                                                         # one name everywhere, whatever the model calls it
    if 'standoff' in k.lower() or 'spacer' in k.lower(): M['screws']['other']['Nylon spacer M2 x 5, inside thread both ends, 4 across flats']=M['screws']['other'].pop(k)
SP='Nylon spacer M2 x 5, inside thread both ends, 4 across flats'; C['screw_source'].setdefault(SP,'parts list'); C['other_where'].setdefault(SP,'under the 5 V regulator')
g=lambda x:(f'{x:.0f}' if x>=10 else f'{x:.1f}' if x>=1 else '<1')
name=lambda f:f.split('/')[-1]
def rng(v): return re.sub(r'\bmm2\b','mm²',v)
SUP={}                                                                                      # short wording for the guide's table
def short_sup(s):
    s=s.lower()
    if s.startswith('none'): return 'no'+(', brim' if 'brim' in s else '')
    if s.startswith(('almost none','a little','small')): return 'a little'+(', brim' if 'brim' in s else '')
    m=re.search(r'under [^(]*|inside[^,(]*|the whole underside[^,(]*',s); return 'yes'+(', '+m.group(0).strip() if m else '')
P=M['printed_parts']
pt='| File | Part | Colour | Side on the bed | Supports | Infill | Weight |\n|---|---|---|---|---|---|---|\n'
for p in P:
    n=p['name']+(f' × {p["copies"]}' if p['copies']>1 else ''); col=re.sub(r'\s*#\w+','',p['colour'])
    pt+=f'| `{name(p["file"])}` | {n} | {col} | {p["print_side_down"]} | {short_sup(p["supports"])} | {p["infill_percent"]} % | {g(p["grams_each"])} g |\n'
W={}
for p in P: W.setdefault(p['walls'],[]).append(p['name'].lower())
top=max(W,key=lambda k:len(W[k])); num={2:'two',3:'three',4:'four',5:'five'}
pt+=f"\nWalls: {num[top]}, but "+'; '.join(f"{num[k]} for "+(', '.join(v[:-1])+' and '+v[-1] if len(v)>1 else v[0]) for k,v in sorted(W.items(),reverse=True) if k!=top)+'.'
sc=Counter(); wh={}
for s in M['screws']['list']: sc[s['type']]+=s['count']; wh.setdefault(s['type'],[]).append(f'{s["where"].replace(" (new)","").split(":")[0].split(", from")[0]} ({s["count"]})')
SRC=C['screw_source']
sr='| Count | Screw | Where | Comes from |\n|---|---|---|---|\n'+''.join(f'| {n} | {t} | {"; ".join(wh[t])} | {SRC.get(t,"parts list")} |\n' for t,n in sc.items())+''.join(f'| {n} | {t} | {C["other_where"].get(t,"")} | {SRC.get(t,"parts list")} |\n' for t,n in M['screws']['other'].items())
sr=re.sub(r'(?<=[\d.]) x (?=\d)',' × ',sr)
miss=[t for t in list(sc)+list(M['screws']['other']) if t not in SRC]; print('no source for:',miss)
H=f"{o['height_on_its_feet']:.0f}"; bed='180 × 180'; assert M['printed_total']['smallest_bed_mm']==[180,180]
lever=o['switch_cap_stands_out_mm']
body=f'''| | |
|---|---|
| Size | {o['width']:.0f} mm across, {o['height_on_its_feet']:.1f} mm tall; the switch lever stands {lever:.1f} mm out of the base |
| Head | {o['head_width']:.1f} × {o['head_height']:.1f} × {o['head_depth']:.1f} mm |
| Front | one black area, {o['front_black_area'][0]} × {o['front_black_area'][1]} mm with R{o['front_corner_radius']:.0f} corners, an even 1.2 mm of white around it. The picture is 121.0 × 68.0 mm (the screen's clear window is 121.8 × 68.7 mm). Two printed strips, 6.4 mm each, continue the glass above and below, and one clear film covers everything |
| Camera | behind a small hole in the upper strip, {o['camera_lens_head_frame'][1]} mm above the middle and {o['camera_lens_head_frame'][0]:.0f} mm to the right |
| Weight | about {ms['expected_total']/1000:.2f} kg: {ms['printed_parts_as_printed']:.0f} g printed, {ms['steel_weights']['pieces']*ms['steel_weights']['grams_each']} g of steel in the base |
| Motion | pan ±150°, tilt −15° to +35°. Hard stops at about ±{mv['hard_stop_pan']}°, {str(mv['hard_stop_tilt_down']).replace('-','−')}° and +{mv['hard_stop_tilt_up']}° |
| Tilt axis | {o['tilt_axis_height']+.5:.1f} mm above the desk, {o['tilt_axis_in_front_of_pan_axis']:.0f} mm in front of the pan axis, near the head's centre of mass |
| Turntable | glides on slippery tape on a printed lip, so the motor's shaft carries no weight |
| Clearance | {C['clear_text']} |
| Taking it apart | two screws at the back, then the head slides out to the front |
| Material | Flame-retardant PC (UL 94 V-0) for {len(P)-1} of the {len(P)} parts ({M['printed_total']['pieces']} pieces in all), clear PETG for the light ring. In an open printer: flame-retardant PETG |'''
T=st['tests']; A=T[0]; B=T[1]
strength=C['strength_text'].format(nf=A['factor'],ff=B['factor'])
wt=ba['tilt_worst']; wp=ba['pan_worst']
balance=f'''Calculated: a push of {ti['weakest_N']:.1f} N, about {round(ti['weakest_N']*102,-1):.0f} g, at the very top edge tips it in its weakest pose. The tilt motor needs about {wt['sum']:.2f} of the {ba['limit_tilt_Nm']} N·m its limit allows. The pan motor needs about {wp['sum']:.2f} of {ba['limit_pan_Nm']} N·m with friction 0.2 on the tape. With twice that friction little is left, and the software must turn more slowly.'''
heat=C['heat_text']
fill={'W':f"{o['width']:.0f}",'H':H,'BED':bed,'COST':f"{C['total']:.0f}",'COSTMIN':f"{C['needed']:.0f}",'WIRES':str(C['wires']),'REGHOLES':C['regholes'],'PRINT':pt.strip(),'GRAMS':f"{M['printed_total']['grams']:.0f}",'PANSTOP':str(mv['hard_stop_pan']),
 'WEIGHTS':str(ms['steel_weights']['pieces']),'FEET':str(C['feet']),'FACESCREWS':str(C['face_screws']),'SCREENSCREWS':str(C['screen_screws']),'SCREWS':sr.strip(),'BODY':body,'STRENGTH':strength,'BALANCE':balance,'HEAT':heat,'TIP':f"{ti['weakest_N']:.1f}"}
def do(t):
    for k,v in fill.items(): t=t.replace('{{'+k+'}}',v)
    assert '{{' not in t,re.findall(r'\{\{\w+',t); return t
(OUT/'BUILD-GUIDE.md').write_text(do((D/'BUILD-GUIDE.src.md').read_text(encoding='utf8')),encoding='utf8')
(OUT/'SPEC.md').write_text(do((D/'SPEC.src.md').read_text(encoding='utf8')),encoding='utf8')
fill.update(DATE='27 December 2026',TESTS='199')                                              # README only: change both by hand
(OUT.parent/'README.md').write_text(do((D/'README.src.md').read_text(encoding='utf8')),encoding='utf8',newline='\n')
V=dict(date='27 December 2026',wiring_pages=['wiring','power','pinout','boards'],
 body=[('Size',f"{o['width']:.0f} wide, {o['height_on_its_feet']:.0f} high; base ⌀ {o['base_diameter']:.0f} mm"),('Head',f"{o['head_width']:.0f} × {o['head_height']:.0f} × {o['head_depth']:.0f} mm"),('Weight',f"about {ms['expected_total']/1000:.2f} kg"),('Material',f"flame-retardant PC, {len(P)} printed parts, {M['printed_total']['grams']:.0f} g"),('Colour','white with a black front')],
 screen=[('Panel','5.5 inch IPS, 16:9, 1440 × 2560 used on its side'),('Picture','121.0 × 68.0, 260 cd/m², 50 Hz'),('Touch','10 points, through one clear film'),('Edge','one black front, an even 1.2 of white around it'),('Night','IPS cannot burn in like OLED; it dims and goes dark')],
 movement=[('Pan','±150°'),('Tilt','−15° to +35°'),('Motors','2 × ROBOTIS XL330-M288-T'),('Follows','a face or a voice, sideways and up and down')],
 senses=[('Microphones','4 in a ring, with echo removal and direction of the voice'),('Camera','5 MP with autofocus, hidden in the black strip'),('Speaker','4 Ω in its own chamber, about 2 W used'),('Light','70 lights in a ring under the base')],
 computer=[('Module','Raspberry Pi CM5 Lite, 4 GB, on CM5-NANO-B'),('Links','Wi-Fi and Bluetooth from the module'),('System','Raspberry Pi OS, 64 bit'),('Helper','optional hub in Docker on a home server')],
 power=[('Input','USB-C, 12 V, at least 2 A (Raspberry Pi 27 W supply)'),('Normal','12.5 W (calculated)'),('Worst second','23.7 W, 1.97 A (calculated)'),('Inside','5 V, 5 A regulator'),('Protection','five fuses, voltage guard, heat cut-out at 75 °C (untested)'),('PRIVATE','switch opens the power wires of microphones, speaker and camera')],
 limits=[('Tips over at',f"{ti['weakest_N']:.1f} N at the top edge (calculated)"),('Neck','30 N sideways with a factor of '+f"{A['factor']:.1f} (estimate)"),('Inside air',C['heat_short']),('Room','15 to 30 °C, dry, indoors'),('Lift it','by the base, never by the head')],
 build=[('Printer',f'{bed} bed, closed, for flame-retardant PC'),('Parts',f"about ${C['total']:.0f}, tools extra"),('Skills','soldering, a multimeter, patience'),('Later','threads and a spare plug for a helping hand')])
json.dump(V,open(D/'values.json','w',encoding='utf8'),ensure_ascii=False,indent=1)
X=dict(printed=[[name(p['file']),p['name'],p['copies'],' × '.join(f'{a:g}' for a in p['size_as_printed_mm']),p['grams_each'],p['material']+', '+re.sub(r'\s*#\w+','',p['colour']),p['print_side_down'],p['supports'].replace('mm2','mm²')] for p in P],
 printed_note='Weights as printed, without supports. 0.4 mm nozzle, 0.2 mm layers.',screws=[[n,re.sub(r'(?<=[\d.]) x (?=\d)',' × ',t),'; '.join(wh[t]),SRC.get(t,'')] for t,n in sc.items()]+[[n,re.sub(r'(?<=[\d.]) x (?=\d)',' × ',t),C['other_where'].get(t,''),SRC.get(t,'')] for t,n in M['screws']['other'].items()],qty=C['qty'],note=C['note'],drop=C['drop'])
json.dump(X,open(D/'extra.json','w',encoding='utf8'),ensure_ascii=False,indent=1); print('ok',len(P),'parts',dict(sc))
