"""The lock simulation, in normalized trigger travel. No rendering or I/O."""
from dataclasses import dataclass
import random


def clamp(x, lo=0.0, hi=1.0):
    return max(lo, min(hi, x))


@dataclass
class Pin:
    height: float
    spring: int
    held: bool = False
    lift: float = 0
    driver: float = 0
    flash: float = 0


class Lock:
    def __init__(self, number=1, rng=None):
        rng = rng or random.Random()
        self.number = number
        self.tier = min(2, number - 1)
        self.low = (.22, .28, .33)[self.tier]
        self.high = (.78, .69, .63)[self.tier]
        self.margin = (.17, .14, .11)[self.tier]
        self.n = 4 + self.tier
        self.order = list(range(self.n))
        heights = [5, 7, 4, 6]
        if number == 1:
            self.order = [0, 2, 1, 3]
            springs = [1, 2, 1, 2]
        else:
            heights = [4, 5, 6, 7, rng.choice((4, 5, 6, 7)), rng.choice((4, 5, 6, 7))]
            rng.shuffle(heights)
            rng.shuffle(self.order)
            springs = [rng.randint(1, 2) for _ in range(self.n)]
        self.pins = [Pin(z/10, s) for z, s in zip(heights, springs)]
        self.reset()

    def reset(self):
        for p in self.pins:
            p.held = False
            p.driver = p.lift = p.flash = 0
        self.stack = []
        self.index = 0
        self.pick = 0.
        self.depth = None
        self.under_pin = True
        self.in_slot = False
        self.depth_goal = 0.
        self.tension = self.r = self.elapsed = self.won = 0.
        self.turn = self.loose = 0.
        self.seat_curve = ()
        self.started = self.catch = False
        self.jam_index = None
        self.ready = False
        self.needs_release = False
        self.events = []
        self.message = ""
        self.msg_left = 0.
        self.faults = 0
        self.scrape = 0

    @property
    def pin(self):
        return self.pins[self.index]

    @property
    def jammed(self):
        return self.jam_index is not None

    @property
    def target(self):
        return self.order[len(self.stack)] if len(self.stack) < self.n else -1

    @property
    def sweet(self):
        return self.low <= self.tension <= self.high

    @property
    def bound(self):
        return self.under_pin and self.target == self.index and self.sweet

    @property
    def over(self):
        return min(.96, self.pin.height + self.margin)

    def note(self, name, duration=.8):
        self.message = name
        self.msg_left = duration

    def emit(self, name, pos=None):
        self.events.append((name, self.index if pos is None else pos))

    def drain(self):
        events, self.events = self.events, []
        return events

    def pin_depth(self, idx):
        """L2 travel, from the opening at the right toward the back on the left."""
        return (idx + .625) / self.n

    @property
    def aligned(self):
        return self.under_pin and abs(self.pick-self.index) < .18

    def track_depth(self, depth):
        # During a lift the hook cannot pass through a pin. Resume absolute
        # positioning as soon as R2 clears it, without a second L2 squeeze.
        if self.won or self.catch or self.in_slot:
            return
        if depth is None:
            self.under_pin = True
            self.depth_goal = self.index
            return
        raw = min(self.n-1., depth*self.n - .625)
        near = int(clamp(int(raw+.5), 0, self.n-1))
        # A slightly wider exit band rejects trigger noise at the contact edge.
        staying = self.under_pin and self.index == near
        contact = abs(raw-near) <= (.408 if staying else .32)
        if contact and not staying and self.ready:
            self.emit("move", near)
            self.msg_left = 0.
        self.under_pin = contact
        self.index = near
        self.depth_goal = float(near) if contact else raw

    def move(self, delta):
        if self.won or not self.ready:
            return
        if self.r > .12 or self.catch:
            if not self.jammed:
                self.note("lower")
            self.emit("stop")
            return
        new = int(clamp(self.index + delta, 0, self.n - 1))
        if new == self.index:
            self.emit("stop")
            return
        self.index = new
        self.under_pin = True
        self.depth_goal = float(new)
        self.msg_left = 0
        self.emit("move")

    def advance(self, dt, tension, right, depth=None):
        # Interpolate all three independent inputs so fast sweeps still cross
        # the contact points in order. Keyboard uses discrete depth steps.
        tension, right = clamp(tension), clamp(right)
        if depth is not None:
            depth = clamp(depth)
        start = self.depth if self.depth is not None else depth
        a, b = self.tension, self.r
        span = 0. if depth is None else abs(depth-start)
        steps = max(1, int(dt/.006)+1, int(max(abs(a-tension), abs(b-right), span)*40))
        for i in range(1, steps+1):
            v = i/steps
            self.depth = None if depth is None else start+(depth-start)*v
            self.step(dt/steps, a+(tension-a)*v, b+(right-b)*v)

    def step(self, dt, tension, right):
        was, prev, prev_tension = self.sweet, self.r, self.tension
        self.track_depth(self.depth)
        self.tension, self.r = tension, right
        self.msg_left = max(0, self.msg_left-dt)
        self.scrape = max(0, self.scrape-dt)
        self.pick += (self.depth_goal-self.pick)*min(1, dt*48)
        # Sliding under a pin and actually entering its slot are distinct.
        # Use a narrow release deadband to keep noisy readings from chattering.
        if right < .12 or self.won:
            self.in_slot = False
        elif self.ready and prev < .14 <= right:
            self.in_slot = self.aligned
            if self.in_slot:
                self.emit("touch" if not self.pin.held else "hollow")
            else:
                self.needs_release = True
        if self.won:
            self.won += dt
        elif not self.ready:
            self.ready = tension < .1 and right < .1
        else:
            self.started |= max(tension, right, self.depth or 0.) > .12
            if self.started:
                self.elapsed += dt
            if not was and self.sweet and self.scrape == 0:
                self.emit("tension")
                self.scrape = .18
            if prev_tension <= self.high < tension and self.scrape == 0:
                self.emit("tight")
                self.scrape = .15
            if right < .115:
                self.needs_release = False
            if self.jammed and tension < self.low - .035 and right < .12:
                self.emit("drop", self.jam_index)
                self.jam_index = None
                self.note("clear")
                self.loose = 0
            # A little slack can clear just the jam. Full slack loses held pins.
            if tension < .105 and (self.stack or self.catch) and not self.jammed:
                self.loose += dt
                if self.loose >= (.22 if self.tier == 0 else .14):
                    idx = self.index if self.catch else self.stack.pop()
                    self.pins[idx].held = False
                    self.emit("drop", idx)
                    self.note("dropped", 1.2)
                    self.loose = (.22 if self.tier == 0 else .14) - .085
                    self.catch = False
                    self.needs_release = True
            else:
                self.loose = 0.

            pin = self.pin
            if self.catch:
                # The click marks entry into the window. Travel beyond its far
                # edge jams immediately, even on a fast single stroke. Only a
                # clean release commits the pin, with no time limit to react.
                if right >= self.over:
                    self.catch = False
                    self.jam_index = self.index
                    self.faults += 1
                    self.emit("jam")
                elif right < .12:
                    self.catch = False
                    if tension >= .105:
                        self.stack.append(self.index)
                        pin.held = True
                        pin.flash = 1.
                        self.note("set", .65)
                    else:
                        self.emit("drop")
                        self.note("dropped", 1.2)
            elif not self.jammed and self.in_slot:
                if not pin.held and prev < pin.height <= right and not self.needs_release:
                    if self.bound and self.aligned:
                        self.seat_curve = self.binding_curve()
                        self.catch = True
                        self.emit("click")
                    else:
                        self.needs_release = True
                        self.note("spring")
                        if self.sweet:
                            self.emit("spring")
                if right >= .16 and prev < .16 and self.sweet and not pin.held:
                    if self.index != self.target:
                        self.note("spring", .65)
            elif right < .12 <= prev and self.aligned and not pin.held and not self.jammed:
                self.emit("return")
            if len(self.stack) == self.n and not self.catch and tension >= .105:
                self.won = .001
                self.emit("open")

        target_turn = (1 if self.won else .105*tension + .027*len(self.stack))
        self.turn += (target_turn-self.turn)*min(1, dt*(8 if self.won else 22))
        for i, p in enumerate(self.pins):
            # The upper driver stays behind while the lower pin follows the pick down.
            selected = i == self.index and self.aligned
            lift = max(0., right-.115) if selected and self.in_slot else 0.
            seat = p.height-.115
            aligned = p.held or (selected and self.catch)
            if aligned:
                lift = min(lift, seat)
            if i == self.jam_index:
                lift = max(lift, seat+.12)
            if tension > self.high and not p.held and not self.jammed:
                lift = min(lift, seat*.82)
            p.lift += (lift-p.lift)*min(1, dt*53)
            driver = max(seat if aligned else 0., p.lift)
            p.driver += (driver-p.driver)*min(1, dt*75)
            p.flash = max(0, p.flash - dt*2.5)

    def binding_curve(self):
        # No force transition across the target. One continuous spring curve
        # spans the usable stroke, with a plateau around the click.
        z = round(self.pin.height*10)
        base = self.pin.spring + 2 + int(self.tension > .53)
        return tuple(0 if i == 0 else min(7, base + int(i >= z-2) + int(i >= z+2))
                     for i in range(10))

    def curves(self, strength=2):
        """Generate spatial resistance profiles before the finger reaches the wall."""
        off = (0,)*10
        if self.won or not self.ready or strength == 0:
            return off, off
        pin = self.pin
        # Just two L2 forces at every position. Changing lift height, selected
        # pin or stick tension cannot modulate the insertion resistance.
        left = (6 if self.in_slot else 1,) * 10
        z = round(pin.height*10)
        if not self.under_pin:
            right = [0, 1, 2, 3, 4, 5, 5, 5, 5, 5]
        elif self.jammed:
            right = [0, 2, 4, 5, 6, 7, 7, 7, 7, 7]
        elif self.catch:
            right = self.seat_curve
        elif pin.held:
            right = [0 if i < z else 4 for i in range(10)]
        elif self.tension > self.high:
            right = [0, 2, 4, 6, 7, 7, 8, 8, 8, 8]
        else:
            right = [0] + [min(4, pin.spring + i//4) for i in range(1, 10)]
            if self.bound and not self.needs_release:
                right = self.binding_curve()
        def scale(curve):
            return tuple(max(1, min(8, round(f*(0, .62, 1., 1.27)[strength])))
                         if f else 0 for f in curve)
        return scale(left), scale(right)
