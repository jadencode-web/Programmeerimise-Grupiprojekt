"""
Projekt: Ajaplaneerija (beetaversioon)
Fail: algoritm.py - kava koostamise loogika
Autorid: Jaden Ordašokov, Lennart Parašin
Kirjeldus: selles failis on kõik arvutused: kasutaja sisestatud aegade
kontroll, vabade aegade leidmine, pauside lisamine ja ülesande paigutamine.
Veebilehe osa (Flask) on failis app.py, mis kasutab neid funktsioone.
Allikad: abiks kasutasime Claude AI-d ja ChatGPT-d.
"""

from datetime import datetime, time, date, timedelta
from math import ceil


# ---------- Sisestatud aegade lugemine ja kontroll ----------

def uni_on_ka_tähtis(ajavahemikud):
    """Kui ajavahemik lõpeb pärast 23:30, muudab lõpuks 23:30."""
    uneaeg = time(23, 30)
    for ajavahemik in ajavahemikud:
        if ajavahemik[1] > uneaeg:
            ajavahemik[1] = uneaeg
    return ajavahemikud


def kontrolli_ajavahemikke(ajavahemikud):
    """Kontrollib, et iga ajavahemiku algus oleks enne lõppu ja vahemikud ei kattuks."""
    for algus, lõpp in ajavahemikud:
        if algus >= lõpp:
            return False

    for i in range(len(ajavahemikud)):
        for j in range(i + 1, len(ajavahemikud)):
            algus1, lõpp1 = ajavahemikud[i]
            algus2, lõpp2 = ajavahemikud[j]
            if algus1 < lõpp2 and algus2 < lõpp1:
                return False
    return True


def loe_ajavahemikud(tekst):
    """
    Teeb tekstist "16:00-18:00, 20:00-22:00" ajavahemike järjendi
    [[time(16, 0), time(18, 0)], [time(20, 0), time(22, 0)]].
    Tühi tekst tähendab, et sel päeval ei saa õppida.
    Vigase sisestuse korral annab ValueError vea.
    """
    ajavahemikud = []
    if tekst.strip():
        for vahemik in tekst.split(','):
            algus, lõpp = vahemik.strip().split('-')
            algus = datetime.strptime(algus.strip(), '%H:%M').time()
            lõpp = datetime.strptime(lõpp.strip(), '%H:%M').time()
            # Kalender on poole tunni kaupa, seega peab aeg olema täis- või pooltund
            if algus.minute not in (0, 30) or lõpp.minute not in (0, 30):
                raise ValueError('Ajad peavad olema poole tunni täpsusega')
            ajavahemikud.append([algus, lõpp])

    ajavahemikud = uni_on_ka_tähtis(ajavahemikud)
    if not kontrolli_ajavahemikke(ajavahemikud):
        raise ValueError('Ajavahemikud kattuvad või on vales järjekorras')
    return ajavahemikud


# ---------- Kuupäevad ja ajakulu ----------

def aeg_parajaks(kuluv_aeg):
    """Lisab ajakulule 10% varu ja ümardab üles poole tunni täpsusega."""
    uus_aeg = ceil(kuluv_aeg * 1.1 * 2) / 2
    return uus_aeg


def aega_tähtajani(tähtaeg):
    """Tagastab kuupäevad tänasest kuni tähtajale eelneva päevani."""
    täna = date.today()
    päevad_töötamiseks = []
    while täna < tähtaeg:
        päevad_töötamiseks.append(täna)
        täna += timedelta(days=1)
    return päevad_töötamiseks


def päevas_õppida(vaba_aeg, päevad_töötamiseks):
    """Paneb iga kuupäeva juurde selle nädalapäeva õppimise ajavahemikud."""
    kuupäevad_õppimiseks = []
    for päev in päevad_töötamiseks:
        nädalapäev = päev.weekday()
        kuupäevad_õppimiseks.append([päev, []])
        for vaba in vaba_aeg:
            if vaba[0] == nädalapäev:
                for ajavahemik in vaba[1]:
                    kuupäevad_õppimiseks[-1][1].append(ajavahemik)
    return kuupäevad_õppimiseks


# ---------- Vabad ajad, pausid ja paigutamine ----------

def lisa_pausid(yhe_paeva_ajad):
    """Esimene paus tuleb 90 min pärast õppimise algust, siis iga 2 tunni järel uuesti."""
    if len(yhe_paeva_ajad) > 0:
        algus = min(yhe_paeva_ajad)
        lopp = max(yhe_paeva_ajad)
        for paus in range(algus + 90, lopp + 30, 120):
            if paus in yhe_paeva_ajad:
                yhe_paeva_ajad.remove(paus)
    return yhe_paeva_ajad


def leia_vabad_ajad(kuupäevad_õppimiseks, kell_praegu):
    """
    Tagastab iga päeva vabad pooltunnid koos pausidega. [0] on täna, [1] on homme jne.
    Pooltund on arv: mitu minutit keskööst, nt 810 = 13:30.
    """
    vabad_ajad = []
    for päev in kuupäevad_õppimiseks:
        yhe_paeva_ajad = set()
        for ajavahemik in päev[1]:
            algus = ajavahemik[0].hour * 60 + ajavahemik[0].minute
            lopp = ajavahemik[1].hour * 60 + ajavahemik[1].minute
            yhe_paeva_ajad = yhe_paeva_ajad | set(range(algus, lopp, 30))
        vabad_ajad.append(yhe_paeva_ajad)

    kell_praegu_minutites = kell_praegu.hour * 60 + kell_praegu.minute
    tanased_moodunud_ajad = set(range(0, kell_praegu_minutites, 30))
    vabad_ajad[0] = vabad_ajad[0] - tanased_moodunud_ajad

    for paev in range(len(vabad_ajad)):
        yhe_paeva_ajad = vabad_ajad[paev]
        vabad_ajad[paev] = lisa_pausid(yhe_paeva_ajad)

    return vabad_ajad


def eemalda_voetud_ajad(vabad_ajad, päevad_töötamiseks, kava):
    """Võtab vabadest aegadest ära pooltunnid, mis on juba teistele ülesannetele antud."""
    for kirje in kava:
        for paev in range(len(päevad_töötamiseks)):
            kuupäev = päevad_töötamiseks[paev].isoformat()
            if kirje["kuupaev"] == kuupäev and kirje["kellaaeg"] in vabad_ajad[paev]:
                vabad_ajad[paev].remove(kirje["kellaaeg"])
    return vabad_ajad


def vaba_aeg_kokku_minutites(vabad_ajad, paevi_tahtajani):
    """Tagastab, mitu minutit on enne tähtaega kokku vaba."""
    kokku = 0
    for paev in range(paevi_tahtajani):
        kokku = kokku + len(vabad_ajad[paev]) * 30
    return kokku


def paiguta_ylesanne(vabad_ajad, kulub_minuteid, paevi_tahtajani):
    """
    Jagab ülesande päevade peale: igale päevale kuni 90 min, vajadusel rohkem.
    Tagastab järjendi, nt [{"paev": 0, "kellaaeg": 810}, ...].
    """
    ylesande_ajad = []
    paigutamata_minuteid = kulub_minuteid

    while paigutamata_minuteid > 0 and vaba_aeg_kokku_minutites(vabad_ajad, paevi_tahtajani) > 0:
        for paev in range(paevi_tahtajani):
            yhe_paeva_ajad = sorted(vabad_ajad[paev])
            mitu_pooltundi = min(3, paigutamata_minuteid // 30, len(yhe_paeva_ajad))

            for pooltund in yhe_paeva_ajad[:mitu_pooltundi]:
                vabad_ajad[paev].remove(pooltund)
                ylesande_ajad.append({"paev": paev, "kellaaeg": pooltund})

            paigutamata_minuteid = paigutamata_minuteid - mitu_pooltundi * 30

    return ylesande_ajad


# ---------- Kõik kokku ----------

def planeeri_ylesanne(seaded, kava, kulub_minuteid, tähtaeg, praegu):
    """
    Paigutab ühe uue ülesande kalendrisse. Juba paigutatud ülesandeid ei liigutata.
    seaded   - 7 teksti, iga nädalapäeva õppimise ajad, nt "16:00-18:00"
    kava     - kõik juba paigutatud pooltunnid, nt [{"kuupaev": "2026-12-15", "kellaaeg": 810, ...}]
    tähtaeg  - kuupäev, nt date(2026, 12, 20)
    praegu   - praegune aeg, nt datetime(2026, 12, 15, 12, 30)
    Tagastab uued pooltunnid, nt [{"kuupaev": "2026-12-15", "kellaaeg": 810}, ...].
    """
    vaba_aeg = []
    for nädalapäev in range(7):
        vaba_aeg.append([nädalapäev, loe_ajavahemikud(seaded[nädalapäev])])

    päevad_töötamiseks = aega_tähtajani(tähtaeg)
    if len(päevad_töötamiseks) == 0:
        return []

    kuupäevad_õppimiseks = päevas_õppida(vaba_aeg, päevad_töötamiseks)
    vabad_ajad = leia_vabad_ajad(kuupäevad_õppimiseks, praegu.time())
    vabad_ajad = eemalda_voetud_ajad(vabad_ajad, päevad_töötamiseks, kava)
    ylesande_ajad = paiguta_ylesanne(vabad_ajad, kulub_minuteid, len(päevad_töötamiseks))

    uued_ajad = []
    for kirje in ylesande_ajad:
        kuupäev = päevad_töötamiseks[kirje["paev"]].isoformat()
        uued_ajad.append({"kuupaev": kuupäev, "kellaaeg": kirje["kellaaeg"]})
    return uued_ajad
