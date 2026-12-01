#!/usr/bin/env python3
"""Les trois expériences de l'article, et la lemmatisation, blocs de signature au choix.

Deux méthodes, chacune avec ses signatures :

  socle    — la méthode de l'article : union des symboles, fusion du meilleur couple
             tant que ses DEUX côtés dépassent config.SEUIL_SOCLE (0,5), classification
             exhaustive sur les règles finales (Trim) ou sur toutes les règles ayant
             existé pendant l'apprentissage (No Trim). Signatures initiales : symboles
             binaires, terme lui-même compris (config.REFERENCE_VARIANTES).
  retenue  — somme · arbre · descente, signatures retenues (config.SIGNATURES_RETENUES).
             Pour l'Expérience 3, la descente est comparée à l'exhaustif sur les quinze
             racines (Trim) et sur tous les nœuds des arbres (No Trim).

Une signature est partitionnée en blocs : H (hyperonymes, et le terme lui-même quand la
méthode le garde), TRT, SST, et DEF, du côté B seulement (`DEF:Det|NoDet`,
`DEF:Def|NoDef`, poids 1, tirés du corpus). `--blocs` choisit les combinaisons ; par
défaut, celles des Tableaux 2 et 4 de l'article.

  Exp. 1 : H, H+SST, H+TRT, H+TRT+SST    Exp. 2 : H+TRT+SST+DEF
  Exp. 3 : Trim contre No Trim, sur config.BLOCS_ELAGAGE (H+TRT+SST) : règles, temps
           pour le test, F1
  --lemmes : les modes de config.MODES_LEMME, méthode retenue, blocs retenus

Protocole :
  1. validation croisée sur l'entraînement seul : 5 plis stratifiés × les graines de
     config.GRAINES_VARIANTES, soit 15 mesures par configuration, sur les MÊMES plis
     que variantes_signatures.py ; différences appariées pli par pli ;
  2. puis, sauf --sans-test, une évaluation sur le test (arbres appris sur les 750
     exemples), avec un intervalle de confiance bootstrap stratifié du F1.
     Aucune configuration n'est choisie sur ces chiffres. La lemmatisation ne lit le
     test que pour le mode de config.LEMMATISATION, choisi en validation croisée.

Les temps de l'Expérience 3 sont ceux du test, mesurés dans le processus principal,
sans concurrence. Résultats dans data/resultats/experiences.json, matrice de confusion
de la configuration finale (config.BLOCS_RETENUS, config.LEMMATISATION) dans
data/resultats/matrice_confusion_configuration_finale.csv, tableaux en Markdown sur la
sortie standard. Aucun appel réseau.

Usage : python3 src/experiences.py [--blocs H,H+TRT] [--methodes socle,retenue]
                                   [--lemmes] [--sans-test] [--rapport-seulement]
                                   [--processus N]
"""

import argparse
import csv
import json
import multiprocessing
import statistics
import time
from datetime import datetime, timezone

import blocs as bl
import classify
import config
import grasp
import grille
import lemmes as lm
import signatures as sig
import variantes_signatures as vs


METHODES = {
    "socle": {"representation": "union", "seuil": config.SEUIL_SOCLE,
              "signatures": config.REFERENCE_VARIANTES,
              "classifications": ("Trim", "No Trim"), "principale": "Trim",
              "libelle": "socle de l'article (union · seuil 0,5 · exhaustif)"},
    "retenue": {"representation": "somme", "seuil": grille.ARBRE,
                "signatures": config.SIGNATURES_RETENUES,
                "classifications": ("descente", "Trim", "No Trim"),
                "principale": "descente",
                "libelle": "méthode retenue (somme · arbre · descente)"},
}

# Données lues une fois avant de lancer les processus, héritées par les processus fils.
DONNEES = {}


# ---------------------------------------------------------------------------
# Données
# ---------------------------------------------------------------------------

def preparer_donnees():
    """Lit le corpus, la collecte et les lemmes ; prépare les plis et les bases de chaque
    mode de lemmatisation. Ne retourne rien."""
    vs.preparer_donnees()
    collecte = sig.charger_collecte()
    lignes_test = grasp.charger_lignes("test")
    termes = vs.DONNEES["termes"] | vs.termes_des_lignes(lignes_test)
    vs.completer_bases(termes, collecte)
    bases = dict(vs.DONNEES["bases"])
    lemmes = lm.charger_lemmes()
    enregistrements = {**lm.charger_collecte_lemmes(), **collecte}
    bases_des_lemmes = {l: vs.base_du_terme(enregistrements.get(l))
                        for l in set(lemmes.values()) if l}
    DONNEES.update({
        "train": vs.DONNEES["lignes_train"], "test": lignes_test,
        "types": vs.DONNEES["types"], "plis": vs.DONNEES["plis"], "lemmes": lemmes,
        "bases": {mode: lm.bases_lemmatisees(bases, lemmes, bases_des_lemmes, mode)
                  for mode in config.MODES_LEMME},
    })


def signatures_pour(methode, lemme, termes, termes_train):
    """Signatures des termes pour une méthode et un mode de lemmatisation.
    Retourne terme -> (symbole -> poids).

    Les statistiques éventuelles ne portent que sur `termes_train`."""
    vs.DONNEES["bases"] = DONNEES["bases"][lemme]
    cle = vs.cle_de(METHODES[methode]["signatures"])
    return vs.signatures_ponderees(termes, termes_train, cle)


# ---------------------------------------------------------------------------
# Apprentissage et classification
# ---------------------------------------------------------------------------

def apprendre(apprentissage, signatures, blocs, methode):
    """Les quinze arbres et leur coupe au seuil de la méthode.
    Retourne (nœuds, racines des arbres, forêt coupée)."""
    representation = METHODES[methode]["representation"]
    depart = {}
    for relation in sorted(apprentissage):
        depart[relation] = []
        for ligne in apprentissage[relation]:
            gauche, droite = bl.cotes(ligne, signatures, blocs, representation)
            depart[relation].append({"syntagme": ligne["syntagme"], "sL": gauche,
                                     "sR": droite})
    noeuds, racines, _ = grasp.construire_foret(depart, representation)
    parents = classify.parents_des_noeuds(noeuds)
    foret = grille.structure(noeuds, parents, METHODES[methode]["seuil"])
    return noeuds, racines, foret


def classer_exhaustif(signature_a, signature_b, noeuds, candidats):
    """Le candidat de meilleur score, plus petit identifiant à égalité. Retourne un id."""
    meilleur, meilleur_score = None, -1.0
    for identifiant in candidats:
        score = classify.score_noeud(signature_a, signature_b, noeuds[identifiant])
        if score > meilleur_score:
            meilleur, meilleur_score = identifiant, score
    return meilleur


def candidats_de(classification, racines, foret):
    """Les nœuds que la classification compare, ou None pour la descente.
    Retourne une liste ou None."""
    if classification == "descente":
        return None
    if classification == "Trim":
        return foret["racines"]
    return foret["ids"]


def classer_tout(validation, signatures, blocs, methode, modele, classification):
    """Classe des exemples, chronométré. Retourne (prédictions, durée en secondes)."""
    noeuds, racines, foret = modele
    representation = METHODES[methode]["representation"]
    candidats = candidats_de(classification, racines, foret)
    entrees = [bl.cotes(ligne, signatures, blocs, representation) for ligne in validation]
    debut = time.perf_counter()
    predites = []
    for signature_a, signature_b in entrees:
        if candidats is None:
            predites.append(classify.classer_par_descente(
                signature_a, signature_b, noeuds, racines)["gagnante"]["rt"])
        else:
            predites.append(noeuds[classer_exhaustif(signature_a, signature_b, noeuds,
                                                     candidats)]["rt"])
    duree = time.perf_counter() - debut
    predictions = [{"syntagme": ligne["syntagme"], "attendu": ligne["rt"], "predit": rt,
                    "correct": rt == ligne["rt"]}
                   for ligne, rt in zip(validation, predites)]
    return predictions, duree


def nombre_de_regles(classification, foret, noeuds):
    """Taille du modèle consulté par la classification. Retourne un entier.

    La descente garde tous les nœuds des arbres, même si elle n'en lit qu'une part."""
    if classification == "Trim":
        return len(foret["racines"])
    if classification == "No Trim":
        return len(foret["ids"])
    return len(noeuds)


def evaluer_configuration(apprentissage, validation, signatures, blocs, methode):
    """Apprend une fois, classe avec chaque classification de la méthode.
    Retourne classification -> (mesures, prédictions)."""
    modele = apprendre(apprentissage, signatures, blocs, methode)
    resultats = {}
    for classification in METHODES[methode]["classifications"]:
        predictions, duree = classer_tout(validation, signatures, blocs, methode, modele,
                                          classification)
        evaluation = classify.evaluer(predictions, DONNEES["types"])
        resultats[classification] = (
            {"f1": evaluation["f1"], "exactitude": evaluation["exactitude"],
             "regles": nombre_de_regles(classification, modele[2], modele[0]),
             "temps": duree},
            predictions)
    return resultats


def tache(arguments):
    """Une méthode, un mode de lemmatisation, un pli (ou le test), plusieurs blocs.
    Retourne (arguments, blocs -> classification -> (mesures, prédictions))."""
    methode, lemme, graine, pli, liste_blocs = arguments
    if graine is None:
        apprentissage, validation = DONNEES["train"], [
            l for r in sorted(DONNEES["test"]) for l in DONNEES["test"][r]]
    else:
        apprentissage, validation = grille.separer(DONNEES["train"], DONNEES["plis"][graine],
                                                   pli)
    termes_train = vs.termes_des_lignes(apprentissage)
    termes = termes_train | {l["A"] for l in validation} | {l["B"] for l in validation}
    signatures = signatures_pour(methode, lemme, termes, termes_train)
    return arguments, {blocs: evaluer_configuration(apprentissage, validation, signatures,
                                                    blocs, methode)
                       for blocs in liste_blocs}


# ---------------------------------------------------------------------------
# Enchaînement et stockage
# ---------------------------------------------------------------------------

def cle_resultat(methode, lemme, blocs):
    """Clé d'une configuration dans experiences.json. Retourne une chaîne."""
    return f"{methode}|{lemme}|{blocs}"


def charger_resultats():
    """Relit experiences.json. Retourne {cv, test}."""
    if not config.FICHIER_EXPERIENCES.exists():
        return {"cv": {}, "test": {}}
    return json.loads(config.FICHIER_EXPERIENCES.read_text(encoding="utf-8"))


def ecrire_resultats(resultats):
    """Écrit experiences.json. Ne retourne rien."""
    config.FICHIER_EXPERIENCES.parent.mkdir(parents=True, exist_ok=True)
    resultats["genere_le"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    with open(config.FICHIER_EXPERIENCES, "w", encoding="utf-8", newline="") as f:
        json.dump(resultats, f, ensure_ascii=False, indent=1, sort_keys=True)
        f.write("\n")


def validation_croisee(demandes, processus, resultats):
    """Mesure en validation croisée chaque (méthode, lemme) -> blocs demandés.
    Ne retourne rien ; remplit resultats["cv"]."""
    taches = [(methode, lemme, graine, pli, tuple(liste))
              for (methode, lemme), liste in demandes.items()
              for graine in config.GRAINES_VARIANTES for pli in range(config.GRILLE_PLIS)]
    print(f"Validation croisée : {len(taches)} plis à apprendre "
          f"({processus} processus).", flush=True)
    debut = time.perf_counter()
    brut = {}
    contexte = multiprocessing.get_context("fork")
    with contexte.Pool(processus) as groupe:
        for (methode, lemme, graine, pli, _), par_blocs in groupe.imap_unordered(tache, taches):
            for blocs, par_classification in par_blocs.items():
                for classification, (mesures, _) in par_classification.items():
                    brut.setdefault(cle_resultat(methode, lemme, blocs), {}).setdefault(
                        classification, []).append({"graine": graine, "pli": pli, **mesures})
    for cle, par_classification in brut.items():
        resultats["cv"][cle] = {c: sorted(m, key=lambda x: (x["graine"], x["pli"]))
                                for c, m in par_classification.items()}
    print(f"  terminé en {time.perf_counter() - debut:.0f} s.", flush=True)


def evaluation_test(demandes, resultats):
    """Évalue chaque configuration sur le test, dans le processus principal pour des temps
    non perturbés. Ne retourne rien ; remplit resultats["test"]."""
    print("Lecture du test : apprentissage sur les 750 exemples.", flush=True)
    for (methode, lemme), liste in demandes.items():
        _, par_blocs = tache((methode, lemme, None, None, tuple(liste)))
        for blocs, par_classification in par_blocs.items():
            sortie = {}
            for classification, (mesures, predictions) in par_classification.items():
                bas, haut = classify.ic_bootstrap(
                    predictions, DONNEES["types"], config.BOOTSTRAP_TIRAGES,
                    config.BOOTSTRAP_NIVEAU, config.GRAINE_ALEATOIRE)
                sortie[classification] = {
                    **mesures, "ic": [bas, haut],
                    "predictions": [[p["syntagme"], p["attendu"], p["predit"]]
                                    for p in predictions]}
            resultats["test"][cle_resultat(methode, lemme, blocs)] = sortie
            principale = sortie[METHODES[methode]["principale"]]
            print(f"  {methode:<8s} {lemme:<10s} {blocs:<15s} F1 {fr(principale['f1'])} "
                  f"[{fr(principale['ic'][0])} ; {fr(principale['ic'][1])}]", flush=True)


# ---------------------------------------------------------------------------
# Tableaux
# ---------------------------------------------------------------------------

fr = grasp.fr


def f1_cv(resultats, cle, classification):
    """Les 15 F1 de validation croisée d'une configuration, ou None. Retourne une liste."""
    mesures = resultats["cv"].get(cle, {}).get(classification)
    return [m["f1"] for m in mesures] if mesures else None


def texte_cv(valeurs):
    """« 0,784 ± 0,021 », ou « — ». Retourne une chaîne."""
    if not valeurs:
        return "—"
    return f"{fr(statistics.fmean(valeurs))} ± {fr(statistics.stdev(valeurs))}"


def texte_test(resultats, cle, classification):
    """« 0,778 [0,741 ; 0,812] », ou « — ». Retourne une chaîne."""
    mesure = resultats["test"].get(cle, {}).get(classification)
    if not mesure:
        return "—"
    return f"{fr(mesure['f1'])} [{fr(mesure['ic'][0])} ; {fr(mesure['ic'][1])}]"


def texte_difference(resultats, cle, reference, classification):
    """Différence appariée à une référence, « +0,012 ± 0,020 », ou « — ».
    Retourne une chaîne."""
    a, b = f1_cv(resultats, cle, classification), f1_cv(resultats, reference, classification)
    if not a or not b or cle == reference:
        return "—"
    ecarts = [x - y for x, y in zip(a, b)]
    return f"{classify.ecart_signe(statistics.fmean(ecarts))} ± {fr(statistics.stdev(ecarts))}"


def tableau(entete, lignes):
    """Un tableau Markdown. Retourne une liste de lignes."""
    sortie = ["| " + " | ".join(entete) + " |", "|" + "---|" * len(entete)]
    sortie += ["| " + " | ".join(str(c) for c in ligne) + " |" for ligne in lignes]
    return sortie


def tableau_blocs(resultats, liste_blocs, methodes):
    """Expériences 1 et 2 : une ligne par combinaison de blocs. Retourne des lignes."""
    entete = ["blocs"]
    for methode in methodes:
        entete += [f"{methode} : validation croisée", f"{methode} : test [IC 95 %]",
                   f"{methode} : écart à la ligne précédente (VC)"]
    entete.append("article")
    lignes = []
    for rang, blocs in enumerate(liste_blocs):
        ligne = [f"**{blocs}**"]
        for methode in methodes:
            principale = METHODES[methode]["principale"]
            cle = cle_resultat(methode, "aucune", blocs)
            precedente = (cle_resultat(methode, "aucune", liste_blocs[rang - 1])
                          if rang else cle)
            ligne += [texte_cv(f1_cv(resultats, cle, principale)),
                      texte_test(resultats, cle, principale),
                      texte_difference(resultats, cle, precedente, principale)]
        article = config.F1_ARTICLE_BLOCS.get(blocs)
        ligne.append(fr(article) if article else "—")
        lignes.append(ligne)
    return tableau(entete, lignes)


def tableau_elagage(resultats, methodes):
    """Expérience 3 : règles, temps sur le test, F1, par classification. Retourne des lignes."""
    entete = ["méthode", "classification", "règles", "temps test (s)", "ms / exemple",
              "F1 test [IC 95 %]", "F1 validation croisée", "article"]
    lignes = []
    for methode in methodes:
        cle = cle_resultat(methode, "aucune", config.BLOCS_ELAGAGE)
        for classification in METHODES[methode]["classifications"]:
            mesure = resultats["test"].get(cle, {}).get(classification)
            cv = resultats["cv"].get(cle, {}).get(classification)
            regles = mesure["regles"] if mesure else (
                round(statistics.fmean(m["regles"] for m in cv)) if cv else "—")
            temps = fr(mesure["temps"], 2) if mesure else "—"
            par_exemple = fr(1000 * mesure["temps"] / len(mesure["predictions"]), 2) \
                if mesure else "—"
            article = config.ARTICLE_ELAGAGE.get(classification) if methode == "socle" else None
            texte_article = (f"F1 {fr(article['f1'])}, {article['regles']} règles, "
                             f"{fr(article['temps'], 1)} s") if article else "—"
            lignes.append([methode, classification, regles, temps, par_exemple,
                           texte_test(resultats, cle, classification),
                           texte_cv(f1_cv(resultats, cle, classification)), texte_article])
    return tableau(entete, lignes)


def tableau_lemmes(resultats):
    """Lemmatisation : une ligne par mode, méthode retenue. Retourne des lignes."""
    reference = cle_resultat("retenue", "aucune", config.BLOCS_RETENUS)
    lignes = []
    for mode in config.MODES_LEMME:
        cle = cle_resultat("retenue", mode, config.BLOCS_RETENUS)
        lignes.append([mode, texte_cv(f1_cv(resultats, cle, "descente")),
                       texte_difference(resultats, cle, reference, "descente"),
                       texte_test(resultats, cle, "descente")])
    return tableau(["mode", "validation croisée", "écart apparié à « aucune »",
                    "test [IC 95 %]"], lignes)


def predictions_finales(resultats):
    """Prédictions de test de la configuration finale, ou None. Retourne une liste."""
    cle = cle_resultat("retenue", config.LEMMATISATION, config.BLOCS_RETENUS)
    mesure = resultats["test"].get(cle, {}).get(METHODES["retenue"]["principale"])
    if not mesure:
        return None
    return [{"syntagme": s, "attendu": a, "predit": p, "correct": a == p}
            for s, a, p in mesure["predictions"]]


def ecrire_matrice_finale(resultats):
    """Écrit la matrice de confusion de la configuration finale en CSV, si le test a été
    évalué. Retourne le chemin ou None."""
    predictions = predictions_finales(resultats)
    if predictions is None:
        return None
    types = sorted({p["attendu"] for p in predictions})
    matrice = classify.matrice_confusion(predictions, types)
    with open(config.FICHIER_MATRICE_CONFIGURATION_FINALE, "w", encoding="utf-8",
              newline="") as f:
        redacteur = csv.writer(f, lineterminator="\n")
        redacteur.writerow(["attendu \\ prédit"] + types)
        for attendu in types:
            redacteur.writerow([attendu] + [matrice[attendu][p] for p in types])
    return config.FICHIER_MATRICE_CONFIGURATION_FINALE


def tableau_confusion(resultats):
    """Matrice de confusion de la configuration finale, colonnes numérotées comme les
    lignes, puis F1 par type. Retourne des lignes."""
    predictions = predictions_finales(resultats)
    if predictions is None:
        return ["Test non évalué pour la configuration finale."]
    types = sorted({p["attendu"] for p in predictions})
    matrice = classify.matrice_confusion(predictions, types)
    evaluation = classify.evaluer(predictions, types)
    corps = []
    for i, attendu in enumerate(types):
        cellules = [f"**{matrice[attendu][p]}**" if attendu == p
                    else (str(matrice[attendu][p]) if matrice[attendu][p] else "·")
                    for p in types]
        corps.append([f"{i + 1}. `{attendu}`"] + cellules
                     + [fr(evaluation["par_type"][attendu]["f1"], 2),
                        fr(classify.ARTICLE_PAR_TYPE[attendu][2], 2)])
    entete = (["attendu \\ prédit"] + [str(i + 1) for i in range(len(types))]
              + ["F1", "F1 article"])
    au_dessus = sum(1 for t in types
                    if evaluation["par_type"][t]["f1"] > classify.ARTICLE_PAR_TYPE[t][2])
    return (tableau(entete, corps)
            + ["", f"{evaluation['corrects']} justes sur {evaluation['total']}, F1 macro "
                   f"{fr(evaluation['f1'])}. {au_dessus} types sur {len(types)} dépassent "
                   "le F1 de l'article (Tableau 3)."])


def afficher(resultats, liste_blocs, methodes, avec_lemmes):
    """Imprime les tableaux en Markdown. Ne retourne rien."""
    sortie = ["", "## Expériences 1 et 2 — blocs de la signature", "",
              "F1 macro. Validation croisée : moyenne ± écart-type sur 15 plis. "
              "Écart : différence appariée pli par pli avec la ligne précédente.", ""]
    sortie += tableau_blocs(resultats, liste_blocs, methodes)
    sortie += ["", f"## Expérience 3 — élagage ({config.BLOCS_ELAGAGE})", ""]
    sortie += tableau_elagage(resultats, methodes)
    if "retenue" in methodes:
        sortie += ["", f"## Matrice de confusion — configuration finale, test "
                       f"({config.BLOCS_RETENUS}, lemmatisation {config.LEMMATISATION})", ""]
        sortie += tableau_confusion(resultats)
    if avec_lemmes:
        sortie += ["", "## Lemmatisation (méthode retenue, " + config.BLOCS_RETENUS + ")", ""]
        sortie += tableau_lemmes(resultats)
    print("\n".join(sortie))


# ---------------------------------------------------------------------------
# Point d'entrée
# ---------------------------------------------------------------------------

def analyser_arguments():
    """Lit la ligne de commande. Retourne les options."""
    analyseur = argparse.ArgumentParser(description="Expériences 1 à 3 et lemmatisation.")
    analyseur.add_argument("--blocs", default=",".join(config.BLOCS_ARTICLE),
                           help="combinaisons séparées par des virgules, ex. H,H+TRT+DEF")
    analyseur.add_argument("--methodes", default="retenue",
                           help="retenue (défaut), socle, ou les deux séparées par une "
                                "virgule")
    analyseur.add_argument("--lemmes", action="store_true",
                           help="compare les modes de lemmatisation (méthode retenue)")
    analyseur.add_argument("--sans-test", action="store_true", dest="sans_test",
                           help="validation croisée seulement, le test n'est pas lu")
    analyseur.add_argument("--rapport-seulement", action="store_true",
                           dest="rapport_seulement",
                           help="réaffiche les tableaux depuis experiences.json")
    analyseur.add_argument("--processus", type=int, default=None)
    return analyseur.parse_args()


def demandes_de(liste_blocs, methodes, avec_lemmes):
    """Ce qu'il faut mesurer. Retourne (validation croisée, test), chacun
    (méthode, lemme) -> liste de blocs."""
    cv = {(methode, "aucune"): list(liste_blocs) for methode in methodes}
    for methode in methodes:
        for blocs in (config.BLOCS_ELAGAGE, config.BLOCS_RETENUS):
            if blocs not in cv[(methode, "aucune")]:
                cv[(methode, "aucune")].append(blocs)
    test = {k: list(v) for k, v in cv.items()}
    if avec_lemmes:
        for mode in config.MODES_LEMME[1:]:
            cv[("retenue", mode)] = [config.BLOCS_RETENUS]
        if config.LEMMATISATION != "aucune":
            test[("retenue", config.LEMMATISATION)] = [config.BLOCS_RETENUS]
    return cv, test


def main():
    options = analyser_arguments()
    liste_blocs = [bl.lire_blocs(b) for b in options.blocs.split(",") if b.strip()]
    methodes = [m.strip() for m in options.methodes.split(",") if m.strip()]
    for methode in methodes:
        if methode not in METHODES:
            raise SystemExit(f"méthode inconnue : {methode} (socle ou retenue)")
    resultats = charger_resultats()
    if not options.rapport_seulement:
        preparer_donnees()
        demandes_cv, demandes_test = demandes_de(liste_blocs, methodes, options.lemmes)
        validation_croisee(demandes_cv, vs.nombre_de_processus(options.processus), resultats)
        ecrire_resultats(resultats)
        if not options.sans_test:
            evaluation_test(demandes_test, resultats)
            ecrire_resultats(resultats)
    ecrire_matrice_finale(resultats)
    afficher(resultats, liste_blocs, methodes, options.lemmes)


if __name__ == "__main__":
    main()
