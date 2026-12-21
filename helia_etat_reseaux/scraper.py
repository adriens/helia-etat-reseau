from __future__ import annotations

import hashlib
import re
import time
from datetime import UTC, date, datetime, timedelta

import requests
from bs4 import BeautifulSoup

from .models import COMMUNES_OFFICIELLES, COMMUNES_PAR_PROVINCE, Maintenance, Province

SOURCE_URL = "https://helia.nc/etat-du-reseau"
NC_TZ = "+11:00"

ALL_COMMUNES = sorted(COMMUNES_OFFICIELLES)

ZONE_TO_COMMUNE: dict[str, str] = {
    "Houailou": "HOUAILOU",
    "Houaïlou": "HOUAILOU",
    "Poindimié": "POINDIMIE",
    "Ponerihouen": "PONERIHOUEN",
    "Ponérihouen": "PONERIHOUEN",
    "Hienghene": "HIENGHENE",
    "Mont Dore": "MONT-DORE",
    "Mont-Dore": "MONT-DORE",
    "Koumac": "KOUMAC",
    "Koumax": "KOUMAC",
    "Voh": "VOH",
    "Pouembout": "POUEMBOUT",
    "Boulouparis": "BOULOUPARIS",
    "Koné": "KONE",
    "Bourail": "BOURAIL",
    "Paita": "PAITA",
    "Païta": "PAITA",
    "Farino": "FARINO",
    "Pic Boucher": "FARINO",
    "Dumbéa": "DUMBEA",
    "Lifou": "LIFOU",
    "Ouvéa": "OUVEA",
    "Kaala Gomen": "KAALA-GOMEN",
    "Kaala-Gomen": "KAALA-GOMEN",
    "La Foa": "LA FOA",
    "Poya": "POYA",
    "Chepenehe": "LIFOU",
    "Gossanah": "LIFOU",
    "Pinhyp": "LIFOU",
    "We": "LIFOU",
    "Wé": "LIFOU",
    "Jozip": "LIFOU",
    "Luengoni": "LIFOU",
    "Hapétra": "LIFOU",
    "Fayahoué": "OUVEA",
    "TADINE (Maré)": "MARE",
    "La Coulée": "MONT-DORE",
    "Plum": "MONT-DORE",
    "Prony": "MONT-DORE",
    "Usine Prony": "MONT-DORE",
    "Cosmogolf": "MONT-DORE",
    "Koghis": "MONT-DORE",
    "Kafeate": "MONT-DORE",
    "Nouméa": "NOUMEA",
    "Nouméa (Val Plaisance, Anse-Vata)": "NOUMEA",
    "Boulari": "MONT-DORE",
    "Robinson": "NOUMEA",
    "Cassis": "NOUMEA",
    "Le Cap": "NOUMEA",
    "Kaméré": "NOUMEA",
    "PK4": "NOUMEA",
    "PK7": "NOUMEA",
    "Normandie": "NOUMEA",
    "Tina": "NOUMEA",
    "Tina sur mer": "NOUMEA",
    "Tina Golf": "NOUMEA",
    "Tuband": "NOUMEA",
    "Vallée des colons": "NOUMEA",
    "Vallée des Colons": "NOUMEA",
    "Magenta": "NOUMEA",
    "Point aux Longs Cous": "NOUMEA",
    "Pointe aux Longs Cous": "NOUMEA",
    "Tamoa": "PAITA",
    # Karikaté est un quartier de Païta (et non de Voh)
    "Karikaté": "PAITA",
    "Hauts de Karikaté": "PAITA",
    "Timbia": "PAITA",
    "Tontouta": "PAITA",
    "Katiramona": "PAITA",
    "Beauvallon": "PAITA",
    "Naia": "PAITA",
    "Naïa": "PAITA",
    "Val Suzon": "PAITA",
    "Mont Mou": "PAITA",
    "Tiaré": "PAITA",
    "fayard": "PAITA",
    "Pont des français": "MONT-DORE",
    "Pont des Français": "MONT-DORE",
    "mou": "PAITA",
    "Savannah": "DUMBEA",
    "Zico": "DUMBEA",
    "Koutio": "DUMBEA",
    "Butte de Koutio": "DUMBEA",
    "Apogoti": "DUMBEA",
    "Apogotti": "DUMBEA",
    "Néméara": "BOURAIL",
    "Paya": "BOURAIL",
    "Nessadiou": "BOURAIL",
    "Boghen": "BOURAIL",
    "Gouaro": "BOURAIL",
    "Ouenghi": "BOULOUPARIS",
    "Bouraké": "BOULOUPARIS",
    "Tomo": "BOULOUPARIS",
    "Nakutakouin": "BOULOUPARIS",
    "Nondoué": "BOULOUPARIS",
    "Ouatom": "BOULOUPARIS",
    "Ouitchambo": "HOUAILOU",
    "Poro": "HOUAILOU",
    "Monea": "HOUAILOU",
    "Vavouto": "KONE",
    "Colnette": "KOUMAC",
    "Ouaco": "KOUMAC",
    "Gomen": "KAALA-GOMEN",
    "Arama": "POUM",
    "Tchamba": "PONERIHOUEN",
    "Coula": "PONERIHOUEN",
    "Kédeigne": "LIFOU",
    "Kumo": "HIENGHENE",
    "Temala": "VOH",
    "Népoui": "POYA",
    "Nepoui": "POYA",
    "Nékou": "POYA",
    "Netea": "POYA",
    "Nepou 2": "POYA",
    "Col des Citrons": "POYA",
    "Kradji": "POYA",
    "Gohapin": "POYA",
    "Nekiai": "POYA",
    "Beaupré": "BOURAIL",
    "Cap": "BOURAIL",
    "Poo": "BOURAIL",
    "Couli": "MOINDOU",
    "Touho": "TOUHO",
    "Yaté": "YATE",
    "Thio": "THIO",
    "Canala": "CANALA",
    "Malabou": "POUM",
    "Karembe": "KOUMAC",
    "Pouebo": "POUEBO",
    "Ouégoa": "OUEGOA",
    "Ouegoa": "OUEGOA",
    "Poum": "POUM",
    "Tiabet": "POUM",
    "Belep": "BELEP",
    "Hienghène": "HIENGHENE",
    "Mon-Dore": "MONT-DORE",
    "Moindou": "MOINDOU",
    "Kouaoua": "KOUAOUA",
    "Sarraméa": "SARRAMEA",
    "Porte de Fer": "NOUMEA",
    "Galliéni": "NOUMEA",
    "Nouville": "NOUMEA",
    "PK5": "NOUMEA",
    "Vélodrome": "NOUMEA",
    "Ducos": "NOUMEA",
    "Dumbéa sur mer": "DUMBEA",
    "pointe à la Dorade": "DUMBEA",
    "Zac Panda": "DUMBEA",
    "Inco Base Vie": "MONT-DORE",
    "Tadine": "MARE",
    "La Roche": "MARE",
    "Fayaoué": "OUVEA",
    "Hapetra": "LIFOU",
    "Kedeigne": "LIFOU",
    "Mou": "LIFOU",
    "Kouma": "LA FOA",
    "Néoupi": "POYA",
    "Tribus de Medu": "MARE",
    "Tribu de Cengeite": "MARE",
    "Tribus de Thogone": "MARE",
    "Eni": "MARE",
    "Wabao": "MARE",
    "Ro": "MARE",
    "Hôtel Nengone": "MARE",
    "Kuendu beach": "MARE",
    "Tiga": "MARE",
    "Receiving": "NOUMEA",
    "Motor-Pool": "NOUMEA",
    "Logicoop": "NOUMEA",
    "Tindu": "NOUMEA",
    "ZI de Ducos": "NOUMEA",
    "Penelo": "MARE",
    "Pénélo": "MARE",
    "La Crouen": "CANALA",
    "Nanon Kénérou": "CANALA",
    "Nanon-Kénérou": "CANALA",
    "Ema": "CANALA",
    "Emma": "CANALA",
    "mine de Méa": "KOUAOUA",
    "Méa": "KOUAOUA",
    "Ile des Pins": "ILE DES PINS",
    "Île des Pins": "ILE DES PINS",
    "Baie de la Corbeille": "ILE DES PINS",
    "Kuto": "ILE DES PINS",
    "ZI Ducos": "NOUMEA",
    "Baie des citrons": "NOUMEA",
    "Baie des Citrons": "NOUMEA",
    "Marina du CNC": "NOUMEA",
    "Îlot Maître": "NOUMEA",
    "Ilot Maître": "NOUMEA",
    "Port Autonome": "NOUMEA",
    "Petite Rade": "NOUMEA",
    "Anse du Tir": "NOUMEA",
    "Hôtel le Méridien": "NOUMEA",
    "Hôtel Le Méridien": "NOUMEA",
    "Pointe Magnin": "NOUMEA",
    "Château Royal": "NOUMEA",
    "Faubourg Blanchot": "NOUMEA",
    "Trianon": "NOUMEA",
    "Quartier Latin": "NOUMEA",
    "Place Bir Hakeim": "NOUMEA",
    "Golf de Tina": "NOUMEA",
    "Gold de Tina": "NOUMEA",
    "baie de Tina": "NOUMEA",
    "Baie de Tina": "NOUMEA",
    "Vallée de Hienghène": "HIENGHENE",
    "Koulnoué": "HIENGHENE",
    "Hôtel Koulnoué Village": "HIENGHENE",
    "Pindache": "HIENGHENE",
    "Lindéralique": "HIENGHENE",
    "Tendo": "HIENGHENE",
    "routes de Tendo": "HIENGHENE",
    "Tiendanite": "HIENGHENE",
    "Nessakouya": "PONERIHOUEN",
    "Teganpaik": "TOUHO",
    "Téganpaïk": "TOUHO",
    "Tewade": "TOUHO",
    "Tewadé": "TOUHO",
    "Tiouandé": "TOUHO",
    "Saint Louis": "MONT-DORE",
    "Saint-Louis": "MONT-DORE",
    "Tribu de Kélé": "MOINDOU",
    "Kélé": "MOINDOU",
}

# Libellés génériques sans commune propre (« Koulnoué, Village, Pindache ») :
# ignorés sans être signalés comme zones inconnues.
# « RT1 » (route territoriale 1) traverse plusieurs communes de la côte ouest.
GENERIC_ZONES = {"Village", "Tribus", "RT1"}

MONTHS = {
    "janvier": 1,
    "février": 2,
    "mars": 3,
    "avril": 4,
    "mai": 5,
    "juin": 6,
    "juillet": 7,
    "août": 8,
    "septembre": 9,
    "octobre": 10,
    "novembre": 11,
    "décembre": 12,
}

IMPACT_PATTERNS = [
    (re.compile(r"coupure de 20 à 30", re.I), "COUPURE_20_30_MIN"),
    (re.compile(r"coupure de 30", re.I), "COUPURE_30_MIN"),
]

IMPACT_DUREE: dict[str, tuple[int, int] | None] = {
    "COUPURE_20_30_MIN": (20, 30),
    "COUPURE_30_MIN": (30, 30),
    "A_DETERMINER": None,
}


# ---------------------------------------------------------------------------
# Fetch
# ---------------------------------------------------------------------------


def fetch_html(url: str = SOURCE_URL, retries: int = 3, backoff: float = 2.0) -> str:
    for attempt in range(1, retries + 1):
        try:
            r = requests.get(url, timeout=15)
            r.raise_for_status()
            return r.text
        except requests.RequestException as exc:
            if attempt == retries:
                raise RuntimeError(f"Scrape échoué après {retries} tentatives : {exc}") from exc
            time.sleep(backoff**attempt)


# ---------------------------------------------------------------------------
# Parse HTML
# ---------------------------------------------------------------------------


def parse_items(html: str) -> list[dict]:
    soup = BeautifulSoup(html, "html.parser")
    items = []
    for block in soup.find_all("div", class_="collapse-item"):
        body = block.find("div", class_="collapse-body")
        if body is None:
            # Bloc sans corps : état vide « Aucune maintenance programmée »
            continue
        date_raw = block.find("p", class_="title-accordion").get_text(strip=True)
        for ul in body.find_all("ul"):
            fields: dict[str, str] = {}
            for li in ul.find_all("li", recursive=False):
                label_tag = li.find("strong")
                if not label_tag:
                    continue
                key = label_tag.get_text(strip=True).rstrip(":").strip()
                val = li.get_text(" ", strip=True)
                val = val.replace(label_tag.get_text(" ", strip=True), "").lstrip(": ").strip()
                fields[key] = val
            if fields:
                items.append({"date": date_raw, **fields})
    return items


# ---------------------------------------------------------------------------
# Parsing helpers
# ---------------------------------------------------------------------------


def _month_num(month_name: str) -> int:
    m = MONTHS.get(month_name.lower())
    if m is None:
        raise ValueError(f"Mois inconnu : {month_name!r}")
    return m


def _infer_year(month: int, today: date | None = None) -> int:
    """Année implicite quand la source l'omet.

    L'année courante, ou la suivante si le mois est nettement passé — les
    maintenances annoncées sont à venir (bascule décembre → janvier).
    """
    today = today or date.today()
    return today.year + 1 if month < today.month - 6 else today.year


def _parse_date_range(date_str: str) -> tuple[date, date]:
    # « Du 17 août au 19 août » : préfixe et année sont optionnels sur helia.nc
    date_str = re.sub(r"^[Dd]u\s+", "", date_str.strip())
    range_m = re.match(r"^(\d+)(?:\s+(\S+))?\s+au\s+(\d+)\s+(\S+)(?:\s+(\d+))?$", date_str)
    # « 7-8-9 juillet » ou « 07 & 08 octobre »
    list_m = re.match(r"^(\d+(?:\s*[-&]\s*\d+)+)\s+(\S+)(?:\s+(\d+))?$", date_str)
    single_m = re.match(r"^(\d+)\s+(\S+)(?:\s+(\d+))?$", date_str)
    if range_m:
        d1, month1_name, d2, month2_name, year = range_m.groups()
        m2 = _month_num(month2_name)
        m1 = _month_num(month1_name) if month1_name else m2
        y2 = int(year) if year else _infer_year(m2)
        # « 30 décembre au 2 janvier » : le début est sur l'année précédente
        y1 = y2 - 1 if m1 > m2 else y2
        return date(y1, m1, int(d1)), date(y2, m2, int(d2))
    if list_m:
        days_str, month_name, year = list_m.groups()
        days = [int(d) for d in re.split(r"\s*[-&]\s*", days_str)]
        m = _month_num(month_name)
        y = int(year) if year else _infer_year(m)
        return date(y, m, min(days)), date(y, m, max(days))
    if single_m:
        d, month_name, year = single_m.groups()
        m = _month_num(month_name)
        y = int(year) if year else _infer_year(m)
        s = date(y, m, int(d))
        return s, s
    raise ValueError(f"Date non parseable : {date_str!r}")


def _parse_time(s: str) -> tuple[int, int]:
    s = s.lower().replace("h", ":")
    h, _, m = s.partition(":")
    return int(h), int(m or 0)


def _split_zones(zones_str: str) -> list[str]:
    # Virgule parfois remplacée par un &nbsp; sur helia.nc : "Gohapin  Nekiai"
    zones_str = re.sub(r" {2,}", ",", zones_str.replace("\xa0", " "))
    depth, chars, i = 0, [], 0
    while i < len(zones_str):
        c = zones_str[i]
        if c == "(":
            depth += 1
            chars.append(c)
        elif c == ")":
            # Parenthèse fermante orpheline (coquille helia.nc) : ignorée
            if depth > 0:
                depth -= 1
                chars.append(c)
        elif depth == 0 and c == "/":
            # « Touho/Poindimié » : le slash sépare deux zones
            chars.append(",")
        elif depth == 0 and zones_str[i : i + 4] == " et ":
            # « route entre Kuto et l'aérodrome » : le « et » appartient à la zone
            segment = "".join(chars).rsplit(",", 1)[-1]
            chars.append(" et " if re.search(r"\bentre\s", segment) else ",")
            i += 3
        else:
            chars.append(c)
        i += 1
    parts = re.split(r",\s*(?![^(]*\))", "".join(chars))
    return [p.strip().replace("\xa0", " ") for p in parts if p.strip()]


def _parse_zone_field(zone_str: str) -> list[str]:
    if re.search(r"Impact\s+\w+\s*:", zone_str):
        zone_str = re.sub(r"Impact\s+\w+\s*:\s*", ",", zone_str)
    return _split_zones(zone_str)


def _zones_to_communes(zones: list[str]) -> tuple[list[str], list[str]]:
    if "Nouvelle-Calédonie" in zones or "Tout le territoire" in zones:
        return ALL_COMMUNES[:], []
    communes: list[str] = []
    unknown: list[str] = []
    for z in zones:
        if z in GENERIC_ZONES:
            continue
        commune = ZONE_TO_COMMUNE.get(z)
        if commune is None:
            # Retente sans le suffixe parenthésé : "Koutio (Rue Becquerel)" -> "Koutio"
            base = re.sub(r"\s*\(.*\)\s*$", "", z).strip()
            if base != z:
                commune = ZONE_TO_COMMUNE.get(base)
        if commune is None:
            # La parenthèse porte parfois la commune : "Tendéa (Farino)" -> "Farino"
            paren = re.search(r"\(([^()]*)\)\s*$", z)
            if paren:
                commune = ZONE_TO_COMMUNE.get(paren.group(1).strip())
        if commune is None and " - " in z:
            # Qualificatif après un tiret : "Bourail - Beaupré", "Vallée des colons - Immeuble BOGEY"
            for part in z.split(" - "):
                commune = ZONE_TO_COMMUNE.get(part.strip())
                if commune:
                    break
        if commune is None:
            # Tronçon entre deux lieux : « route entre Kuto et l'aérodrome » -> "Kuto"
            between = re.search(r"\bentre\s+(.+?)\s+et\s+(.+)$", z)
            if between:
                for part in between.groups():
                    commune = ZONE_TO_COMMUNE.get(part.strip())
                    if commune:
                        break
        if commune is None:
            # « environs de Teganpaik » -> "Teganpaik"
            near = re.match(r"(?:les\s+)?(?:environs|alentours)\s+(?:de\s+|d')(.+)$", z, re.I)
            if near:
                commune = ZONE_TO_COMMUNE.get(near.group(1).strip())
        if commune is None:
            unknown.append(z)
        elif commune not in communes:
            communes.append(commune)
    return communes, unknown


# « téléphonie et Internet Mobile et Fixe », « l'Internet et la téléphonie Fixe » :
# une liste de services suivie d'une liste de qualificatifs, à croiser
_SERVICE_TERM = r"(?:l'|la\s+|le\s+)?(téléphonie|internet)"
_SERVICE_QUALIF_RE = re.compile(
    rf"({_SERVICE_TERM}(?:\s+et\s+{_SERVICE_TERM})*)\s+((?:mobile|fixe)(?:\s+et\s+(?:mobile|fixe))*)\b"
)
_SERVICE_ORDER = [
    "TELEPHONIE_FIXE",
    "INTERNET_FIXE",
    "TELEPHONIE_MOBILE",
    "INTERNET_MOBILE",
    "RESEAU_CUIVRE",
    "FIBRE_OPTIQUE",
    "IMOD",
    "RECHARGES",
    "ESIM",
    "REVENDEURS",
    "CSNO",
    "NUMEROS_COURTS",
    "APPLICATION_HELIA_NC",
]


def _extract_services(text: str) -> list[str]:
    t = re.sub(r"\s+", " ", text.replace("\xa0", " ").lower())
    if "céléris" in t or "celeris" in t:
        return ["LIAISONS_CELERIS_ETHERNET"]
    found: set[str] = set()
    for m in _SERVICE_QUALIF_RE.finditer(t):
        services = re.findall(r"téléphonie|internet", m.group(1))
        qualifs = re.findall(r"mobile|fixe", m.group(m.lastindex))
        for svc in services:
            for q in qualifs:
                found.add(f"{'TELEPHONIE' if svc == 'téléphonie' else 'INTERNET'}_{q.upper()}")
    if not found:
        # Repli : formulations sans « service + qualificatif » explicite
        if "fixe" in t:
            found.add("TELEPHONIE_FIXE")
        if "mobile" in t:
            found.add("TELEPHONIE_MOBILE")
    if "cuivre" in t:
        found.add("RESEAU_CUIVRE")
    if "fibre" in t:
        found.add("FIBRE_OPTIQUE")
    # Services commerciaux : « Perturbation du services IMoD et recharges »,
    # « Pas de saisie possible (eSIM, revendeurs et CSNO) »
    if "imod" in t:
        found.add("IMOD")
    if "recharge" in t:
        found.add("RECHARGES")
    if "esim" in t:
        found.add("ESIM")
    if "revendeur" in t:
        found.add("REVENDEURS")
    if "csno" in t:
        found.add("CSNO")
    # « Suspension des numéros courts et indisponibilité de l'application Helia NC »
    if "numéros courts" in t or "numeros courts" in t:
        found.add("NUMEROS_COURTS")
    if re.search(r"appli(?:cation)?\s+helia", t):
        found.add("APPLICATION_HELIA_NC")
    # « Coupure des services 4G » : seul l'accès data mobile est coupé,
    # la voix bascule sur les autres générations de réseau
    if not found and re.search(r"\b[2-5]g\b", t):
        found.add("INTERNET_MOBILE")
    if not found and "latence" in t:
        # « Augmentation de la latence (20ms) » : dégradation de l'accès Internet
        found |= {"INTERNET_FIXE", "INTERNET_MOBILE"}
    return [s for s in _SERVICE_ORDER if s in found]


def _extract_impact(text: str | None) -> str:
    if not text:
        return "A_DETERMINER"
    for pattern, value in IMPACT_PATTERNS:
        if pattern.search(text):
            return value
    return "A_DETERMINER"


def _parse_impacts(impacts_str: str) -> tuple[list[str], str]:
    m = re.match(r"(Coupure de [^s]+?)\s+sur\s+(.+)", impacts_str, re.I)
    if m:
        return _extract_services(m.group(2)), _extract_impact(m.group(1))
    if " - " in impacts_str:
        parts = impacts_str.split(" - ", 1)
        return _extract_services(parts[0]), _extract_impact(parts[1])
    return _extract_services(impacts_str), "A_DETERMINER"


def _to_iso(d: date, h: int, m: int) -> str:
    return f"{d.isoformat()}T{h:02d}:{m:02d}:00{NC_TZ}"


# ---------------------------------------------------------------------------
# Transform
# ---------------------------------------------------------------------------


def _transform(item: dict, scraped_at: str) -> Maintenance:
    date_str = item["date"]
    creneau = item.get("Créneau d'intervention", "")
    zone_raw = item.get("Zone concernée", item.get("Zone concernée :", ""))
    impacts_raw = item.get("Impacts", "")

    debut_raw, fin_raw = creneau.partition(" à ")[::2]
    start, end = _parse_date_range(date_str)
    h_d, m_d = _parse_time(debut_raw.strip())
    h_f, m_f = _parse_time(fin_raw.strip())

    fin_date = end
    if start == end and (h_f, m_f) < (h_d, m_d):
        fin_date = end + timedelta(days=1)

    ts_debut = _to_iso(start, h_d, m_d)
    ts_fin = _to_iso(fin_date, h_f, m_f)

    communes, unknown_zones = _zones_to_communes(_parse_zone_field(zone_raw))
    if not communes:
        raise ValueError(f"Aucune commune reconnue — zones brutes : {_parse_zone_field(zone_raw)}")
    services, impact = _parse_impacts(impacts_raw)
    if not services:
        # Champ « Impacts » vide ou non interprétable sur helia.nc
        services = ["A_DETERMINER"]

    duree_fenetre = int(
        (datetime.fromisoformat(ts_fin) - datetime.fromisoformat(ts_debut)).total_seconds() // 60
    )
    coupure = IMPACT_DUREE.get(impact)
    fingerprint = "|".join([ts_debut, ts_fin, *sorted(services), *sorted(communes)])

    provinces: list[Province] = []
    for c in communes:
        p = COMMUNES_PAR_PROVINCE.get(c)
        if p and p not in provinces:
            provinces.append(p)

    return Maintenance(
        id=hashlib.sha256(fingerprint.encode()).hexdigest()[:8],
        scraped_at=scraped_at,
        source_url=SOURCE_URL,
        timestamp_debut=ts_debut,
        timestamp_fin=ts_fin,
        duree_fenetre_minutes=duree_fenetre,
        duree_coupure_min_minutes=coupure[0] if coupure else None,
        duree_coupure_max_minutes=coupure[1] if coupure else None,
        communes_concernees=communes,
        services=services,
        impact=impact,
        nb_communes_concernees=len(communes),
        est_toute_nc=len(communes) == len(COMMUNES_OFFICIELLES),
        zones_non_reconnues=unknown_zones or None,
        provinces_concernees=provinces,
    )


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------


def scrape_maintenances(url: str = SOURCE_URL) -> list[Maintenance]:
    import logging

    log = logging.getLogger(__name__)
    scraped_at = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    html = fetch_html(url)
    items = parse_items(html)
    results: list[Maintenance] = []
    seen: set[str] = set()
    for item in items:
        try:
            maintenance = _transform(item, scraped_at)
            # Plusieurs lignes de zones distinctes (ex. tribus de Maré) peuvent donner
            # le même créneau, les mêmes services et les mêmes communes : une seule suffit
            if maintenance.id in seen:
                continue
            seen.add(maintenance.id)
            results.append(maintenance)
        except Exception as exc:
            log.warning(
                "Item ignoré (parsing échoué) — %s: %s | item=%r", type(exc).__name__, exc, item
            )
    return results
