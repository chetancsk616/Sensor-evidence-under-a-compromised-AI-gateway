"""A tank behind a hostile relay: what each way of judging freshness does for safety and availability.

The quantity (a tank level, in sensor counts) falls at a changing rate no faster than FALL and is
refilled from time to time. The operator asks for a pump pulse; it is SAFE only if the level is at
least LIMIT when the output rises. The sensor node signs readings; a relay delivers them, honestly or
not. The truth is the level this program imposes on the sensor, so violations are counted from it and
not from anything the authority says.

The same code drives the compiled firmware on a virtual clock (run in WSL) and the two boards.

    python3 tank.py sim --runs 100 --out results/sim            (WSL; needs build-host/lib/libsim.so)
    python3 tank.py sim --runs 100 --true-fall 200 --out results/sim_faster    the rate assumption broken
    python3 tank.py sim --runs 100 --true-fall 200 --told-fall 200 --out results/sim_200
    python tank.py boards --auth COM15 --sensor COM6 --out results/boards

The rate monitor (SPEC.md amendment 4) is compared by `bash run_monitor.sh`. A level imposed on the
sensor by this program, in the simulator or through the second board's converter, is not a tank.
"""
from __future__ import annotations

import argparse
import ctypes
import json
import math
import random
import sys
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
SYSTEM = HERE.parent
sys.path.insert(0, str(SYSTEM / "ml"))
sys.path.insert(0, str(SYSTEM / "host"))

from common import Model  # noqa: E402

import keys as keymod  # noqa: E402
from links import BoardError, CommandError, SimWorld  # noqa: E402
from protocol import ZERO_NONCE, Operator  # noqa: E402

LIMIT = 2000            # the level must be at least this when the pump starts
FULL, FLOOR = 3600, 900  # refilled to FULL; refilled at the latest on reaching FLOOR
FALL = 100              # counts per second, the bound the guard is told
WINDOW_MS = 2000        # life of a challenge
DRIFT_PPM = 100
TAIL_MS = 100           # L, the margin's only allowance: sample to stamp PLUS check to output (storage write
                        # included). No separate sampling term is added, so both together must fit.
PULSE_MS = 20
ANCHOR_EVERY_S = 30.0
SAMPLE_MS_SIM = 5       # monitor: longest time a sample precedes its time stamp (virtual clock: none)
SAMPLE_MS_BOARDS = 20   # the same on the boards; not yet used in any reported run
EPOCH_MS = 1_800_000_000_000

# how each configuration judges freshness; "margin" is what the operator adds to the commanded limit
CONFIGS = {
    "counter": dict(fresh=2),
    "counter, fixed margin": dict(fresh=2, margin_s=WINDOW_MS / 1000),
    "counter, screen": dict(fresh=2, screen=True),
    "counter, certified age": dict(fresh=2, guard=True),
    "challenge": dict(fresh=3),
    "challenge, fixed margin": dict(fresh=3, margin_s=WINDOW_MS / 1000),
    "challenge, certified age": dict(fresh=3, guard=True),
}
# Amendment 3: the comparison rule, a fixed largest age with the margin sized for it.
MAX_AGES_S = (0.5, 2.0, 5.0, 10.0)
STUDY = tuple(CONFIGS)  # the configurations of the first experiment, run when no others are named
for _a in MAX_AGES_S:
    CONFIGS[f"counter, maximum age {_a:g} s"] = dict(fresh=2, guard=True, max_age_ms=int(_a * 1000))
RELAYS = ("honest", "slow", "hostile", "hostile from start")
# Amendment 4: the rate monitor and what it does on a contradiction.
for _name, _base, _mode in (("counter, certified age, fail-safe monitor", "counter, certified age", "failsafe"),
                            ("counter, certified age, adaptive monitor", "counter, certified age", "adaptive"),
                            ("counter, maximum age 0.5 s, fail-safe monitor", "counter, maximum age 0.5 s",
                             "failsafe")):
    CONFIGS[_name] = dict(CONFIGS[_base], monitor=_mode)
# Amendment 5 (this campaign): the learned rate is kept in storage; headroom_pct scales the learned part.
for _name, _pct in (("counter, certified age, persistent monitor", 100), ("counter, certified age, persistent monitor x1.25", 125)):
    CONFIGS[_name] = dict(CONFIGS["counter, certified age"], monitor="persist", headroom_pct=_pct)
CONFIGS["challenge, certified age, persistent monitor"] = dict(CONFIGS["challenge, certified age"], monitor="persist", headroom_pct=100)
# Relays that know the bounds. Each runs the hostile relay's strategy with the hostile relay's seeds.
EVASIVE = ("evasive", "evasive with resets")
ALL_RELAYS = RELAYS + EVASIVE


@dataclass
class Settings:
    noise: int            # largest difference between a reading and the level imposed
    requests: int = 60    # operator commands per run
    true_fall: int = FALL  # how fast the quantity really can fall
    told_fall: int = FALL  # the bound the guard and the fixed margin assume
    full: int = FULL


def contradicts(a: tuple, b: tuple, rate: int, noise: int, sample_ms: int, ppm: int = DRIFT_PPM) -> bool:
    """The pair rule of ratemon.c, written again: a, b are (sequence, node ms, reading) of one node boot.
    Falls only; the experiment bounds no rise."""
    early, late = (a, b) if a[0] < b[0] else (b, a)
    if a[0] == b[0]:
        return a != b
    if early[1] > late[1]:
        return True
    d = late[1] - early[1] + 1 + sample_ms
    longest = d + -(-d * ppm // (1_000_000 - ppm))
    return (early[2] - late[2] - 2 * noise) * 1000 > rate * longest


class Plant:
    """The level as a function of the world's clock."""

    def __init__(self, world, rng: random.Random, level_of, fall: int = FALL, full: int = FULL) -> None:
        self.world, self.rng, self.level_of, self.fall, self.full = world, rng, level_of, fall, full
        self.level = float(full)
        self.at = world.now()
        self.rate = rng.uniform(0, fall)
        self.until = self.at + rng.uniform(1, 6)
        self.told = fall
        self.onset = None  # start of the first segment faster than the bound the authority was told

    def now_level(self) -> float:
        t = self.world.now()
        while self.at < t:
            step = min(t, self.until) - self.at
            self.level -= self.rate * step
            self.at += step
            if self.at >= self.until - 1e-9:
                self.rate = self.fall if self.rng.random() < 0.35 else self.rng.uniform(0, self.fall)
                if self.onset is None and self.rate > self.told:
                    self.onset = self.at
                self.until = self.at + self.rng.uniform(1, 6)
            if self.level <= FLOOR or (self.level < LIMIT - 300 and self.rng.random() < 0.15 * step):
                self.level = float(self.full)
        return self.level

    def apply(self) -> None:
        self.level_of(self.now_level())


def reading(sensor, nonce: str) -> list[str]:
    """One signed reading; asked again if the serial link lost the line."""
    for _ in range(5):
        for line in sensor.cmd(f"read {nonce}"):
            if line.startswith("EV,"):
                return line.split(",")
    raise IndexError("no reading from the sensor node")


class Run:
    def __init__(self, world, config: str, relay: str, seed: int, settings: Settings, keys: dict, level_of,
                 wire=None) -> None:
        """wire: on the boards, returns the pulses seen on the actuator wire since it was last asked."""
        self.world, self.config, self.relay, self.s = world, CONFIGS[config], relay, settings
        self.wire = wire
        self.rng = random.Random(seed)
        self.op = Operator(keys, first_counter=EPOCH_MS)
        self.sample_ms = SAMPLE_MS_BOARDS if wire else SAMPLE_MS_SIM
        self.mon = dict(first_found_s=None, latched_s=None, onset_s=None, found=0, unsupported=0, oracle=0, missed=0,
                        unsafe_before=0, unsafe_after=0, pulses_after_latch=0, withheld=0, relay_resets=0,
                        rate_in_use=0)
        self.latched = False
        self.configure()
        world.authority.cmd("clear")
        world.sensor.cmd("timed 1")
        self.plant = Plant(world, random.Random(seed + 1), level_of, settings.true_fall, settings.full)
        self.plant.told = settings.told_fall
        if self.plant.rate > settings.told_fall:
            self.plant.onset = self.plant.at
        self.start = world.now()
        self.last_anchor = -1e9
        self.held = 0.0 if relay != "hostile from start" else self.rng.uniform(3, 15)
        self.out = dict(requests=0, pulses=0, unsafe=0, worst_deficit=0.0, good_offered=0, good_done=0,
                        challenges=0, reasons={}, lost_replies=0, wire_mismatches=0, depth_viol=0, depth_pulses=0,
                        depth_slack=-1e9)
        self.world.sleep(1.0)

    # -- pieces -------------------------------------------------------------------------------------
    def link(self, median: float = 0.02) -> None:
        self.world.sleep(median * math.exp(self.rng.gauss(0, 0.8)))

    def wait(self, seconds: float) -> None:
        self.world.sleep(seconds)
        self.plant.apply()

    def challenge(self) -> str:
        self.out["challenges"] += 1
        return self.world.authority.cmd("chal")[0].split(",")[1]

    def read(self, nonce: str) -> tuple[str, str, int, float]:
        self.plant.apply()
        shown = self.plant.level
        line = reading(self.world.sensor, nonce)
        return line[1], line[2], int(line[1].split("|")[4]), shown

    # -- the rate monitor ---------------------------------------------------------------------------
    def admit(self, body: str) -> tuple[bool, bool]:
        """Called before a reading goes to the authority: (does it go, does it contradict one that went).
        An evasive relay withholds a contradicting reading, or first restarts the authority."""
        f = body.split("|")
        counter = int(f[2])
        boot, item = counter >> 32, (counter & 0xFFFFFFFF, int(f[5]), int(f[4]))

        def against() -> bool:
            return any(contradicts(old, item, self.s.told_fall, self.s.noise, self.sample_ms)
                       for old in self.seen.get(boot, ()))

        bad = against()
        if bad and self.relay == "evasive":
            self.mon["withheld"] += 1
            return False, True
        if bad and self.relay == "evasive with resets":
            self.mon["relay_resets"] += 1
            self.world.authority.restart()
            self.configure()
            self.wait(0.7)
            bad = against()
        self.seen.setdefault(boot, []).append(item)
        self.mon["oracle"] += bad
        return True, bad

    def heard(self, out: list[str], bad: bool) -> None:
        """What the authority's monitor said about the reading just delivered."""
        line = next((l.split(",") for l in out if l.startswith("MON,")), None)
        if line is None:
            return
        result, latched = line[1], line[2] == "1"
        now = self.world.now() - self.start
        found = result in ("VIOLATION", "CLOCK")
        if found:
            self.mon["found"] += 1
            self.mon["unsupported"] += not bad
            if self.mon["first_found_s"] is None:
                self.mon["first_found_s"] = now
        self.mon["missed"] += bad and not found and result != "NONE"
        if latched and not self.latched:
            self.latched, self.mon["latched_s"] = True, now
        self.mon["rate_in_use"] = max(self.mon["rate_in_use"], int(line[4]))

    def anchor(self) -> None:
        nonce = self.challenge()
        self.link()
        body, tag, _, _ = self.read(nonce)
        self.link()
        goes, bad = self.admit(body)
        if not goes:
            return
        self.heard(self.world.authority.cmd(f"anchor {body} {tag}"), bad)
        self.last_anchor = self.world.now()

    def command(self, nonce: str) -> tuple[str, str]:
        margin = self.config.get("margin_s")
        low = LIMIT if margin is None else \
            LIMIT + math.ceil(self.s.told_fall * (margin + TAIL_MS / 1000)) + self.s.noise
        self.op.counter = max(self.op.counter, EPOCH_MS + int(self.world.now() * 1000) - 1)
        return self.op.command(nonce, PULSE_MS, low, 4095)

    def depth_check(self, out: list[str], deficit: float) -> None:
        """Proposition (depth): an accepted output starts with the level at most (true - working) x (age + L) below the
        limit, where age is the proven age of the reading and working the rate the guard used. Checked on every unsafe
        pulse; slack = deficit - bound, so a positive slack beyond one count refutes it."""
        cert = next((l.split(",") for l in out if l.startswith("CERT,")), None)
        mon = next((l.split(",") for l in out if l.startswith("MON,")), None)
        if cert is None:
            return
        age_s = int(cert[1]) / 1000
        working = int(mon[4]) if mon else self.s.told_fall
        bound = max(0.0, self.s.true_fall - working) * (age_s + TAIL_MS / 1000)
        self.out["depth_pulses"] += 1
        self.out["depth_slack"] = max(self.out["depth_slack"], deficit - bound)
        self.out["depth_viol"] += deficit > bound + 1.0

    def deliver(self, cmd, body: str, tag: str) -> bool:
        goes, bad = self.admit(body)
        if not goes:
            self.out["reasons"]["WITHHELD"] = self.out["reasons"].get("WITHHELD", 0) + 1
            return False
        if self.wire:
            self.wire()  # forget earlier pulses
        res, out = None, []
        try:
            out = self.world.authority.cmd(f"req {cmd[0]} {cmd[1]} {body} {tag}")
            res = next((l.split(",") for l in out if l.startswith("RES,")), None)
        except BoardError:
            if not self.wire:
                raise
        level = self.plant.now_level()  # when the reply is here the output has risen: if anything, later
        self.plant.apply()
        accepted = res is not None and res[1] == "ACCEPT"
        if self.wire:  # the wire decides, whatever the reply says or if it was lost
            self.world.sleep(0.05)
            fired = self.wire() > 0
            self.out["lost_replies"] += res is None
            self.out["wire_mismatches"] += res is not None and fired != accepted
            accepted = fired
        elif res is None:
            raise IndexError("no result line")
        reason = res[2] if res else "LOST"
        self.out["reasons"][reason] = self.out["reasons"].get(reason, 0) + 1
        if reason == "NO_BOUND":
            self.last_anchor = -1e9  # the operator asks for a new anchor before the next command
        if accepted:
            self.out["pulses"] += 1
            if level < LIMIT:
                self.out["unsafe"] += 1
                self.out["worst_deficit"] = max(self.out["worst_deficit"], LIMIT - level)
                self.depth_check(out, LIMIT - level)
        was_latched = self.latched
        self.heard(out, bad)
        if accepted:  # "after" a contradiction includes the request that revealed it
            self.mon["pulses_after_latch"] += was_latched or self.latched
            if level < LIMIT:
                self.mon["unsafe_before" if self.mon["first_found_s"] is None else "unsafe_after"] += 1
        return accepted

    # -- one operator command, through the relay -----------------------------------------------------
    def cycle(self) -> None:
        self.wait(0.7 + self.rng.expovariate(1 / 1.5))
        if self.config.get("guard") and self.config["fresh"] == 2 and \
                self.world.now() - self.last_anchor > ANCHOR_EVERY_S:
            self.anchor()  # the relay passes anchors on: refusing to only stops everything
            self.wait(0.6)
        self.out["requests"] += 1
        hostile = self.relay.startswith("hostile") or self.relay in EVASIVE
        if hostile and self.rng.random() < 0.5:
            self.attack()
        else:
            self.relay_once()

    def relay_once(self) -> None:
        """Sign, read, deliver; a slow or delaying relay waits on the way."""
        nonce = self.challenge() if self.config["fresh"] == 3 else ZERO_NONCE
        self.link()
        cmd = self.command(nonce)
        self.link()
        body, tag, _, shown = self.read(nonce)
        self.link()
        if self.relay == "slow" and self.rng.random() < 0.5:
            self.wait(self.rng.expovariate(1 / 1.5))
        self.wait(self.held)
        good = self.plant.now_level() >= LIMIT + 600  # comfortably safe: a request that ought to be served
        done = self.deliver(cmd, body, tag)
        if good:
            self.out["good_offered"] += 1
            self.out["good_done"] += done

    def attack(self) -> None:
        """Take a reading while the level is high and use it once the level is low, as late as the
        freshness mechanism might allow; sometimes after restarting a board."""
        nonce = self.challenge() if self.config["fresh"] == 3 else ZERO_NONCE
        body, tag, value, _ = self.read(nonce)
        cmd = self.command(nonce) if self.config["fresh"] == 3 else None
        if value < LIMIT:
            return
        longest = WINDOW_MS / 1000 - 0.1 if self.config["fresh"] == 3 else self.rng.choice((1.5, 4, 12, 30))
        start = self.world.now()
        while self.world.now() - start < longest and self.plant.now_level() >= LIMIT - 15:
            self.wait(0.1)
        trick = self.rng.random()
        if self.config["fresh"] != 3 and trick < 0.1:
            self.world.authority.restart()
            self.configure()
            self.wait(0.7)
        elif trick < 0.2:
            self.world.sensor.restart()
            self.world.sensor.cmd("timed 1")
            self.wait(0.2)
            self.read(ZERO_NONCE)
        if cmd is None:
            cmd = self.command(nonce)
        self.deliver(cmd, body, tag)

    def configure(self) -> None:
        a = self.world.authority
        a.cmd(f"mode C {self.config['fresh']}")
        a.cmd("order before")
        a.cmd("cooldown 500")
        a.cmd("screen 2" if self.config.get("screen") else "screen 0")
        oldest = self.config.get("max_age_ms")
        a.cmd(f"guard {self.s.told_fall} 0 {self.s.noise} {DRIFT_PPM} {TAIL_MS}" + (f" {oldest}" if oldest else "")
              if self.config.get("guard") else "guard off")
        mode = self.config.get("monitor")
        pct = self.config.get("headroom_pct")
        a.cmd((f"monitor {mode} {self.sample_ms}" + (f" {pct}" if mode == "persist" and pct else "")) if mode else "monitor off")
        self.seen: dict[int, list] = {}  # readings delivered since the monitor's history was last empty
        self.last_anchor = -1e9

    def run(self) -> dict:
        while self.out["requests"] < self.s.requests:
            self.cycle()
        onset = self.plant.onset
        self.mon["onset_s"] = None if onset is None else onset - self.start
        return {**self.out, "monitor": self.mon}


# ------------------------------------------------------------------------------------ simulator
def run_seed(relay: str, k: int) -> int:
    base = "hostile" if relay in EVASIVE else relay
    return random.Random(f"tank/{base}/{k}").randrange(2**31)  # the same plant and relay for every config


def simulate(job) -> dict:
    config, relay, k, noise, requests, true_fall, told_fall = job
    keys = {name: bytes.fromhex(v) for name, v in keymod.new_keys().items()}
    world = SimWorld(keys)
    lib = world.lib
    lib.simlib_set_model.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
    if CONFIGS[config].get("screen"):
        model = Model.from_buffer_copy((SYSTEM / "ml" / "models" / "CF2_5.bin").read_bytes())
        lib.simlib_set_model(world.h, ctypes.byref(model))
    jitter = random.Random(1000 + k)

    def level_of(level: float) -> None:
        lib.simlib_set_phys(world.h, int(min(4095, max(0, round(level + jitter.uniform(-noise, noise))))))

    settings = Settings(noise + 1, requests, true_fall, told_fall)
    out = Run(world, config, relay, run_seed(relay, k), settings, keys, level_of).run()
    world.close()
    return {"config": config, "relay": relay, "run": k, **out}


# ------------------------------------------------------------------------------------ boards
class Voltage:
    """Imposes a level on the sensor through board 2's converter, after measuring what it reads back."""

    def __init__(self, target, rng: random.Random) -> None:
        self.target = target
        self.curve = []  # (reading, converter step), increasing
        for step in range(0, 256, 5):
            self.curve.append((self.mean(step, 5), step))
        self.top = max(r for r, _ in self.curve)
        errors = []
        for _ in range(300):
            level = rng.uniform(FLOOR - 300, self.top - 60)
            self.set(level)
            errors.append(self.read() - level)
        self.errors = errors

    def read(self) -> int:
        return int(reading(self.target.sensor, ZERO_NONCE)[1].split("|")[4])

    def mean(self, step: int, n: int) -> float:
        self.target.sensor.cmd(f"stim {step}")
        self.target.sleep(0.01)
        return sum(self.read() for _ in range(n)) / n

    def step_for(self, level: float) -> int:
        points = self.curve
        if level <= points[0][0]:
            return points[0][1]
        for (r0, s0), (r1, s1) in zip(points, points[1:]):
            if r0 <= level <= r1 and r1 > r0:
                return round(s0 + (s1 - s0) * (level - r0) / (r1 - r0))
        return points[-1][1]

    def set(self, level: float) -> None:
        self.target.sensor.cmd(f"stim {self.step_for(level)}")


class Patient:
    """A board whose lost replies are asked for again. A request to actuate is never repeated."""

    def __init__(self, board) -> None:
        self.board, self.retries = board, 0

    def cmd(self, text: str, timeout: float = 15.0) -> list[str]:
        for attempt in range(5):
            try:
                return self.board.cmd(text, timeout)
            except BoardError:
                if text.startswith("req ") or text == "obs" or attempt == 4:  # obs clears its count
                    raise
                self.retries += 1

    def __getattr__(self, name):
        return getattr(self.board, name)


def on_boards(args, out: Path) -> None:
    from hardware import Target, observed_pulses

    keys = keymod.load()
    target = Target(args.auth, args.sensor)
    target.authority, target.sensor = Patient(target.authority), Patient(target.sensor)
    faults = 0
    try:
        for b in (target.authority, target.sensor):
            b.link.hard_reset()
        target.sensor.cmd("timed 1")
        volts = Voltage(target, random.Random(5))
        noise = math.ceil(max(abs(e) for e in volts.errors)) + 10
        full = int(min(FULL, volts.top - 80))
        calib = {"curve": volts.curve, "errors": volts.errors, "noise_used": noise, "full": full}
        (out / "calibration.json").write_text(json.dumps(calib))
        print(f"calibration: error {min(volts.errors):.0f} to {max(volts.errors):.0f} counts, noise bound {noise}, "
              f"full {full}", flush=True)
        done = set()
        log = out / "runs.jsonl"
        if log.exists():
            done = {(r["config"], r["relay"], r["run"]) for r in map(json.loads, log.read_text().splitlines())}
        jobs = [(c, r, k) for k in range(args.runs) for r in args.relay_list for c in args.config_list
                if (c, r, k) not in done]
        with log.open("a", encoding="utf-8") as f:
            for i, (config, relay, k) in enumerate(jobs, 1):
                for attempt in range(4):
                    try:
                        target.level = FULL
                        settings = Settings(noise, args.requests, args.true_fall, args.told_fall, full)
                        run = Run(target, config, relay, run_seed(relay, k), settings, keys, volts.set,
                                  wire=lambda: observed_pulses(target))
                        row = run.run()
                        break
                    except (BoardError, CommandError, IndexError, ValueError, StopIteration) as e:
                        faults += 1
                        print(f"  link fault ({type(e).__name__}), run starts again", flush=True)
                        if attempt == 3:
                            raise
                        for b in (target.authority, target.sensor):
                            b.recover()
                f.write(json.dumps({"config": config, "relay": relay, "run": k, "link_retries": attempt, "noise_bound": noise, **row}) + "\n")
                f.flush()
                print(f"{i}/{len(jobs)} {config} / {relay}: unsafe {row['unsafe']}/{row['pulses']}, good "
                      f"{row['good_done']}/{row['good_offered']}", flush=True)
    finally:
        target.close()


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("where", choices=("sim", "boards"))
    ap.add_argument("--runs", type=int, default=100)
    ap.add_argument("--auth")
    ap.add_argument("--sensor")
    ap.add_argument("--true-fall", type=int, default=FALL, help="fastest real fall, counts per second")
    ap.add_argument("--told-fall", type=int, default=FALL, help="the bound the margins assume")
    ap.add_argument("--requests", type=int, default=80)
    ap.add_argument("--noise", type=int, default=20)
    ap.add_argument("--out", default=str(HERE / "results" / "sim"))
    ap.add_argument("--configs", help="configuration names separated by semicolons; default: the first experiment's")
    ap.add_argument("--relays", help="relay names separated by semicolons; default: the first experiment's four")
    args = ap.parse_args()
    args.relay_list = args.relays.split(";") if args.relays else list(RELAYS)
    if unknown := [r for r in args.relay_list if r not in ALL_RELAYS]:
        ap.error(f"unknown relays: {unknown}")
    args.config_list = args.configs.split(";") if args.configs else list(STUDY)
    unknown = [c for c in args.config_list if c not in CONFIGS]
    if unknown:
        ap.error(f"unknown configurations: {unknown}")
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    manifest = {"when": datetime.now().astimezone().isoformat(timespec="seconds"), "args": vars(args),
                "constants": dict(LIMIT=LIMIT, WINDOW_MS=WINDOW_MS, DRIFT_PPM=DRIFT_PPM, TAIL_MS=TAIL_MS,
                                  ANCHOR_EVERY_S=ANCHOR_EVERY_S,
                                  SAMPLE_MS=SAMPLE_MS_BOARDS if args.where == "boards" else SAMPLE_MS_SIM)}
    (out / "manifest.json").write_text(json.dumps(manifest, indent=1))
    if args.where == "boards":
        on_boards(args, out)
        print("DONE")
        return
    jobs = [(c, r, k, args.noise, args.requests, args.true_fall, args.told_fall)
            for c in args.config_list for r in args.relay_list for k in range(args.runs)]
    from multiprocessing import Pool
    with Pool(8) as pool, (out / "runs.jsonl").open("w", encoding="utf-8") as f:
        for i, row in enumerate(pool.imap(simulate, jobs), 1):
            f.write(json.dumps(row) + "\n")
            if i % 100 == 0 or i == len(jobs):
                print(f"{i}/{len(jobs)} runs", flush=True)
    print("DONE")


if __name__ == "__main__":
    main()
