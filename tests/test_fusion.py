"""Fusion de règles : commutativité, idempotence, poids, et arbres d'un type."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

import grasp  # noqa: E402


def feuille(identifiant, sL, sR, representation="union", ordre=None):
    """Une feuille de test. Retourne un nœud."""
    exemple = {"syntagme": f"ex{identifiant}", "sL": sL, "sR": sR}
    return grasp.nouvelle_feuille(identifiant, "r_test", exemple,
                                  identifiant if ordre is None else ordre, representation)


class TestUnir(unittest.TestCase):

    def test_union_commutative_et_idempotente(self):
        """A ∪ B = B ∪ A, et A ∪ A = A."""
        a, b = {"x", "y"}, {"y", "z"}
        self.assertEqual(grasp.unir(a, b), grasp.unir(b, a))
        self.assertEqual(grasp.unir(a, a), a)

    def test_somme_commutative(self):
        """A + B = B + A, symbole par symbole."""
        a, b = {"x": 1, "y": 2}, {"y": 3, "z": 1}
        self.assertEqual(grasp.unir(a, b), grasp.unir(b, a))
        self.assertEqual(grasp.unir(a, b), {"x": 1, "y": 5, "z": 1})

    def test_somme_idempotente_au_cosinus_pres(self):
        """A + A = 2A : pas égal à A, mais de même direction, donc indiscernable au
        cosinus. C'est l'idempotence qui compte pour la classification."""
        a, v = {"x": 1, "y": 2}, {"x": 2, "z": 1}
        double = grasp.unir(a, a)
        self.assertEqual(double, {"x": 2, "y": 4})
        self.assertAlmostEqual(grasp.similarite_signatures(double, v),
                               grasp.similarite_signatures(a, v))

    def test_unir_ne_modifie_pas_les_entrees(self):
        """La fusion crée un nouveau côté sans toucher ceux de ses enfants."""
        a, b = {"x": 1}, {"x": 2}
        grasp.unir(a, b)
        self.assertEqual(a, {"x": 1})
        self.assertEqual(b, {"x": 2})


class TestFusionner(unittest.TestCase):

    def test_poids_et_enfants(self):
        """Les poids s'additionnent, les côtés fusionnent côté à côté."""
        n1, n2 = feuille(0, {"a"}, {"p"}), feuille(1, {"b"}, {"q"})
        parent = grasp.fusionner(2, n1, n2, 0.7)
        self.assertEqual(parent["poids"], 2)
        self.assertEqual(parent["sL"], {"a", "b"})
        self.assertEqual(parent["sR"], {"p", "q"})
        self.assertEqual(parent["enfants"], [0, 1])
        self.assertEqual(parent["rt"], "r_test")

    def test_commutative(self):
        """fusionner(n1, n2) et fusionner(n2, n1) donnent le même nœud."""
        n1, n2 = feuille(0, {"a"}, {"p"}), feuille(1, {"b"}, {"q"})
        self.assertEqual(grasp.fusionner(2, n1, n2, 0.5), grasp.fusionner(2, n2, n1, 0.5))


class TestArbre(unittest.TestCase):

    def exemples(self):
        """Quatre exemples : deux paires bien séparées."""
        return [{"syntagme": "e0", "sL": {"a", "b"}, "sR": {"p"}},
                {"syntagme": "e1", "sL": {"a", "b", "c"}, "sR": {"p"}},
                {"syntagme": "e2", "sL": {"x", "y"}, "sR": {"q"}},
                {"syntagme": "e3", "sL": {"x", "y", "z"}, "sR": {"q"}}]

    def test_taille(self):
        """n feuilles donnent 2n − 1 nœuds, et la racine couvre tout le type."""
        noeuds, racine, _ = grasp.construire_arbre("r_test", self.exemples(), 0, "union")
        self.assertEqual(len(noeuds), 7)
        self.assertEqual(noeuds[racine]["poids"], 4)
        self.assertEqual(noeuds[racine]["profondeur"], 0)

    def test_fusionne_d_abord_les_plus_proches(self):
        """Les deux premières fusions réunissent les paires semblables."""
        noeuds, _, _ = grasp.construire_arbre("r_test", self.exemples(), 0, "union")
        premieres = sorted(sorted(noeuds[i]["enfants"]) for i in (4, 5))
        self.assertEqual(premieres, [[0, 1], [2, 3]])

    def test_jamais_entre_types(self):
        """Une forêt garde un arbre par type : aucun nœud ne mélange deux types."""
        depart = {"r_un": self.exemples()[:2], "r_deux": self.exemples()[2:]}
        noeuds, racines, _ = grasp.construire_foret(depart, "union")
        self.assertEqual(set(racines), {"r_un", "r_deux"})
        for noeud in noeuds.values():
            for enfant in noeud["enfants"] or []:
                self.assertEqual(noeuds[enfant]["rt"], noeud["rt"])


if __name__ == "__main__":
    unittest.main()
