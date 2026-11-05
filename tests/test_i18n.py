from linesim.backtest import Scenario
from linesim.forecast.alerts import AlertConfig
from linesim.i18n import TEXT, suggestion
from linesim.live import LiveSession


def test_every_english_key_has_a_turkish_translation() -> None:
    assert TEXT["en"].keys() == TEXT["tr"].keys()


def test_turkish_suggestion_carries_the_same_numbers() -> None:
    en = suggestion("C", 12.0, 0.2, 0.1, None, "en")
    tr = suggestion("C", 12.0, 0.2, 0.1, None, "tr")
    assert "~12 min" in en and "100%" in en and "50%" in en
    assert "C istasyonunda" in tr and "~12 dk" in tr and "%100" not in tr
    assert "100%" in tr and "50%" in tr


def test_turkish_variants() -> None:
    assert "zaten yığılma" in suggestion("C", 0, 0.2, 0.1, None, "tr")
    assert "ihtimali %80" in suggestion("C", 9, 0.2, 0.1, 0.8, "tr")
    assert "yakın" in suggestion("C", 9, 0.1, 0.2, None, "tr")
    assert ">200%" in suggestion("C", 9, 0.5, 0.01, None, "tr")


def test_alert_describe_rewords_a_real_alert() -> None:
    sc = Scenario([4, 5, 4, 3, 4], arrival=6, slow=("C", 300, 3))
    live = LiveSession(sc, AlertConfig(), seed=7)
    live.advance(1500)
    alert = next(a for a in live.alerts if a.station == "C")
    assert alert.describe("en") == alert.suggestion
    assert "istasyonunda" in alert.describe("tr")
