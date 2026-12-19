"""Regression tests. Runs without a controller or display."""
import os
os.environ.update(SDL_VIDEODRIVER="dummy",SDL_AUDIODRIVER="dummy",PYGAME_HIDE_SUPPORT_PROMPT="1")
import random
import unittest
from array import array
from dualsense import Pad, decode, report, feedback, NEUTRAL, OFF
from mechanism import Lock
from feel import GRIPS, waveform
from shearline import App, pg, stick_tension
from view import instruction, typeset


def stroke(g, left, right, seconds, rate=120):
    n=max(1,round(rate*seconds))
    l,r=g.tension,g.r
    for i in range(1,n+1):
        g.advance(seconds/n,l+(left-l)*i/n,r+(right-r)*i/n)


def seat(g):
    g.advance(.2,.46,0)
    stroke(g,.46,g.pin.height+.02,.4)
    stroke(g,.46,0,.14)


class GameTests(unittest.TestCase):
    def setUp(self):
        self.g=Lock()
        self.g.advance(.012,0,0)
        self.g.advance(.1,.45,0)

    def test_trigger_curve(self):
        g=self.g
        left,bound=g.curves()
        self.assertEqual(tuple(sorted(bound)),bound)
        self.assertGreaterEqual(bound[4],4)
        g.move(1)
        self.assertLess(max(g.curves()[1]),max(bound))
        g.move(-1)
        g.advance(.08,.44,.51)
        self.assertTrue(g.catch)
        self.assertEqual(g.curves()[1],bound)
        self.assertTrue(g.in_slot)
        self.assertGreater(min(g.curves()[0]),max(left))
        g.advance(.15,.44,.53)
        self.assertEqual(g.curves()[1],bound)
        g.advance(.08,.45,0)
        self.assertEqual(g.stack,[0])
        self.assertEqual(g.curves()[0],left)
        self.assertGreater(g.pin.driver,g.pin.lift)

    def test_mistakes(self):
        g=self.g
        for l in (.08,.173,.86,1.):
            g.advance(.1,l,0)
            g.advance(.3,l,.85)
            self.assertFalse(g.stack)
            g.advance(.2,l,0)
        g.move(1)
        g.advance(.45,.47,0)
        g.advance(.3,.47,1)
        self.assertFalse(g.stack)
        g.move(1)
        self.assertEqual(g.index,1)
        g.advance(.25,.45,0)
        g.move(-1)
        seat(g)
        self.assertEqual(g.stack,[0])

    def test_jam_then_ease(self):
        g=self.g
        seat(g)
        g.move(2)
        g.advance(.25,.45,0)
        stroke(g,.45,.99,.2)
        g.advance(.4,.45,1.)
        self.assertTrue(g.jammed)
        self.assertEqual(g.stack,[0])
        g.advance(.15,.45,0)
        self.assertTrue(g.jammed)
        g.advance(.12,.16,0)
        self.assertFalse(g.jammed)
        self.assertEqual(g.stack,[0])
        seat(g)
        self.assertEqual(g.stack,[0,2])

    def test_no_gap_before_during_or_after_click(self):
        for n in (1,2,3):
            for level in (1,2,3):
                g=Lock(n,random.Random(n))
                g.advance(.01,0,0)
                for index in g.order:
                    g.move(index-g.index)
                    g.advance(.22,.46,0)
                    z=round(g.pin.height*10)
                    g.advance(.16,.46,g.pin.height-.01)
                    left, before=g.curves(level)
                    self.assertTrue(all(before[z-1:]))
                    g.advance(.01,.46,g.pin.height+.01)
                    self.assertTrue(g.catch)
                    for age in (.01,.04,.06,.09,.4):
                        g.advance(age,.46,g.pin.height+.06)
                        self.assertEqual(g.curves(level),(left,before))
                        self.assertEqual(before[z-1],before[z])
                        self.assertEqual(before[z],before[z+1])
                    self.assertEqual(g.curves(level)[1],before)
                    stroke(g,.46,0,.24)
                self.assertTrue(g.won)

    def test_every_full_pull_jams_even_on_a_single_frame(self):
        for n in (1,2,3):
            for duration in (.006, .19, 1.4):
                g=Lock(n,random.Random(n))
                g.advance(.02,0,0)
                for idx in g.order:
                    g.move(idx-g.index)
                    g.advance(.2,.46,0)
                    before = g.stack[:]
                    stroke(g,.46,1.,duration)
                    g.advance(.008,.46,0)
                    self.assertTrue(g.jammed)
                    self.assertEqual(g.stack,before)
                    self.assertFalse(g.won)
                    self.assertFalse(g.pin.held)
                    g.advance(.1,.16,0)
                    self.assertFalse(g.jammed)
                    seat(g)
                self.assertTrue(g.won)
                self.assertEqual(g.faults,g.n)

    def test_tolerance_and_no_deadline(self):
        for n in (1,2,3):
            g=Lock(n,random.Random(n))
            g.advance(.02,0,0)
            for idx in g.order:
                g.move(idx-g.index)
                g.advance(.2,.46,0)
                before=g.stack[:]
                g.drain()
                g.advance(.15,.46,g.pin.height-.01)
                self.assertFalse(g.catch)
                g.advance(.01,.46,g.pin.height+.005)
                self.assertTrue(g.catch)
                for offset in (-.01,.01,-.005,.005):
                    g.advance(.02,.46,g.pin.height+offset)
                g.advance(.06,.46,g.over-.005)
                g.advance(2.5,.46,g.over-.005)
                self.assertEqual(g.stack,before)
                self.assertFalse(g.jammed)
                self.assertEqual([name for name,_ in g.drain()].count("click"),1)
                stroke(g,.46,0,.4)
                self.assertTrue(g.pin.held)
            self.assertTrue(g.won)

    def test_too_little_then_too_much(self):
        g=self.g
        stroke(g,.46,.49,.27)
        stroke(g,.46,0,.08)
        self.assertFalse(g.stack)
        self.assertFalse(g.jammed)
        stroke(g,.46,.52,.24)
        self.assertTrue(g.catch)
        stroke(g,.46,g.over+.001,.3)
        self.assertTrue(g.jammed)
        self.assertFalse(g.stack)
        self.assertFalse(g.catch)

    def test_constant_depth_cannot_solve_any_lock(self):
        for seed in range(60):
            g=Lock(1+seed%3,random.Random(seed))
            self.assertGreater(max(p.height for p in g.pins)-min(p.height for p in g.pins),g.margin)

    def test_release_without_tension_cannot_commit(self):
        g=self.g
        g.advance(.15,.46,.53)
        g.advance(.1,0,.53)
        g.advance(.5,0,.53)
        self.assertFalse(g.catch)
        g.advance(.15,.46,0)
        self.assertFalse(g.stack)
        seat(g)
        self.assertEqual(g.stack,[0])

    def test_click_is_one_brief_right_grip_pulse(self):
        self.assertNotIn("touch",GRIPS)
        self.assertEqual(len(GRIPS["click"]),1)
        pcm=array("h",waveform(GRIPS["click"],.94))
        self.assertLess(len(pcm)/(4*48000),.04)
        self.assertFalse(any(pcm[2::4]))
        self.assertGreater(max(pcm[3::4]),7000)
        self.assertLess(max(pcm[3::4]),15000)

    def test_drop_sequence(self):
        g=self.g
        for i in g.order[:3]:
            g.move(i-g.index)
            seat(g)
        self.assertEqual(g.stack,[0,2,1])
        g.drain()
        g.advance(.1,0,0)
        g.advance(.08,.45,0)
        self.assertEqual(len(g.stack),3)
        g.advance(.08,0,0)
        g.advance(.58,0,0)
        self.assertFalse(g.stack)
        self.assertEqual([i for evt,i in g.drain() if evt=="drop"],[1,2,0])

    def test_all_locks(self):
        for i in range(60):
            g=Lock(1+i%3,random.Random(i))
            g.advance(.04,0,0)
            stroke(g,.46,0,.18)
            for idx in g.order:
                g.move(idx-g.index)
                g.advance(.2,.46,0)
                fps=(30,60,90,120,144)[i%5]
                stroke(g,.46,g.pin.height+.065,.24, fps)
                self.assertTrue(g.catch)
                stroke(g,.46,0,.2,fps)
            self.assertGreater(g.won,0)
            self.assertFalse(any(sum(c) for c in g.curves()))
            g.reset()
            self.assertEqual(g.stack,[])
            self.assertEqual(g.elapsed,0)

    def test_chaotic_input(self):
        rng=random.Random(991)
        for number in range(1,5):
            g=Lock(number,rng)
            g.advance(.01,0,0)
            for _ in range(2000):
                if rng.random()<.2:
                    g.move(rng.choice([-1,1]))
                g.advance(.027,rng.choice([0,.46,.75,rng.random()]),rng.choice([0,1,rng.random()]))
                self.assertEqual(g.stack,g.order[:len(g.stack)])
                self.assertEqual(set(g.stack),{i for i,p in enumerate(g.pins) if p.held})
                self.assertFalse(g.catch and g.jammed)
                for curve in g.curves(rng.randrange(4)):
                    self.assertEqual(len(feedback(curve)),11)


class DepthTests(unittest.TestCase):
    def test_radial_stick(self):
        for pad in (Pad(),Pad(x=.07,y=.04),Pad(l=1)):
            self.assertEqual(stick_tension(pad),0)
        for x,y in [(.5,0),(-.5,0),(0,.5),(0,-.5),(.3,.4)]:
            self.assertAlmostEqual(stick_tension(Pad(x=x,y=y)),.39/.89)
        self.assertEqual(stick_tension(Pad(x=1,y=-1)),1.)

    def test_l2_light_during_depth_sweep(self):
        for tier in (1,2,3):
            g=Lock(tier)
            g.advance(.1,0,0,0)
            self.assertFalse(g.under_pin)
            for i in range(256):
                g.advance(.008,0,0,i/255)
                self.assertEqual(g.curves()[0],(1,)*10)
                self.assertFalse(g.in_slot)
                self.assertEqual(g.tension,0.)
            self.assertEqual([i for event,i in g.drain() if event=='move'],list(range(g.n)))
            self.assertEqual(g.index,g.n-1)
            for i in reversed(range(256)):
                g.advance(.008,0,0,i/255)
            self.assertEqual([i for event,i in g.drain() if event=='move'],list(range(g.n-2,-1,-1)))
            self.assertFalse(g.under_pin)

    def test_constant_resistance_in_every_slot(self):
        for tier in (1,2,3):
            for i in range(3+tier):
                g=Lock(tier)
                g.advance(.02,0,0,0)
                d=g.pin_depth(i)
                g.advance(.2,.46,0,d)
                g.advance(.1,.46,0,d)
                self.assertTrue(g.aligned)
                self.assertFalse(g.in_slot)
                self.assertEqual(g.curves()[0],(1,)*10)
                for lift in (.16,.26,.36,.25,.145,.13):
                    g.advance(.05,.46,lift,d)
                    self.assertTrue(g.in_slot)
                    self.assertEqual(g.curves()[0],(6,)*10)
                    self.assertEqual(g.curves(0)[0],(0,)*10)
                    self.assertEqual(g.curves(1)[0],(4,)*10)
                    self.assertEqual(g.curves(3)[0],(8,)*10)
                g.advance(.05,.46,0,d)
                self.assertFalse(g.in_slot)
                self.assertEqual(g.curves()[0],(1,)*10)

    def test_lifting_between_slots_never_stiffens_l2(self):
        g=Lock()
        gap=(g.pin_depth(0)+g.pin_depth(1))*.5
        g.advance(.15,0,0,gap)
        self.assertFalse(g.under_pin)
        g.advance(.2,.46,.6,gap)
        self.assertFalse(g.in_slot)
        self.assertEqual(g.curves()[0],(1,)*10)
        g.advance(.25,.46,.6,g.pin_depth(0))
        self.assertFalse(g.in_slot)
        self.assertFalse(g.catch)
        self.assertFalse(g.stack)

    def test_l2_cannot_move_between_pins_until_clear(self):
        g=Lock()
        g.advance(.05,0,0,g.pin_depth(0))
        g.advance(.15,.46,.3,g.pin_depth(0))
        g.advance(.3,.46,.33,g.pin_depth(2))
        self.assertEqual(g.index,0)
        self.assertTrue(g.in_slot)
        self.assertEqual(g.curves()[0],(6,)*10)
        g.advance(.16,.46,0,g.pin_depth(2))
        g.advance(.15,.46,0,g.pin_depth(2))
        self.assertEqual(g.index,2)
        self.assertFalse(g.in_slot)
        self.assertTrue(g.aligned)
        self.assertEqual(g.curves()[0],(1,)*10)

    def test_jam_does_not_trap_lowered_rake(self):
        g=Lock()
        d=g.pin_depth(0)
        g.advance(.1,0,0,d)
        g.advance(.2,.46,0,d)
        g.advance(.4,.46,.88,d)
        self.assertTrue(g.jammed)
        self.assertTrue(g.in_slot)
        g.advance(.2,.46,0,d)
        g.advance(.25,.46,0,g.pin_depth(1))
        self.assertEqual(g.index,1)
        self.assertEqual(g.jam_index,0)
        self.assertFalse(g.in_slot)
        self.assertEqual(g.curves()[0],(1,)*10)
        g.advance(.2,.16,0,g.pin_depth(1))
        self.assertFalse(g.jammed)

    def test_easing_l2_does_not_drop_pins(self):
        g=Lock()
        d=g.pin_depth(0)
        g.advance(.1,0,0,d)
        g.advance(.1,.46,0,d)
        g.advance(.18,.46,.53,d)
        g.advance(.2,.46,0,d)
        g.advance(.45,.46,0,0)
        self.assertEqual(g.stack,[0])
        g.advance(.02,0,0,0)
        g.advance(.35,0,0,0)
        self.assertFalse(g.stack)


class TransportTests(unittest.TestCase):
    def test_input_packet(self):
        d=bytearray(64)
        d[0:3]=bytes([1,255,127])
        d[5:7]=bytes([102,153])
        d[8:10]=bytes([0x86,0x20])
        p=decode(d)
        self.assertEqual((p.l,p.r,p.x),(.4,.6,1))
        self.assertEqual(p.buttons,{"left","triangle","options"})
        with self.assertRaises(ValueError):
            decode(bytes(78))

    def test_out_packet(self):
        self.assertEqual(len(NEUTRAL),48)
        self.assertEqual(NEUTRAL[:3],bytes([2,12,0]))
        self.assertEqual(NEUTRAL[11:22],OFF)
        self.assertEqual(NEUTRAL[22:33],OFF)
        left=feedback((0,1,2,3,4,5,6,7,8,0))
        right=feedback((8,)*10)
        self.assertEqual(right,bytes.fromhex("21 ff 03 ff ff ff 3f 00 00 00 00"))
        self.assertEqual(left[1:3],bytes([254,1]))
        packet=report(left,right,(50,120))
        self.assertEqual(packet[3:5],bytes([120,50]))
        self.assertEqual(packet[11:22],right)
        self.assertEqual(packet[22:33],left)
        self.assertEqual(feedback((0,)*10),OFF)

    def test_audio_channels(self):
        for layers in GRIPS.values():
            pcm=array("h",waveform(layers,1.07))
            self.assertFalse(any(pcm[0::4]))
            self.assertFalse(any(pcm[1::4]))
            self.assertTrue(any(pcm[2::4]) or any(pcm[3::4]))


class UITests(unittest.TestCase):
    def test_controller(self):
        a=App(False)
        try:
            a.focus=True
            a.tick(.01,Pad())
            a.tick(.1,Pad(x=1))
            self.assertEqual(a.game.tension,1.)
            self.assertFalse(a.game.under_pin)
            self.assertEqual(a.game.index,0)
            a.tick(.2,Pad(y=-.52,l=.4))
            self.assertTrue(a.game.sweet)
            self.assertEqual(a.game.index,1)
            a.tick(.2,Pad(x=-.52,l=.4))
            self.assertEqual(a.game.index,1)
            self.assertTrue(a.game.sweet)
            for button in ("options","down","right","cross"):
                a.tick(.01,Pad(buttons=frozenset({button})))
                a.tick(.01,Pad())
            self.assertEqual(a.game.n,5)
            self.assertFalse(a.paused)
            a.tick(.01,Pad(buttons=frozenset({"triangle"})))
            self.assertEqual(a.mode,1)
            a.tick(.01,None)
            self.assertTrue(a.paused)
            a.paint()
            a.check()
        finally:
            a.close()


if __name__=="__main__":
    unittest.main(verbosity=2)
