import json
from pathlib import Path

import pytest

from linesim.cli import main
from linesim.presets import load_scenario

SCENARIOS = sorted(Path(__file__).parent.parent.glob("scenarios/*.json"))


def test_shipped_scenarios_all_load() -> None:
    assert len(SCENARIOS) >= 4
    for path in SCENARIOS:
        sc = load_scenario(path)
        assert sc.means and sc.arrival > 0


def test_slow_duration_is_read(tmp_path: Path) -> None:
    f = tmp_path / "s.json"
    f.write_text(json.dumps({"means": [4], "arrival": 6,
                             "slow": {"station": "a", "at": 10, "factor": 2, "duration": 50}}))
    sc = load_scenario(f)
    assert sc.slow == ("A", 10.0, 2.0) and sc.slow_for == 50.0


def test_missing_field_is_reported(tmp_path: Path) -> None:
    f = tmp_path / "s.json"
    f.write_text(json.dumps({"means": [4]}))
    with pytest.raises(ValueError, match="arrival"):
        load_scenario(f)


def test_cli_runs_a_scenario_file(capsys: pytest.CaptureFixture[str]) -> None:
    main(["--scenario", str(SCENARIOS[0]), "--until", "300"])
    assert "exited:" in capsys.readouterr().out


def test_cli_needs_means_or_scenario() -> None:
    with pytest.raises(SystemExit):
        main(["--until", "10"])


@pytest.mark.parametrize(
    ("extra", "message"),
    [
        (["--slow", "Z", "100", "3"], "unknown station 'Z'"),
        (["--slow", "A", "soon", "3"], "two numbers"),
        (["--slow", "A", "100", "0"], "FACTOR must be > 0"),
        (["--slow", "A", "100", "3", "--slow-for", "0"], "--slow-for must be > 0"),
        (["--scenario", "no-such-file.json"], "cannot load scenario"),
    ],
)
def test_cli_reports_bad_input_without_a_traceback(
    extra: list[str], message: str, capsys: pytest.CaptureFixture[str]
) -> None:
    with pytest.raises(SystemExit) as exc:
        main(["--means", "4", "5", "--arrival", "6", *extra])
    assert exc.value.code == 2
    assert message in capsys.readouterr().err
