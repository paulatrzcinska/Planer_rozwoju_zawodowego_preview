"""Wspólna lista stanowisk dla profilu użytkownika i ofert pracy."""

STANOWISKA: list[str] = [
    "Backend Developer",
    "Frontend Developer",
    "Fullstack Developer",
    "Mobile Developer",
    "Embedded Developer",
    "DevOps Engineer",
    "Tester / QA Engineer",
    "Data Engineer / Analityk danych",
    "AI / ML Engineer",
    "Specjalista ds. bezpieczeństwa",
    "Architekt IT",
    "Administrator systemów",
    "Help Desk / IT Support",
]

# Kategoria oferty w No Fluff Jobs -> stanowisko z listy powyżej.
# Kategorie spoza mapy (np. finance, marketing, projectManager) są pomijane przez scraper.
NOFLUFFJOBS_KATEGORIE: dict[str, str] = {
    "backend": "Backend Developer",
    "frontend": "Frontend Developer",
    "fullstack": "Fullstack Developer",
    "mobile": "Mobile Developer",
    "embedded": "Embedded Developer",
    "devops": "DevOps Engineer",
    "testing": "Tester / QA Engineer",
    "data": "Data Engineer / Analityk danych",
    "artificialIntelligence": "AI / ML Engineer",
    "security": "Specjalista ds. bezpieczeństwa",
    "architecture": "Architekt IT",
    "sysAdministrator": "Administrator systemów",
    "support": "Help Desk / IT Support",
}

# Preferowany kierunek rozwoju (kategoria technologii) -> stanowisko, którego oferty
# reprezentują ten kierunek. Przypisanie sprawdzone na danych z 25.11.2026: dla
# każdej kategorii jest to stanowisko, w którego ofertach technologie z tej kategorii mają
# największy łączny udział. Wyjątki: „bazy danych” -> Data Engineer (zamiast Fullstack),
# „sieci” -> Administrator systemów (remis). Kategoria „metodyki” nie ma stanowiska.
KIERUNEK_STANOWISKO: dict[str, str] = {
    "frontend": "Frontend Developer",
    "backend": "Backend Developer",
    "mobile": "Mobile Developer",
    "DevOps": "DevOps Engineer",
    "chmura": "DevOps Engineer",
    "testowanie": "Tester / QA Engineer",
    "dane": "Data Engineer / Analityk danych",
    "bazy danych": "Data Engineer / Analityk danych",
    "AI": "AI / ML Engineer",
    "bezpieczeństwo": "Specjalista ds. bezpieczeństwa",
    "administracja systemami": "Administrator systemów",
    "sieci": "Administrator systemów",
}
