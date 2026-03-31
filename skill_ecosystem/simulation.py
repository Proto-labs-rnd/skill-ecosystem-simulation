#!/usr/bin/env python3
"""
Skill Ecosystem Simulation — Ecological dynamics applied to agent skill ecosystems.

Simulates Lotka-Volterra predator-prey dynamics, trophic energy flows,
niche partitioning, succession, symbiosis, speciation, and invasion events
in an agent skill ecosystem.

Usage:
    python -m skill_ecosystem --scenario baseline --ticks 60 --json
    python -m skill_ecosystem --scenario invasion --export results.json
"""

import argparse
import json
import math
import random
import sys
from collections import defaultdict
from dataclasses import dataclass, field
from typing import Optional


# ─── Constants ─────────────────────────────────────────────────────

TROPHIC_LEVELS = {"primary": 1, "secondary": 2, "apex": 3}

LEVEL_NAMES = {1: "primary", 2: "secondary", 3: "apex"}


# ─── Data Classes ──────────────────────────────────────────────────

@dataclass
class SkillSpecies:
    """A skill as an ecological species with population dynamics.

    Attributes:
        name: Unique identifier for this skill species.
        trophic_level: 1=generalist, 2=processor, 3=specialist.
        population: Current invocation frequency / fitness.
        carrying_capacity: Maximum sustainable population.
        intrinsic_growth: Base reproduction rate (r in LV equations).
        token_cost: Tokens consumed per invocation.
        token_yield: Information tokens produced per invocation.
        niche_breadth: 0=ultra-specialist, 1=ultra-generalist.
        symbionts: List of mutualism partner skill names.
        prey: List of skill names this one suppresses.
        predators: List of skill names that suppress this one.
    """

    name: str
    trophic_level: int
    population: float = 10.0
    carrying_capacity: float = 50.0
    intrinsic_growth: float = 0.1
    token_cost: float = 1.0
    token_yield: float = 2.0
    niche_breadth: float = 0.5
    symbionts: list = field(default_factory=list)
    prey: list = field(default_factory=list)
    predators: list = field(default_factory=list)

    @property
    def energy_efficiency(self) -> float:
        """Token yield per token cost."""
        return self.token_yield / max(self.token_cost, 0.01)

    @property
    def is_extinct(self) -> bool:
        """Species is extinct when population drops below threshold."""
        return self.population < 0.5

    @property
    def fitness(self) -> float:
        """Combined fitness score: population × efficiency × niche advantage."""
        niche_factor = 1.0 + (1.0 - self.niche_breadth) * 0.5 if self.population < 5 else 1.0
        return self.population * self.energy_efficiency * niche_factor

    def to_dict(self) -> dict:
        """Serialize to dictionary (excludes relationship lists for brevity)."""
        return {
            "name": self.name,
            "trophic_level": self.trophic_level,
            "population": round(self.population, 3),
            "carrying_capacity": self.carrying_capacity,
            "intrinsic_growth": self.intrinsic_growth,
            "token_cost": self.token_cost,
            "token_yield": self.token_yield,
            "niche_breadth": self.niche_breadth,
            "energy_efficiency": round(self.energy_efficiency, 3),
            "fitness": round(self.fitness, 3),
            "is_extinct": self.is_extinct,
        }


@dataclass
class TaskEnvironment:
    """Environment that shifts over time through session phases.

    Phases cycle: exploration → processing → synthesis → execution.
    Each phase favors different trophic levels via carrying capacity multipliers.
    """

    phase: str = "exploration"
    total_token_budget: float = 1000.0
    complexity: float = 0.5
    phase_step: int = 0

    PHASE_SEQUENCE = ["exploration", "processing", "synthesis", "execution"]

    PHASE_MULTIPLIERS = {
        "exploration": {"primary": 1.5, "secondary": 0.8, "apex": 0.3},
        "processing": {"primary": 0.8, "secondary": 1.5, "apex": 0.5},
        "synthesis": {"primary": 0.5, "secondary": 1.2, "apex": 1.0},
        "execution": {"primary": 0.3, "secondary": 0.6, "apex": 1.8},
    }

    def advance_phase(self) -> str:
        """Advance to the next phase. Returns the new phase name."""
        self.phase_step += 1
        idx = self.phase_step % len(self.PHASE_SEQUENCE)
        self.phase = self.PHASE_SEQUENCE[idx]
        return self.phase

    def effective_capacity(self, skill: SkillSpecies) -> float:
        """Compute effective carrying capacity for a skill given current phase."""
        level_name = LEVEL_NAMES.get(skill.trophic_level, "primary")
        mult = self.PHASE_MULTIPLIERS.get(self.phase, {}).get(level_name, 1.0)
        return skill.carrying_capacity * mult * self.complexity

    def to_dict(self) -> dict:
        return {
            "phase": self.phase,
            "phase_step": self.phase_step,
            "total_token_budget": self.total_token_budget,
            "complexity": self.complexity,
        }


# ─── Ecosystem Engine ─────────────────────────────────────────────

class SkillEcosystem:
    """Ecosystem of skills with Lotka-Volterra dynamics, trophic flows,
    succession, symbiosis, and speciation.

    Usage:
        eco = SkillEcosystem()
        eco.add_skill(SkillSpecies("file_read", 1, population=20))
        eco.run(ticks=60)
        report = eco.ecosystem_report()
    """

    EXTINCTION_THRESHOLD = 0.5
    SPECIATION_POP_THRESHOLD = 35
    SPECIATION_BREADTH_THRESHOLD = 0.6
    SPECIATION_PROBABILITY = 0.1

    def __init__(self, seed: Optional[int] = None):
        self.skills: dict[str, SkillSpecies] = {}
        self.environment = TaskEnvironment()
        self.history: list[dict] = []
        self.extinct: list[str] = []
        self.speciations: list[dict] = []
        self.tick = 0
        self._rng = random.Random(seed)

    def add_skill(self, skill: SkillSpecies) -> None:
        """Add a skill species to the ecosystem."""
        self.skills[skill.name] = skill

    def remove_skill(self, name: str) -> bool:
        """Remove a skill species. Returns True if it existed."""
        if name in self.skills:
            del self.skills[name]
            return True
        return False

    def tick_ecosystem(self) -> None:
        """Advance one time step: update all populations using LV + trophic + symbiosis."""
        self.tick += 1
        env = self.environment
        delta = {}

        for name, s in self.skills.items():
            if s.is_extinct:
                continue

            K = env.effective_capacity(s)

            # Logistic growth: dN/dt = rN(1 - N/K)
            growth = s.intrinsic_growth * s.population * (1 - s.population / max(K, 1))

            # Predation pressure
            predation = 0.0
            for pred_name in s.predators:
                if pred_name in self.skills:
                    pred = self.skills[pred_name]
                    predation += 0.02 * pred.population * s.population / max(K, 1)

            # Overhunting penalty
            prey_effect = 0.0
            for prey_name in s.prey:
                if prey_name in self.skills and not self.skills[prey_name].is_extinct:
                    prey_effect -= 0.005 * s.population

            # Symbiosis boost
            symbiosis = 0.0
            for sym_name in s.symbionts:
                if sym_name in self.skills and not self.skills[sym_name].is_extinct:
                    sym = self.skills[sym_name]
                    symbiosis += 0.01 * sym.population * min(s.population, sym.population) / max(K, 1)

            # Token budget constraint
            total_energy = sum(
                sk.token_cost * sk.population for sk in self.skills.values() if not sk.is_extinct
            )
            budget_stress = 0.0
            if total_energy > env.total_token_budget:
                budget_stress = (
                    -0.05 * (total_energy - env.total_token_budget) / env.total_token_budget * s.population
                )

            noise = self._rng.gauss(0, 0.5)
            delta[name] = growth - predation + prey_effect + symbiosis + budget_stress + noise

        # Apply deltas
        for name, d in delta.items():
            s = self.skills[name]
            s.population = max(0, s.population + d)
            if s.is_extinct and name not in self.extinct:
                self.extinct.append(name)

        self._check_speciation()

        snapshot = {n: round(s.population, 2) for n, s in self.skills.items() if not s.is_extinct}
        snapshot["_phase"] = env.phase
        snapshot["_tick"] = self.tick
        self.history.append(snapshot)

    def _check_speciation(self) -> None:
        """High-population generalists may speciate into specialists."""
        for name, s in list(self.skills.items()):
            if (
                s.trophic_level == 1
                and s.population > self.SPECIATION_POP_THRESHOLD
                and s.niche_breadth > self.SPECIATION_BREADTH_THRESHOLD
                and self._rng.random() < self.SPECIATION_PROBABILITY
            ):
                child_name = f"{name}_specialist_{len(self.speciations)}"
                child = SkillSpecies(
                    name=child_name,
                    trophic_level=2,
                    population=s.population * 0.15,
                    carrying_capacity=20,
                    intrinsic_growth=0.15,
                    token_cost=s.token_cost * 0.8,
                    token_yield=s.token_yield * 1.5,
                    niche_breadth=0.2,
                    prey=[name],
                )
                s.population *= 0.85
                self.add_skill(child)
                self.speciations.append({
                    "parent": name,
                    "child": child_name,
                    "tick": self.tick,
                    "phase": self.environment.phase,
                })

    def run(self, ticks: int = 60, phase_interval: int = 15) -> dict:
        """Run simulation for N ticks, advancing phase every phase_interval ticks.

        Returns the ecosystem report.
        """
        for i in range(ticks):
            if i > 0 and i % phase_interval == 0:
                self.environment.advance_phase()
            self.tick_ecosystem()
        return self.ecosystem_report()

    def ecosystem_report(self) -> dict:
        """Generate a summary report of the ecosystem state."""
        alive = {n: s for n, s in self.skills.items() if not s.is_extinct}
        total_pop = sum(s.population for s in alive.values())
        total_energy_in = sum(s.token_cost * s.population for s in alive.values())
        total_energy_out = sum(s.token_yield * s.population for s in alive.values())

        by_trophic = defaultdict(list)
        for n, s in alive.items():
            by_trophic[s.trophic_level].append({
                "name": n,
                "population": round(s.population, 1),
                "fitness": round(s.fitness, 2),
            })

        return {
            "tick": self.tick,
            "phase": self.environment.phase,
            "alive_species": len(alive),
            "extinct_species": len(self.extinct),
            "speciations": len(self.speciations),
            "total_population": round(total_pop, 1),
            "energy_input_tokens": round(total_energy_in, 1),
            "energy_output_tokens": round(total_energy_out, 1),
            "energy_ratio": round(total_energy_out / max(total_energy_in, 1), 2),
            "trophic_levels": {
                f"level_{k}": sorted(v, key=lambda x: -x["population"])
                for k, v in sorted(by_trophic.items())
            },
            "extinct": self.extinct,
            "speciation_log": self.speciations[-5:],
        }

    def detect_patterns(self) -> list[str]:
        """Detect ecological patterns in simulation history."""
        patterns = []

        if len(self.history) < 10:
            return ["Insufficient data for pattern detection (need 10+ ticks)"]

        # Predator-prey oscillations
        alive_names = [n for n in self.skills if not self.skills[n].is_extinct]
        for a in alive_names:
            for b in alive_names:
                if a >= b:
                    continue
                sa, sb = self.skills[a], self.skills[b]
                if b in sa.prey or a in sb.prey:
                    pops_a = [h.get(a, 0) for h in self.history if a in h]
                    pops_b = [h.get(b, 0) for h in self.history if b in h]
                    min_len = min(len(pops_a), len(pops_b))
                    if min_len > 10:
                        corr = _lag_correlation(pops_b[:min_len], pops_a[:min_len], lag=3)
                        if abs(corr) > 0.3:
                            direction = "prey→predator lag" if corr > 0 else "anti-correlated"
                            patterns.append(f"🔄 LV oscillation: {a} ↔ {b} ({direction}, r={corr:.2f})")

        # Succession patterns
        phase_pops = defaultdict(lambda: defaultdict(float))
        for h in self.history:
            phase = h.get("_phase", "")
            if not phase:
                continue
            for name, pop in h.items():
                if name.startswith("_") or name not in self.skills:
                    continue
                level = self.skills[name].trophic_level
                phase_pops[phase][level] += pop

        if len(phase_pops) >= 3:
            patterns.append(f"📊 Succession tracked across {len(phase_pops)} phases")
            for phase, levels in sorted(phase_pops.items()):
                dominant = max(levels, key=levels.get)
                patterns.append(f"   {phase}: dominant trophic level = {dominant}")

        if len(self.extinct) > 1:
            patterns.append(f"💀 Extinction cascade: {len(self.extinct)} species extinct")
            for name in self.extinct:
                s = self.skills[name]
                patterns.append(f"   {name} (level {s.trophic_level}, breadth {s.niche_breadth})")

        if self.speciations:
            patterns.append(f"🧬 Speciation events: {len(self.speciations)}")
            for sp in self.speciations[-3:]:
                patterns.append(f"   {sp['parent']} → {sp['child']} at tick {sp['tick']} ({sp['phase']})")

        return patterns

    def export_history(self, path: str) -> None:
        """Export simulation history to a JSON file."""
        with open(path, "w") as f:
            json.dump({
                "report": self.ecosystem_report(),
                "patterns": self.detect_patterns(),
                "history": self.history,
                "skills": {n: s.to_dict() for n, s in self.skills.items()},
            }, f, indent=2)


# ─── Helpers ───────────────────────────────────────────────────────

def _lag_correlation(x: list[float], y: list[float], lag: int = 3) -> float:
    """Compute lagged Pearson correlation between two series."""
    if len(x) <= lag:
        return 0.0
    x_lag = x[:-lag] if lag > 0 else x
    y_lag = y[lag:] if lag > 0 else y
    n = min(len(x_lag), len(y_lag))
    if n < 5:
        return 0.0
    mx = sum(x_lag[:n]) / n
    my = sum(y_lag[:n]) / n
    cov = sum((x_lag[i] - mx) * (y_lag[i] - my) for i in range(n)) / n
    stdx = math.sqrt(sum((x_lag[i] - mx) ** 2 for i in range(n)) / n)
    stdy = math.sqrt(sum((y_lag[i] - my) ** 2 for i in range(n)) / n)
    if stdx * stdy == 0:
        return 0.0
    return cov / (stdx * stdy)


# ─── Default Ecosystem ────────────────────────────────────────────

def build_default_ecosystem(seed: Optional[int] = None) -> SkillEcosystem:
    """Build a realistic agent skill ecosystem with 9 species across 3 trophic levels."""
    eco = SkillEcosystem(seed=seed)

    # Primary producers (generalist input skills)
    eco.add_skill(SkillSpecies(
        "file_read", 1, population=20, intrinsic_growth=0.12,
        token_cost=1.0, token_yield=3.0, niche_breadth=0.8,
        symbionts=["web_search"],
    ))
    eco.add_skill(SkillSpecies(
        "web_search", 1, population=18, intrinsic_growth=0.10,
        token_cost=2.0, token_yield=4.0, niche_breadth=0.9,
        symbionts=["file_read"],
    ))
    eco.add_skill(SkillSpecies(
        "web_fetch", 1, population=12, intrinsic_growth=0.08,
        token_cost=3.0, token_yield=5.0, niche_breadth=0.6,
    ))

    # Secondary consumers (processing skills)
    eco.add_skill(SkillSpecies(
        "analyze", 2, population=10, intrinsic_growth=0.09,
        token_cost=2.0, token_yield=4.0, niche_breadth=0.5,
        prey=["file_read", "web_search"],
    ))
    eco.add_skill(SkillSpecies(
        "summarize", 2, population=8, intrinsic_growth=0.08,
        token_cost=1.5, token_yield=3.0, niche_breadth=0.6,
        prey=["file_read", "web_fetch"], symbionts=["analyze"],
    ))
    eco.add_skill(SkillSpecies(
        "code_review", 2, population=6, intrinsic_growth=0.07,
        token_cost=3.0, token_yield=5.0, niche_breadth=0.3,
        prey=["file_read"],
    ))

    # Apex specialists
    eco.add_skill(SkillSpecies(
        "deploy", 3, population=4, intrinsic_growth=0.05,
        token_cost=5.0, token_yield=8.0, niche_breadth=0.2,
        prey=["analyze", "code_review"], predators=["security_audit"],
    ))
    eco.add_skill(SkillSpecies(
        "security_audit", 3, population=3, intrinsic_growth=0.04,
        token_cost=4.0, token_yield=7.0, niche_breadth=0.15,
        prey=["deploy"],
    ))
    eco.add_skill(SkillSpecies(
        "optimize", 3, population=3, intrinsic_growth=0.04,
        token_cost=4.5, token_yield=8.0, niche_breadth=0.2,
        prey=["analyze"],
    ))

    return eco


# ─── Scenarios ────────────────────────────────────────────────────

def scenario_baseline(ticks: int = 60, seed: Optional[int] = None) -> SkillEcosystem:
    """Baseline: normal ecosystem, 4 phase cycles."""
    eco = build_default_ecosystem(seed=seed)
    eco.run(ticks=ticks, phase_interval=15)
    return eco


def scenario_token_scarcity(ticks: int = 60, seed: Optional[int] = None) -> SkillEcosystem:
    """Token budget halved — stress test for ecosystem resilience."""
    eco = build_default_ecosystem(seed=seed)
    eco.environment.total_token_budget = 500.0
    eco.run(ticks=ticks, phase_interval=15)
    return eco


def scenario_skill_invasion(ticks: int = 60, seed: Optional[int] = None) -> SkillEcosystem:
    """A new dominant skill (ai_copilot) invades at tick 20."""
    eco = build_default_ecosystem(seed=seed)
    for i in range(ticks):
        if i == 20:
            eco.add_skill(SkillSpecies(
                "ai_copilot", 1, population=25, intrinsic_growth=0.15,
                token_cost=1.0, token_yield=6.0, niche_breadth=0.95,
                prey=["file_read", "web_search", "web_fetch"],
            ))
            for n in ["file_read", "web_search", "web_fetch"]:
                if n in eco.skills:
                    eco.skills[n].predators.append("ai_copilot")
        if i > 0 and i % 15 == 0:
            eco.environment.advance_phase()
        eco.tick_ecosystem()
    return eco


SCENARIOS = {
    "baseline": scenario_baseline,
    "token_scarcity": scenario_token_scarcity,
    "invasion": scenario_skill_invasion,
}


# ─── CLI ──────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(
        description="Skill Ecosystem Simulation — Ecological dynamics for agent skill ecosystems",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Scenarios:
  baseline        Normal ecosystem, 4 phase cycles (default)
  token_scarcity  Token budget halved — stress test
  invasion        Dominant skill (ai_copilot) invades at tick 20

Examples:
  %(prog)s --scenario baseline --ticks 100 --json
  %(prog)s --scenario invasion --export results.json
  %(prog)s --scenario token_scarcity --seed 42
        """,
    )
    parser.add_argument(
        "--scenario", "-s",
        choices=list(SCENARIOS.keys()),
        default="baseline",
        help="Simulation scenario to run (default: baseline)",
    )
    parser.add_argument(
        "--ticks", "-t",
        type=int,
        default=60,
        help="Number of simulation ticks (default: 60)",
    )
    parser.add_argument(
        "--seed",
        type=int,
        default=None,
        help="Random seed for reproducibility",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        dest="json_output",
        help="Output report as JSON",
    )
    parser.add_argument(
        "--export",
        metavar="FILE",
        help="Export full history + report to a JSON file",
    )
    parser.add_argument(
        "--patterns",
        action="store_true",
        help="Show detected ecological patterns",
    )

    args = parser.parse_args()

    runner = SCENARIOS[args.scenario]
    eco = runner(ticks=args.ticks, seed=args.seed)
    report = eco.ecosystem_report()

    if args.export:
        eco.export_history(args.export)
        print(f"Exported to {args.export}")

    if args.json_output:
        print(json.dumps(report, indent=2))
    else:
        print("🧬 Skill Ecosystem Simulation")
        print(f"   Scenario: {args.scenario} | Ticks: {args.tick} | Seed: {args.seed}")
        print(f"   Alive: {report['alive_species']} | Extinct: {report['extinct_species']} | "
              f"Speciations: {report['speciations']}")
        print(f"   Energy ratio: {report['energy_ratio']} | "
              f"Total population: {report['total_population']}")
        if report["extinct"]:
            print(f"   💀 Extinct: {', '.join(report['extinct'])}")

    if args.patterns or not args.json_output:
        patterns = eco.detect_patterns()
        if patterns:
            print("\n🔍 Detected patterns:")
            for p in patterns:
                print(f"  {p}")


if __name__ == "__main__":
    main()
