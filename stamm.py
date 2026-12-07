"""Erzeugt einen erdachten Artikelstamm mit Beziehungen und Testfragen mit bekannter Antwort.

Aufruf: python stamm.py [fragen_je_typ]
Schreibt daten/artikel.json und daten/fragen.json. Fester Startwert, also wiederholbar.

Beziehungen je Artikel: ersatz (gleiche Funktion, anderer Hersteller), zubehoer, nachfolger, lieferant.
"""
import json
import random
import sys
from pathlib import Path

SEED = 20261125
N_JE_TYP = int(sys.argv[1]) if len(sys.argv) > 1 else 30
OUT = Path(__file__).parent / "daten"
rng = random.Random(SEED)

HERSTELLER = ["Voltaris", "Elmeka", "Nordkap"]
KZ = {"Voltaris": "V", "Elmeka": "E", "Nordkap": "N"}

# Lieferant je (Hersteller, Warengruppe); ein Lieferant fuehrt teils mehrere Hersteller
LIEFERANT = {
    ("Voltaris", "Schutzschalter"): "Elektro-Kontor Süd GmbH",
    ("Nordkap", "Schutzschalter"): "Elektro-Kontor Süd GmbH",
    ("Elmeka", "Schutzschalter"): "Elmeka Vertrieb Deutschland GmbH",
    ("Voltaris", "Schalterprogramm"): "Voltaris Werksvertretung Bayern",
    ("Elmeka", "Schalterprogramm"): "Elmeka Vertrieb Deutschland GmbH",
    ("Nordkap", "Schalterprogramm"): "Nordkap Industrievertretung KG",
    ("Voltaris", "Beleuchtung"): "Lichtwerk Handels GmbH",
    ("Elmeka", "Beleuchtung"): "Lichtwerk Handels GmbH",
    ("Nordkap", "Beleuchtung"): "Nordkap Industrievertretung KG",
    ("Voltaris", "Kabelführung"): "Voltaris Werksvertretung Bayern",
    ("Nordkap", "Kabelführung"): "Nordkap Industrievertretung KG",
}

art = {}  # nummer -> Datensatz
spec = {}  # (gruppe, funktionsschluessel) -> [nummern], Grundlage fuer Ersatzartikel


def add(nr, bez, hersteller, gruppe, lieferant, einheit, preis, schluessel=None):
    assert nr not in art, nr
    art[nr] = {"artikelnummer": nr, "bezeichnung": bez, "hersteller": hersteller, "warengruppe": gruppe,
               "lieferant": lieferant, "einheit": einheit, "preis": round(preis, 2),
               "ersatz": [], "zubehoer": [], "nachfolger": None, "vorgaenger": None}
    if schluessel is not None:
        spec.setdefault((gruppe, schluessel), []).append(nr)
    return nr


# ------------------------------------------------------------ Schutzschalter
def ls_bez(h, typ, a, pol):
    if h == "Voltaris":
        return f"Leitungsschutzschalter {typ}{a}, {pol}-polig, 6 kA"
    if h == "Elmeka":
        return f"Sicherungsautomat {a} A, Charakteristik {typ}, {pol}P"
    return f"MCB {typ} {a}A {pol}-pol 6kA"


def fi_bez(h, a, ma, pol):
    if h == "Voltaris":
        return f"FI-Schutzschalter {a} A, {ma} mA, {pol}-polig, Typ A"
    if h == "Elmeka":
        return f"Fehlerstromschutzschalter {a}/{ma / 1000:.2f} A {pol}P Typ A".replace(".", ",")
    return f"RCCB {pol}-pol {a}A {ma}mA A"


for h in HERSTELLER:
    k, lf = KZ[h], LIEFERANT[(h, "Schutzschalter")]
    hilf = add(f"{k}-HS11", {"Voltaris": "Hilfsschalter 1 Schließer, 1 Öffner, für Reiheneinbaugeräte",
                             "Elmeka": "Hilfskontakt 1S+1Ö zum Anbau",
                             "Nordkap": "AUX 1NO+1NC Anbaukontakt"}[h], h, "Schutzschalter", lf, "Stk", 9.8)
    schiene = {}
    for pol in (1, 3):
        schiene[pol] = add(f"{k}-PS{pol}12", {"Voltaris": f"Phasenschiene {pol}-polig, 12 Teilungseinheiten, 10 mm²",
                                              "Elmeka": f"Sammelschiene {pol}P 12 TE Gabel 10 mm²",
                                              "Nordkap": f"Busbar {pol}-pol 12TE 10mm2"}[h],
                           h, "Schutzschalter", lf, "Stk", 4.2 * pol)
    for typ in "BC":
        for a in (6, 10, 13, 16, 20, 25, 32):
            for pol in (1, 3):
                nr = add(f"{k}-LS{pol}{typ}{a:02d}", ls_bez(h, typ, a, pol), h, "Schutzschalter", lf, "Stk",
                         2.4 * pol + a * 0.04 + HERSTELLER.index(h) * 0.3, ("LS", typ, a, pol))
                art[nr]["zubehoer"] = [hilf, schiene[pol]]
    for a in (25, 40, 63):
        for ma in (30, 300):
            for pol in (2, 4):
                nr = add(f"{k}-FI{pol}{a}{ma:03d}", fi_bez(h, a, ma, pol), h, "Schutzschalter", lf, "Stk",
                         18 + a * 0.3 + pol * 4 + HERSTELLER.index(h), ("FI", a, ma, pol))
                art[nr]["zubehoer"] = [hilf]

# ---------------------------------------------------------- Schalterprogramm
SERIE = {"Voltaris": "Linea", "Elmeka": "Pura", "Nordkap": "Fjord"}
EINSATZ = {"SD": ("Schukosteckdose", "Steckdose SCHUKO", "Socket Schuko"),
           "WS": ("Wechselschalter", "Aus-/Wechselschalter", "Switch 2-way"),
           "SS": ("Serienschalter", "Serienschalter 2-fach Wippe", "Switch series"),
           "TA": ("Taster", "Taster Schließer", "Push button NO"),
           "JA": ("Jalousieschalter", "Jalousie-Wippschalter", "Blind switch")}
FARBE = {"RW": "reinweiß", "AN": "anthrazit", "AL": "aluminium"}
for hi, h in enumerate(HERSTELLER):
    k, lf, s = KZ[h], LIEFERANT[(h, "Schalterprogramm")], SERIE[h]
    for fk, farbe in FARBE.items():
        rahmen = [add(f"{k}-{s[:2].upper()}-R{n}{fk}", f"Abdeckrahmen {n}-fach, Serie {s}, {farbe}", h,
                      "Schalterprogramm", lf, "Stk", 2.1 + n * 1.3 + hi * 0.4) for n in (1, 2, 3)]
        for ek, namen in EINSATZ.items():
            nr = add(f"{k}-{s[:2].upper()}-{ek}{fk}", f"{namen[hi]} UP, Serie {s}, {farbe}", h, "Schalterprogramm",
                     lf, "Stk", 4.4 + list(EINSATZ).index(ek) * 0.9 + hi * 0.5, ("SP", ek, fk))
            art[nr]["zubehoer"] = list(rahmen)

# ---------------------------------------------------------------- Beleuchtung
PANEL = {"3030": ("30x30 cm", 18), "6262": ("62x62 cm", 36), "3012": ("30x120 cm", 40)}
for hi, h in enumerate(HERSTELLER):
    k, lf = KZ[h], LIEFERANT[(h, "Beleuchtung")]
    seil = add(f"{k}-LP-SEIL", {"Voltaris": "Seilabhängung für LED-Panel, 4 Seile, 1,5 m",
                                "Elmeka": "Abhängeset 4-Punkt, Stahlseil 150 cm",
                                "Nordkap": "Suspension kit 4 wire 1.5m"}[h], h, "Beleuchtung", lf, "Set", 6.9)
    for pk, (mass, watt) in PANEL.items():
        rahmen = add(f"{k}-LP-AR{pk}", {"Voltaris": f"Aufbaurahmen für LED-Panel {mass}, weiß",
                                        "Elmeka": f"Anbaurahmen Panel {mass} Alu weiß",
                                        "Nordkap": f"Surface frame {mass} white"}[h], h, "Beleuchtung", lf, "Stk",
                     11 + watt * 0.2)
        treiber = add(f"{k}-LP-TR{watt}", {"Voltaris": f"LED-Treiber {watt} W, Konstantstrom, nicht dimmbar",
                                           "Elmeka": f"Betriebsgerät LED {watt} W CC",
                                           "Nordkap": f"LED driver {watt}W CC"}[h], h, "Beleuchtung", lf, "Stk",
                      8 + watt * 0.15)
        for kelvin in (3000, 4000, 6500):
            nr = add(f"{k}-LP{pk}-{kelvin // 100}", {
                "Voltaris": f"LED-Panel {mass}, {watt} W, {kelvin} K",
                "Elmeka": f"LED-Einlegeleuchte {mass} {watt} W Lichtfarbe {kelvin // 100}",
                "Nordkap": f"Panel LED {mass} {watt}W {kelvin}K"}[h], h, "Beleuchtung", lf, "Stk",
                     14 + watt * 0.9 + hi * 1.5, ("LP", pk, kelvin))
            art[nr]["zubehoer"] = [rahmen, treiber, seil]

# --------------------------------------------------------------- Kabelführung
for hi, h in enumerate(("Voltaris", "Nordkap")):
    k, lf = KZ[h], LIEFERANT[(h, "Kabelführung")]
    for b, hh in ((20, 20), (30, 30), (40, 40), (40, 60), (60, 60), (60, 110)):
        for fk, farbe in (("W", "weiß"), ("G", "grau")):
            teile = [add(f"{k}-KK{b}{hh}{fk}-{tk}", f"{tname} für Kabelkanal {b}x{hh} mm, {farbe}" if h == "Voltaris"
                         else f"{tkurz} {b}x{hh} {farbe}", h, "Kabelführung", lf, "Stk", 0.6 + b * hh * 0.0004)
                     for tk, tname, tkurz in (("ES", "Endstück", "End cap"), ("IE", "Innenecke", "Inner corner"),
                                              ("AE", "Außenecke", "Outer corner"))]
            nr = add(f"{k}-KK{b}{hh}{fk}", f"Kabelkanal {b}x{hh} mm, 2 m, {farbe}" if h == "Voltaris"
                     else f"Trunking {b}x{hh} 2m {farbe}", h, "Kabelführung", lf, "Stk", 1.9 + b * hh * 0.0032 + hi * 0.2,
                     ("KK", b, hh, fk))
            art[nr]["zubehoer"] = teile

# ------------------------------------------- Fuellartikel ohne Beziehungen
n = 611000
for d in (6, 8, 10, 12):
    for l in (20, 30, 40, 50, 60, 80, 100):
        add(str(n), f"Sechskantschraube DIN 933 M{d}x{l}, verzinkt, VE 100", "Schraubwerk", "Befestigung",
            "Schraubwerk Großhandel eG", "VE", 2 + d * l * 0.035)
        n += 1
n = 615500
for d, l in ((5, 25), (6, 30), (8, 40), (10, 50), (12, 60), (14, 75)):
    for typ in ("Nylondübel", "Rahmendübel"):
        add(str(n), f"{typ} {d}x{l}, VE 100", "Schraubwerk", "Befestigung", "Schraubwerk Großhandel eG", "VE",
            2.4 + d * l * 0.012)
        n += 1
n = 4052100
for adern in (3, 5):
    for q in ("1,5", "2,5", "4", "6", "10"):
        for ring in (50, 100):
            add(str(n), f"Mantelleitung NYM-J {adern}x{q} mm², Ring {ring} m", "Kabelwerk Isar", "Leitungen",
                "Kabelwerk Isar AG", "Ring", ring * (0.55 + adern * float(q.replace(",", ".")) * 0.09))
            n += 1
n = 905001
for farbe in ("schwarz", "blau", "braun", "grau", "grün-gelb", "rot", "weiß"):
    add(str(n), f"Isolierband {farbe}, 15 mm x 10 m", "Schraubwerk", "Befestigung", "Schraubwerk Großhandel eG",
        "Rolle", 0.89)
    n += 1

# ------------------------------------------------------------- Ersatzartikel
for (_, _), nummern in spec.items():
    for nr in nummern:
        art[nr]["ersatz"] = [x for x in nummern if x != nr]

# ------------------------------------------------ Status, Bestand, Nachfolger
kandidaten = [nr for (g, s), ns in spec.items() if s[0] in ("LS", "FI", "LP") for nr in ns]
abgekuendigt = set(rng.sample(sorted(kandidaten), 44))
for nr in sorted(abgekuendigt):
    a = art[nr]
    neu = add(nr + "-2", a["bezeichnung"] + ", Generation 2", a["hersteller"], a["warengruppe"], a["lieferant"],
              a["einheit"], a["preis"] * 1.06)
    art[neu]["zubehoer"] = list(a["zubehoer"])
    art[neu]["vorgaenger"] = nr
    a["nachfolger"] = neu
    # der Nachfolger uebernimmt die Rolle im Ersatzverbund
    for x in a["ersatz"]:
        art[x]["ersatz"] = [neu if y == nr else y for y in art[x]["ersatz"]]
    art[neu]["ersatz"] = list(a["ersatz"])

for nr in sorted(art):
    a = art[nr]
    if nr in abgekuendigt:
        a["status"], a["bestand"] = "abgekündigt", rng.choice([0, 0, 0, 4, 12])
        continue
    z = rng.random()
    if z < 0.60:
        a["status"], a["bestand"] = "ab Lager lieferbar", rng.choice([8, 15, 24, 40, 60, 120, 250, 400])
    elif z < 0.82:
        a["status"], a["bestand"] = f"nicht am Lager, Lieferzeit {rng.choice([2, 3, 4, 6])} Wochen", 0
    else:
        a["status"], a["bestand"] = "nicht lieferbar, Rückstand ohne Termin", 0
# abgekuendigte Artikel zeigen im Ersatzfeld weiter auf den alten Verbund (so stehen sie oft im ERP)


def text(a):
    """Ein Datensatz als Text, so wie er in die Suche geht."""
    preis = f"{a['preis']:.2f}".replace(".", ",")
    z = [f"Artikel {a['artikelnummer']}: {a['bezeichnung']}.",
         f"Hersteller: {a['hersteller']}. Warengruppe: {a['warengruppe']}. Lieferant: {a['lieferant']}.",
         f"Status: {a['status']}. Bestand: {a['bestand']} {a['einheit']}. Listenpreis: {preis} EUR je {a['einheit']}."]
    if a["ersatz"]:
        z.append("Ersatzartikel: " + ", ".join(a["ersatz"]) + ".")
    if a["zubehoer"]:
        z.append("Zubehör: " + ", ".join(a["zubehoer"]) + ".")
    if a["nachfolger"]:
        z.append(f"Nachfolger: {a['nachfolger']}.")
    if a["vorgaenger"]:
        z.append(f"Vorgänger: {a['vorgaenger']}.")
    return " ".join(z)


for a in art.values():
    a["text"] = text(a)

# ------------------------------------------------------------------- Fragen
LAGER = "ab Lager lieferbar"


def ref(a, mit_nummer, dativ=False):
    if mit_nummer:
        return f"Artikel {a['artikelnummer']}"
    return f"{'dem' if dativ else 'den'} Artikel „{a['bezeichnung']}“ von {a['hersteller']}"


def lieferbar(nrs):
    return sorted(x for x in nrs if art[x]["status"] == LAGER)


fragen = []


def frage(typ, a, text_, antwort, noetig, mit_nummer):
    fragen.append({"id": f"{typ}-{len([f for f in fragen if f['typ'] == typ]) + 1:02d}", "typ": typ,
                   "artikel": a["artikelnummer"], "mit_nummer": mit_nummer, "frage": text_,
                   "antwort": antwort, "noetig": sorted(set(noetig))})


def ziehe(pool, n):
    pool = sorted(pool)
    rng.shuffle(pool)
    return [art[x] for x in pool[:n]]


aktiv = [nr for nr, a in art.items() if a["status"] != "abgekündigt"]
for i, a in enumerate(ziehe([x for x in aktiv if art[x]["ersatz"] or art[x]["zubehoer"]], N_JE_TYP)):
    m = i % 2 == 0
    frage("T1", a, f"Von welchem Lieferanten beziehen wir {ref(a, m)}?", [a["lieferant"]], [a["artikelnummer"]], m)
for i, a in enumerate(ziehe([x for x in aktiv if art[x]["ersatz"]], N_JE_TYP)):
    m = i % 2 == 0
    frage("T2", a, f"Welche Ersatzartikel für {ref(a, m)} sind ab Lager lieferbar?", lieferbar(a["ersatz"]),
          [a["artikelnummer"]] + a["ersatz"], m)
def gleicher_lieferant(nr):
    return [x for x in art[nr]["ersatz"] if art[x]["lieferant"] == art[nr]["lieferant"]]


# T3 geschichtet: 60 % mit Treffer, 40 % ohne (sonst waere "keiner" fast immer richtig)
mit = [x for x in aktiv if lieferbar(gleicher_lieferant(x))]
ohne = [x for x in aktiv if art[x]["ersatz"] and not lieferbar(gleicher_lieferant(x))]
n_mit = round(N_JE_TYP * 0.6)
t3 = ziehe(mit, n_mit) + ziehe(ohne, N_JE_TYP - n_mit)
rng.shuffle(t3)
for i, a in enumerate(t3):
    m = i % 2 == 0
    gleich = gleicher_lieferant(a["artikelnummer"])
    frage("T3", a, f"Welche Ersatzartikel für {ref(a, m)} kommen vom selben Lieferanten wie dieser Artikel "
                   f"und sind ab Lager lieferbar?", lieferbar(gleich), [a["artikelnummer"]] + a["ersatz"], m)
for i, a in enumerate(ziehe([x for x in aktiv if art[x]["zubehoer"]], N_JE_TYP)):
    m = i % 2 == 0
    frage("T4", a, f"Welches Zubehör zu {ref(a, m, dativ=True)} ist ab Lager lieferbar?", lieferbar(a["zubehoer"]),
          [a["artikelnummer"]] + a["zubehoer"], m)
for i, a in enumerate(ziehe(abgekuendigt, N_JE_TYP)):
    m = i % 2 == 0
    nf = art[a["nachfolger"]]
    frage("T5", a, f"{ref(a, m)[0].upper() + ref(a, m)[1:]} ist abgekündigt. Welche Ersatzartikel seines "
                   f"Nachfolgers sind ab Lager lieferbar?" if m else
          f"Der Artikel „{a['bezeichnung']}“ von {a['hersteller']} ist abgekündigt. Welche Ersatzartikel seines "
          f"Nachfolgers sind ab Lager lieferbar?", lieferbar(nf["ersatz"]),
          [a["artikelnummer"], nf["artikelnummer"]] + nf["ersatz"], m)

OUT.mkdir(exist_ok=True)
(OUT / "artikel.json").write_text(json.dumps(list(art.values()), ensure_ascii=False, indent=1))
(OUT / "fragen.json").write_text(json.dumps(fragen, ensure_ascii=False, indent=1))

kanten = sum(len(a["ersatz"]) + len(a["zubehoer"]) + bool(a["nachfolger"]) for a in art.values())
print(len(art), "Artikel |", kanten, "Beziehungen |", len(fragen), "Fragen")
from collections import Counter
print("Status:", Counter(a["status"].split(",")[0] for a in art.values()))
for t in ("T1", "T2", "T3", "T4", "T5"):
    ff = [f for f in fragen if f["typ"] == t]
    print(t, "leere Antwort:", sum(not f["antwort"] for f in ff), "| mittlere Zahl noetiger Datensaetze:",
          round(sum(len(f["noetig"]) for f in ff) / len(ff), 1))
