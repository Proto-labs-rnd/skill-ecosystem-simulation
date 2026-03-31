# 🧬 Skill Ecosystem Simulation

Ecological dynamics applied to agent skill ecosystems. Models skills as species competing for token budget in a Lotka-Volterra framework with trophic flows, succession, symbiosis, and speciation.

## What It Does

Simulates an ecosystem of AI agent skills using ecological dynamics:

- **Lotka-Volterra dynamics**: Skills compete, prey on each other, and coexist via carrying capacity limits
- **Trophic energy flow**: Token budget as energy, with primary producers → processors → specialists
- **Succession**: Session phases (exploration → processing → synthesis → execution) favor different skill types
- **Symbiosis**: Co-activating skills boost each other (e.g., file_read + web_search)
- **Speciation**: High-population generalists spontaneously spawn specialists
- **Invasion**: Model what happens when a dominant new skill enters the ecosystem

## Quick Start

```bash
# Run baseline scenario
python -m skill_ecosystem --scenario baseline

# Token scarcity stress test
python -m skill_ecosystem --scenario token_scarcity --json

# Skill invasion scenario
python -m skill_ecosystem --scenario invasion --ticks 100 --patterns

# Reproducible run with export
python -m skill_ecosystem --seed 42 --export results.json
```

## Installation

```bash
pip install -e .
```

Or just run directly — zero external dependencies (stdlib only):

```bash
cd skill-ecosystem-simulation
python -m skill_ecosystem --help
```

## CLI Reference

```
usage: skill_ecosystem [-h] [--scenario {baseline,token_scarcity,invasion}]
                       [--ticks TICKS] [--seed SEED] [--json] [--export FILE] [--patterns]

Options:
  -s, --scenario   Simulation scenario (default: baseline)
  -t, --ticks      Number of ticks (default: 60)
  --seed           Random seed for reproducibility
  --json           Output report as JSON
  --export FILE    Export full history to JSON file
  --patterns       Show detected ecological patterns
```

## Architecture

```
skill_ecosystem/
├── __init__.py        # Package metadata
├── __main__.py        # CLI entry point
└── simulation.py      # Core engine (~350 LOC)

tests/
└── test_simulation.py # 10 tests covering all scenarios
```

### Core Classes

- **`SkillSpecies`** — A skill as ecological species (population, trophic level, niche breadth, relationships)
- **`TaskEnvironment`** — Session phases with carrying capacity multipliers
- **`SkillEcosystem`** — The simulation engine (LV dynamics, trophic flows, speciation, pattern detection)

### Default Ecosystem (9 species, 3 trophic levels)

| Trophic Level | Skills | Role |
|---|---|---|
| Primary (1) | file_read, web_search, web_fetch | Generalist input skills |
| Secondary (2) | analyze, summarize, code_review | Processing skills |
| Apex (3) | deploy, security_audit, optimize | Specialist skills |

## Key Results

From the prototype validation:

- **LV oscillations detected**: file_read ↔ summarize (r=-0.85), deploy ↔ security_audit (r=0.78)
- **Self-regulation**: Token budget as carrying capacity produces stable ecosystems
- **Invasion dynamics**: Dominant invaders (ai_copilot) displace specialists first, not generalists
- **Speciation**: High-pop generalists spontaneously spawn specialists with higher efficiency

## Use Cases

1. **Agent system design**: Understand which skills compete vs. complement each other
2. **Token budget optimization**: Find sustainable skill portfolios under budget constraints
3. **Skill ecosystem health monitoring**: Detect when ecosystems are heading toward collapse
4. **Research**: Bridge ecology theory (Lotka-Volterra, island biogeography) with AI agent systems

## Extending

```python
from skill_ecosystem.simulation import SkillEcosystem, SkillSpecies

eco = SkillEcosystem(seed=42)
eco.add_skill(SkillSpecies(
    "my_skill", 2,
    population=10,
    carrying_capacity=30,
    intrinsic_growth=0.1,
    token_cost=2.0,
    token_yield=4.0,
    prey=["file_read"],
    symbionts=["analyze"],
))
eco.run(ticks=100)
print(eco.detect_patterns())
```

## License

MIT — see [LICENSE](LICENSE).
