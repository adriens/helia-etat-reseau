"""Tests unitaires du scraper — offline, fixture HTML statique."""

from __future__ import annotations

from datetime import date
from unittest.mock import MagicMock, patch

import pytest

from helia_etat_reseaux.models import COMMUNES_OFFICIELLES, Impact, Province, Service
from helia_etat_reseaux.scraper import (
    _extract_services,
    _infer_year,
    _parse_date_range,
    _split_zones,
    _to_iso,
    _transform,
    _zones_to_communes,
    parse_items,
    scrape_maintenances,
)

# ── _split_zones ──────────────────────────────────────────────────────────────


class TestSplitZones:
    def test_single(self):
        assert _split_zones("NOUMEA") == ["NOUMEA"]

    def test_comma(self):
        assert _split_zones("NOUMEA, DUMBEA") == ["NOUMEA", "DUMBEA"]

    def test_et_separator(self):
        assert _split_zones("NOUMEA et DUMBEA") == ["NOUMEA", "DUMBEA"]

    def test_comma_and_et_mixed(self):
        result = _split_zones("NOUMEA, DUMBEA et PAITA")
        assert result == ["NOUMEA", "DUMBEA", "PAITA"]

    def test_parentheses_not_split(self):
        """La virgule dans les parenthèses ne doit PAS créer de split."""
        result = _split_zones("Nouméa (Val Plaisance, Anse-Vata), Dumbea")
        assert len(result) == 2
        assert any("Val Plaisance" in z for z in result)
        assert any("Dumbea" in z for z in result)

    def test_orphan_closing_paren(self):
        """Une « ) » orpheline ne doit pas empêcher le split sur les virgules."""
        result = _split_zones("Hôtel Le Méridien, Pointe Magnin, Château Royal)")
        assert result == ["Hôtel Le Méridien", "Pointe Magnin", "Château Royal"]

    def test_slash_separator(self):
        """« Touho/Poindimié » : le slash sépare deux zones (issue #128)."""
        assert _split_zones("Touho/Poindimié") == ["Touho", "Poindimié"]
        assert _split_zones("Touho / Poindimié, Hienghène") == ["Touho", "Poindimié", "Hienghène"]

    def test_slash_inside_parentheses_not_split(self):
        assert _split_zones("Nouméa (Ducos/Magenta)") == ["Nouméa (Ducos/Magenta)"]

    def test_strips_whitespace(self):
        result = _split_zones("  NOUMEA  ,  DUMBEA  ")
        assert result == ["NOUMEA", "DUMBEA"]

    def test_nbsp_normalized(self):
        result = _split_zones("NOUMEA\xa0, DUMBEA")
        assert result == ["NOUMEA", "DUMBEA"]

    def test_entre_et_not_split(self):
        """Le « et » d'un tronçon « entre X et Y » ne sépare pas deux zones."""
        result = _split_zones("Baie de la Corbeille, route entre Kuto et l'aérodrome")
        assert result == ["Baie de la Corbeille", "route entre Kuto et l'aérodrome"]


# ── _zones_to_communes ────────────────────────────────────────────────────────


class TestZonesToCommunes:
    def test_exact_match(self):
        communes, unknown = _zones_to_communes(["Koutio"])
        assert communes == ["DUMBEA"]
        assert unknown == []

    def test_parenthetical_suffix_stripped(self):
        """Un suffixe parenthésé (rue/tribu) ne doit pas empêcher la reconnaissance."""
        communes, unknown = _zones_to_communes(["Koutio (Rue Becquerel)"])
        assert communes == ["DUMBEA"]
        assert unknown == []

    def test_meridien_pointe_magnin(self):
        zones = _split_zones("Hôtel Le Méridien, Pointe Magnin, Château Royal)")
        communes, unknown = _zones_to_communes(zones)
        assert communes == ["NOUMEA"]
        assert unknown == []

    def test_parenthetical_commune(self):
        communes, unknown = _zones_to_communes(["La Foa (Pocquereux)"])
        assert communes == ["LA FOA"]
        assert unknown == []

    def test_apogotti_variant(self):
        """Variante orthographique 'Apogotti' (deux t) reconnue comme Dumbéa."""
        communes, unknown = _zones_to_communes(["Apogotti"])
        assert communes == ["DUMBEA"]
        assert unknown == []

    def test_zones_octobre_2026(self):
        """Zones apparues sur helia.nc début octobre 2026 (issues #94-#99)."""
        zones = ["Mon-Dore", "Hienghène", "Sarraméa", "Tadine", "Fayaoué", "Hapetra", "PK5"]
        communes, unknown = _zones_to_communes(zones)
        assert communes == [
            "MONT-DORE",
            "HIENGHENE",
            "SARRAMEA",
            "MARE",
            "OUVEA",
            "LIFOU",
            "NOUMEA",
        ]
        assert unknown == []

    def test_zones_novembre_2026(self):
        """Zones apparues sur helia.nc début novembre 2026 (issue #109)."""
        cases = [
            (["Logicoop", "Tindu", "ZI de Ducos"], ["NOUMEA"]),
            (["Penelo"], ["MARE"]),
            (["La Crouen", "Nanon Kénérou", "Ema", "mine de Méa"], ["CANALA", "KOUAOUA"]),
            (["Baie de la Corbeille", "route entre Kuto et l'aérodrome"], ["ILE DES PINS"]),
        ]
        for zones, expected in cases:
            communes, unknown = _zones_to_communes(zones)
            assert communes == expected
            assert unknown == []

    def test_zones_teganpaik(self):
        """« Tribus et environs de Teganpaik, Saint Louis, Tewade » (issues #117, #118)."""
        zones = _split_zones("Tribus et environs de Teganpaik, Saint Louis, Tewade")
        assert zones == ["Tribus", "environs de Teganpaik", "Saint Louis", "Tewade"]
        communes, unknown = _zones_to_communes(zones)
        assert communes == ["TOUHO", "MONT-DORE"]
        assert unknown == []

    def test_zones_issue_131(self):
        """« Usine Prony » : usine Prony Resources, Baie Nord, Mont-Dore (issues #131, #132)."""
        for raw in ("Usine Prony", "Prony"):
            communes, unknown = _zones_to_communes(_split_zones(raw))
            assert communes == ["MONT-DORE"]
            assert unknown == []

    def test_zones_issue_135(self):
        """« Tribu de Kélé, RT1 » : tribu de Moindou, RT1 générique (issue #135)."""
        communes, unknown = _zones_to_communes(_split_zones("Tribu de Kélé, RT1"))
        assert communes == ["MOINDOU"]
        assert unknown == []

    def test_zones_issue_128(self):
        """Ouégoa avec détail parenthésé et « Touho/Poindimié » (issue #128)."""
        cases = [
            (
                "Ouégoa (Paimboas, Ouégoa,tribu de Wahone dans la vallée de Paimboa)",
                ["OUEGOA"],
            ),
            ("Touho/Poindimié", ["TOUHO", "POINDIMIE"]),
        ]
        for raw, expected in cases:
            communes, unknown = _zones_to_communes(_split_zones(raw))
            assert communes == expected
            assert unknown == []

    def test_zones_issue_125(self):
        """Coupures 4G du 01/12/2026 : Païta (Timbia, Karikaté) et Nouméa (Tina, PK7) (issue #125)."""
        cases = [
            ("Timbia (lotissements Sud et Ouest), Hauts de Karikaté", ["PAITA"]),
            ("Tina sur mer, PK7, Normandie", ["NOUMEA"]),
            ("Tina Golf", ["NOUMEA"]),
            ("Karikaté", ["PAITA"]),
        ]
        for raw, expected in cases:
            communes, unknown = _zones_to_communes(_split_zones(raw))
            assert communes == expected
            assert unknown == []

    def test_genuinely_unknown_zone(self):
        communes, unknown = _zones_to_communes(["ZoneInexistante"])
        assert communes == []
        assert unknown == ["ZoneInexistante"]


class TestExtractServices:
    @pytest.mark.parametrize(
        ("text", "expected"),
        [
            (
                "Ralentissement sur le réseau Internet Mobile et Fixe",
                ["INTERNET_FIXE", "INTERNET_MOBILE"],
            ),
            (
                "30 minutes de coupure sur l'Internet et la téléphonie Fixe fibre optique",
                ["TELEPHONIE_FIXE", "INTERNET_FIXE", "FIBRE_OPTIQUE"],
            ),
            (
                "Coupure des services de téléphonie et Internet Mobile et Fixe sur cuivre",
                [
                    "TELEPHONIE_FIXE",
                    "INTERNET_FIXE",
                    "TELEPHONIE_MOBILE",
                    "INTERNET_MOBILE",
                    "RESEAU_CUIVRE",
                ],
            ),
            (
                "Coupure de 30 min sur la téléphonie et l'Internet Mobile",
                ["TELEPHONIE_MOBILE", "INTERNET_MOBILE"],
            ),
            (
                "Téléphonie et Internet fixe et cuivre - Coupure de 20 à 30min",
                ["TELEPHONIE_FIXE", "INTERNET_FIXE", "RESEAU_CUIVRE"],
            ),
            ("Coupure sur la téléphonie mobile de la zone", ["TELEPHONIE_MOBILE"]),
        ],
    )
    def test_service_qualifier_lists(self, text, expected):
        assert _extract_services(text) == expected

    @pytest.mark.parametrize(
        "text, expected",
        [
            ("Perturbation du services IMoD et recharges", ["IMOD", "RECHARGES"]),
            (
                "Pas de saisie possible (eSIM, revendeurs et CSNO)",
                ["ESIM", "REVENDEURS", "CSNO"],
            ),
        ],
    )
    def test_commercial_services(self, text, expected):
        assert _extract_services(text) == expected

    def test_numeros_courts_et_application(self):
        text = "Suspension des numéros courts et indisponibilité de l'application Helia NC"
        assert _extract_services(text) == ["NUMEROS_COURTS", "APPLICATION_HELIA_NC"]

    def test_latence_maps_to_internet(self):
        assert _extract_services("Augmentation de la latence (20ms)") == [
            "INTERNET_FIXE",
            "INTERNET_MOBILE",
        ]

    @pytest.mark.parametrize("text", ["Coupure des services 4G", "Coupure des services 3G"])
    def test_generation_reseau_maps_to_internet_mobile(self, text):
        assert _extract_services(text) == ["INTERNET_MOBILE"]


# ── _parse_date_range ─────────────────────────────────────────────────────────


class TestParseDateRange:
    def test_single_day(self):
        assert _parse_date_range("16 juillet 2026") == (date(2026, 7, 16), date(2026, 7, 16))

    def test_au_range(self):
        assert _parse_date_range("2 au 4 juillet 2026") == (date(2026, 7, 2), date(2026, 7, 4))

    def test_dash_list(self):
        """Liste de jours '7-8-9 juillet 2026' -> plage du 1er au dernier."""
        assert _parse_date_range("7-8-9 juillet 2026") == (date(2026, 7, 7), date(2026, 7, 9))

    def test_dash_pair(self):
        assert _parse_date_range("7-8 juillet 2026") == (date(2026, 7, 7), date(2026, 7, 8))

    def test_ampersand_pair(self):
        """'07 & 08 octobre 2026' -> plage du 7 au 8."""
        assert _parse_date_range("07 & 08 octobre 2026") == (
            date(2026, 10, 7),
            date(2026, 10, 8),
        )

    def test_unparseable_raises(self):
        with pytest.raises(ValueError, match="Date non parseable"):
            _parse_date_range("la semaine prochaine")

    def test_du_prefix_and_repeated_month(self):
        """'Du 17 août au 19 août' — préfixe 'Du', mois répété, année absente."""
        start, end = _parse_date_range("Du 17 août au 19 août")
        assert (start.day, start.month) == (17, 8)
        assert (end.day, end.month) == (19, 8)
        assert start.year == end.year

    def test_cross_month_range(self):
        assert _parse_date_range("30 août au 2 septembre 2026") == (
            date(2026, 8, 30),
            date(2026, 9, 2),
        )

    def test_year_defaults_to_current(self):
        start, _ = _parse_date_range("16 juillet")
        assert start == date(date.today().year, 7, 16)

    def test_unknown_month_raises(self):
        with pytest.raises(ValueError, match="Mois inconnu"):
            _parse_date_range("3 brumaire 2026")


class TestZonesParenthesees:
    def test_paren_holds_the_commune(self):
        """'Tendéa (Farino)' — la parenthèse porte la commune, pas un détail."""
        communes, unknown = _zones_to_communes(["Tendéa (Farino)"])
        assert communes == ["FARINO"]
        assert unknown == []

    def test_paren_holds_a_detail(self):
        """Le cas inverse reste géré : la base l'emporte."""
        communes, unknown = _zones_to_communes(["Koutio (Rue Becquerel)"])
        assert communes == ["DUMBEA"]
        assert unknown == []

    def test_both_unknown_stays_unknown(self):
        communes, unknown = _zones_to_communes(["Zorglub (Zorglubville)"])
        assert communes == []
        assert unknown == ["Zorglub (Zorglubville)"]

    def test_commune_before_paren_details(self):
        """'Mont-Dore (Boulari, …)' — Boulari est au Mont-Dore, pas à Nouméa."""
        communes, unknown = _zones_to_communes(["Mont-Dore (Boulari, Complexe Boewa)", "Boulari"])
        assert communes == ["MONT-DORE"]
        assert unknown == []


class TestZonesGeneriques:
    def test_generic_zone_is_skipped(self):
        """« Koulnoué, Village, Pindache » : « Village » seul n'est pas une zone inconnue."""
        communes, unknown = _zones_to_communes(["Koulnoué", "Village", "Pindache"])
        assert communes == ["HIENGHENE"]
        assert unknown == []

    def test_generic_zone_alone_yields_no_commune(self):
        assert _zones_to_communes(["Village"]) == ([], [])


class TestInferYear:
    def test_same_month_stays_current_year(self):
        assert _infer_year(8, today=date(2026, 8, 19)) == 2026

    def test_recent_past_stays_current_year(self):
        assert _infer_year(7, today=date(2026, 8, 19)) == 2026

    def test_december_to_january_rolls_over(self):
        """En décembre, un « janvier » annoncé vise l'année suivante."""
        assert _infer_year(1, today=date(2026, 12, 20)) == 2027


# ── _to_iso ───────────────────────────────────────────────────────────────────


class TestToIso:
    def test_format(self):
        result = _to_iso(date(2026, 6, 4), 23, 0)
        assert result == "2026-06-04T23:00:00+11:00"

    def test_midnight(self):
        result = _to_iso(date(2026, 6, 4), 0, 0)
        assert result == "2026-06-04T00:00:00+11:00"

    def test_padding(self):
        result = _to_iso(date(2026, 1, 1), 5, 5)
        assert result == "2026-01-01T05:05:00+11:00"

    def test_timezone_suffix(self):
        assert _to_iso(date(2026, 6, 1), 12, 30).endswith("+11:00")


# ── parse_items ───────────────────────────────────────────────────────────────


class TestParseItems:
    def test_returns_list(self, fixture_html):
        items = parse_items(fixture_html)
        assert isinstance(items, list)

    def test_not_empty(self, fixture_html):
        items = parse_items(fixture_html)
        assert len(items) > 0, "Aucune maintenance parsée depuis la fixture"

    def test_required_keys(self, fixture_html):
        for item in parse_items(fixture_html):
            assert "date" in item
            assert "Créneau d'intervention" in item
            assert "Zone concernée" in item
            assert "Impacts" in item

    def test_date_non_empty(self, fixture_html):
        for item in parse_items(fixture_html):
            assert item["date"].strip()

    def test_zone_non_empty(self, fixture_html):
        for item in parse_items(fixture_html):
            assert item["Zone concernée"].strip()

    def test_aucune_maintenance_programmee(self):
        html = """
        <div class="collapse-item" data-component-id="ui_suite_akabia:collapse">
          <div class="collapse-header"><div class="left">
            <p class="title-accordion" role="heading" aria-level="3">Aucune maintenance programmée</p>
          </div></div>
        </div>
        """
        assert parse_items(html) == []


# ── scrape_maintenances (avec mock HTTP) ──────────────────────────────────────


class TestScrapeMaintenancesMocked:
    def test_returns_maintenance_objects(self, fixture_html):
        mock_resp = MagicMock()
        mock_resp.text = fixture_html
        mock_resp.raise_for_status = MagicMock()

        with patch("helia_etat_reseaux.scraper.requests.get", return_value=mock_resp):
            items = scrape_maintenances()

        assert isinstance(items, list)
        assert len(items) > 0

    def test_ids_are_unique(self, fixture_html):
        mock_resp = MagicMock()
        mock_resp.text = fixture_html
        mock_resp.raise_for_status = MagicMock()

        with patch("helia_etat_reseaux.scraper.requests.get", return_value=mock_resp):
            items = scrape_maintenances()

        ids = [m.id for m in items]
        assert len(ids) == len(set(ids)), "Des id dupliqués ont été générés"

    def test_id_format(self, fixture_html):
        mock_resp = MagicMock()
        mock_resp.text = fixture_html
        mock_resp.raise_for_status = MagicMock()

        with patch("helia_etat_reseaux.scraper.requests.get", return_value=mock_resp):
            items = scrape_maintenances()

        import re

        for m in items:
            assert re.match(r"^[0-9a-f]{8}$", m.id), f"id invalide : {m.id!r}"

    def test_communes_are_official(self, fixture_html):
        mock_resp = MagicMock()
        mock_resp.text = fixture_html
        mock_resp.raise_for_status = MagicMock()

        with patch("helia_etat_reseaux.scraper.requests.get", return_value=mock_resp):
            items = scrape_maintenances()

        for m in items:
            for c in m.communes_concernees:
                assert c in COMMUNES_OFFICIELLES, (
                    f"Commune non officielle {c!r} dans la maintenance {m.id}"
                )

    def test_timestamps_order(self, fixture_html):
        mock_resp = MagicMock()
        mock_resp.text = fixture_html
        mock_resp.raise_for_status = MagicMock()

        with patch("helia_etat_reseaux.scraper.requests.get", return_value=mock_resp):
            items = scrape_maintenances()

        for m in items:
            assert m.timestamp_debut <= m.timestamp_fin, f"début > fin pour {m.id}"

    def test_services_enum(self, fixture_html):
        mock_resp = MagicMock()
        mock_resp.text = fixture_html
        mock_resp.raise_for_status = MagicMock()

        with patch("helia_etat_reseaux.scraper.requests.get", return_value=mock_resp):
            items = scrape_maintenances()

        for m in items:
            for s in m.services:
                assert isinstance(s, Service)

    def test_impact_enum(self, fixture_html):
        mock_resp = MagicMock()
        mock_resp.text = fixture_html
        mock_resp.raise_for_status = MagicMock()

        with patch("helia_etat_reseaux.scraper.requests.get", return_value=mock_resp):
            items = scrape_maintenances()

        for m in items:
            assert isinstance(m.impact, Impact)

    def test_provinces_derived(self, fixture_html):
        mock_resp = MagicMock()
        mock_resp.text = fixture_html
        mock_resp.raise_for_status = MagicMock()

        with patch("helia_etat_reseaux.scraper.requests.get", return_value=mock_resp):
            items = scrape_maintenances()

        for m in items:
            assert len(m.provinces_concernees) >= 1
            for p in m.provinces_concernees:
                assert isinstance(p, Province)

    def test_est_toute_nc_coherence(self, fixture_html):
        mock_resp = MagicMock()
        mock_resp.text = fixture_html
        mock_resp.raise_for_status = MagicMock()

        with patch("helia_etat_reseaux.scraper.requests.get", return_value=mock_resp):
            items = scrape_maintenances()

        for m in items:
            if m.est_toute_nc:
                assert m.nb_communes_concernees == len(COMMUNES_OFFICIELLES)

    def test_http_error_raises_runtime(self):
        import requests as req

        mock_resp = MagicMock()
        mock_resp.raise_for_status.side_effect = req.exceptions.HTTPError("503")

        with (
            patch("helia_etat_reseaux.scraper.requests.get", return_value=mock_resp),
            pytest.raises(RuntimeError, match="3"),
        ):
            scrape_maintenances()

    def test_stable_id_between_scrapes(self, fixture_html):
        """Le même HTML doit produire les mêmes ids."""
        mock_resp = MagicMock()
        mock_resp.text = fixture_html
        mock_resp.raise_for_status = MagicMock()

        with patch("helia_etat_reseaux.scraper.requests.get", return_value=mock_resp):
            first = {m.id for m in scrape_maintenances()}
            second = {m.id for m in scrape_maintenances()}

        assert first == second, "Les ids ne sont pas stables entre deux scrapes du même HTML"


class TestImpactsVides:
    def test_empty_impacts_gives_a_determiner(self):
        """Champ « Impacts » vide sur helia.nc → service et impact A_DETERMINER (issue #128)."""
        item = {
            "date": "08 décembre 2026",
            "Créneau d'intervention": "10h00 à 12H00",
            "Zone concernée": "Touho/Poindimié",
            "Impacts": "",
        }
        m = _transform(item, "2026-12-04T00:00:00+11:00")
        assert m.services == [Service.A_DETERMINER]
        assert m.impact == Impact.A_DETERMINER
        assert m.communes_concernees == ["TOUHO", "POINDIMIE"]
