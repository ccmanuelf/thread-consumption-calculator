"""The app runs on requirements.txt and the tests run on requirements-dev.txt, so every runtime pin must be tested."""

from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]


def pins(name: str) -> dict[str, str]:
    lines = (BACKEND / name).read_text().splitlines()
    return {
        line.split("==")[0].strip().lower(): line.split("==")[1].strip()
        for line in lines
        if "==" in line and not line.lstrip().startswith("#")
    }


def test_every_runtime_pin_is_tested_at_the_same_version() -> None:
    runtime, dev = pins("requirements.txt"), pins("requirements-dev.txt")
    assert runtime, "no pins read from requirements.txt"
    differ = {name: (version, dev.get(name)) for name, version in runtime.items() if dev.get(name) != version}
    assert differ == {}
