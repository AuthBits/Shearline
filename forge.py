"""Bake original, procedurally lit metallic parts for the game. Build-time only."""
import math
import os
from pathlib import Path
os.environ["SDL_VIDEODRIVER"] = "dummy"
import pygame as pg
import numpy as np

pg.display.init()
pg.display.set_mode((1, 1))
pg.font.init()
OUT = Path(__file__).resolve().parent / "parts"
OUT.mkdir(exist_ok=True)
W, H = 1440, 864
rng = np.random.default_rng(6842)
D = pg.draw
pi = math.pi


def save(img, name):
    pg.image.save(img, OUT / (name + ".png"))


def grid(w, h):
    return np.meshgrid(np.arange(w, dtype='f'), np.arange(h, dtype='f'), indexing="ij")


def surface(arr, alpha=None):
    out = pg.surfarray.make_surface(np.clip(arr, 0, 255).astype("uint8"))
    if alpha is not None:
        out = out.convert_alpha()
        pg.surfarray.pixels_alpha(out)[:] = np.clip(alpha, 0, 255).astype("uint8")
    return out


def colour(v, gold=1.):
    cold = v[..., None] * np.array([.84, .935, 1.0])
    warm = v[..., None] * np.array([1.15, .826, .434]) + np.maximum(0., v[..., None]-185) * np.array([.06, .39, 1.01])
    return cold*(1-gold) + warm*gold


def glint(z, center, width):
    return np.exp(-((z-center)/width)**2)


def bg():
    x,y = grid(W,H)
    dist = ((x-710)/775)**2+((y-370)/420)**2
    light = np.exp(-dist*1.8)
    lit = np.exp(-((x+.85*y-780)/560)**2)*np.exp(-(y/520)**2)
    noise = rng.normal(0,1.28,x.shape) + rng.normal(0, .34, (1,H))
    bg = (np.array([8,14,19]) + light[...,None]*[18,26,27]+lit[...,None]*[8,11,11]+noise[...,None])
    gridlines = np.maximum((x%40==0), (y%40==0))*(y>92)*(y<625)
    bg += gridlines[...,None]*np.exp(-dist[...,None]*.75)*[6,8,9]
    s=surface(bg)
    for i in range(80,1410,160):
        for j in range(160,625,160):
            D.line(s,(45,57,62),(i-3,j),(i+3,j))
            D.line(s,(45,57,62),(i,j-3),(i,j+3))
    save(s, "bench")


def rect_distance(x,y,w,h,r):
    dx=abs(x-(w-1)/2)-(w/2-r)
    dy=abs(y-(h-1)/2)-(h/2-r)
    return r-(np.hypot(np.maximum(0,dx),np.maximum(0,dy))+np.minimum(0,np.maximum(dx,dy)))


def block(w,h,r,brass=1,base=153, bevel=6, inner=False):
    x,y=grid(w,h)
    dist=rect_distance(x,y,w,h,r)
    dx,dy=np.gradient(dist)
    incident=(dx*.5+dy*.83)
    b=bevel
    val=base*(.80+.24*glint(x+.74*y,w*.44,w*.46)+.12*np.cos(x/w*15+y/h*.9)-.27*y/h)
    val+=rng.normal(0,4,x.shape)+rng.normal(0,3,(1,h))
    val+=glint(dist,b+1,1)*(-28) + glint(dist,b+2.3,.5)*17
    rim=np.where(dist<1, 45+incident*32, 126+incident*120+glint(dist,2,.56)*52-24*glint(dist,b-1,.54))
    val=np.where(dist<b,rim,val)
    if inner:
        val=np.where(dist<b,122-incident*100,val*(.71+.29*np.minimum(1.,(dist-b)/13)))
    return surface(colour(val,brass),dist*255)


def screw(size,ang):
    x,y=grid(size,size)
    x=(x+.5)*2/size-1
    y=(y+.5)*2/size-1
    r=np.hypot(x,y)
    t=np.arctan2(y,x)
    c=np.cos(t+2.25)
    val=40-28*c
    val=np.where(r<.88,10,val)
    val=np.where(r<.76,88+63*c,val)
    val=np.where(r<.63,106+52*np.sin(2*t+.2)+32*c,val)
    f=x*math.cos(ang)+y*math.sin(ang)
    val=np.where((abs(f)<.1)&(r<.72),11,val)
    val=np.where((abs(f+.12)<.04)&(r<.68),190,val)
    return surface(colour(val,.4), (1-r)*size*128)


def inset(s,xy,sz,ang):
    s.blit(screw(sz,ang),(xy[0]-sz//2,xy[1]-sz//2))


def face():
    # Axially machined annular surfaces with different metal finishes.
    w=704
    x,y=grid(w,w)
    x=(x+.5)/2-176
    y=(y+.5)/2-176
    r=np.hypot(x,y)
    t=np.arctan2(y,x)
    c=np.cos(t+2.15)
    grain=rng.normal(0,3.7,x.shape)+np.sin(r*4.9)*2.5
    base=np.zeros_like(x)
    gold=np.zeros_like(x)
    for rad,mean,lit,shine,brass in [
        (175,22,11,8,.2),(173,91,62,22,.18),(170,39,13,15,.16),
        (166,28,12,8,0),(164,72,-56,21,.25),(161,15,5,5,0),
        (158,100,83,55,.98),(154,166,46,62,.94),(147,63,-41,11,.95),
        (144,28,-9,4,.9),(142,108,84,47,.87),(139,113,28,26,.87),
        (136,42,-22,7,.89),(134,85,-70,41,.94),(131,18,5,8,.2),
        (128,66,43,34,.17),(125,34,12,9,.09),(106,17,5,8,.2),
        (104,91,-73,35,.5),(101,12,3,4,.1),(98,126,94,56,1.),
        (94,141,29,54,.9),(91,61,-57,27,.99),(89,140,28,50,.94),
        (83,82,-43,18,.98),(82,154,69,61,1.),(79,138,33,46,1.)]:
        gl=1.1*np.cos(2*t+rad*.025)**5+.45*np.sin(4*t+rad*.011)
        layer=mean+lit*c+shine*gl
        if rad==79:
            layer=mean + 41*glint(x+.21*y,-19,46)-.33*y+17*np.sin(x/16)+rng.normal(0,4,(1,w))
        base=np.where(r<rad,layer,base)
        gold=np.where(r<rad,brass,gold)
    s=surface(colour(base+grain,gold[...,None]),(175-r)*510)
    def pt(a,rad):
        return (round(352+2*math.cos(a)*rad),round(352+2*math.sin(a)*rad))
    for i in range(96):
        a=i*pi/48
        major = i%8==0
        D.line(s,(211,184,135) if major else (131,146,145),pt(a,109 if major else 115),pt(a,122),4 if major else 2)
    for i in range(4):
        a=pi/4+i*pi/2
        inset(s,pt(a,150),34,a-.3)
    for i in (-1,1):
        D.circle(s,(57,33,18),(352+i*123,352),7)
        D.circle(s,(212,171,95),(352+i*123,354),4)
    D.polygon(s,(255,222,143),[(352,140),(341,123),(363,123)])
    save(pg.transform.smoothscale(s,(352,352)), "wheel")


def keyway():
    s=pg.Surface((920,920),pg.SRCALPHA)
    # Tool sits in a recessed keyway and rotates with the plug.
    def pts(points, dx=0,dy=0):
        return [(round(460+(x+dx)*2),round(460+(y+dy)*2)) for x,y in points]
    path=[(-13,47),(-13,21),(-21,16),(-21,2),(-11,-4),(-11,-12),(-18,-16),
          (-18,-39),(-12,-48),(10,-48),(17,-42),(17,-24),(7,-19),(7,-8),(18,-2),
          (18,13),(10,18),(10,29),(16,34),(16,47)]
    for dx,dy,c in [(0,2,(241,201,126)),(-1,-2,(87,52,23)),(0,0,(46,28,16)),(1,1,(10,13,14))]:
        D.polygon(s,c,pts(path,dx,dy))
    D.polygon(s,(41,22,10),pts([(0,-87),(-6,-73),(6,-73)]))
    D.polygon(s,(255,232,177),pts([(0,-84),(-4,-75),(4,-75)]))
    # Satin steel tension arm.
    path=[(8,29),(8,43),(-9,43),(-180,111),(-189,110),(-193,100),(-14,29)]
    for dx,dy,c in [(0,5,(0,0,0,103)),(0,2,(43,54,57)),(0,0,(165,179,182))]:
        D.polygon(s,c,pts(path,dx,dy))
    D.lines(s,(239,247,245),False,pts([(-192,101),(-14,30),(6,30)]),3)
    D.lines(s,(81,97,106),False,pts([(-187,108),(-13,39),(7,39)]),5)
    for i in range(14):
        D.line(s,(68,78,80),*pts([(-181+i*4,98-i*1.6),(-177+i*4,107-i*1.6)]),3)
    save(pg.transform.smoothscale(s,(460,460)),"plug")


def case(n):
    # All coordinates here are local to the case (origin 307,212).
    s=pg.Surface((928,370),pg.SRCALPHA)
    s.blit(block(909,367,37,.12,83,8),(0,0))
    s.blit(block(885,345,29,.94,187,7),(11,10))
    s.blit(block(861,321,19,.8,95,4,True),(22,22))
    s.blit(block(853,313,15,.88,170,3),(26,26))
    # Keyway cavity
    s.blit(block(812,71,10,.19,26,5,True),(80,261))
    s.blit(block(34,126,6,.21,95,4),(884,206))
    for y in (45,301):
        inset(s,(867,y),26,y*.02)
    for x in range(100,850,16):
        D.line(s,(90,60,31),(x,340),(x+9,340))
    for i in range(n):
        x=round(266 + i*506/(n-1))
        s.blit(block(82,263,11,.86,67,4,True),(x-41,22))
        s.blit(block(72,256,7,.27,26,3,True),(x-36,29))
        s.blit(block(66,13,4,.32,102,3),(x-33,27))
        for j in range(6):
            D.line(s,(65,65,59),(x-21+8*j,31),(x-21+8*j,36))
        for j in (-1,1):
            sd= (242,194,110) if j>0 else (66,46,23)
            D.line(s,sd,(x+j*42,44),(x+j*42,256))
    # Plug/shell interface, machined edge
    for i,c in enumerate([(77,49,22),(239,194,110),(28,21,17),(14,16,13),(41,28,14),(244,188,108),(91,58,26)]):
        D.line(s,c,(100,189+i),(884,189+i))
    # Ambient occlusion at the join with the round housing.
    x,y=grid(228,370)
    shadow=surface(np.zeros((228,370,3)),170*np.exp(-np.maximum(0,np.hypot(x-28,y-192)-170)/13))
    s.blit(shadow,(0,0))
    save(s, "case"+str(n))


def cylinder(w,h,brass,rounded):
    x,y=grid(w,h)
    u=x/(w-1)
    edge=np.maximum(0,abs(x-(w-1)*.5)-(4 if rounded else 30))
    depth=h-1-y-edge*(.78 if rounded else 0)
    val=np.interp(u,[0,.035,.08,.19,.23,.38,.53,.68,.83,.88,.94,1],
                  [34,113,162,228,250,192,156,109,73,84,149,36])
    val+=rng.normal(0,2,x.shape)+rng.normal(0,2,(1,h))
    val+=-32*glint(y,0,3) -38*glint(depth,1,2)+13*glint(y,4,3)
    if not rounded:
        for v in [9,14,h-10]:
            val+=-68*glint(y,v,.8)+34*glint(y,v+1.1,.6)
    else:
        val+=-30*glint(y,6,.7)+31*glint(y,7,.65)
        val+=-38*glint(depth,12,9)
    alpha=255*np.minimum(rect_distance(x,y,w,h,4),depth+1)
    return surface(colour(val,brass),alpha)


def tools():
    save(cylinder(53,80,.1,False),"driver")
    for z in range(4,8):
        save(cylinder(53,round(500-405-110*(z*.1-.115)),.97,True),"pin"+str(z))
    s=pg.Surface((310,57),pg.SRCALPHA)
    s.blit(block(268,44,14,.12,70,6),(40,6))
    for i in range(33):
        x=67+6*i
        D.line(s,(20,29,34),(x,13),(x-7,41),2)
        D.line(s,(90,99,99),(x+2,13),(x-5,41),1)
    s.blit(block(28,32,5,.22,167,5),(10,12))
    s.blit(block(22,44,5,.88,168,4),(31,6))
    save(s,"handle")
    save(block(696,316,17,.25,75,7),"blind")
    for name,c in [("warm",(132,83,29)),("green",(30,124,102)),("red",(160,46,27))]:
        x,y=grid(300,300)
        f=np.exp(-(((x-150)/73)**2+((y-150)/73)**2))
        save(surface(f[...,None]*c),name)
    x,y=grid(1200,540)
    dist=np.maximum(0,-rect_distance(x-213,y-55,895,360,38))
    disk=np.maximum(0,np.hypot(x-245,y-252)-168)
    save(surface(np.zeros((1200,540,3)),193*np.exp(-(np.minimum(dist,disk)/36)**1.35)),"shadow")


if __name__=="__main__":
    bg()
    face()
    keyway()
    for n in (4,5,6):
        case(n)
    tools()
