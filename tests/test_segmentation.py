"""Découpage A / de / B et traits de définitude : dix cas pièges."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

import corpus_check as cc  # noqa: E402


def decoupe(syntagme):
    """Les découpages candidats, en tuples (A, B, det, définitude). Retourne une liste."""
    return [(c["A"], c["B"], c["det"], c["definitude"])
            for c in cc.decoupages_possibles(syntagme)]


class TestSegmentation(unittest.TestCase):

    def test_exemples_du_papier(self):
        """Les trois exemples de l'article, §4.4.2."""
        self.assertEqual(decoupe("chat du rabbin"), [("chat", "rabbin", "Det", "Def")])
        self.assertEqual(decoupe("écran de cinéma"),
                         [("écran", "cinéma", "NoDet", "NoDef")])
        self.assertEqual(decoupe("tableau de Chagall"),
                         [("tableau", "Chagall", "NoDet", "Def")])

    def test_indefini(self):
        """« d'une » : déterminant présent mais indéfini, retiré de B."""
        self.assertEqual(decoupe("photo d'une famille"),
                         [("photo", "famille", "Det", "NoDef")])

    def test_de_l_apostrophe(self):
        """« de l' » passe avant « de » : le motif le plus long gagne."""
        self.assertEqual(decoupe("jus de l'orange"), [("jus", "orange", "Det", "Def")])

    def test_de_la(self):
        """« de la » passe avant « de »."""
        self.assertEqual(decoupe("vin de la région"), [("vin", "région", "Det", "Def")])

    def test_des(self):
        """« des » est un article défini contracté."""
        self.assertEqual(decoupe("carte des vins"), [("carte", "vins", "Det", "Def")])

    def test_apostrophe_typographique(self):
        """L'apostrophe courbe « ’ » est reconnue comme la droite."""
        self.assertEqual(decoupe("pot d’échappement"),
                         [("pot", "échappement", "NoDet", "NoDef")])

    def test_nom_propre_force_def(self):
        """Un nom propre sans déterminant est forcé en Def."""
        self.assertEqual(decoupe("pomme d'Adam"), [("pomme", "Adam", "NoDet", "Def")])

    def test_possessif(self):
        """« de sa mère » : possessif, défini, retiré de B."""
        self.assertEqual(decoupe("portrait de sa mère"),
                         [("portrait", "mère", "Det", "Def")])

    def test_prepositions_multiples(self):
        """Deux prépositions donnent deux candidats, dans l'ordre du texte."""
        self.assertEqual([(a, b) for a, b, _, _ in decoupe("lunettes de soleil de marque")],
                         [("lunettes", "soleil de marque"), ("lunettes de soleil", "marque")])

    def test_arbitrage_par_la_base(self):
        """« cacao de Côte d'Ivoire » : le découpage où A et B existent dans JDM gagne."""
        candidats = cc.decoupages_possibles("cacao de Côte d'Ivoire")
        self.assertEqual(len(candidats), 2)
        retenu = cc.arbitrer("cacao de Côte d'Ivoire", candidats)
        self.assertEqual((retenu["A"], retenu["B"]), ("cacao", "Côte d'Ivoire"))

    def test_preposition_jamais_en_tete(self):
        """Un « de » en tête n'est pas une préposition de séparation."""
        self.assertEqual(decoupe("de passage"), [])


if __name__ == "__main__":
    unittest.main()
