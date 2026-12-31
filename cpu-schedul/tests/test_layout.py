from pathlib import Path


def test_cpu_schedul_layout():
    root = Path(__file__).parents[1]
    for relative in ["configs", "docs", "examples", "runs", "src/cpu_schedul", "tools"]:
        assert (root / relative).is_dir()
