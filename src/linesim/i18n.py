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
        "slow_for": "Slowdown lasts (minutes)",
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
        "detail": "Station detail",
        "pick_station": "Station (blank = most congested)",
        "lam_hat": "Arrival rate (λ̂, per min)",
        "mu_hat": "Service rate (μ̂, per min)",
        "rho": "Utilization (ρ = λ̂/μ̂)",
        "eta": "Time to alarm level",
        "eta_none": "none",
        "eta_now": "already there",
        "eta_min": "{n:.0f} min",
        "series_history": "measured",
        "series_forecast": "forecast",
        "series_alarm": "alarm level",
        "series_whatif": "what if +{pct}% speed",
        "whatif": "What if: raise this station's speed by",
        "whatif_result": "With +{pct}% speed, time to alarm level: {eta}.",
        "detail_wait": "Not enough data yet.",
        "respond_on": "Offer fixes for congestion and add random disturbances",
        "retry_after": "Offer new fixes after (min)",
        "calm_after": "Calm time before a disturbance (min)",
        "propose_title": "Congestion at station {station}: choose a fix",
        "opt_speed_up": "Speed up {station} by {percent}%",
        "opt_extra_station": "Open an extra station {station}2 below {station}",
        "opt_slow_upstream": "Slow the stations before {station} by {percent}%",
        "opt_warehouse": "Send the excess items of {station} to the warehouse",
        "opt_nothing": "Do nothing",
        "waiting_for_choice": "Simulation is paused until you choose.",
        "ev_declined": "{station}: no action taken",
        "ev_proposed": "{station}: two fixes offered",
        "ev_applied": "{station}: applied. {what}",
        "ev_resolved": "{station}: congestion over, fixes undone",
        "ev_expired": "{station}: the queue shrank by itself, proposal dropped",
        "ev_returned": "{station}: warehouse emptied, items are back",
        "ev_disturbance": "Station {station} slowed down (x{value})",
        "ev_recovered": "Station {station} is back to normal speed",
        "events": "Event log",
        "no_events": "Nothing has happened yet.",
        "helper_busy": "working",
        "helper_idle": "idle",
        "helper_closing": "closing",
        "warehouse_label": "warehouse {n}",
        "fixes_active": "fixes: {what}",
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
        "slow_for": "Yavaşlama süresi (dakika)",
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
        "detail": "İstasyon detayı",
        "pick_station": "İstasyon (boş = en yoğun olan)",
        "lam_hat": "Varış hızı (λ̂, dk başına)",
        "mu_hat": "Servis hızı (μ̂, dk başına)",
        "rho": "Kullanım oranı (ρ = λ̂/μ̂)",
        "eta": "Alarm seviyesine kalan süre",
        "eta_none": "yok",
        "eta_now": "zaten ulaştı",
        "eta_min": "{n:.0f} dk",
        "series_history": "ölçülen",
        "series_forecast": "tahmin",
        "series_alarm": "alarm seviyesi",
        "series_whatif": "ya hızı %{pct} artırsam",
        "whatif": "Ya olsaydı: bu istasyonun hızını şu kadar artır",
        "whatif_result": "Hız %{pct} artarsa alarm seviyesine kalan süre: {eta}.",
        "detail_wait": "Henüz yeterli veri yok.",
        "respond_on": "Yığılmaya çözüm öner ve rastgele arızalar ekle",
        "retry_after": "Yeni çözüm önerme süresi (dk)",
        "calm_after": "Arızadan önceki sakin süre (dk)",
        "propose_title": "{station} istasyonunda yığılma: bir çözüm seçin",
        "opt_speed_up": "{station} hızını %{percent} artır",
        "opt_extra_station": "{station} altına ek istasyon aç ({station}2)",
        "opt_slow_upstream": "{station} öncesi istasyonları %{percent} yavaşlat",
        "opt_warehouse": "{station} fazla ürünlerini depoya aktar",
        "opt_nothing": "Bir şey yapma",
        "waiting_for_choice": "Siz seçene kadar simülasyon duraklatıldı.",
        "ev_declined": "{station}: bir şey yapılmadı",
        "ev_proposed": "{station}: iki çözüm önerildi",
        "ev_applied": "{station}: uygulandı. {what}",
        "ev_resolved": "{station}: yığılma bitti, çözümler geri alındı",
        "ev_expired": "{station}: kuyruk kendiliğinden eridi, öneri kaldırıldı",
        "ev_returned": "{station}: depo boşaldı, ürünler geri döndü",
        "ev_disturbance": "{station} istasyonu yavaşladı (x{value})",
        "ev_recovered": "{station} istasyonu normal hıza döndü",
        "events": "Olay günlüğü",
        "no_events": "Henüz bir şey olmadı.",
        "helper_busy": "çalışıyor",
        "helper_idle": "boşta",
        "helper_closing": "kapanıyor",
        "warehouse_label": "depo {n}",
        "fixes_active": "çözümler: {what}",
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


def option_label(lang: Lang, kind: str, station: str, percent: int | None) -> str:
    """One-line description of a fix, e.g. "Speed up C by 40%"."""
    return tr(lang, f"opt_{kind}", station=station, percent=percent)
