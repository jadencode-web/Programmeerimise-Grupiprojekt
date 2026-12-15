"""
Projekt: Ajaplaneerija (beetaversioon)
Fail: app.py - veebileht (Flask), mis kasutab failis algoritm.py olevaid funktsioone
Autorid: Jaden Ordašokov, Lennart Parašin

Kirjeldus:
Õppimise ajaplaneerija. Kasutaja sisestab iga nädalapäeva kohta ajad, millal
ta saab õppida, ja lisab ülesanded (nimi, kui kaua kulub, tähtaeg). Programm
paigutab iga ülesande automaatselt vabadele aegadele enne tähtaega: igale
päevale kuni 90 min, vajadusel rohkem, ja pärast 90 min õppimist tuleb
30 min paus. Juba paigutatud ülesandeid ei liigutata. Kui aega ei jätku,
annab programm hoiatuse. Kava salvestatakse faili andmed.json.

Käivitamine:
1. Paigalda Flask (ühe korra): pip install flask
2. Käivita see fail: python app.py (või Thonnys nupp Run)
3. Ava brauseris aadress: http://127.0.0.1:5001
4. Esimesel korral täida seadistuse lehel oma õppimise ajad,
   seejärel lisa ülesandeid nupuga "+ Lisa ülesanne".

Failid: app.py, algoritm.py, templates/index.html, templates/seadistus.html,
static/style.css. Fail andmed.json tekib ise esimesel salvestamisel.

Allikad: abiks kasutasime Claude AI-d ja ChatGPT-d, Flaski dokumentatsioon
(https://flask.palletsprojects.com).
"""

import json
import os
from datetime import datetime, date, timedelta
from flask import Flask, request, redirect, render_template, flash
from algoritm import loe_ajavahemikud, aeg_parajaks, planeeri_ylesanne

app = Flask(__name__)
app.secret_key = "ajaplaneerija"   # vajalik, et flash() saaks teateid näidata

# andmed.json asub samas kaustas, kus see fail
ANDMETE_FAIL = os.path.join(os.path.dirname(os.path.abspath(__file__)), "andmed.json")

NÄDALAPÄEVAD = ["Esmaspäev", "Teisipäev", "Kolmapäev", "Neljapäev", "Reede", "Laupäev", "Pühapäev"]
PÄEVATÄHED = ["E", "T", "K", "N", "R", "L", "P"]
KUUD = ["jaan", "veebr", "märts", "apr", "mai", "juuni", "juuli", "aug", "sept", "okt", "nov", "dets"]
VÄRVE = 3   # mitu erinevat ülesande värvi on style.css failis (varv0, varv1, varv2)


# ---------- Andmete salvestamine ----------

def loe_andmed():
    """Loeb andmed.json failist seaded, ülesanded ja kava. Kui faili pole, tagastab tühjad andmed."""
    if not os.path.exists(ANDMETE_FAIL):
        return {"seaded": None, "ylesanded": [], "kava": [], "jargmine_id": 1}
    with open(ANDMETE_FAIL, encoding="utf-8") as fail:
        return json.load(fail)


def salvesta_andmed(andmed):
    """Kirjutab andmed andmed.json faili."""
    with open(ANDMETE_FAIL, "w", encoding="utf-8") as fail:
        json.dump(andmed, fail, ensure_ascii=False, indent=2)


# ---------- Abifunktsioonid kalendri jaoks ----------

def minutid_kellaajaks(minutid):
    """Teeb minutitest alates keskööst (810) kellaaja teksti "13:30"."""
    tunnid = minutid // 60
    minutid = minutid % 60
    return f"{tunnid:02d}:{minutid:02d}"


def tunnid_tekstiks(minutid):
    """Teeb minutitest tundide teksti eesti moodi, nt 150 -> "2,5" ja 120 -> "2"."""
    tunnid = minutid / 60
    if tunnid == int(tunnid):
        return str(int(tunnid))
    return str(tunnid).replace(".", ",")


def kuupaev_tekstiks(kuupaev):
    """Teeb kuupäevast teksti, nt date(2026, 12, 15) -> "15. dets"."""
    return f"{kuupaev.day}. {KUUD[kuupaev.month - 1]}"


def paeva_vahemikud_minutites(seade_tekst):
    """Teeb seade tekstist "16:00-18:00" minutite paarid [[960, 1080]]."""
    vahemikud = []
    for algus, lopp in loe_ajavahemikud(seade_tekst):
        vahemikud.append([algus.hour * 60 + algus.minute, lopp.hour * 60 + lopp.minute])
    return vahemikud


def kalendri_piirid(seaded):
    """Leiab, mis kellast mis kellani kalendrit näidata. Vaikimisi 08:00 kuni 22:00."""
    algus = 8 * 60
    lopp = 22 * 60
    for seade_tekst in seaded:
        for vahemik in paeva_vahemikud_minutites(seade_tekst):
            if vahemik[0] < algus:
                algus = vahemik[0] // 60 * 60       # ümardame alla täistunnini
            if vahemik[1] > lopp:
                lopp = (vahemik[1] + 59) // 60 * 60  # ümardame üles täistunnini
    return algus, lopp


def rida(minutid, kalendri_algus):
    """Arvutab, mitmendast reast kalendris see kellaaeg algab (üks rida = pool tundi)."""
    return (minutid - kalendri_algus) // 30 + 1


def ylesande_varv(ylesande_id):
    """Igal ülesandel on oma värv: varv0, varv1 või varv2."""
    return "varv" + str(ylesande_id % VÄRVE)


def tee_nadala_vaade(andmed, nadala_nihe):
    """Kogub kokku kõik, mida kalender ühe nädala kohta näitama peab."""
    täna = date.today()
    esmaspäev = täna - timedelta(days=täna.weekday()) + timedelta(weeks=nadala_nihe)
    kalendri_algus, kalendri_lopp = kalendri_piirid(andmed["seaded"])

    nimed = {}
    for ylesanne in andmed["ylesanded"]:
        nimed[ylesanne["id"]] = ylesanne["nimi"]

    paevad = []
    planeeritud_minuteid = 0
    for i in range(7):
        kuupaev = esmaspäev + timedelta(days=i)

        # Ajad, mil kasutaja ei saa õppida (triibuline taust)
        ei_sobi = []
        eelmine_lopp = kalendri_algus
        for vahemik in paeva_vahemikud_minutites(andmed["seaded"][i]):
            if vahemik[0] > eelmine_lopp:
                ei_sobi.append({"algus": rida(eelmine_lopp, kalendri_algus), "lopp": rida(vahemik[0], kalendri_algus)})
            eelmine_lopp = vahemik[1]
        if eelmine_lopp < kalendri_lopp:
            ei_sobi.append({"algus": rida(eelmine_lopp, kalendri_algus), "lopp": rida(kalendri_lopp, kalendri_algus)})

        # Selle päeva pooltunnid kavast, kellaaja järjekorras
        paeva_kirjed = []
        for kirje in andmed["kava"]:
            if kirje["kuupaev"] == kuupaev.isoformat():
                paeva_kirjed.append(kirje)
        paeva_kirjed = sorted(paeva_kirjed, key=kellaaja_jargi)
        planeeritud_minuteid = planeeritud_minuteid + len(paeva_kirjed) * 30

        # Järjestikused sama ülesande pooltunnid pannakse üheks plokiks kokku
        plokid = []
        for kirje in paeva_kirjed:
            if len(plokid) > 0 and plokid[-1]["id"] == kirje["ylesande_id"] and plokid[-1]["lopp_min"] == kirje["kellaaeg"]:
                plokid[-1]["lopp_min"] = kirje["kellaaeg"] + 30
            else:
                plokid.append({"id": kirje["ylesande_id"], "algus_min": kirje["kellaaeg"], "lopp_min": kirje["kellaaeg"] + 30})

        for plokk in plokid:
            plokk["nimi"] = nimed.get(plokk["id"], "")
            plokk["varv"] = ylesande_varv(plokk["id"])
            plokk["aeg"] = minutid_kellaajaks(plokk["algus_min"]) + " – " + minutid_kellaajaks(plokk["lopp_min"])
            plokk["algus"] = rida(plokk["algus_min"], kalendri_algus)
            plokk["lopp"] = rida(plokk["lopp_min"], kalendri_algus)

        paevad.append({
            "taht": PÄEVATÄHED[i],
            "number": kuupaev.day,
            "tana": kuupaev == täna,
            "ei_sobi": ei_sobi,
            "plokid": plokid,
        })

    kellaajad = []
    for minutid in range(kalendri_algus, kalendri_lopp, 60):
        kellaajad.append(minutid_kellaajaks(minutid))

    pühapäev = esmaspäev + timedelta(days=6)
    return {
        "paevad": paevad,
        "kellaajad": kellaajad,
        "ridu": (kalendri_lopp - kalendri_algus) // 30,
        "nadal_tekst": kuupaev_tekstiks(esmaspäev) + " – " + kuupaev_tekstiks(pühapäev),
        "planeeritud_tunde": tunnid_tekstiks(planeeritud_minuteid),
        "nihe": nadala_nihe,
    }


def kellaaja_jargi(kirje):
    """Ütleb sorted()-ile, et kava kirjed tuleb järjestada kellaaja järgi."""
    return kirje["kellaaeg"]


def tahtaja_jargi(ylesanne):
    """Ütleb sorted()-ile, et ülesanded tuleb järjestada tähtaja järgi."""
    return ylesanne["tahtaeg"]


def tee_ylesannete_tabel(andmed):
    """Teeb ülesannete tabeli read: nimi, kestus, palju on planeeritud ja tähtaeg."""
    read = []
    for ylesanne in sorted(andmed["ylesanded"], key=tahtaja_jargi):
        planeeritud = 0
        for kirje in andmed["kava"]:
            if kirje["ylesande_id"] == ylesanne["id"]:
                planeeritud = planeeritud + 30
        tahtaeg = date.fromisoformat(ylesanne["tahtaeg"])
        read.append({
            "id": ylesanne["id"],
            "nimi": ylesanne["nimi"],
            "varv": ylesande_varv(ylesanne["id"]),
            "kestus": tunnid_tekstiks(ylesanne["kestus"] * 60),
            "planeeritud_tunde": tunnid_tekstiks(planeeritud),
            "vaja_tunde": tunnid_tekstiks(ylesanne["kulub_minuteid"]),
            "puudu": planeeritud < ylesanne["kulub_minuteid"],
            "tahtaeg": PÄEVATÄHED[tahtaeg.weekday()] + " " + kuupaev_tekstiks(tahtaeg),
        })
    return read


# ---------- Lehed ----------

@app.route("/")
def avaleht():
    """Näitab kalendrit ja ülesannete tabelit."""
    andmed = loe_andmed()
    if andmed["seaded"] is None:
        return redirect("/seadistus")

    try:
        nadala_nihe = int(request.args.get("nadal", 0))
    except ValueError:
        nadala_nihe = 0   # kui aadressis on vigane nädal, näitame praegust nädalat
    vaade = tee_nadala_vaade(andmed, nadala_nihe)
    tabel = tee_ylesannete_tabel(andmed)
    homme = date.today() + timedelta(days=1)   # tähtaeg saab olla kõige varem homme
    return render_template("index.html", vaade=vaade, tabel=tabel, homme=homme.isoformat())


@app.route("/lisa", methods=["POST"])
def lisa_ylesanne():
    """Võtab vormist uue ülesande, paigutab selle vabadele aegadele ja salvestab."""
    andmed = loe_andmed()
    nimi = request.form["nimi"].strip()

    try:
        kestus = float(request.form["kestus"].replace(",", "."))
        tahtaeg = date.fromisoformat(request.form["tahtaeg"])
    except ValueError:
        flash("Kontrolli kestust ja tähtaega.")
        return redirect("/#lisa")

    if nimi == "" or kestus <= 0:
        flash("Ülesande nimi ei tohi olla tühi ja kestus peab olema suurem kui 0.")
        return redirect("/#lisa")
    if tahtaeg <= date.today():
        flash("Tähtaeg peab olema hiljem kui täna.")
        return redirect("/#lisa")

    kulub_minuteid = int(aeg_parajaks(kestus) * 60)
    uued_ajad = planeeri_ylesanne(andmed["seaded"], andmed["kava"], kulub_minuteid, tahtaeg, datetime.now())

    ylesande_id = andmed["jargmine_id"]
    andmed["jargmine_id"] = ylesande_id + 1
    andmed["ylesanded"].append({
        "id": ylesande_id,
        "nimi": nimi,
        "kestus": kestus,
        "kulub_minuteid": kulub_minuteid,
        "tahtaeg": tahtaeg.isoformat(),
    })
    for aeg in uued_ajad:
        andmed["kava"].append({"ylesande_id": ylesande_id, "kuupaev": aeg["kuupaev"], "kellaaeg": aeg["kellaaeg"]})
    salvesta_andmed(andmed)

    puudu_minuteid = kulub_minuteid - len(uued_ajad) * 30
    if puudu_minuteid > 0:
        flash(f'Ülesandele "{nimi}" ei jätkunud enne tähtaega aega: puudu jäi {tunnid_tekstiks(puudu_minuteid)} h. '
              "Lisa seadetes õppimise aegu või kustuta mõni teine ülesanne.")
    return redirect("/")


@app.route("/kustuta/<int:ylesande_id>", methods=["POST"])
def kustuta_ylesanne(ylesande_id):
    """Kustutab ülesande ja vabastab selle ajad kalendris."""
    andmed = loe_andmed()

    alles_ylesanded = []
    for ylesanne in andmed["ylesanded"]:
        if ylesanne["id"] != ylesande_id:
            alles_ylesanded.append(ylesanne)
    andmed["ylesanded"] = alles_ylesanded

    alles_kava = []
    for kirje in andmed["kava"]:
        if kirje["ylesande_id"] != ylesande_id:
            alles_kava.append(kirje)
    andmed["kava"] = alles_kava

    salvesta_andmed(andmed)
    return redirect("/")


@app.route("/seadistus", methods=["GET", "POST"])
def seadistus():
    """Näitab ja salvestab iga nädalapäeva õppimise ajad."""
    andmed = loe_andmed()
    seaded = andmed["seaded"]
    if seaded is None:
        seaded = ["16:00-21:00"] * 5 + ["10:00-18:00"] * 2
    vead = [""] * 7

    if request.method == "POST":
        seaded = []
        on_vigu = False
        for i in range(7):
            tekst = request.form.get("paev" + str(i), "").strip()
            seaded.append(tekst)
            try:
                loe_ajavahemikud(tekst)
            except ValueError:
                vead[i] = "Kasuta kuju 16:00-18:00, pooltunni täpsusega. Mitu vahemikku eralda komaga."
                on_vigu = True

        if not on_vigu:
            andmed["seaded"] = seaded
            salvesta_andmed(andmed)
            return redirect("/")

    read = []
    for i in range(7):
        read.append({"nimi": NÄDALAPÄEVAD[i], "vali": "paev" + str(i), "vaartus": seaded[i], "viga": vead[i]})
    esimene_kord = andmed["seaded"] is None
    return render_template("seadistus.html", read=read, esimene_kord=esimene_kord)


def main():
    """Käivitab veebiserveri aadressil http://127.0.0.1:5001 (port 5000 on Macis AirPlay jaoks hõivatud)"""
    app.run(debug=True, port=5001)


if __name__ == "__main__":
    main()

