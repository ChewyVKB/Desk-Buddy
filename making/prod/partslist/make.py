"""Desk Buddy parts list. python make.py parts.json extra.json out.xlsx
parts.json = the checked shopping data. extra.json (from the 3D model) = {"printed":[[file,what,size,grams,material,way up,supports]],
"screws":[[count,screw,where,comes from]], "qty":{"part name":n}, "note":{"part name":text}, "drop":[part names]}"""
import json, sys, pathlib
from urllib.parse import urlparse
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.worksheet.datavalidation import DataValidation
D=json.load(open(sys.argv[1],encoding='utf-8')); X=json.load(open(sys.argv[2],encoding='utf-8')) if len(sys.argv)>3 else {}
OUT=pathlib.Path(sys.argv[-1])
SHOP={'seeedstudio':'Seeed Studio','waveshare':'Waveshare','bhphotovideo':'B&H Photo','supershieldz':'Supershieldz','adafruit':'Adafruit','digikey':'Digi-Key','robotis':'ROBOTIS US',
'robotshop':'RobotShop','rcbearings':'RC Bearings','cshyde':'CS Hyde','pishop':'PiShop.us','pololu':'Pololu','sparkfun':'SparkFun','jameco':'Jameco','bntechgo':'BNTECHGO','lcsc':'LCSC',
'chapmoto':'Chaparral','dancopackaging':'Danco Packaging','prusa3d':'Prusa','boltdepot':'Bolt Depot','harfington':'Harfington','californiafilament':'California Filament','startech':'StarTech','zoro':'Zoro','ebay':'eBay','bambulab':'Bambu Lab'}
NOTE={
'Computer module':'Order this first, it is the hardest to find. It must say Lite, 4 GB and wireless. PiShop.us sells it for $105 when it has any.',
'Carrier board':'The B version, because the A version has no picture socket. Its box holds a loose 2 × 20 pin strip: cut it to 2 × 10.',
'Cooler with fan':'With the fan. The plain Raspberry Pi cooler has none and is not enough in a closed head.',
'Memory card':'Any microSD with 32 GB or more and the A2 mark will do.',
'Touch screen':'The bare screen. The one sold with a case (SKU 23113) does not fit. Its screws and spacers are in the box.',
'Clear front film':'Clear PET film, not glass and not matte. It gets cut to the size of the template. Check that no camera hole falls inside it.',
'Plug board, screen end':'Not "Vertical (B)": that one points the wrong way and hits the glass.',
'Plug board, computer end':'Goes in the small picture socket of the carrier board.',
'Flat ribbon 20 cm':'One is a spare. Never fold it flat.',
'Micro-USB plugs, solder yourself':'Screen touch, screen power and one spare.',
'USB-A plug, solder yourself':'One is a spare. With four short wires it becomes the cable from the computer to the USB hub.',
'USB hub':'Has solder holes instead of sockets.',
'Microphones, echo removal, amplifier':'The round one, without the extra XIAO board, and not the Linear one.',
'Speaker in its own chamber':'',
'Camera computer':'Leave it out and the robot turns to voices only. Its own fixed camera also works, with less sharp pictures.',
'Camera with autofocus':'Take the one with the heat sink: the sensor gets hot.',
'Pan and tilt servos':'M288, not M077. If the US shop has none: Generation Robots in France, €33.50 each. Cables and small screws are in the box.',
'Spare servo cable for the arm-ready plug':'Only if you have used up the two cables that come with the servos.',
'Slippery tape':'For the lip the neck glides on.',
'USB-C supply':'It must offer 12 V, and this one does. Pick the plug for your country.',
'12 V from USB-C':'Arrives set to 5 V and 1 A. Four small solder changes set it to 12 V and 2 A: see the build guide.',
'Privacy switch':'Two poles, ON-ON, six legs. Not ON-OFF-ON.',
'Buzzer, passive':'Passive piezo type. Adafruit 1536 looks the same but beeps on its own, so it is the wrong one.',
'Diode 1N5817, 10 pieces':'One is used.','Capacitor 470 uF 16 V, 10 pieces':'Two are used. Must be under 12 mm high.',
'Resistors':'Used: 330 Ω (4), 1 kΩ (2), 10 kΩ (2), 22 kΩ (1), 220 Ω (1), and one 100 Ω for test T0b.',
'Wire, 26 AWG, orange':'Camera power, about 0.8 m.','Wire, 26 AWG, white':'Red light and buzzer.',
'Wire, 22 AWG, red, black, grey':'Must be silicone: it bends all day in the neck. Grey is only for 12 V, so the two voltages never look alike. Used with spare: black 2.5 m, red 2.2 m, grey 0.5 m.',
'Wire, 30 AWG, signal colours':'Must be silicone too.',
'Resettable fuse 0.5 A (F1)':'One is a spare.','Resettable fuse 1.1 A (F2)':'One is a spare. Lay it flat on the board.','Diode 1N4148':'One is a spare.','Capacitor 100 nF, 10 pieces':'Two are used.',
'Board for the three small circuits':'One piece for each small board.',
'XH contacts for 22 to 28 AWG wire, 100 pieces':'Five are used. Without crimp pliers, buy an XH kit with ready-made wires instead.',
'XH contacts for 26 to 30 AWG wire, 100 pieces':'Five are used, for the thin wires. The other type does not grip them.',
'XH 6-pin socket for the board (J2), 5 pieces':'','Servo socket for the board (J3) and arm plug, 10 pieces':'Two are used: one inside, one for the later helping hand.',
"2 x 10 plug for the computer's pins, 5 pieces":'One is used. Leave hole 7 blocked, so it only fits one way round.',
'Ready-crimped wires for the 2 x 10 plug':'Cut in half, they give 20 ready ends. Nine are used.',
'2 x 10 pin strip':'Comes with the carrier board. Nothing to buy.',
'USB-C plugs for the microphone and camera boards':'Choose "Plug" on the page.',
'Glow ring strip':'Pick the 1 m option. 70 lights, 437.5 mm, are used.','Level shifter':'Only for the light ring. It must be AHCT or HCT.',
'Extra weight for the base':'Steel, not lead. A box is far more than you need; any 5 g steel stick-on wheel weights will do.',
'Rubber feet':'Sold out here on 27 December 2026. Any stick-on foot 8 mm across will do.','Foam tape':'0.8 mm thick.',
'Heat-set inserts M3, 100 pieces':'4.6 mm outside, 5.7 mm long.',
'M2 x 6 self-tapping, 100 pieces':'Twelve also come with the two servos.','M2 x 8 self-tapping':'They come in the servo box. No separate shop found.',
'Flame-retardant PC, white, 1 kg':'The white body, about 130 g. Needs a closed printer. For an open one take Prusament PETG V0 Natural: the body is then milky. Not ordinary PETG, PLA or ABS: they burn.','Flame-retardant PC, black, 1 kg':'All other parts, about 180 g. For an open printer: Prusament PETG V0 Jet Black.',
'Fuse 3 A slow (F3)':'In the 12 V wire. One is a spare. The one with two wires, not the square one for circuit boards.','Fuse 4 A slow (F4)':'In the 5 V wire to the head. One is a spare.','Fuse 0.5 A slow (F5)':'In the wire of the light ring. One is a spare. MAT1L and MRT1L should be the same fuse, only packed differently.',
'Heat cut-out 75 °C (K1)':'Normally closed (NC), plastic case, 75 °C. Not the open type (NO), not a metal case. Test a few of the ten as in the build guide and keep the best.','Thyristor (Q1)':'For the guard board.','Zener diode 5.6 V, 2 % (D3)':'The letter B matters: the C type is less exact. The link opens the shop\'s search. One is a spare.',
'PETG clear, 1 kg':'A few grams, for the light ring.',
'Crimp pliers for the XH contacts':'Not needed if you buy a ready-made XH kit.','Servo adapter':'Only if the simple servo connection fails its bench test.','USB-C power meter':'For the power tests in the build guide.'}
EXACT={'Clear front film':'Supershieldz clear PET film for Galaxy Tab A9 Plus 11 inch, 3 sheets','Flat ribbon 20 cm':'Waveshare FFC, 20-pin, 0.5 mm pitch, 0.2 m, opposite-side contact',
 'M2 x 8 self-tapping':'M2 × 8 pan head, self-tapping','2 x 10 pin strip':'Cut from the 2 × 20 strip in the carrier board box'}
def nice(t): return t.replace(' x ',' × ').replace(' ohm',' Ω').replace(' uF',' µF')
P=[]
for p in D:
    n=p['part']
    if n in X.get('drop',[]): continue
    host=urlparse(p['link'] or '').netloc; shop=next((v for k,v in SHOP.items() if k in host),'')
    basis='No price found' if p['unit_price_usd'] is None and p['link'] else 'Comes with another part' if p['unit_price_usd'] in (None,0) else 'Shop page' if p['price_basis'].startswith('shop page') else 'Search result'
    if n in('M2 x 8 self-tapping','2 x 10 pin strip'): shop='Included'
    P.append(dict(group=p['group'],part=nice(n),exact=nice(EXACT.get(n,p['exact'])),number='' if str(p.get('maker_number')) in('not stated','not found','None','comes with SKU 30581') else str(p['maker_number']),
        qty=X.get('qty',{}).get(n,p['qty']),price=p['unit_price_usd'] or 0,basis=basis,shop=shop,link=p['link'] if shop!='Included' else '',need={'yes':'Yes','optional':'Optional','tool':'Tool'}[str(p['needed'])],
        note=X.get('note',{}).get(n,NOTE.get(n,'')),second=(p.get('second_shop') or '')))
F='Arial'; ink='1F2430'; grey='5B6270'; thin=Side(style='thin',color='E3E5EA'); wb=Workbook()
def cell(ws,a,v,size=10,bold=False,color=ink,u=None,wrap=True,h=None,fmt=None,fill=None):
    c=ws[a]; c.value=v; c.font=Font(name=F,size=size,bold=bold,color=color,underline=u); c.alignment=Alignment(vertical='center',wrap_text=wrap,horizontal=h)
    if fmt: c.number_format=fmt
    if fill: c.fill=PatternFill('solid',start_color=fill)
    return c
def head(ws,row,names,right=()):
    for i,h in enumerate(names): cell(ws,f'{chr(65+i)}{row}',h,bold=True,color='FFFFFF',fill='2B3040',h='right' if i in right else None)
    ws.row_dimensions[row].height=22
def page(ws,widths,rows):
    for i,w in enumerate(widths): ws.column_dimensions[chr(65+i)].width=w
    ws.sheet_view.showGridLines=False; ws.page_setup.orientation='landscape'; ws.page_setup.fitToWidth=1; ws.page_setup.fitToHeight=0; ws.sheet_properties.pageSetUpPr.fitToPage=True; ws.print_title_rows=rows
USD='$#,##0.00'
ws=wb.active; ws.title='Parts'; first=11; last=first+len(P)-1; R=lambda c,s='': f"{s}${c}${first}:${c}${last}"
cell(ws,'A1','Desk Buddy: parts list',size=16,bold=True,wrap=False)
cell(ws,'A2','US dollars, before shipping and tax. Prices from 27 December 2026. "Shop page" was read on the shop\'s own page. "Search result" was not, so it can be out of date.',wrap=False,color=grey)
cell(ws,'A3','Blue cells are yours to change (how many, price, needed). Everything else follows.',wrap=False,color=grey)
for r,l,f in ((5,'Complete robot',f'=SUMIF({R("I")},"Yes",{R("G")})+SUMIF({R("I")},"Optional",{R("G")})'),(6,'Without camera, light ring and other optional parts',f'=SUMIF({R("I")},"Yes",{R("G")})'),
              (7,'Tools you may already have',f'=SUMIF({R("I")},"Tool",{R("G")})'),(8,'Part of the complete price that comes from search results',f'=SUMIFS({R("G")},{R("H")},"Search result",{R("I")},"<>Tool")')):
    cell(ws,f'B{r}',l,bold=r==5,wrap=False); cell(ws,f'G{r}',f,bold=True,fmt=USD,h='right')
head(ws,first-1,['Group','Part','Exactly this one','Order number','How many','Price each','Together','Price from','Needed','Shop','Link','Note'],(4,5,6))
for r,p in enumerate(P,first):
    fl='F6F7F9' if (r-first)%2 else 'FFFFFF'
    for c,v,k in (('A',p['group'],dict(color=grey)),('B',p['part'],dict(bold=True)),('C',p['exact'],{}),('D',p['number'],dict(color=grey)),('E',p['qty'],dict(color='0000FF',h='right')),('F',p['price'],dict(color='0000FF',fmt=USD,h='right')),
        ('G',f'=E{r}*F{r}',dict(fmt=USD,h='right')),('H',p['basis'],{}),('I',p['need'],dict(color='0000FF')),('J',p['shop'],{}),('K','Open' if p['link'] else '',dict(color='0563C1',u='single') if p['link'] else {}),('L',p['note'],dict(color=grey))):
        cell(ws,f'{c}{r}',v,fill=fl,**k).border=Border(bottom=thin)
    if p['link']: ws[f'K{r}'].hyperlink=p['link']; ws[f'K{r}'].font=Font(name=F,size=10,color='0563C1',underline='single')
    ws.row_dimensions[r].height=15*max(1,-(-len(p['part'])//27),-(-len(p['exact'])//44),-(-len(p['note'])//58),-(-len(p['number'])//20))+6
page(ws,(12,29,46,20,10,11,11,14,10,18,8,60),f'{first-1}:{first-1}'); ws.freeze_panes=f'C{first}'; ws.auto_filter.ref=f'A{first-1}:L{last}'
dv=DataValidation(type='list',formula1='"Yes,Optional,Tool"',allow_blank=False); ws.add_data_validation(dv); dv.add(f'I{first}:I{last}')
# orders by shop
w2=wb.create_sheet('Orders by shop'); cell(w2,'A1','Orders by shop',size=16,bold=True,wrap=False)
cell(w2,'A2','Every shop adds shipping, so order from few. The totals follow the first sheet.',wrap=False,color=grey); head(w2,4,['Shop','Lines','Together','What to order there'],(1,2))
shops=sorted({p['shop'] for p in P if p['shop']!='Included'},key=lambda s:-sum(p['qty']*p['price'] for p in P if p['shop']==s)); r=4
for s in shops:
    r+=1; items=', '.join(p['part'] for p in P if p['shop']==s)
    cell(w2,f'A{r}',s,bold=True); cell(w2,f'B{r}',f"=COUNTIF({R('J','Parts!')},A{r})",h='right',color='008000'); cell(w2,f'C{r}',f"=SUMIF({R('J','Parts!')},A{r},{R('G','Parts!')})",fmt=USD,h='right',color='008000'); cell(w2,f'D{r}',items,color=grey)
    for c in 'ABCD': w2[f'{c}{r}'].border=Border(bottom=thin)
    w2.row_dimensions[r].height=15*max(1,-(-len(items)//105))+6
r+=1; cell(w2,f'A{r}','All orders',bold=True); cell(w2,f'B{r}',f'=SUM(B5:B{r-1})',bold=True,h='right'); cell(w2,f'C{r}',f'=SUM(C5:C{r-1})',bold=True,fmt=USD,h='right'); page(w2,(22,8,12,110),'4:4')
if X.get('printed'):
    w3=wb.create_sheet('Printed parts'); cell(w3,'A1','Printed parts',size=16,bold=True,wrap=False); cell(w3,'A2',X.get('printed_note',''),wrap=False,color=grey)
    head(w3,4,['File','What it is','How many','Size on the printer (mm)','Weight each (g)','Material','Which way up','Supports'],(2,4)); r=4
    for row in X['printed']:
        r+=1
        for i,v in enumerate(row): cell(w3,f'{chr(65+i)}{r}',v,h='right' if i in(2,4) else None,fmt='0' if i==4 else None).border=Border(bottom=thin)
        w3.row_dimensions[r].height=34
    cell(w3,f'B{r+1}','Together',bold=True); cell(w3,f'C{r+1}',f'=SUM(C5:C{r})',bold=True,h='right'); cell(w3,f'E{r+1}',f'=SUMPRODUCT(C5:C{r},E5:E{r})',bold=True,fmt='0',h='right'); page(w3,(26,44,10,26,14,22,40,40),'4:4')
if X.get('screws'):
    w4=wb.create_sheet('Screws'); cell(w4,'A1','Screws, nuts and inserts',size=16,bold=True,wrap=False); cell(w4,'A2','What the finished robot uses, without spares.',wrap=False,color=grey); head(w4,4,['How many','Which','Where they go','Where they come from'],(0,)); r=4
    for row in X['screws']:
        r+=1
        for i,v in enumerate(row): cell(w4,f'{chr(65+i)}{r}',v,h='right' if i==0 else None).border=Border(bottom=thin)
        w4.row_dimensions[r].height=15*max(1,-(-len(str(row[2]))//62))+8
    cell(w4,f'A{r+1}',f'=SUM(A5:A{r})',bold=True,h='right'); cell(w4,f'B{r+1}','Together',bold=True); page(w4,(11,34,66,34),'4:4')
wb.calculation.fullCalcOnLoad=True; wb.save(OUT); t=lambda *k: round(sum(p['qty']*p['price'] for p in P if p['need'] in k),2)
print('rows',len(P),'complete',t('Yes','Optional'),'needed',t('Yes'),'tools',t('Tool'),'no shop:',[p['part'] for p in P if not p['shop']],'no note match:',[k for k in NOTE if k not in {q['part'] for q in D}])
