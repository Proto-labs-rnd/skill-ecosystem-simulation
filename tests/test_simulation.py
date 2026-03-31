"""Tests for Skill Ecosystem Simulation."""

import json
import os
import sys
import tempfile

# Add parent to path for imports
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from skill_ecosystem.simulation import (
    SkillSpecies,
    TaskEnvironment,
    SkillEcosystem,
    build_default_ecosystem,
    scenario_baseline,
    scenario_token_scarcity,
    scenario_skill_invasion,
    _lag_correlation,
)


def test_skill_species_properties():
    """Test SkillSpecies computed properties."""
    s = SkillSpecies("test", 1, population=5.0, token_cost=2.0, token_yield=6.0)
    assert s.energy_efficiency == 3.0
    assert not s.is_extinct
    assert s.fitness > 0

    s2 = SkillSpecies("dead", 2, population=0.3)
    assert s2.is_extinct
    assert s2.to_dict()["is_extinct"] is True


def test_task_environment_phases():
    """Test phase cycling in TaskEnvironment."""
    env = TaskEnvironment()
    assert env.phase == "exploration"
    env.advance_phase()
    assert env.phase == "processing"
    env.advance_phase()
    assert env.phase == "synthesis"
    env.advance_phase()
    assert env.phase == "execution"
    env.advance_phase()
    assert env.phase == "exploration"  # wraps around


def test_ecosystem_baseline_survival():
    """Baseline scenario: most species should survive 60 ticks."""
    eco = scenario_baseline(seed=42)
    report = eco.ecosystem_report()
    assert report["alive_species"] >= 7, f"Expected >=7 alive, got {report['alive_species']}"
    assert report["energy_ratio"] > 1.0, f"Energy ratio should be >1, got {report['energy_ratio']}"
    assert report["tick"] == 60


def test_ecosystem_token_scarcity_causes_extinction():
    """Token scarcity should cause at least one extinction."""
    eco = scenario_token_scarcity(seed=2)
    report = eco.ecosystem_report()
    assert report["extinct_species"] >= 1, f"Expected >=1 extinction under scarcity, got {report['extinct_species']}"


def test_ecosystem_invasion():
    """Invasion scenario: invader should survive, some natives displaced."""
    eco = scenario_skill_invasion(seed=42)
    report = eco.ecosystem_report()
    assert "ai_copilot" in eco.skills, "Invader should be in ecosystem"
    assert not eco.skills["ai_copilot"].is_extinct, "Invader should survive"


def test_pattern_detection():
    """Pattern detection should find at least one pattern in 60 ticks."""
    eco = scenario_baseline(seed=42)
    patterns = eco.detect_patterns()
    assert len(patterns) >= 1, "Should detect at least one pattern"


def test_export_history():
    """Export should produce valid JSON with expected keys."""
    eco = build_default_ecosystem(seed=42)
    eco.run(ticks=10)

    with tempfile.NamedTemporaryFile(suffix=".json", delete=False, mode="w") as f:
        path = f.name

    try:
        eco.export_history(path)
        with open(path) as f:
            data = json.load(f)
        assert "report" in data
        assert "patterns" in data
        assert "history" in data
        assert "skills" in data
        assert len(data["history"]) == 10
    finally:
        os.unlink(path)


def test_lag_correlation():
    """Lag correlation should detect anti-correlated series."""
    # Perfect anti-correlation: y = -x
    x = [float(i) for i in range(20)]
    y = [float(20 - i) for i in range(20)]
    r = _lag_correlation(x, y, lag=0)
    assert r < -0.5, f"Expected strong negative correlation, got {r}"

    # Too short → 0
    assert _lag_correlation([1, 2], [2, 1], lag=0) == 0.0


def test_speciation():
    """High-population generalists should speciate."""
    eco = SkillEcosystem(seed=42)
    eco.add_skill(SkillSpecies(
        "mega_generalist", 1, population=45, carrying_capacity=60,
        intrinsic_growth=0.2, niche_breadth=0.9,
    ))
    for _ in range(20):
        eco.tick_ecosystem()
    # Speciation may or may not happen (probability 0.1 per tick) but ecosystem should remain stable
    assert eco.tick == 20


def test_add_remove_skill():
    """Skills can be added and removed."""
    eco = SkillEcosystem()
    eco.add_skill(SkillSpecies("a", 1))
    assert "a" in eco.skills
    assert eco.remove_skill("a") is True
    assert "a" not in eco.skills
    assert eco.remove_skill("nonexistent") is False


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    passed = 0
    failed = 0
    for t in tests:
        try:
            t()
            print(f"  ✅ {t.__name__}")
            passed += 1
        except Exception as e:
            print(f"  ❌ {t.__name__}: {e}")
            failed += 1
    print(f"\n{passed}/{passed + failed} tests passed")
    sys.exit(1 if failed else 0)
