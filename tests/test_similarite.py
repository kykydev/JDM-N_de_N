"""Cosinus sur ensembles et sur vecteurs creux, valeurs calculées à la main."""

import math
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

import grasp  # noqa: E402
import signatures as sig  # noqa: E402


class TestCosinus(unittest.TestCase):

    def test_ensembles(self):
        """{a, b} · {b, c} = 1, normes √2 et √2 : cosinus 1/2."""
        self.assertAlmostEqual(sig.similarite({"a", "b"}, {"b", "c"}), 0.5)

    def test_vecteurs(self):
        """(1, 2) · (2, 1) = 4, normes √5 et √5 : cosinus 4/5."""
        self.assertAlmostEqual(
            grasp.similarite_signatures({"a": 1, "b": 2}, {"a": 2, "b": 1}), 0.8)

    def test_ensemble_contre_vecteur(self):
        """Un ensemble vaut un vecteur de 1 : {a, b} · (a:3, c:4) = 3 / (√2 × 5)."""
        attendu = 3 / (math.sqrt(2) * 5)
        self.assertAlmostEqual(
            grasp.similarite_signatures({"a", "b"}, {"a": 3, "c": 4}), attendu)
        self.assertAlmostEqual(
            grasp.similarite_signatures({"a": 3, "c": 4}, {"a", "b"}), attendu)

    def test_identiques_et_disjoints(self):
        """1 pour deux signatures égales, 0 sans symbole commun."""
        self.assertAlmostEqual(grasp.similarite_signatures({"a": 2, "b": 5},
                                                           {"a": 2, "b": 5}), 1.0)
        self.assertEqual(grasp.similarite_signatures({"a": 1}, {"b": 1}), 0.0)
        self.assertEqual(sig.similarite({"a"}, {"b"}), 0.0)

    def test_vide(self):
        """Une signature vide n'est semblable à rien."""
        self.assertEqual(grasp.similarite_signatures({}, {"a": 1}), 0.0)
        self.assertEqual(sig.similarite(set(), {"a"}), 0.0)

    def test_homothetie(self):
        """Le cosinus ignore l'échelle : multiplier un vecteur par 7 ne change rien."""
        u, v = {"a": 1, "b": 2, "c": 0.5}, {"a": 3, "c": 1}
        sept_u = {s: 7 * p for s, p in u.items()}
        self.assertAlmostEqual(grasp.similarite_signatures(u, v),
                               grasp.similarite_signatures(sept_u, v))

    def test_symetrie(self):
        """sim(u, v) = sim(v, u)."""
        u, v = {"a": 1, "b": 2}, {"b": 3, "c": 1}
        self.assertAlmostEqual(grasp.similarite_signatures(u, v),
                               grasp.similarite_signatures(v, u))

    def test_symbole_etranger_fait_baisser(self):
        """Ajouter à u un symbole que v n'a pas augmente la norme sans changer le produit
        scalaire : le cosinus baisse."""
        u, v = {"a": 1, "b": 1}, {"a": 1, "b": 1}
        avant = grasp.similarite_signatures(u, v)
        apres = grasp.similarite_signatures({**u, "z": 1}, v)
        self.assertLess(apres, avant)


if __name__ == "__main__":
    unittest.main()
