"""Non-fuite train / test : splits disjoints, plis étanches, statistiques du seul train."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

import config  # noqa: E402
import grasp  # noqa: E402
import grille  # noqa: E402
import variantes_signatures as vs  # noqa: E402


def lignes_jouet():
    """Deux types de dix lignes, sans lien avec le corpus. Retourne relation -> liste."""
    return {rt: [{"syntagme": f"{rt}-{i}", "A": f"a{i}", "B": f"b{i}", "rt": rt}
                 for i in range(10)] for rt in ("r_un", "r_deux")}


class TestSplitsDuCorpus(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.train = grasp.charger_lignes("train")
        cls.test = grasp.charger_lignes("test")

    def test_tailles(self):
        """50 exemples d'entraînement et 30 de test par type, 15 types."""
        self.assertEqual(len(self.train), 15)
        for relation in self.train:
            self.assertEqual(len(self.train[relation]), config.TAILLE_TRAIN)
            self.assertEqual(len(self.test[relation]),
                             config.LIGNES_ATTENDUES - config.TAILLE_TRAIN)

    def test_disjoints(self):
        """Aucun syntagme du test n'apparaît dans l'entraînement."""
        train = {l["syntagme"] for ls in self.train.values() for l in ls}
        test = {l["syntagme"] for ls in self.test.values() for l in ls}
        self.assertFalse(train & test)


class TestPlis(unittest.TestCase):

    def test_plis_etanches_et_complets(self):
        """Pour chaque pli : apprentissage et validation disjoints, leur réunion est le
        train ; chaque exemple est validé exactement une fois."""
        lignes = lignes_jouet()
        plis = grille.decouper_plis(lignes, 7)
        tous = {l["syntagme"] for ls in lignes.values() for l in ls}
        valides = []
        for pli in range(config.GRILLE_PLIS):
            apprentissage, validation = grille.separer(lignes, plis, pli)
            appris = {l["syntagme"] for ls in apprentissage.values() for l in ls}
            vus = {l["syntagme"] for l in validation}
            self.assertFalse(appris & vus)
            self.assertEqual(appris | vus, tous)
            valides += vus
        self.assertEqual(sorted(valides), sorted(tous))

    def test_plis_stratifies(self):
        """Chaque pli valide le même nombre d'exemples de chaque type."""
        lignes = lignes_jouet()
        plis = grille.decouper_plis(lignes, 7)
        for pli in range(config.GRILLE_PLIS):
            _, validation = grille.separer(lignes, plis, pli)
            par_type = {rt: sum(1 for l in validation if l["rt"] == rt) for rt in lignes}
            self.assertEqual(set(par_type.values()), {10 // config.GRILLE_PLIS})


class TestStatistiquesDuTrain(unittest.TestCase):

    def setUp(self):
        self.sauvegarde = dict(vs.DONNEES)
        base = {"H": [("animal", 10.0)], "H_bruts": 1, "H_positifs": 1, "TRT": {},
                "SST": {}}
        vs.DONNEES["bases"] = {"chat": base, "chien": base,
                               "loup": {**base, "H": [("animal", 10.0), ("sauvage", 5.0)]}}

    def tearDown(self):
        vs.DONNEES.clear()
        vs.DONNEES.update(self.sauvegarde)

    def test_idf_ignore_les_termes_hors_train(self):
        """Avec l'idf, les poids des termes du train ne dépendent pas d'un terme de
        validation : ajouter « loup » hors du train ne change rien."""
        cle = vs.cle_de({**config.REFERENCE_VARIANTES, "pond": "idf", "terme": "T2"})
        seuls = vs.signatures_ponderees({"chat", "chien"}, {"chat", "chien"}, cle)
        avec = vs.signatures_ponderees({"chat", "chien", "loup"}, {"chat", "chien"}, cle)
        self.assertEqual(seuls["chat"], avec["chat"])
        self.assertEqual(seuls["chien"], avec["chien"])

    def test_idf_change_si_le_terme_entre_au_train(self):
        """Témoin : si « loup » entre au train, l'idf de « sauvage » existe et change."""
        cle = vs.cle_de({**config.REFERENCE_VARIANTES, "pond": "idf", "terme": "T2"})
        hors = vs.signatures_ponderees({"loup"}, {"chat", "chien"}, cle)
        dedans = vs.signatures_ponderees({"loup"}, {"chat", "chien", "loup"}, cle)
        self.assertNotEqual(hors["loup"], dedans["loup"])


if __name__ == "__main__":
    unittest.main()
