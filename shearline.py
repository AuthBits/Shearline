"""Shearline. Run with Python 3.12 and pygame 2.5.2 on Windows."""
import os
import sys
import time
from math import hypot
os.environ["PYGAME_HIDE_SUPPORT_PROMPT"] = "1"
os.environ["SDL_JOYSTICK_HIDAPI_PS5"] = "0"
TEST = "--self-test" in sys.argv or "--check-usb" in sys.argv
if TEST:
    os.environ["SDL_VIDEODRIVER"] = "dummy"
    if "--check-usb" not in sys.argv:
        os.environ["SDL_AUDIODRIVER"] = "dummy"

import pygame as pg
from dualsense import Controller, Pad, feedback, report
from feel import Audio
from mechanism import Lock
from view import View, W, H, GOLD, DARK, MODES, STRENGTH, FEEDBACK, emblem

KEYS = {pg.K_ESCAPE:"options", pg.K_RETURN:"cross", pg.K_r:"square",
        pg.K_LEFT:"left", pg.K_RIGHT:"right", pg.K_a:"left", pg.K_d:"right",
        pg.K_v:"triangle", pg.K_UP:"up", pg.K_DOWN:"down", pg.K_F11:"fullscreen"}


def stick_tension(pad):
    # A radial dead zone keeps the resting stick from tensioning the plug.
    radius = min(1., hypot(pad.x,pad.y))
    return max(0., (radius-.11)/.89)


class App:
    def __init__(self, live=True):
        pg.display.init()
        pg.font.init()
        self.running = True
        self.fullscreen = False
        sw, sh = pg.display.get_desktop_sizes()[0]
        scale = min(1., (sw-50)/W, (sh-100)/H)
        self.window_size = (int(W*scale), int(H*scale))
        self.screen = pg.display.set_mode(self.window_size,pg.RESIZABLE)
        pg.display.set_caption("Shearline   /   DualSense   /   v1.1.0")
        icon = pg.Surface((56,56))
        icon.fill(DARK)
        emblem(icon,28,28,GOLD)
        pg.display.set_icon(icon)
        self.view = View()
        self.game = Lock()
        self.audio = Audio()
        self.device = Controller() if live else None
        self.mode = 0
        self.force = 2
        self.paused = False
        self.usb = False
        self.focus = True
        self.cursor = 0
        self.new_level = 0
        self.prev = frozenset()
        self.stick = None
        self.kl = self.kr = 0.
        self.keyboard_depth = None
        self.last_l2 = 0.
        self.frame_area = self.screen.get_rect()
        self.scaled = None

    def items(self):
        return [("Resume",""),("New lock", ("Practice","Workshop","Master")[self.new_level]),
                ("View",MODES[self.mode]),("Trigger resistance",STRENGTH[self.force]),
                ("Grip effects",FEEDBACK[self.audio.mode]),("Sound","On" if self.audio.sound else "Off"),
                ("Fullscreen","On" if self.fullscreen else "Off"),("Quit","")]

    def toggle_fullscreen(self):
        self.fullscreen = not self.fullscreen
        if self.fullscreen:
            self.window_size = self.screen.get_size()
            self.screen=pg.display.set_mode((0,0),pg.FULLSCREEN)
        else:
            self.screen=pg.display.set_mode(self.window_size,pg.RESIZABLE)

    def pause(self, flag):
        self.paused = flag
        self.new_level = self.game.tier
        self.cursor = 0
        if flag:
            self.stick = "await-center"
            if self.device:
                self.device.output()
            self.audio.stop()

    def new(self, number):
        self.audio.stop()
        self.keyboard_depth = None
        self.game = Lock(number)
        self.pause(False)

    def menu(self, delta, choose):
        i = self.cursor
        if i==0 and choose:
            self.pause(False)
        elif i==1:
            if choose:
                self.new(self.new_level+1)
            else:
                self.new_level = (self.new_level+delta)%3
        elif i==2:
            self.mode = (self.mode+delta)%3
        elif i==3:
            self.force = (self.force+delta)%4
        elif i==4:
            self.audio.mode = (self.audio.mode+delta)%3
            self.audio.retry = 0
            self.audio.stop()
        elif i==5:
            self.audio.sound = not self.audio.sound
        elif i==6:
            self.toggle_fullscreen()
        elif i==7 and choose:
            self.running = False

    def action(self, key):
        if key=="fullscreen":
            self.toggle_fullscreen()
        elif key in ("options","pad","circle"):
            self.pause(not self.paused)
        elif self.paused:
            if isinstance(key,tuple):
                self.cursor = key[1]
                self.menu(1,True)
            elif key in ("up","down"):
                self.cursor = (self.cursor+(1 if key=="down" else -1))%len(self.items())
            elif key in ("left","right","cross"):
                self.menu(-1 if key=="left" else 1,key=="cross")
        elif key=="square":
            self.audio.stop()
            self.keyboard_depth = None
            self.game.reset()
        elif key=="cross" and self.game.won:
            self.new(self.game.number+1)
        elif key=="triangle":
            self.mode = (self.mode+1)%3
        elif key in ("left","right"):
            # Keyboard navigation follows the direction of the on-screen shaft.
            if self.usb:
                self.keyboard_depth = self.last_l2
            self.game.move(1 if key=="left" else -1)

    def click(self,pos):
        r = self.frame_area
        if not r.collidepoint(pos):
            return
        p = ((pos[0]-r.left)*W/r.w,(pos[1]-r.top)*H/r.h)
        for bounds, action in self.view.hotspots:
            if bounds.collidepoint(p):
                if action==("menu",1) and p[0]>765:
                    self.cursor = 1
                    self.menu(-1 if p[0]<880 else 1,False)
                else:
                    self.action(action)
                break

    def handle_events(self):
        for event in pg.event.get():
            if event.type==pg.QUIT:
                self.running=False
            elif event.type==pg.WINDOWFOCUSLOST:
                self.focus=False
                self.pause(True)
            elif event.type==pg.WINDOWFOCUSGAINED:
                self.focus=True
            elif event.type==pg.KEYDOWN and self.focus:
                self.action(KEYS.get(event.key))
            elif event.type==pg.MOUSEBUTTONDOWN and event.button==1 and self.focus:
                self.click(event.pos)

    def input(self, pad):
        if self.usb and pad is None:
            self.pause(True)
        self.usb = pad is not None
        if not self.usb:
            self.keyboard_depth = None
        self.audio.connect(self.usb)
        pad = pad or Pad()
        self.last_l2 = pad.l
        pressed = pad.buttons - self.prev
        self.prev = pad.buttons
        direction = self.stick
        if not self.paused or max(abs(pad.x), abs(pad.y)) < .34:
            self.stick = None
        elif self.stick is None:
            if abs(pad.x) > .57 and abs(pad.x) > abs(pad.y):
                self.stick = "left" if pad.x<0 else "right"
            elif abs(pad.y)>.57 and self.paused:
                self.stick = "up" if pad.y<0 else "down"
        if direction is None and self.stick:
            pressed = pressed | {self.stick}
        if not self.paused:
            pressed = pressed - {"left","right","up","down"}
        if self.focus:
            for button in ("options","pad","circle","triangle","square","left","right","up","down","cross"):
                if button in pressed:
                    self.action(button)
                    break
        return pad

    def tick(self,dt,pad):
        pad = self.input(pad)
        if self.paused or not self.focus or not self.running:
            if self.device:
                self.device.output()
            return
        keys = pg.key.get_pressed()
        self.kl = min(.465,self.kl+dt*1.85) if keys[pg.K_SPACE] else max(0,self.kl-dt*2.6)
        self.kr = min(1.,self.kr+dt*.49) if keys[pg.K_UP] or keys[pg.K_w] else max(0,self.kr-dt*3.35)
        if self.keyboard_depth is not None and abs(pad.l-self.keyboard_depth) > .03:
            self.keyboard_depth = None
        depth = pad.l if self.usb and self.keyboard_depth is None else None
        self.game.advance(dt,max(stick_tension(pad),self.kl),max(pad.r,self.kr),depth)
        for event,index in self.game.drain():
            self.audio.play(event,1-index/(self.game.n-1),self.force)
        if self.device and self.usb:
            left,right=self.game.curves(self.force)
            self.device.output(report(feedback(left),feedback(right),self.audio.motors()))

    def paint(self):
        frame=self.view.draw(self)
        dest=self.screen.get_rect()
        self.frame_area=frame.get_rect().fit(dest)
        r=self.frame_area
        if r.size!=dest.size:
            self.screen.fill((5,10,14))
        if r.size!=frame.get_size() and min(r.size)>0:
            if self.scaled is None or self.scaled.get_size()!=r.size:
                self.scaled=pg.Surface(r.size).convert()
            pg.transform.smoothscale(frame,r.size,self.scaled)
            frame=self.scaled
        self.screen.blit(frame,r)
        pg.display.flip()

    def run(self):
        clock=pg.time.Clock()
        while self.running:
            dt=min(.05,clock.tick(120)/1000)
            self.handle_events()
            self.tick(dt,self.device.pad)
            if self.running:
                self.paint()
            if not self.focus:
                pg.time.wait(38)

    def check(self):
        # Exercise the packaged renderer and control path without displaying a window.
        self.handle_events()
        self.focus=True
        self.pause(False)
        if self.device:
            end=time.monotonic()+2.
            while self.device.pad is None and time.monotonic()<end:
                time.sleep(.01)
            if not self.device.pad:
                raise RuntimeError("USB validation failed")
            self.force=1
            for _ in range(18):
                self.tick(.01,self.device.pad)
                self.paint()
                time.sleep(.008)
            if self.device.writes<2 or self.device.reads<10 or not self.audio.dev:
                raise RuntimeError("USB input, output or audio unavailable")
            return
        self.audio.sound=False
        for number in (1,2,3):
            self.new(number)
            self.tick(.01,Pad())
            self.paint()
            for index in self.game.order:
                depth = self.game.pin_depth(index)
                self.tick(.22,Pad(x=.52,l=depth))
                self.tick(.08,Pad(x=.52,l=depth))
                if self.game.index != index or not self.game.aligned:
                    raise RuntimeError("Analog depth validation failed")
                self.tick(.35,Pad(x=.52,l=depth,r=self.game.pin.height+.01))
                self.paint()
                self.tick(.19,Pad(x=.52,l=depth))
            if not self.game.won:
                raise RuntimeError("Lock validation failed")
            self.tick(.4,Pad())
            self.paint()
            self.action("triangle")
        self.action("options")
        self.paint()

    def close(self):
        if self.device:
            self.device.close()
        self.audio.close()
        pg.quit()


if __name__=="__main__":
    app = App(live=not TEST or "--check-usb" in sys.argv)
    try:
        if TEST:
            app.check()
        else:
            app.run()
    finally:
        app.close()
