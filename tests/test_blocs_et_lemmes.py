"""Blocs de la signature, lemmatisation et intervalle bootstrap."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

import blocs as bl  # noqa: E402
import classify  # noqa: E402
import lemmes as lm  # noqa: E402


SIGNATURE = {"chat": 1.0, "H:animal": 0.8, "TRT:r_lieu": 0.5, "SST:LIVING": 1.0}


class TestBlocs(unittest.TestCase):

    def test_forme_canonique(self):
        """L'ordre et la casse ne comptent pas : la forme suit config.BLOCS."""
        self.assertEqual(bl.lire_blocs("sst+h"), "H+SST")
        self.assertEqual(bl.lire_blocs("DEF+TRT+H+SST"), "H+TRT+SST+DEF")

    def test_combinaisons_invalides(self):
        """Un bloc inconnu, ou DEF seul, sont refusés."""
        with self.assertRaises(ValueError):
            bl.lire_blocs("H+XYZ")
        with self.assertRaises(ValueError):
            bl.lire_blocs("DEF")

    def test_le_terme_appartient_a_h(self):
        """Un symbole sans préfixe est le terme lui-même : il suit H."""
        self.assertEqual(bl.garder_blocs(SIGNATURE, "H"), {"chat": 1.0, "H:animal": 0.8})
        self.assertEqual(bl.garder_blocs(SIGNATURE, "TRT+SST"),
                         {"TRT:r_lieu": 0.5, "SST:LIVING": 1.0})

    def test_def_seulement_a_droite(self):
        """DEF s'ajoute au côté B, jamais au côté A, et seulement s'il est demandé."""
        ligne = {"A": "chat", "B": "chat", "det": "Det", "definitude": "Def"}
        signatures = {"chat": SIGNATURE}
        gauche, droite = bl.cotes(ligne, signatures, "H+DEF", "somme")
        self.assertNotIn("DEF:Det", gauche)
        self.assertEqual(droite["DEF:Det"], 1.0)
        self.assertEqual(droite["DEF:Def"], 1.0)
        _, sans = bl.cotes(ligne, signatures, "H", "somme")
        self.assertNotIn("DEF:Det", sans)

    def test_union_donne_des_ensembles(self):
        """Pour le socle, les côtés sont des ensembles de symboles."""
        ligne = {"A": "chat", "B": "chat", "det": "NoDet", "definitude": "NoDef"}
        gauche, droite = bl.cotes(ligne, {"chat": SIGNATURE}, "H+DEF", "union")
        self.assertEqual(gauche, {"chat", "H:animal"})
        self.assertIn("DEF:NoDet", droite)


POS = {
    "films": [{"nom": "Nom:Mas+PL", "poids": 80}],
    "film": [{"nom": "Nom:Mas+SG", "poids": 127}, {"nom": "Nom:", "poids": 175}],
    "affiche": [{"nom": "Nom:Fem+SG", "poids": 90}],
    "afficher": [{"nom": "Ver:Inf", "poids": 131}],
    "bois": [{"nom": "Nom:Mas+PL", "poids": 60}, {"nom": "Nom:Mas+SG", "poids": 60}],
    "boire": [{"nom": "Ver:Inf", "poids": 402}, {"nom": "Nom:", "poids": 139}],
    "avaries": [{"nom": "Nom:Fem+PL", "poids": 50}],
    "avarier": [{"nom": "Ver:Inf", "poids": 100}],
    "avarie": [{"nom": "Nom:Fem+SG", "poids": 97}],
}


def cibles(*paires):
    """Cibles r_lemma, triées par poids décroissant. Retourne une liste de dicts."""
    return [{"nom": n, "poids": p} for n, p in paires]


class TestLemmes(unittest.TestCase):

    def test_pluriel_ramene_au_singulier(self):
        """« films » -> « film »."""
        self.assertEqual(lm.choisir_lemme("films", cibles(("film", 72)), POS), "film")

    def test_singulier_inchange(self):
        """« affiche » est un nom singulier : pas de lemme, même si r_lemma propose
        « afficher »."""
        self.assertIsNone(lm.choisir_lemme("affiche", cibles(("afficher", 186),
                                                             ("affiche", 55)), POS))

    def test_infinitif_refuse(self):
        """« bois » -> « boire » est refusé : un infinitif n'est pas le lemme d'un nom."""
        self.assertIsNone(lm.choisir_lemme("bois", cibles(("boire", 151), ("bois", 56)), POS))

    def test_saute_le_verbe_pour_le_nom(self):
        """« avaries » : « avarier » est sauté, « avarie » retenu."""
        self.assertEqual(lm.choisir_lemme("avaries", cibles(("avarier", 112), ("avarie", 71),
                                                             ("avaries", 31)), POS), "avarie")

    def test_poids_negatif_ignore(self):
        """Une cible de poids négatif est niée dans JDM."""
        self.assertIsNone(lm.choisir_lemme("films", cibles(("film", -10)), POS))

    def base(self, *hyperonymes):
        """Une base minimale. Retourne un dict."""
        return {"H": list(hyperonymes), "H_bruts": len(hyperonymes),
                "H_positifs": len(hyperonymes), "TRT": {"r_lieu": 2},
                "SST": {"LIVING": (10, False)}}

    def test_modes(self):
        """Les quatre modes, sur un terme pauvre dont le lemme est riche."""
        pauvre, riche = self.base(("x", 5)), self.base(("x", 9), ("y", 3))
        self.assertIs(lm.base_lemmatisee(pauvre, riche, "aucune"), pauvre)
        self.assertIs(lm.base_lemmatisee(pauvre, riche, "remplacer"), riche)
        self.assertIs(lm.base_lemmatisee(pauvre, riche, "plus_riche"), riche)
        self.assertIs(lm.base_lemmatisee(riche, pauvre, "plus_riche"), riche)
        union = lm.base_lemmatisee(pauvre, riche, "union")
        self.assertEqual(union["H"], [("x", 9), ("y", 3)])

    def test_sans_lemme_rien_ne_change(self):
        """Un terme sans lemme garde sa base dans tous les modes."""
        base = self.base(("x", 5))
        for mode in ("aucune", "remplacer", "plus_riche", "union"):
            self.assertIs(lm.base_lemmatisee(base, None, mode), base)


class TestBootstrap(unittest.TestCase):

    def predictions(self, justes):
        """Deux types de dix exemples, les `justes` premiers de chaque type corrects."""
        sortie = []
        for rt, autre in (("r_a", "r_b"), ("r_b", "r_a")):
            for i in range(10):
                predit = rt if i < justes else autre
                sortie.append({"attendu": rt, "predit": predit, "correct": predit == rt})
        return sortie

    def test_parfait(self):
        """Des prédictions toutes justes donnent l'intervalle [1 ; 1]."""
        bas, haut = classify.ic_bootstrap(self.predictions(10), ["r_a", "r_b"], 200, 0.95, 1)
        self.assertEqual((bas, haut), (1.0, 1.0))

    def test_encadre_et_deterministe(self):
        """L'intervalle encadre le F1 observé et ne dépend que de la graine."""
        predictions = self.predictions(7)
        f1 = classify.evaluer(predictions, ["r_a", "r_b"])["f1"]
        un = classify.ic_bootstrap(predictions, ["r_a", "r_b"], 500, 0.95, 3)
        deux = classify.ic_bootstrap(predictions, ["r_a", "r_b"], 500, 0.95, 3)
        self.assertEqual(un, deux)
        self.assertLessEqual(un[0], f1)
        self.assertGreaterEqual(un[1], f1)


if __name__ == "__main__":
    unittest.main()
