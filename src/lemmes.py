#!/usr/bin/env python3
"""Lemmatisation des termes du corpus par la relation r_lemma de JeuxDeMots.

Lemmatiser, c'est ramener une forme fléchie à son entrée de dictionnaire : « films »
-> « film », « chevaux » -> « cheval ». Dans JDM, « films » est un nœud distinct, bien
plus pauvre que « film » : ses relations se dispersent sur les variantes. La base sait
elle-même quel est le lemme d'une forme (r_lemma) : aucun lemmatiseur externe.

Critère : on ne lemmatise que le NOMBRE. Un terme reçoit un lemme seulement s'il est un
nom au pluriel (une étiquette r_pos `Nom:…PL` de poids > 0), et ce lemme est la cible
r_lemma de poids > 0 la mieux pondérée qui diffère du terme, est un nom et n'est pas un
infinitif. Sans ce garde-fou, r_lemma ramène « affiche » à « afficher », « bois » à
« boire », « armée » à « armer » : un nom singulier n'est jamais une forme fléchie à
réduire, et ses homographes verbaux changent de sens.

Trois temps de collecte, tous mis en cache et interruptibles (un terme déjà écrit est
sauté) :

  1. r_lemma pour chaque terme de termes.csv -> data/collecte/lemmes.jsonl (cibles
     brutes ; le lemme est choisi à la lecture, le critère peut changer sans recollecte) ;
  2. r_pos pour les termes qui ont une cible autre qu'eux-mêmes, et pour ces cibles
     -> data/collecte/pos.jsonl ;
  3. collecte, comme jdm_collect.py, des lemmes retenus absents de la collecte
     -> data/collecte/lemmes_jdm.jsonl.

data/collecte/termes_jdm.jsonl n'est jamais modifié.
  2. Les fonctions `bases_lemmatisees` et `base_lemmatisee` appliquent un des modes de
     config.MODES_LEMME aux bases de variantes_signatures.py, en mémoire.

Le choix du mode se fait en validation croisée (src/experiences.py --lemmes), jamais
sur le test.

Usage : python3 src/lemmes.py [--limit N]
"""

import argparse
import json
import time

import config
import jdm_collect as jc
from jdm_client import ClientJDM, JDMErreur, JDMIntrouvable


# ---------------------------------------------------------------------------
# Choix du lemme
# ---------------------------------------------------------------------------

def etiquettes_positives(etiquettes):
    """Les étiquettes r_pos de poids > 0. Retourne un ensemble de chaînes."""
    return {e["nom"] for e in etiquettes or [] if e["poids"] > 0}


def est_nom_pluriel(etiquettes):
    """Dit si les étiquettes r_pos font du terme un nom au pluriel. Retourne un booléen."""
    return any(e.startswith("Nom:") and ("+PL" in e or e == "Nom:PL")
               for e in etiquettes_positives(etiquettes))


def est_nom_non_verbal(etiquettes):
    """Dit si les étiquettes r_pos font du terme un nom qui n'est pas un infinitif.
    Retourne un booléen."""
    positives = etiquettes_positives(etiquettes)
    return any(e.startswith("Nom:") for e in positives) and "Ver:Inf" not in positives


def autres_cibles(terme, cibles):
    """Cibles r_lemma de poids > 0 autres que le terme, ordre d'origine. Retourne une liste.

    `cibles` est déjà triée par poids décroissant. Le terme est souvent sa propre cible
    (« film » -> « film »)."""
    return [c["nom"] for c in cibles if c["poids"] > 0 and c["nom"] != terme]


def choisir_lemme(terme, cibles, pos):
    """Le lemme d'un terme, d'après ses cibles r_lemma et les étiquettes r_pos connues.
    Retourne une chaîne ou None.

    None si le terme n'est pas un nom au pluriel, ou si aucune cible n'est un nom non
    verbal. `pos` donne les étiquettes de chaque nom, {nom, poids}."""
    if not est_nom_pluriel(pos.get(terme)):
        return None
    for nom in autres_cibles(terme, cibles):
        if est_nom_non_verbal(pos.get(nom)):
            return nom
    return None


# ---------------------------------------------------------------------------
# Lecture des fichiers
# ---------------------------------------------------------------------------

def lire_jsonl(chemin):
    """Lit un fichier JSONL, une entrée par terme. Retourne terme -> dict."""
    entrees = {}
    if not chemin.exists():
        return entrees
    with open(chemin, encoding="utf-8") as f:
        for ligne in f:
            if not ligne.strip():
                continue
            try:
                entree = json.loads(ligne)
            except ValueError:
                continue  # ligne tronquée par une coupure en pleine écriture
            entrees[entree["terme"]] = entree
    return entrees


def charger_pos():
    """Étiquettes r_pos collectées. Retourne nom -> liste de {nom, poids}."""
    return {nom: entree["pos"] for nom, entree in lire_jsonl(config.FICHIER_POS).items()}


def charger_lemmes():
    """Lemme retenu de chaque terme du corpus, choisi à la lecture.
    Retourne terme -> lemme ou None."""
    pos = charger_pos()
    return {terme: choisir_lemme(terme, entree["cibles"], pos)
            for terme, entree in lire_jsonl(config.FICHIER_LEMMES).items()}


def charger_collecte_lemmes():
    """Enregistrements de collecte des lemmes absents du corpus. Retourne terme -> dict."""
    return lire_jsonl(config.FICHIER_COLLECTE_LEMMES)


# ---------------------------------------------------------------------------
# Application d'un mode aux bases de variantes_signatures.py
# ---------------------------------------------------------------------------

def nombre_d_hyperonymes(base):
    """Nombre d'hyperonymes d'une base, 0 pour un terme absent. Retourne un entier."""
    return len(base["H"]) if base else 0


def unir_bases(base_1, base_2):
    """Hyperonymes, TRT et SST de deux bases, au poids ou à l'effectif maximal.
    Retourne une base."""
    if base_1 is None or base_2 is None:
        return base_1 or base_2
    hyperonymes = dict(base_2["H"])
    for nom, poids in base_1["H"]:
        hyperonymes[nom] = max(poids, hyperonymes.get(nom, 0))
    trt = dict(base_2["TRT"])
    for type_relation, effectif in base_1["TRT"].items():
        trt[type_relation] = max(effectif, trt.get(type_relation, 0))
    sst = dict(base_2["SST"])
    for tag, (poids, morpho) in base_1["SST"].items():
        if poids >= sst.get(tag, (0, morpho))[0]:
            sst[tag] = (poids, morpho)
    return {"H": sorted(hyperonymes.items(), key=lambda c: (-c[1], c[0])),
            "H_bruts": base_1["H_bruts"] + base_2["H_bruts"],
            "H_positifs": base_1["H_positifs"] + base_2["H_positifs"],
            "TRT": trt, "SST": sst}


def base_lemmatisee(base, base_du_lemme, mode):
    """Base d'un terme après application du mode, son lemme étant connu.
    Retourne une base ou None."""
    if mode == "aucune" or base_du_lemme is None:
        return base
    if mode == "remplacer":
        return base_du_lemme
    if mode == "plus_riche":
        if nombre_d_hyperonymes(base_du_lemme) > nombre_d_hyperonymes(base):
            return base_du_lemme
        return base
    if mode == "union":
        return unir_bases(base, base_du_lemme)
    raise ValueError(f"mode de lemmatisation inconnu : {mode}")


def bases_lemmatisees(bases, lemmes, bases_des_lemmes, mode):
    """Applique un mode à toutes les bases. Retourne terme -> base, sans rien modifier.

    `bases_des_lemmes` donne la base de chaque lemme ; un terme sans lemme, ou dont le
    lemme n'a pas de base, garde la sienne."""
    resultat = {}
    for terme, base in bases.items():
        lemme = lemmes.get(terme)
        resultat[terme] = base_lemmatisee(base, bases_des_lemmes.get(lemme), mode)
    return resultat


# ---------------------------------------------------------------------------
# Collecte
# ---------------------------------------------------------------------------

def cibles_r_lemma(client, terme, id_type):
    """Cibles d'une relation sortante (r_lemma ou r_pos), poids compris, triées par poids
    décroissant. Retourne une liste de {nom, poids} ; vide si le terme est absent de JDM."""
    try:
        cibles = jc.cibles_sortantes(client, terme, id_type)
    except JDMIntrouvable:
        return []
    return [{"nom": c["nom"], "poids": c["poids"]} for c in cibles]


def collecter_lemmes(client, termes, id_r_lemma):
    """Interroge r_lemma pour les termes pas encore faits, écrit lemmes.jsonl au fil de
    l'eau. Retourne (terme -> entrée, nombre d'erreurs)."""
    deja = lire_jsonl(config.FICHIER_LEMMES)
    a_faire = [t for t in termes if t not in deja]
    erreurs = 0
    print(f"r_lemma : {len(termes)} termes, {len(deja)} déjà faits, {len(a_faire)} à faire.",
          flush=True)
    with open(config.FICHIER_LEMMES, "a", encoding="utf-8") as sortie:
        for numero, terme in enumerate(a_faire, 1):
            try:
                cibles = cibles_r_lemma(client, terme, id_r_lemma)
            except JDMErreur as e:
                erreurs += 1
                print(f"  [{numero}/{len(a_faire)}] ERREUR {terme} : {e}", flush=True)
                continue
            entree = {"terme": terme, "cibles": cibles}
            deja[terme] = entree
            sortie.write(json.dumps(entree, ensure_ascii=False) + "\n")
            sortie.flush()
            if numero % 100 == 0:
                print(f"  [{numero}/{len(a_faire)}]", flush=True)
    return deja, erreurs


def collecter_pos(client, noms, id_r_pos):
    """Interroge r_pos pour les noms pas encore faits, écrit pos.jsonl au fil de l'eau.
    Retourne le nombre d'erreurs."""
    deja = lire_jsonl(config.FICHIER_POS)
    a_faire = sorted(set(noms) - set(deja))
    print(f"r_pos : {len(a_faire)} noms à interroger.", flush=True)
    erreurs = 0
    with open(config.FICHIER_POS, "a", encoding="utf-8") as sortie:
        for numero, nom in enumerate(a_faire, 1):
            try:
                etiquettes = cibles_r_lemma(client, nom, id_r_pos)
            except JDMErreur as e:
                erreurs += 1
                print(f"  [{numero}/{len(a_faire)}] ERREUR {nom} : {e}", flush=True)
                continue
            sortie.write(json.dumps({"terme": nom, "pos": etiquettes},
                                    ensure_ascii=False) + "\n")
            sortie.flush()
            if numero % 100 == 0:
                print(f"  [{numero}/{len(a_faire)}]", flush=True)
    return erreurs


def collecter_bases_des_lemmes(client, lemmes, connus):
    """Collecte, comme jdm_collect.py, les lemmes absents de la collecte.
    Retourne le nombre de lemmes collectés."""
    nom_vers_id, id_vers_relation = client.tables_types_relations()
    noms_types_noeuds = {t["id"]: t["name"] for t in client.types_de_noeuds()}
    ids_relations = {n: nom_vers_id[n] for n in ("r_isa", "r_infopot", "r_raff_sem")}
    deja = charger_collecte_lemmes()
    a_faire = sorted({l for l in lemmes.values() if l} - set(connus) - set(deja))
    print(f"Lemmes absents de la collecte : {len(a_faire)} à collecter.", flush=True)
    faits = 0
    with open(config.FICHIER_COLLECTE_LEMMES, "a", encoding="utf-8") as sortie:
        for numero, lemme in enumerate(a_faire, 1):
            try:
                enregistrement = jc.collecter_terme(client, lemme, ids_relations,
                                                    id_vers_relation, noms_types_noeuds)
            except (JDMErreur, KeyError, TypeError, ValueError) as e:
                print(f"  [{numero}/{len(a_faire)}] ERREUR {lemme} : {e}", flush=True)
                continue
            sortie.write(json.dumps(enregistrement, ensure_ascii=False) + "\n")
            sortie.flush()
            faits += 1
            print(f"  [{numero}/{len(a_faire)}] {lemme}", flush=True)
    return faits


def termes_du_corpus():
    """Les termes de termes.csv, triés. Retourne une liste."""
    return sorted(jc.charger_meta_termes())


def main():
    analyseur = argparse.ArgumentParser(description="Lemmes des termes du corpus par r_lemma.")
    analyseur.add_argument("--limit", type=int, default=None,
                           help="ne traite que les N premiers termes (essai)")
    options = analyseur.parse_args()

    debut = time.monotonic()
    config.DOSSIER_COLLECTE.mkdir(parents=True, exist_ok=True)
    client = ClientJDM()
    nom_vers_id, _ = client.tables_types_relations()
    termes = termes_du_corpus()[:options.limit] if options.limit else termes_du_corpus()
    entrees, erreurs = collecter_lemmes(client, termes, nom_vers_id["r_lemma"])
    a_etiqueter = set()
    for terme in termes:
        autres = autres_cibles(terme, entrees.get(terme, {"cibles": []})["cibles"])
        if autres:
            a_etiqueter |= {terme, *autres}
    erreurs += collecter_pos(client, a_etiqueter, nom_vers_id["r_pos"])
    lemmes = {t: l for t, l in charger_lemmes().items() if t in set(termes)}
    connus, _ = jc.charger_deja_collectes(config.FICHIER_COLLECTE)
    faits = collecter_bases_des_lemmes(client, lemmes, connus)
    avec_lemme = sum(1 for terme in termes if lemmes.get(terme))
    print(f"\n{avec_lemme} termes sur {len(termes)} ont un lemme différent d'eux-mêmes ; "
          f"{faits} lemmes collectés ; {erreurs} erreurs ; "
          f"{time.monotonic() - debut:.0f} s.", flush=True)


if __name__ == "__main__":
    main()
