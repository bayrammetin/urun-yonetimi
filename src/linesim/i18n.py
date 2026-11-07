"""Translations for the dashboard and the alert advice (English and Turkish).

Alerts keep numbers, not sentences: the sentence is built from them on demand, so switching
language re-words old alerts too. Domain code (forecast, sim) never imports this module
except `suggestion`, which `forecast.alerts` uses for its English default.
"""

from typing import Literal

Lang = Literal["en", "tr"]
LANGUAGES: dict[Lang, str] = {"en": "English", "tr": "Türkçe"}

TEXT: dict[Lang, dict[str, str]] = {
    "en": {
        "title": "Dynamic bottleneck and queue simulator",
        "caption": "Forecasts congestion before it happens, then suggests an action.",
        "language": "Language",
        "scenario": "Scenario",
        "means": "Mean service time per station (min); blank = automatic",
        "station_count": "Number of stations (blank = automatic, 4-6)",
        "arrival": "Mean time between arrivals (min)",
        "limited_buffer": "Limited buffer",
        "capacity": "Buffer capacity",
        "slowdown": "Slowdown",
        "slow_on": "A station slows down mid-run",
        "station": "Station",
        "at_minute": "At minute",
        "factor": "Slowdown factor",
        "alerts_speed": "Alerts and speed",
        "horizon": "Alert horizon (min)",
        "seed": "Seed",
        "speed": "Simulated minutes per second",
        "start": "Start / restart",
        "err_means": "Enter 1-26 positive numbers separated by spaces or commas.",
        "err_count": "{count} stations requested but {given} service times were entered.",
        "err_station": (
            "Station {station} does not exist: "
            "the line has stations {available}. Pick one of them or turn the slowdown off."
        ),
        "hint_start": "Set the scenario in the sidebar and press **Start / restart**.",
        "pause": "Pause",
        "resume": "Resume",
        "sim_time": "Simulated time: {now:.0f} min",
        "queue_label": "queue",
        "status_green": "OK",
        "status_yellow": "Warning",
        "status_red": "Congested",
        "queue_chart": "Queue length (last 4 hours)",
        "alerts": "Alerts",
        "no_alerts": "No alerts yet.",
        "alert_line": "**t={t:.0f} min** · {text}",
        "minute": "minute",
    },
    "tr": {
        "title": "Dinamik darboğaz ve kuyruk simülatörü",
        "caption": "Yığılmayı olmadan önce tahmin eder, sonra bir aksiyon önerir.",
        "language": "Dil",
        "scenario": "Senaryo",
        "means": "İstasyon başına ortalama işlem süresi (dk); boş = otomatik",
        "station_count": "İstasyon sayısı (boş = otomatik, 4-6)",
        "arrival": "Ortalama varış aralığı (dk)",
        "limited_buffer": "Sınırlı tampon",
        "capacity": "Tampon kapasitesi",
        "slowdown": "Yavaşlama",
        "slow_on": "Bir istasyon koşu sırasında yavaşlıyor",
        "station": "İstasyon",
        "at_minute": "Kaçıncı dakikada",
        "factor": "Yavaşlama çarpanı",
        "alerts_speed": "Uyarılar ve hız",
        "horizon": "Uyarı ufku (dk)",
        "seed": "Seed",
        "speed": "Saniyede simüle edilen dakika",
        "start": "Başlat / yeniden başlat",
        "err_means": "Boşluk veya virgülle ayrılmış 1-26 pozitif sayı girin.",
        "err_count": "{count} istasyon istendi ama {given} işlem süresi girildi.",
        "err_station": (
            "{station} istasyonu yok: "
            "hatta {available} istasyonları var. Birini seçin veya yavaşlamayı kapatın."
        ),
        "hint_start": "Kenar çubuğunda senaryoyu ayarlayın ve **Başlat / yeniden başlat**a basın.",
        "pause": "Duraklat",
        "resume": "Devam et",
        "sim_time": "Simülasyon zamanı: {now:.0f} dk",
        "queue_label": "kuyruk",
        "status_green": "Normal",
        "status_yellow": "Uyarı",
        "status_red": "Yığılma",
        "queue_chart": "Kuyruk uzunluğu (son 4 saat)",
        "alerts": "Uyarılar",
        "no_alerts": "Henüz uyarı yok.",
        "alert_line": "**t={t:.0f} dk** · {text}",
        "minute": "dakika",
    },
}


def tr(lang: Lang, key: str, **kw: object) -> str:
    """Look up a UI string; formats it when keyword arguments are given."""
    text = TEXT[lang][key]
    return text.format(**kw) if kw else text


def _pct(x: float, cap: float = 200.0) -> str:
    """Percentages from noisy rates can explode (mu_hat ~ 0); show a cap instead."""
    return f">{cap:.0f}%" if x > cap else f"{x:.0f}%"


def suggestion(
    station: str, eta: float, lam: float, mu: float, prob: float | None, lang: Lang = "en"
) -> str:
    """The advice sentence for an alert, built from its numbers."""
    tr_ = lang == "tr"
    if eta == 0:
        if tr_:
            return (
                f"{station} istasyonunda zaten yığılma var: hızını varış hızına çıkarın "
                f"veya girişi yavaşlatın."
            )
        return (
            f"Station {station} is already congested: bring its speed to at least the "
            f"arrival rate or slow the input."
        )
    if prob is not None:
        lead = (
            f"{station} istasyonunda yığılma ihtimali %{prob * 100:.0f} (medyan ~{eta:.0f} dk)"
            if tr_
            else f"{prob:.0%} chance of congestion at station {station} (median ~{eta:.0f} min)"
        )
    else:
        lead = (
            f"{station} istasyonunda ~{eta:.0f} dk sonra yığılma bekleniyor"
            if tr_
            else f"Congestion expected at station {station} in ~{eta:.0f} min"
        )
    if lam <= mu:
        if tr_:
            return f"{lead}: hızlar birbirine yakın, kuyruğu izleyin ve yedek kapasite hazır tutun."
        return f"{lead}: rates are close, so watch the queue and keep spare capacity ready."
    speed_up = (lam / mu - 1) * 100
    slow_input = (1 - mu / lam) * 100
    if tr_:
        return (
            f"{lead}: istasyonun hızını {_pct(speed_up)} artırın "
            f"veya girişi {_pct(slow_input)} yavaşlatın."
        )
    return f"{lead}: raise its speed by {_pct(speed_up)} or slow the input by {_pct(slow_input)}."
