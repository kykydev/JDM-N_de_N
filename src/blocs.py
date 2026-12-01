#!/usr/bin/env python3
"""Blocs d'une signature : H, TRT, SST, et DEF du côté B.

Une signature est partitionnée en blocs activables séparément. H regroupe les
hyperonymes et, quand la méthode le garde, le symbole du terme lui-même (sans préfixe) ;
TRT et SST se reconnaissent à leur préfixe. DEF n'appartient pas au terme mais au
syntagme : deux symboles `DEF:Det|NoDet` et `DEF:Def|NoDef`, de poids 1, ajoutés au seul
côté B d'après le découpage (corpus_check.py).

Ce module n'importe que config : experiences.py, variantes_signatures.py, predire.py et
les tests s'en servent sans cycle. Pas de point d'entrée.
"""

import config


def lire_blocs(texte):
    """Lit une combinaison « H+TRT+DEF ». Retourne la forme canonique, dans l'ordre de
    config.BLOCS. Lève ValueError sur un bloc inconnu ou une combinaison vide."""
    demandes = {b.strip().upper() for b in texte.split("+") if b.strip()}
    inconnus = demandes - set(config.BLOCS)
    if inconnus or not demandes - {"DEF"}:
        raise ValueError(f"combinaison de blocs invalide : {texte!r} "
                         f"(blocs : {', '.join(config.BLOCS)} ; DEF ne suffit pas seul)")
    return "+".join(b for b in config.BLOCS if b in demandes)


def avec_def(blocs):
    """Dit si une combinaison contient DEF. Retourne un booléen."""
    return "DEF" in blocs.split("+")


def bloc_du_symbole(symbole):
    """Le bloc auquel appartient un symbole. Retourne une chaîne.

    Un symbole sans préfixe est le terme lui-même : il appartient à H, dont il est
    l'élément le plus spécifique."""
    for bloc, prefixe in (("H", config.PREFIXE_H), ("TRT", config.PREFIXE_TRT),
                          ("SST", config.PREFIXE_SST), ("DEF", config.PREFIXE_DEF)):
        if symbole.startswith(prefixe):
            return bloc
    return "H"


def garder_blocs(signature, blocs):
    """Restreint une signature aux blocs voulus. Retourne symbole -> poids."""
    actifs = set(blocs.split("+"))
    return {s: p for s, p in signature.items() if bloc_du_symbole(s) in actifs}


def symboles_def(det, definitude):
    """Les deux symboles DEF d'un syntagme, poids 1. Retourne symbole -> poids."""
    return {config.PREFIXE_DEF + det: 1.0, config.PREFIXE_DEF + definitude: 1.0}


def cotes_de_signatures(signature_a, signature_b, det, definitude, blocs, representation):
    """Côtés gauche et droit d'un syntagme : signatures restreintes aux blocs, DEF ajouté
    à droite s'il est demandé. Retourne un couple de dicts (somme) ou d'ensembles (union)."""
    gauche = garder_blocs(signature_a, blocs)
    droite = garder_blocs(signature_b, blocs)
    if avec_def(blocs):
        droite.update(symboles_def(det, definitude))
    if representation == "union":
        return set(gauche), set(droite)
    return gauche, droite


def cotes(ligne, signatures, blocs, representation):
    """Côtés d'une ligne de corpus (A, B, det, definitude). Retourne un couple."""
    return cotes_de_signatures(signatures[ligne["A"]], signatures[ligne["B"]], ligne["det"],
                               ligne["definitude"], blocs, representation)
