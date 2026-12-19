"""Draw the mechanical cutaway and its controls at a fixed logical resolution."""
from functools import lru_cache
from pathlib import Path
import math
import os
import pygame as pg
from mechanism import clamp

W, H = 1440, 864
FONTS = Path(os.getenv("WINDIR", "C:/Windows")) / "Fonts"
BASE = Path(__file__).resolve().parent / "parts"
D = pg.draw
GOLD = (251, 198, 112)
CREAM = (242, 236, 219)
DIM = (153, 172, 178)
GHOST = (94, 116, 124)
DARK = (17, 26, 31)
TEAL = (104, 231, 195)
RED = (255, 129, 102)
BORDER = (51, 68, 74)
MODES = ("Guided", "Cutaway", "Blind")
STRENGTH = ("Off", "Light", "Normal", "Firm")
FEEDBACK = ("Auto", "Rumble", "Off")


@lru_cache(None)
def font(n, style):
    name = dict(serif="georgia.ttf", italic="georgiai.ttf", mono="consola.ttf",
                plain="segoeui.ttf", bold="seguisb.ttf", title="bahnschrift.ttf")[style]
    path = FONTS / name
    return pg.font.Font(str(path) if path.exists() else None, n)


@lru_cache(512)
def typeset(s, size, color, style, space):
    f = font(size, style)
    if not space:
        return f.render(s, True, color)
    bits = [f.render(c, True, color) for c in s]
    out = pg.Surface((sum(b.get_width() for b in bits)+space*(len(bits)-1),
                      max(b.get_height() for b in bits)), pg.SRCALPHA)
    x = 0
    for b in bits:
        out.blit(b, (x, 0))
        x += b.get_width()+space
    return out


def emblem(s, x, y, c):
    D.polygon(s, c, [(x,y-23),(x+20,y-11),(x+20,y+11),(x,y+23),(x-20,y+11),(x-20,y-11)], 2)
    D.circle(s,c,(x,y-4),7)
    D.polygon(s,c,[(x-2,y),(x+2,y),(x+6,y+12),(x-6,y+12)])
    for a in (-1,1):
        D.line(s,c,(x+9*a,y+1),(x+20*a,y+1),2)


def center_x(i, n):
    # Number from the keyway entrance on the right toward the back.
    return 1079 - round(i*(190 if i < 0 else 506/(n-1)))


def instruction(g, mode, usb):
    left, right = ("the stick","R2") if usb else ("Space","Up")
    if g.won:
        return "Lock open", ("Press X" if usb else "Press Enter") + " for the next cylinder.", TEAL
    if not g.ready:
        return ("Center the stick" if usb else "Release the keys"), f"Release {right} to start.", GOLD
    if g.jammed:
        return "Pin jammed", f"Release {right}, then ease off {left} to free it.", RED
    if g.catch:
        return f"Release {right}", f"Keep {left} steady. Pressing deeper can jam the pin.", TEAL
    if g.msg_left and g.message == "lower":
        return "Lower the rake", f"Release {right} before moving to another pin.", GOLD
    if g.msg_left and g.message == "dropped" and g.tension < g.low:
        return "Tension lost", f"Hold {left} steady to keep the pins in place.", RED
    if g.tension > g.high:
        return "Too tight", ("Bring the stick a little closer to center." if usb else "Ease off Space."), RED
    if g.tension < g.low:
        if g.r > .12:
            return "Start with tension", f"Lower the rake, then hold {left} halfway.", GOLD
        if usb:
            return "Tilt the left stick", "Hold it halfway in any direction to keep tension.", CREAM
        return "Hold Space", "Keep tension in the lit band to set all the pins.", CREAM
    if g.r > .12 and (not g.under_pin or g.needs_release):
        return "Lower the rake", f"Release {right} before trying again.", GOLD
    if mode == 2:
        return "By feel", ("L2 finds each pin. Release R2 at the click." if usb else
                           "Find the stiff pin. Release at the click."), CREAM
    if not g.under_pin or g.pin.held or (mode == 0 and g.index != g.target):
        if g.r > .12:
            return ("Already set" if g.pin.held else "Springy pin"), f"Release {right} to move the rake.", GOLD
        if mode == 0 and g.target != -1:
            if usb:
                deeper = g.depth is not None and g.depth < g.pin_depth(g.target)
                action = "Squeeze L2" if deeper else "Ease off L2"
                return f"{action} to pin {g.target+1}", "Hold the stick steady. Feel for a tick on the left.", CREAM
            direction = "left" if g.target > g.index else "right"
            return f"Move to pin {g.target+1}", f"Tap the {direction} arrow. Keep holding Space.", CREAM
        if not g.under_pin:
            return "Slide the rake", "Adjust L2 until the rake is under a pin.", GOLD
        return "Already set", "Move the rake to another pin.", TEAL
    if mode == 1:
        return "Find the stiff pin", f"Probe with {right}. Release at the click.", CREAM
    if g.r > .15:
        if usb:
            return "Feel for the click", "Release R2 at the small rumble in your right hand.", GOLD
        return "Lift the pin", "Release Up inside the lit band.", GOLD
    if usb:
        return "Slowly squeeze R2", "Keep L2 and the stick steady. Release R2 at the click.", CREAM
    return "Hold the Up arrow", "Release Up at the click. Keep holding Space.", CREAM


@lru_cache(200)
def spring(height):
    # The rear and front faces of the coil use different reflectance.
    s=pg.Surface((64,height+12),pg.SRCALPHA)
    for front in (False,True):
        for j in range(9):
            y0=4+(j+front*.5)*height/9
            y1=y0+height/18
            x0,x1=((9,54) if front else (54,9))
            shades=[(12,15,16),(46,56,60),(127,143,145),(216,224,216),(110,127,129)] if front else [
                (8,10,11),(25,30,34),(55,63,68),(75,83,85),(34,42,47)]
            for dy,c in zip((3,2,1,0,-1),shades):
                D.aaline(s,c,(x0,y0+dy),(x1,y1+dy))
            D.circle(s,shades[2],(x0,round(y0)+1),2)
    return s


class View:
    def __init__(self):
        self.s = pg.Surface((W,H)).convert()
        self.art = {}
        for file in BASE.glob("*.png"):
            img = pg.image.load(str(file))
            self.art[file.stem] = img.convert_alpha() if img.get_flags() & pg.SRCALPHA else img.convert()
        self.glows = {}
        for name in ("green","red","warm"):
            glow = pg.transform.smoothscale(self.art[name],(98,290))
            glow.fill((156,156,156),special_flags=pg.BLEND_RGB_MULT)
            self.glows[name] = glow
        self.shade = pg.Surface((W,H),pg.SRCALPHA)
        self.shade.fill((2,7,10,201))
        self.hotspots = []
        self.time = 0.

    def text(self, string, x, y, size=20, color=CREAM, style="plain", anchor="left", space=0):
        a = typeset(string,size,color,style,space)
        r=a.get_rect()
        setattr(r,{"left":"midleft","center":"center","right":"midright"}[anchor], (round(x),round(y)))
        self.s.blit(a,r)
        return r

    def small(self, string, x, y, color=DIM, anchor="left"):
        return self.text(string,x,y,15,color,"title",anchor,2)

    def key(self, label, x, y, c=CREAM):
        a = typeset(label,16,c,"bold",0)
        w = max(34,a.get_width()+20)
        r=pg.Rect(x,y-15,w,31)
        D.rect(self.s,(24,35,41),r,border_radius=7)
        D.rect(self.s,(84,105,111),r,1,border_radius=7)
        self.s.blit(a,a.get_rect(center=r.center))
        return w

    def button(self, kind, x, y, color=CREAM):
        s=self.s
        cx=x+16
        D.circle(s,(32,44,49),(cx,y),16)
        D.circle(s,(85,105,111),(cx,y),16,1)
        if kind=="triangle":
            D.polygon(s,color,[(cx,y-8),(cx-8,y+6),(cx+8,y+6)],2)
        if kind=="square":
            D.rect(s,color,(cx-7,y-7,15,15),2)
        if kind=="cross":
            for a in (-1,1):
                D.line(s,color,(cx-6,y-a*6),(cx+6,y+a*6),2)
        if kind=="circle":
            D.circle(s,color,(cx,y),8,2)
        if kind=="options":
            for a in (-5,0,5):
                D.line(s,color,(cx-7,y+a),(cx+7,y+a),2)
        if kind=="stick":
            self.text("L",cx,y,16,color,"bold","center")
            for a in (-1,1):
                D.lines(s,color,False,[(cx+23*a,y-5),(cx+28*a,y),(cx+23*a,y+5)],2)
            return 45
        return 33

    def hint(self,x,y,usb,shape,keyboard,label,action=None):
        start=x
        if usb:
            x+=self.button(shape,x,y)
        else:
            x+=self.key(keyboard,x,y)
        r=self.text(label,x+10,y,19,CREAM,"plain")
        if action:
            self.hotspots.append((pg.Rect(start-8,y-20,r.right-start+18,41),action))
        return r.right

    def header(self,a,usb):
        s=self.s
        emblem(s,84,52,GOLD)
        self.text("SHEARLINE",125,54,29,CREAM,"title","left",6)
        D.line(s,BORDER,(63,99),(1377,99))
        self.hint(1263,51,usb,"options","Esc","Menu","options")
        D.line(s,BORDER,(1232,37),(1232,65))
        status="DualSense   /   USB" if usb else "Keyboard   /   Connect USB"
        r=self.text(status,1201,51,18,DIM,"plain","right")
        D.circle(s,TEAL if usb else GOLD,(r.left-18,52),5)

    def mechanism(self,g,mode):
        s=self.s
        art=self.art
        num=g.n
        open_amount = clamp((g.turn-.2)/.8)
        s.blit(art["shadow"],(93,170))
        # Moving bolt protrudes from the right end.
        x=round(1264-65*open_amount)
        for dx,c in [(0,(5,10,12)),(-2,(65,77,80)),(-4,(148,158,158)),(-7,(67,84,92))]:
            D.rect(s,c,(1170,344,x-1170+dx,85),border_radius=9)
        for j in range(5,81):
            f=int(57+139*math.exp(-((j-20)/16)**2)+52*math.exp(-((j-76)/3)**2))
            D.line(s,(f-8,f,f+3),(1177,344+j),(x-6,344+j))
        s.blit(art["case"+str(num)],(307,212))
        for i,p in enumerate(g.pins):
            xx=center_x(i,num)
            chosen=g.under_pin and g.index==i and not g.won
            hue=TEAL if p.held else (RED if g.jam_index==i else GOLD if chosen else DIM)
            if chosen and mode!=2:
                D.rect(s,hue,(xx-21,152,42,36),border_radius=9)
                D.polygon(s,hue,[(xx-6,193),(xx+6,193),(xx,199)])
                self.text(str(i+1),xx,170,21,DARK,"title","center")
            elif mode!=2:
                self.text(str(i+1),xx,170,21,hue,"title","center")
                if p.held:
                    D.lines(s,TEAL,False,[(xx-7,193),(xx-2,198),(xx+7,189)],2)
                elif mode==0 and i==g.target:
                    D.circle(s,GOLD,(xx,195),4)
            if mode==2:
                continue
            top=404+round((p.height-.115-p.driver)*110)-81
            low=405+round((p.height-.115-p.lift)*110)+round(16*open_amount)
            s.blit(spring(max(5,top-255)),(xx-32,248))
            s.blit(art["driver"],(xx-26,top))
            s.blit(art["pin"+str(round(p.height*10))],(xx-26,low))
            if p.held or chosen or i==g.jam_index:
                hi="green" if p.held else "red" if i==g.jam_index else "warm"
                s.blit(self.glows[hi],(xx-49,233),special_flags=pg.BLEND_RGB_ADD)
                for side in (-1,1):
                    a=xx+side*35
                    D.line(s,hue,(a,258),(a,462),2)
                    D.line(s,hue,(a,462),(a-side*6,462),2)
                    D.line(s,hue,(a,258),(a-side*6,258),2)
            if p.held:
                D.line(s,TEAL,(xx-32,404),(xx+32,404),3)
                if p.flash:
                    length=round(33+24*(1-p.flash))
                    for dx in (-1,1):
                        for dy in (-1,1):
                            D.aaline(s,CREAM,(xx+dx*length,404+dy*(length-33)),
                                     (xx+dx*(length+10*p.flash),404+dy*(length-33+9*p.flash)))
            elif chosen and mode==0:
                for side in (-1,1):
                    D.polygon(s,hue,[(xx+31*side,398),(xx+31*side,410),(xx+23*side,404)])

        # Slim hook. Its tip stays just under the physical bottom of the key pin.
        x=round(center_x(g.pick,num)*(1-open_amount) + 1200*open_amount)
        raised = min(g.pin.lift, max(0.,g.r-.115)) if g.in_slot else 0.
        tip=round(512-12*clamp(g.r/.115)-110*raised) if not g.won and g.under_pin else 511
        path=[(x-3,tip+2),(x+4,tip+2)]
        for j in range(1,33):
            u=j/32
            path.append((x+4+u*73,tip+2+(521-tip)*(3*u*u-2*u*u*u)))
        hx=1250+round(133*(x-573)/627)
        path.append((hx+27,523))
        for dy,c,width in [(4,(4,8,11),9),(1,(64,78,85),8),(0,(162,176,181),6),(-2,(237,248,248),2)]:
            points=[(round(px),round(py+dy)) for px,py in path]
            D.lines(s,c,False,points,width)
            D.aalines(s,c,False,points)
        # Shaft markings move with the rake and make small depth changes visible.
        for mark in range(x+100,hx+9,32):
            D.line(s,(77,92,96),(mark,521),(mark,525),2)
        s.blit(art["handle"],(hx,495))
        if mode==2:
            s.blit(art["blind"],(478,237))
            for ypos in (265,524):
                for xpos in (518,1145):
                    D.circle(s,(14,19,20),(xpos,ypos),9)
                    D.circle(s,(106,116,114),(xpos,ypos),7)
                    D.line(s,(25,35,38),(xpos-4,ypos+4),(xpos+4,ypos-4),3)
            emblem(s,835,365,(184,165,123))
            self.text("SHEARLINE",835,422,26,(181,171,150),"title","center",7)
        s.blit(art["wheel"],(159,228))
        plug=pg.transform.rotozoom(art["plug"],-71*g.turn,1)
        s.blit(plug,plug.get_rect(center=(335,404)))
        if g.won:
            D.arc(s,TEAL,(153,222,364,364),math.pi*.48,math.pi*(.48+1.97*open_amount),3)
        if g.depth is not None and mode!=2 and not g.won:
            # Rail and contact windows sit directly under their physical pins.
            y=600
            D.line(s,BORDER,(545,y),(1198,y),2)
            for i in range(num):
                xx=center_x(i,num)
                span=round(.32*506/(num-1))
                hue=TEAL if g.pins[i].held else GOLD if not mode and i==g.target else GHOST
                D.line(s,hue,(xx-span,y),(xx+span,y),3)
                D.line(s,hue,(xx,y-4),(xx,y+5),2)
            pos=center_x(min(g.depth*num-.625,num-1),num)
            D.polygon(s,CREAM,[(pos,y-3),(pos-6,y-12),(pos+6,y-12)])
        self.small("CYLINDER  %02d"%g.number,64,142,GOLD)
        self.text(("Practice","Workshop","Master")[g.tier],63,179,34,CREAM,"serif")
        self.small("PINS SET",1376,142,DIM,"right")
        self.text(f"{len(g.stack)} / {num}",1376,180,30,TEAL if g.won else CREAM,"title","right")

    def meter(self,x,y,key,name,value,band,hue,usb):
        s=self.s
        width=323
        kw=self.key(key,x,y,hue)
        self.small(name,x+kw+13,y+2,CREAM)
        self.text(f"{round(value*100)}%",x+width,y+1,19,hue,"mono","right")
        y+=40
        if band:
            lo,hi=band
            a,b=x+round(lo*width),x+round(hi*width)
            D.rect(s,(73,60,41) if hue!=TEAL else (30,68,62),(a,y-8,b-a,28),border_radius=4)
            for edge in (a,b):
                D.line(s,GOLD if hue!=TEAL else TEAL,(edge,y-8),(edge,y+19),2)
        D.rect(s,(49,65,72),(x,y,width,11),border_radius=3)
        if value:
            D.rect(s,hue,(x,y,round(value*width),11),border_radius=3)
        for i in range(1,20):
            z=x+round(width*i/20)
            D.line(s,(15,24,29),(z,y),(z,y+10))
        z=x+round(value*width)
        D.rect(s,CREAM,(z-2,y-5,5,21),border_radius=2)

    def dashboard(self,a,usb):
        g=a.game
        s=self.s
        title,detail,color=instruction(g,a.mode,usb)
        for x,end in [(64,685),(755,1376)]:
            D.line(s,BORDER,(x,624),(end,624))
        for dx in (-12,0,12):
            x=720+dx
            D.polygon(s,GOLD if not dx else BORDER,[(x,620),(x+4,624),(x,628),(x-4,624)])
        self.text(title,720,676,36,color,"serif","center")
        self.text(detail,720,725,20,DIM,"plain","center")
        c1=TEAL if g.sweet else RED if g.tension>g.high else GOLD
        c2=RED if g.jammed else TEAL if g.catch or (g.under_pin and g.pin.held) else GOLD
        band = (g.pin.height,g.over) if not a.mode and g.under_pin and g.index==g.target else None
        self.meter(64,672,"Left stick" if usb else "Space","TENSION",g.tension,(g.low,g.high) if a.mode!=2 else None,c1,usb)
        self.meter(1053,672,"R2" if usb else "Up","LIFT",g.r,band,c2,usb)
        D.line(s,BORDER,(64,783),(1376,783))
        if g.won:
            self.hint(65,823,usb,"cross","Enter","Next lock","cross")
        else:
            if usb:
                self.key("L2",64,823,GOLD)
                self.text("Depth",124,823,19,CREAM)
                if a.mode != 2 and g.depth is not None:
                    self.text(f"{round(100*g.depth)}%",228,824,19,GOLD,"mono","right")
                    if g.in_slot:
                        self.text("In slot",258,823,18,TEAL,"bold")
                    elif g.under_pin:
                        self.text(f"Pin {g.index+1}",258,823,18,DIM)
            else:
                self.hint(65,823,False,"","Left / Right","Move rake")
        self.hint(377,823,usb,"triangle","V",MODES[a.mode]+" view","triangle")
        self.hint(670,823,usb,"square","R","Retry","square")
        self.small("TIME",1234,825,DIM,"right")
        secs=int(g.elapsed)
        self.text(f"{secs//60:02d}  {secs%60:02d}",1376,824,22,CREAM,"mono","right")
        for y in (820,828):
            D.circle(s,GOLD,(1339,y),2)

    def menu(self,a,usb):
        s=self.s
        s.blit(self.shade,(0,0))
        self.hotspots=[]
        D.rect(s,(15,24,30),(397,68,646,728),border_radius=22)
        D.rect(s,(90,99,96),(397,68,646,728),1,border_radius=22)
        self.text("Paused",446,132,39,CREAM,"serif")
        state = "USB  /  HD HAPTICS" if a.audio.dev else "USB" if usb else "KEYBOARD"
        self.small(state,994,136,TEAL if usb else DIM,"right")
        for i,(name,val) in enumerate(a.items()):
            y=210+58*i
            selected = i==a.cursor
            r=pg.Rect(430,y-26,580,52)
            self.hotspots.append((r,("menu",i)))
            if selected:
                D.rect(s,(49,52,48),r,border_radius=8)
                D.rect(s,GOLD,(430,y-16,4,32),border_radius=2)
            self.text(name,451,y,21,GOLD if selected else CREAM,"bold" if selected else "plain")
            if val:
                self.text(("<   "+val+"   >") if selected else val,988,y,19,GOLD if selected else DIM,"plain","right")
        D.line(s,BORDER,(441,699),(999,699))
        self.hint(450,744,usb,"cross","Enter","Select")
        self.hint(789,744,usb,"circle","Esc","Back","options")

    def draw(self,a):
        self.hotspots=[]
        self.s.blit(self.art["bench"],(0,0))
        usb=a.usb
        self.header(a,usb)
        self.mechanism(a.game,a.mode)
        self.dashboard(a,usb)
        if a.paused:
            self.menu(a,usb)
        return self.s
