"""Lietuvos kelio zenklai pagal KET 1 prieda. 512 px PNG su alfa.
Paleidimas: python build_signs.py"""
import json, math, os
from PIL import Image, ImageDraw, ImageFont
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '../game/assets/tex/signs')
os.makedirs(OUT, exist_ok=True)
S = 2048; K = S/512
RED = (196, 18, 32, 255); BLUE = (0, 82, 160, 255); WHITE = (250, 250, 248, 255); BLACK = (16, 16, 18, 255)
YEL = (255, 200, 0, 255)
FONT = '/usr/share/fonts/opentype/inter/Inter-Bold.otf'
for f in ('/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf',):
    if os.path.exists(f): FONT = f

class C:
    def __init__(s):
        s.im = Image.new('RGBA', (S, S), (0, 0, 0, 0)); s.d = ImageDraw.Draw(s.im)
    def poly(s, p, c): s.d.polygon([(x*K, y*K) for x, y in p], fill=c)
    def circ(s, x, y, r, c): s.d.ellipse([(x-r)*K, (y-r)*K, (x+r)*K, (y+r)*K], fill=c)
    def rrect(s, x0, y0, x1, y1, r, c): s.d.rounded_rectangle([x0*K, y0*K, x1*K, y1*K], r*K, fill=c)
    def line(s, p, w, c, cap=True):
        """storas lauztas bruksnys su apvaliais galais"""
        for (x0, y0), (x1, y1) in zip(p, p[1:]):
            L = math.hypot(x1-x0, y1-y0) or 1; nx, ny = -(y1-y0)/L*w/2, (x1-x0)/L*w/2
            s.poly([(x0+nx, y0+ny), (x1+nx, y1+ny), (x1-nx, y1-ny), (x0-nx, y0-ny)], c)
        for i, (x, y) in enumerate(p):
            if cap or 0 < i < len(p)-1: s.circ(x, y, w/2, c)
    def rpoly(s, pts, r, c):
        """daugiakampis suapvalintais kampais"""
        out = []; n = len(pts)
        for i in range(n):
            p0, p1, p2 = pts[i-1], pts[i], pts[(i+1) % n]
            a = math.atan2(p0[1]-p1[1], p0[0]-p1[0]); b = math.atan2(p2[1]-p1[1], p2[0]-p1[0])
            h = abs((a-b+math.pi) % (2*math.pi)-math.pi)/2
            t = r/math.tan(h); A = (p1[0]+t*math.cos(a), p1[1]+t*math.sin(a)); B = (p1[0]+t*math.cos(b), p1[1]+t*math.sin(b))
            m = math.atan2(math.sin(a)+math.sin(b), math.cos(a)+math.cos(b)); cx, cy = p1[0]+r/math.sin(h)*math.cos(m), p1[1]+r/math.sin(h)*math.sin(m)
            a0 = math.atan2(A[1]-cy, A[0]-cx); a1 = math.atan2(B[1]-cy, B[0]-cx); d = (a1-a0+math.pi) % (2*math.pi)-math.pi
            out += [(cx+r*math.cos(a0+d*k/24), cy+r*math.sin(a0+d*k/24)) for k in range(25)]
        s.poly(out, c)
    def text(s, t, cx, cy, h, c, sx=1.0, track=0):
        """tekstas, h = didziosios raides / skaitmens aukstis px"""
        f = ImageFont.truetype(FONT, 1000); b = f.getbbox('0' if t.isdigit() else 'H'); fs = 1000*h*K/(b[3]-b[1]); f = ImageFont.truetype(FONT, int(fs))
        widths = [f.getlength(ch) for ch in t]; W = int(sum(widths)+track*K*(len(t)-1))+20; H = int(h*K*1.6)
        L = Image.new('L', (W, H), 0); d = ImageDraw.Draw(L); x = 10; bb = f.getbbox('0' if t.isdigit() else 'H')
        for ch, w in zip(t, widths): d.text((x, H/2-(bb[1]+bb[3])/2), ch, font=f, fill=255); x += w+track*K
        L = L.resize((max(1, int(W*sx)), H), Image.LANCZOS)
        s.im.paste(Image.new('RGBA', L.size, c), (int(cx*K-L.size[0]/2), int(cy*K-H/2)), L)
    def paste(s, o): s.im.alpha_composite(o.im)
    def save(s, name):
        im = s.im.resize((512, 512), Image.LANCZOS)
        # balta spalva po permatomais krastais, kad mip'uose nebutu tamsaus apvado
        w = Image.new('RGBA', im.size, (255, 255, 255, 0)); w.paste(im, (0, 0), im.getchannel('A').point(lambda a: 255 if a else 0)); im = w
        im.save(os.path.join(OUT, name+'.png'), optimize=True)

def xf(pts, sx=1, sy=1, dx=0, dy=0, rot=0, cx=256, cy=256):
    c, s = math.cos(rot), math.sin(rot); o = []
    for x, y in pts:
        x, y = (x-cx)*sx, (y-cy)*sy; o.append((cx+x*c-y*s+dx, cy+x*s+y*c+dy))
    return o

TRI_UP = [(256, 22), (510, 462), (2, 462)]
def warning():
    k = C(); k.rpoly(TRI_UP, 26, WHITE); k.rpoly([(256, 34), (500, 456), (12, 456)], 22, RED)
    k.rpoly([(256, 116), (429, 414), (83, 414)], 8, WHITE); return k
def prohib(bg=WHITE):
    k = C(); k.circ(256, 256, 252, WHITE); k.circ(256, 256, 246, RED); k.circ(256, 256, 190, bg); return k
def mandatory():
    k = C(); k.circ(256, 256, 252, WHITE); k.circ(256, 256, 243, BLUE); return k
def panel(x0=8, y0=8, x1=504, y1=504):
    k = C(); k.rrect(x0, y0, x1, y1, 34, WHITE); k.rrect(x0+9, y0+9, x1-9, y1-9, 27, BLUE); return k

def arrow(k, c, rot=0, cx=256, cy=256, L=330, w=62, hw=170, hl=130):
    p = [(cx-w/2, cy+L/2), (cx-w/2, cy-L/2+hl-14), (cx-hw/2, cy-L/2+hl+14), (cx-hw/2, cy-L/2+hl-38+14-24), (cx, cy-L/2), (cx+hw/2, cy-L/2+hl-48), (cx+hw/2, cy-L/2+hl+14), (cx+w/2, cy-L/2+hl-14), (cx+w/2, cy+L/2)]
    k.poly(xf(p, rot=rot, cx=cx, cy=cy), c)

def person(k, c, x, y, h, flip=1, skirt=False):
    """zengiantis zmogelis; (x,y) = pedu vidurys, h = ugis"""
    u = h/100
    P = lambda a: [(x+flip*px*u, y-py*u) for px, py in a]
    k.circ(x+flip*3*u, y-91*u, 8.6*u, c)
    k.poly(P([(-7, 80), (9, 80), (10, 66), (8, 46), (-8, 46), (-9, 66)]), c)
    for j in P([(-3, 77), (5, 77)]): k.circ(*j, 5.5*u, c)
    if skirt: k.poly(P([(-8, 60), (9, 60), (17, 34), (-15, 34)]), c)
    w = 9.5*u
    k.line(P([(4, 46), (14, 26), (21, 4)]), w, c); k.line(P([(21, 3), (28, 3)]), 6*u, c)
    k.line(P([(-3, 46), (-6, 26), (-22, 5)]), w, c); k.line(P([(-23, 4), (-17, 2)]), 6*u, c)
    k.line(P([(6, 76), (17, 62), (26, 54)]), 6.8*u, c); k.line(P([(-5, 76), (-15, 60), (-18, 48)]), 6.8*u, c)

IDX = {}
def save(k, name, no, lt): k.save(name); IDX[name+'.png'] = {'ket_number': no, 'name_lt': lt}

# --- pirmumo
k = C(); k.rpoly([(2, 50), (510, 50), (256, 490)], 26, WHITE); k.rpoly([(12, 56), (500, 56), (256, 478)], 22, RED)
k.rpoly([(83, 98), (429, 98), (256, 396)], 8, WHITE); save(k, 'give_way', '203', 'Duoti kelią')
def octo(r): return [(256+r*math.cos(math.radians(22.5+45*i)), 256+r*math.sin(math.radians(22.5+45*i))) for i in range(8)]
k = C(); k.rpoly(octo(272), 10, RED); k.rpoly(octo(260), 9, WHITE); k.rpoly(octo(246), 8, RED)
k.text('STOP', 256, 256, 150, WHITE, .68, 5); save(k, 'stop', '204', 'Stop')
def dia(r): return [(256, 256-r), (256+r, 256), (256, 256+r), (256-r, 256)]
def main_road(end=False):
    k = C(); k.rpoly(dia(262), 24, BLACK); k.rpoly(dia(254), 21, WHITE); k.rpoly(dia(168), 10, BLACK); k.rpoly(dia(160), 8, YEL)
    if end:
        for o in (-39, -13, 13, 39):
            k.line([(256-86+o*.71, 256+86+o*.71), (256+86+o*.71, 256-86+o*.71)], 12, BLACK, False)
    return k
save(main_road(), 'main_road', '201', 'Pagrindinis kelias')
k = main_road()
band = C()
for o in (-54, -27, 0, 27, 54):
    band.line([(256-300+o*.71, 256+300+o*.71), (256+300+o*.71, 256-300+o*.71)], 11, BLACK, False)
m = C(); m.rpoly(dia(254), 21, BLACK)
from PIL import ImageChops
band.im.putalpha(ImageChops.multiply(band.im.getchannel('A'), m.im.getchannel('A'))); k.paste(band)
save(k, 'end_main_road', '202', 'Pagrindinio kelio pabaiga')

# --- draudziamieji
k = C(); k.circ(256, 256, 252, WHITE); k.circ(256, 256, 246, RED); k.rrect(62, 212, 450, 300, 6, WHITE); save(k, 'no_entry', '301', 'Įvažiuoti draudžiama')
for v in (20, 30, 40, 50, 60, 70, 80, 90):
    k = prohib(); k.text(str(v), 256, 257, 178, BLACK, .92, -3); save(k, f'limit_{v}', '329', f'Ribotas greitis ({v} km/h)')
def carfront(k, c, x, y, s=1):
    P = lambda a: [(x+px*s, y+py*s) for px, py in a]
    k.poly(P([(-38, -44), (38, -44), (50, -6), (-50, -6)]), c); k.rrect(x-60*s, y-10*s, x+60*s, y+34*s, 12*s, c)
    k.rrect(x-56*s, y+20*s, x-32*s, y+52*s, 5*s, c); k.rrect(x+32*s, y+20*s, x+56*s, y+52*s, 5*s, c)
    k.poly(P([(-31, -36), (31, -36), (39, -10), (-39, -10)]), WHITE); k.circ(x-41*s, y+10*s, 9*s, WHITE); k.circ(x+41*s, y+10*s, 9*s, WHITE)
k = prohib(); carfront(k, RED, 174, 254, 1.26); carfront(k, BLACK, 338, 254, 1.26); save(k, 'no_overtaking', '325', 'Lenkti draudžiama')
def nostop(both):
    k = C(); k.circ(256, 256, 252, WHITE); k.circ(256, 256, 246, RED); k.circ(256, 256, 196, BLUE); r = 142
    k.line([(256-r, 256-r), (256+r, 256+r)], 50, RED, False)
    if both: k.line([(256-r, 256+r), (256+r, 256-r)], 50, RED, False)
    return k
save(nostop(True), 'no_stopping', '332', 'Sustoti draudžiama'); save(nostop(False), 'no_parking', '333', 'Stovėti draudžiama')

# --- nukreipiamieji
for n, r, no, lt in (('dir_straight', 0, '401', 'Važiuoti tiesiai'), ('dir_right', math.pi/2, '402', 'Važiuoti į dešinę'), ('dir_left', -math.pi/2, '403', 'Važiuoti į kairę')):
    k = mandatory(); arrow(k, WHITE, r); save(k, n, no, lt)
k = mandatory(); arrow(k, WHITE, math.radians(135)); save(k, 'keep_right', '407', 'Apvažiuoti kliūtį iš dešinės')
k = mandatory()
for i in range(3):
    a0 = -math.pi/2+i*2*math.pi/3+.32; sweep = -1.42      # pries laikrodzio rodykle
    R, w = 142, 44; N = 40
    o = [(256+(R+w/2)*math.cos(a0+sweep*t/N), 256+(R+w/2)*math.sin(a0+sweep*t/N)) for t in range(N+1)]
    q = [(256+(R-w/2)*math.cos(a0+sweep*t/N), 256+(R-w/2)*math.sin(a0+sweep*t/N)) for t in range(N+1)]
    k.poly(o+q[::-1], WHITE); e = a0+sweep
    tip = e-.50
    k.poly([(256+(R+54)*math.cos(e+.02), 256+(R+54)*math.sin(e+.02)), (256+R*math.cos(tip), 256+R*math.sin(tip)), (256+(R-54)*math.cos(e+.02), 256+(R-54)*math.sin(e+.02))], WHITE)
save(k, 'roundabout', '410', 'Žiedinis eismas')

# --- nurodomieji
k = panel(); arrow(k, WHITE, 0, L=400, w=84, hw=214, hl=166); save(k, 'one_way', '503', 'Vienpusis eismas')
def crossing(f):
    k = panel(); k.rpoly([(256, 62), (468, 430), (44, 430)], 8, WHITE)
    for i in range(5):                                   # zebras perspektyvoje
        x = 122+i*56; k.poly([(x+(256-x)*.10, 384), (x+34+(256-x-34)*.10, 384), (x+38, 414), (x-4, 414)], BLACK)
    person(k, BLACK, 254, 380, 232, f); return k
save(crossing(-1), 'ped_crossing', '533', 'Pėsčiųjų perėja'); save(crossing(1), 'ped_crossing_l', '534', 'Pėsčiųjų perėja')
k = panel(); k.text('P', 262, 256, 330, WHITE, 1.0); save(k, 'parking', '528', 'Stovėjimo vieta')
def busside(k, c, bg, x, y, s):
    k.rrect(x-150*s, y-86*s, x+150*s, y+58*s, 20*s, c)
    for i in range(4): k.rrect(x+(-134+i*56)*s, y-66*s, x+(-134+i*56+46)*s, y-14*s, 5*s, bg)
    k.rrect(x+92*s, y-66*s, x+138*s, y+36*s, 5*s, bg)
    for wx in (-88, 62): k.circ(x+wx*s, y+58*s, 33*s, bg); k.circ(x+wx*s, y+58*s, 26*s, c); k.circ(x+wx*s, y+58*s, 10*s, bg)
k = C(); k.rrect(8, 8, 504, 504, 34, BLUE); k.rrect(20, 20, 492, 492, 24, WHITE); busside(k, BLACK, WHITE, 256, 188, 1.22)
k.d.rectangle([20*K, 352*K, 492*K, 470*K], fill=BLUE); k.rrect(20, 440, 492, 492, 24, BLUE); k.d.rectangle([20*K, 350*K, 492*K, 355*K], fill=BLUE)
k.text('STOTELĖ', 256, 422, 62, WHITE, .95, 5); save(k, 'bus_stop', '548', 'Stotelė')
k = panel(8, 78, 504, 434)
# gyvenamoji zona: namas, automobilis, suauges, vaikas su kamuoliu
k.poly([(300, 246), (384, 128), (476, 246)], WHITE); k.d.rectangle([316*K, 240*K, 462*K, 356*K], fill=WHITE); k.d.rectangle([426*K, 142*K, 446*K, 200*K], fill=WHITE)
k.rrect(340, 262, 374, 300, 3, BLUE); k.rrect(402, 262, 436, 356, 3, BLUE)
k.d.rectangle([20*K, 380*K, 492*K, 390*K], fill=WHITE)
k.rrect(352, 318, 482, 356, 12, BLUE)
k.poly([(384, 322), (402, 296), (446, 296), (466, 322)], BLUE)
k.rrect(358, 322, 478, 350, 10, WHITE); k.poly([(390, 324), (405, 301), (443, 301), (460, 324)], WHITE); k.poly([(399, 321), (410, 307), (422, 307), (422, 321)], BLUE); k.poly([(428, 321), (428, 307), (440, 307), (450, 321)], BLUE)
for wx in (384, 452): k.circ(wx, 352, 16, BLUE); k.circ(wx, 352, 12, WHITE)
person(k, WHITE, 104, 368, 234, 1); person(k, WHITE, 208, 368, 140, 1); k.circ(262, 354, 14, WHITE)
save(k, 'living_zone', '552', 'Gyvenamoji zona')
k = C(); k.rrect(56, 4, 456, 508, 26, BLACK); k.rrect(61, 9, 451, 503, 22, WHITE)
q = prohib(); q.text('30', 256, 257, 178, BLACK, .92, -3); im = q.im.resize((int(330*K),)*2, Image.LANCZOS); k.im.alpha_composite(im, (int((256-165)*K), int(28*K)))
k.text('ZONA', 256, 432, 84, BLACK, .88, 4); save(k, 'zone_30', '542', 'Riboto greičio zona (30 km/h)')

# --- ispejamieji
k = warning(); pts = []
for i in range(121):
    t = i/120; x = 132+248*t; h = 0
    for c0 in (.29, .71):
        d = abs(t-c0)/.21
        if d < 1: h = max(h, 54*(.5+.5*math.cos(math.pi*d))**.8)
    pts.append((x, 362-h))
k.poly(pts+[(380, 388), (132, 388)], BLACK); save(k, 'speed_bump', '120', 'Nelygus kelias')
k = warning(); person(k, BLACK, 224, 396, 178, -1, True); person(k, BLACK, 306, 396, 140, -1)
k.line([(248, 306), (283, 318)], 8, BLACK); save(k, 'children', '105', 'Vaikai')

json.dump(IDX, open(os.path.join(OUT, 'index.json'), 'w'), ensure_ascii=False, indent=1)
if __name__ == '__main__':
    import sys
    if len(sys.argv) > 1:
        W = 7; fs = list(IDX); sh = Image.new('RGB', (W*260, -(-len(fs)//W)*260), (120, 140, 120))
        for i, f in enumerate(fs):
            a = Image.open(os.path.join(OUT, f)).resize((250, 250), Image.LANCZOS); sh.paste(a, (i % W*260+5, i//W*260+5), a)
        sh.save(sys.argv[1])
