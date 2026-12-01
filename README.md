# JDM-N_de_N

Reproduction de **Guenoune & Lafourcade, IC@PFIA 2024**, « Extraction automatique de
règles pour la détermination de types de relations sémantiques dans les constructions
génitives en français ».

Article : [docs/papier.pdf](docs/papier.pdf) · Sujet du projet : [docs/projet.pdf](docs/projet.pdf)

**Le problème.** Dans « A de B », quelle relation sémantique lie A et B ? « vin de
France » porte une origine, « coque du bateau » une holonymie, « photo d'une famille »
une dépiction. L'article retient 15 types et cherche à les prédire automatiquement.

**L'idée.** On ne regarde pas la forme du syntagme mais ce que le réseau lexical
**JeuxDeMots** sait de A et de B. Ce « ce que JDM sait d'un terme » s'appelle une
**signature** : un ensemble pondéré de symboles, partitionné en blocs — les hyperonymes du
terme (`H:`), les types de relations qui pointent vers lui (`TRT:`), ses types
ontologiques standard (`SST:`) et, du côté B seulement, la présence d'un déterminant et la
définitude (`DEF:`). Le côté gauche (A) et le côté droit (B) ne sont jamais mélangés :
« vin de France » n'est pas « France de vin ».

Python 3, **bibliothèque standard uniquement** (`requests` pour les appels JDM). Aucun
modèle neuronal. Tous les scripts se lancent depuis la racine : `python3 src/<script>.py`
(`py -3` sous Windows).

Ce README est le résumé du projet : résultats, choix et leurs justifications. Les deux
notes de méthode de `reports/` détaillent les algorithmes.

---

## Où en est-on

La configuration finale est **somme · arbre · descente**, avec les signatures retenues et le
bloc **DEF**. Chaque élément a été choisi en validation croisée sur l'entraînement, puis
évalué sur le test.

| | F1 macro test [IC 95 %] | validation croisée |
|---|---|---|
| **configuration finale : somme · arbre · descente, signatures retenues + DEF** | **0,845 [0,812 ; 0,878]** | 0,866 ± 0,029 |
| la même sans DEF | 0,778 [0,740 ; 0,812] | 0,819 ± 0,031 |
| article | 0,772 | — |
| socle de l'article reproduit (union · seuil 0,5 · Trim) | 0,563 [0,517 ; 0,607] | 0,535 ± 0,039 |

Intervalles : bootstrap stratifié par type, 2 000 tirages. Validation croisée : moyenne ±
écart-type sur 15 mesures (5 plis stratifiés × 3 graines), entraînement seul.

**381 des 450 exemples de test sont justes (84,7 %).** Le F1 de l'article (0,772) est sous
la borne basse de notre intervalle : nous faisons **mieux que l'article**, sur notre corpus.
Onze types sur quinze dépassent son F1, dont `r_has_property-1` (0,97 contre 0,59), qui
est son pire type. Les plus faibles sont `r_product_of` (0,69), `r_own-1` (0,76) et
`r_processus_agent` (0,77).

**DEF.** Ajouter le déterminant et la définitude de B gagne **+0,047 ± 0,013** en
validation croisée (différence appariée sur les 15 plis), le seul ajout de toute la phase
de réglage dont le gain dépasse nettement son écart-type. Il a été adopté sur ce seul
critère. Le test confirme : +0,067, avec 39 exemples corrigés contre 8 cassés (test des
signes, p < 0,0001). Ce F1 de test avait été calculé une fois, avec les autres lignes de
l'Expérience 2, avant l'adoption ; il n'a servi à rien décider.

Trois réserves :

- **Le gain de DEF tient en grande partie à la régularité du corpus.** Chaque type y a
  presque toujours la même construction : `r_holo`, `r_own-1` et `r_product_of` sont
  en Det+Def dans 80 cas sur 80 (« selle **de la** moto »), `r_depict` en Det+NoDef dans
  77 sur 80 (« photo **d'une** famille »), `r_objet>matiere` et `r_quantificateur` en
  NoDet+NoDef dans 80 sur 80. DEF sépare donc des groupes de types presque à coup sûr
  **sur ce corpus**. En français courant, « photo de la famille » ou « coque d'un
  bateau » se disent aussi : sur des syntagmes rédigés autrement, comme le test caché de
  la soutenance, le gain sera plus faible. L'article observe d'ailleurs que DEF dégrade
  Agent et Patient, ce que nous ne retrouvons pas.
- **Le gain vient de la représentation, pas de l'arbre.** Sans DEF, comparer l'exemple aux
  seules quinze racines (Trim) donne le même F1 que la descente, en validation croisée
  (0,817 contre 0,819) comme sur le test (0,778 tous deux).
- **Le gain des signatures retenues sur les signatures initiales n'est pas établi** :
  +0,025 sur le test, mais sur les 68 exemples dont la justesse change (39 corrigés, 29
  cassés), un test des signes donne p = 0,27.

---

## Reproduction des tendances de l'article

`python3 src/experiences.py` rejoue les trois expériences de l'article sur deux
méthodes : le **socle** de l'article (union des symboles, fusion tant que les deux côtés
dépassent 0,5, classification exhaustive) et la **méthode retenue**. Chaque ligne est un
pipeline complet : signatures restreintes aux blocs, arbres réappris, classification.

### Expériences 1 et 2 — apport de chaque bloc (Tableaux 2 et 4)

F1 macro. VC : validation croisée, 15 mesures. Δ : différence appariée avec la ligne
précédente, en validation croisée.

| blocs | socle VC | socle test [IC 95 %] | socle Δ | retenue VC | retenue test [IC 95 %] | retenue Δ | article |
|---|---|---|---|---|---|---|---|
| **H** | 0,384 ± 0,035 | 0,443 [0,397 ; 0,485] | — | 0,483 ± 0,050 | 0,489 [0,446 ; 0,530] | — | 0,653 |
| **H+SST** | 0,426 ± 0,031 | 0,471 [0,425 ; 0,514] | +0,041 ± 0,022 | 0,642 ± 0,037 | 0,612 [0,569 ; 0,653] | +0,159 ± 0,054 | 0,691 |
| **H+TRT** | 0,481 ± 0,045 | 0,505 [0,457 ; 0,547] | +0,056 ± 0,048 | 0,808 ± 0,040 | 0,758 [0,718 ; 0,795] | +0,166 ± 0,044 | 0,767 |
| **H+TRT+SST** | 0,535 ± 0,039 | 0,563 [0,517 ; 0,607] | +0,054 ± 0,042 | 0,819 ± 0,031 | 0,778 [0,740 ; 0,812] | +0,011 ± 0,021 | 0,772 |
| **H+TRT+SST+DEF** | 0,559 ± 0,040 | 0,554 [0,506 ; 0,599] | +0,024 ± 0,034 | 0,866 ± 0,029 | 0,845 [0,812 ; 0,878] | +0,047 ± 0,013 | 0,795 |

### Expérience 3 — élagage des règles (Tableau 5), blocs H+TRT+SST

Trim : les seules règles finales (jamais absorbées par une fusion). No Trim : toutes les
règles ayant existé. Temps : classement des 450 exemples de test, un seul processus.

| méthode | classification | règles | temps test | ms / exemple | F1 test [IC 95 %] | F1 VC | article |
|---|---|---|---|---|---|---|---|
| socle | **Trim** | 445 | 2,38 s | 5,3 | 0,563 [0,517 ; 0,607] | 0,535 ± 0,039 | 0,770 · 49 règles · 25,4 s |
| socle | **No Trim** | 1 055 | 5,62 s | 12,5 | 0,589 [0,543 ; 0,632] | 0,525 ± 0,031 | 0,798 · 1 384 règles · 92,8 s |
| retenue | descente | 1 485 | 0,64 s | 1,4 | 0,778 [0,740 ; 0,812] | 0,819 ± 0,031 | — |
| retenue | Trim (15 racines) | 15 | 0,13 s | 0,3 | 0,778 [0,740 ; 0,812] | 0,817 ± 0,031 | — |
| retenue | No Trim | 1 485 | 15,12 s | 33,6 | 0,748 [0,709 ; 0,785] | 0,766 ± 0,044 | — |

### Bilan face aux critères du socle

| tendance attendue | socle | méthode retenue |
|---|---|---|
| H < H+SST < H+TRT ≤ H+TRT+SST | ✅ en VC et sur le test | ✅ en VC et sur le test |
| DEF améliore globalement | ⚠️ +0,024 ± 0,034 en VC, −0,009 sur le test : non établi | ✅ +0,047 ± 0,013 en VC, +0,067 sur le test (adopté) |
| Trim ≈ 4× plus rapide pour une perte de quelques points | ⚠️ 2,4× plus rapide ; −0,026 sur le test, mais +0,010 en VC | ✅ 5× plus rapide que la descente, 116× que No Trim, sans perte |
| quelques dizaines de ms par exemple en Trim | ✅ 5,3 ms | ✅ 0,3 ms |
| prédiction explicable | ✅ | ✅ `predire.py` |

**Lecture.** Les **tendances** de l'article sont retrouvées : l'ordre des blocs dans les
deux méthodes, et l'apport de TRT, le plus fort de tous, comme dans l'article (+11,4
points sur H chez lui). Les **niveaux** du socle restent 20 points sous l'article, à tous
les blocs. L'écart tient à la représentation, pas aux données : à signatures et structure
égales (arbre · descente, signatures initiales), unir les ensembles donne 0,224 en
validation croisée, sommer les vecteurs 0,786. Une union de dizaines de signatures finit
par contenir les symboles les plus répandus de JDM, et toutes les règles se ressemblent. L'article dit d'ailleurs (p. 29) que la fusion est
« la somme vectorielle des deux signatures ». DEF est le seul écart de tendance qui tienne
au socle : sur des ensembles, deux symboles de plus pèsent peu face à quelques centaines
d'autres. Dans une somme pondérée, où les symboles sont normalisés par trait, ils pèsent
autant qu'un hyperonyme fort.

---

## Les choix, et pourquoi

Le sujet laisse plusieurs points ouverts (**[Choix]**) et fixe un socle. Voici nos choix,
y compris là où nous nous écartons du socle.

| point | socle du sujet | notre choix | justification |
|---|---|---|---|
| Base de connaissances | export JDM chargé en mémoire | **API REST de JDM, réponses mises en cache sur disque** | Aucun export ne nous a été fourni. L'API sert le même graphe, et le cache rend chaque exécution reproductible et hors ligne (la collecte date du 20/09/2026, pas du 11/02/2024 de l'article). La collecte stocke les traits bruts, sans coupure, une fois pour toutes : aucun réglage n'impose de la refaire. |
| Hyperonymes | `r_isa` transitive, profondeur ≤ k | **`r_isa` directes, les 20 mieux pondérées** | Dans JDM, les `r_isa` directes d'un terme contiennent déjà des ancêtres de plusieurs niveaux (« vélo » → cycle, deux-roues, véhicule, moyen de locomotion, mode de transport) : la fermeture transitive ajouterait surtout du bruit. La sonde a montré que les poids s'effondrent après le 20ᵉ ; en validation croisée, en garder 50, 100, 200 ou tous fait moins bien (de 0,794 à 0,764, contre 0,819). |
| TRT | types « cibles » listés | **tous les types de relations entrantes, sauf 15 non sémantiques** | C'est la lecture fidèle de l'exemple de signature de l'article (terme « véhicule »), qui contient des types très répandus (`r_isa`, `r_has_part`, `r_lieu`…). Les 15 types écartés (`r_wiki`, `r_lemma`, `r_translation`…) disent comment un mot s'écrit, pas ce qu'il désigne. Retirer les types trop fréquents ou appliquer un centile ne fait pas mieux en VC. |
| Le terme dans sa signature | **obligatoire**, pour capter les hyponymes | **absent** (signatures retenues) ; présent dans le socle | Mesuré en VC, à pondération égale : sans le terme +0,003 ± 0,011, donc indiscernable ; et la règle de choix prend alors la version la plus simple. La capture des hyponymes suppose que le terme d'entraînement soit noté comme un hyperonyme (`H:ville`) : c'est la variante T1, qui donne exactement le même F1 que le terme sans préfixe (0,786). Le terme ne sert que s'il revient tel quel, ce qui n'arrive que pour 20 % des A et 16 % des B du test. |
| Pondération | ensemble pondéré | **poids JDM, normalisés par terme et par trait** | +0,033 en VC sur les symboles binaires. L'idf, testée, dégrade le F1 à toutes les tailles (jusqu'à −0,129). |
| Représentation d'une règle fusionnée | union, `w = nombre de fusions` | **somme des vecteurs** ; le poids compte les exemples couverts (w + 1) | Le sujet lui-même écrit que « l'union des ensembles correspond à la somme vectorielle ». Une somme est un profil moyen du type ; une union finit par tout contenir (voir le bilan ci-dessus). |
| Critère de fusion | à choisir | **minimum des deux côtés** | Exige que les A ET les B se ressemblent, comme le critère « les deux côtés > seuil » ; la moyenne laisse fusionner une paire qui ne colle que d'un côté. |
| Stratégie de fusion | glouton, agglomératif ou point fixe | **agglomératif : le meilleur couple d'abord** | Ne dépend pas de l'ordre du corpus, contrairement au glouton séquentiel ; les ex æquo sont départagés par l'ordre du corpus, de façon déterministe. |
| Seuil de fusion | 0,5, « fixé empiriquement » | **aucun : chaque type fusionne jusqu'à sa racine**, puis descente | Choisi parmi 61 configurations en VC (représentation × seuil de coupe de 0,30 à 0,70 × classification). Plus de seuil à régler, donc plus de risque de le régler sur le test. Le socle à 0,5 reste disponible (`experiences.py`). |
| Score de classification | moyenne des deux côtés | **moyenne** (formule 3) | Fidèle à l'article. L'asymétrie avec le minimum de la fusion est voulue : exigeant pour fusionner, fidèle pour classer. |
| Polysémie | union des signatures de tous les sens | **le nœud général du terme** | Dans JDM, le nœud général porte déjà les relations de tous ses sens : c'est l'union. Les 5 222 raffinements collectés ne sont pas utilisés ; les exploiter serait la désambiguïsation (variante B3). |
| Entités nommées | remplacement par une entité connue | **aucun remplacement** | Les 158 noms propres du corpus sont **tous** présents dans JDM, avec des hyperonymes pour 156 d'entre eux : il n'y a rien à remplacer. Un nom propre est forcé en `Def`. |
| Lemmatisation | de A et B | **implémentée, non adoptée** (`config.LEMMATISATION = "aucune"`) | Seulement le nombre des noms, par `r_lemma` et `r_pos`. Aucun des trois modes ne bat l'absence de lemmatisation en VC (de −0,008 à −0,016) : voir la section suivante. |
| Bloc DEF | testé à l'Expérience 2 | **adopté** dans la configuration finale (`config.BLOCS_RETENUS`) | +0,047 ± 0,013 en VC, différence appariée, le plus net de tous les gains mesurés ; en partie dû à la régularité des constructions du corpus (voir les réserves). DEF est ajouté au seul côté B, deux symboles de poids 1 (`DEF:Det`/`DEF:NoDet`, `DEF:Def`/`DEF:NoDef`), comme les autres traits normalisés à 1. |
| Possessifs, démonstratifs | non prévus par l'article | `Det` + `Def`, déterminant retiré de B | « portrait de sa mère » → B = « mère ». Aucun cas dans le corpus ; utile pour `predire.py`. |
| Découpages multiples | candidats, puis base | **le découpage dont A et B existent dans JDM** | Deux cas dans le corpus, tranchés par la sonde (« cacao de Côte d'Ivoire »). `predire.py` teste les candidats en direct et demande à l'utilisateur si plusieurs restent possibles. |

## Lemmatisation

Lemmatiser, c'est ramener une forme fléchie à son entrée de dictionnaire : « films » →
« film », « chevaux » → « cheval ». Dans JDM, « films » est un nœud à part, bien plus pauvre
que « film » : l'article note que les relations se dispersent sur les variantes. La base
connaît elle-même le lemme d'une forme (`r_lemma`) : aucun lemmatiseur externe.

**On ne lemmatise que le nombre.** `r_lemma` ramène aussi « affiche » à « afficher »,
« bois » à « boire », « armée » à « armer » : pour un nom singulier, le lemme le mieux pondéré
est souvent un verbe homographe, de sens différent. Un terme reçoit donc un lemme seulement
s'il est un **nom au pluriel** (`r_pos` `Nom:…PL`), et ce lemme est la cible `r_lemma` la
mieux pondérée qui est un nom et pas un infinitif (`src/lemmes.py`).

216 des 1 867 termes reçoivent un lemme (« chevaux » → « cheval », « applaudissements » →
« applaudissement ») ; ils touchent 144 exemples d'entraînement et 98 de test. Le lemme est
bien plus riche que le pluriel : 37 hyperonymes contre 5 en médiane (39,5 contre 5,5), et 103
pluriels ont moins de 5 hyperonymes. Quatre modes comparés en validation croisée, méthode
et blocs de la configuration finale :

| mode | validation croisée | écart apparié à « aucune » |
|---|---|---|
| **aucune** (retenu) | **0,866 ± 0,029** | — |
| remplacer : la signature du lemme remplace celle du terme | 0,850 ± 0,024 | −0,016 ± 0,018 |
| plus riche : celle des deux qui a le plus d'hyperonymes | 0,856 ± 0,021 | −0,009 ± 0,013 |
| union : les deux, au poids maximal | 0,857 ± 0,025 | −0,008 ± 0,015 |

**La lemmatisation n'apporte rien : aucun mode ne bat l'absence de lemmatisation**, et tous
font un peu moins bien, sans que l'écart dépasse son écart-type. Elle reste disponible
(`config.LEMMATISATION`), mais n'est pas adoptée ; le test n'a pas été lu pour ces modes.

Pourquoi, alors que les lemmes sont plus riches ? Deux hypothèses, non vérifiées :

- **le pluriel est lui-même une information.** Le corpus répartit les pluriels très
  inégalement selon les types (A dans « pleurs du bébé », « applaudissements du public »
  pour l'agent ; B dans « pile de livres », « brassée de fleurs » pour le quantificateur).
  La signature d'un nœud pluriel, pauvre mais propre aux pluriels, porte ce signal ; celle
  du singulier l'efface. Ce n'est pas une annotation `PLUR` : aucun terme collecté n'en a ;
- **`r_lemma` se trompe parfois** sur des formes ambiguës : « bus » → « bu », « bronze » →
  « bronzeur », « cours » → « cour », « caries » → « cary ».

Le constat de l'article (« liste de films ») reste vrai : les pluriels sont pauvres dans
JDM. Mais ici, leur pauvreté ne coûte rien de mesurable.

---

## Analyse des erreurs (configuration finale, test)

### Matrice de confusion

Lignes : type attendu, 30 exemples chacun. Colonnes : type prédit, numérotés comme les
lignes. Aussi dans `data/resultats/matrice_confusion_configuration_finale.csv` ;
`python3 src/experiences.py --rapport-seulement` la réaffiche sans relire le test.

| attendu \ prédit | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 | 11 | 12 | 13 | 14 | 15 | F1 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1. `r_depict` | **24** | · | · | · | · | · | · | 1 | 1 | · | 3 | · | · | 1 | · | 0,87 |
| 2. `r_has_causatif` | · | **26** | 1 | 1 | · | · | · | · | · | · | 2 | · | · | · | · | 0,87 |
| 3. `r_has_property-1` | · | · | **29** | · | · | · | · | · | · | · | · | · | · | 1 | · | 0,97 |
| 4. `r_holo` | · | · | · | **30** | · | · | · | · | · | · | · | · | · | · | · | 0,88 |
| 5. `r_lieu` | · | · | · | · | **27** | 2 | · | · | · | · | · | · | · | 1 | · | 0,92 |
| 6. `r_lieu>origine` | · | · | · | · | 2 | **26** | · | · | · | · | · | 1 | · | 1 | · | 0,88 |
| 7. `r_objet>matiere` | · | · | · | · | · | · | **27** | · | · | · | · | · | 3 | · | · | 0,93 |
| 8. `r_own-1` | · | · | · | 1 | · | · | · | **24** | · | · | · | 3 | · | 2 | · | 0,76 |
| 9. `r_processus>instr-1` | · | · | · | 1 | · | · | · | · | **25** | · | · | · | 3 | · | 1 | 0,83 |
| 10. `r_processus_agent` | · | 4 | · | · | · | · | · | · | · | **22** | 3 | · | · | 1 | · | 0,77 |
| 11. `r_processus_patient` | · | · | · | · | · | · | · | · | · | 3 | **27** | · | · | · | · | 0,82 |
| 12. `r_product_of` | 1 | · | · | 1 | · | 1 | · | 6 | · | 2 | 1 | **18** | · | · | · | 0,69 |
| 13. `r_quantificateur` | · | · | · | · | · | · | 1 | 1 | · | · | · | · | **26** | · | 2 | 0,83 |
| 14. `r_social_tie` | · | · | · | · | · | · | · | 1 | · | · | · | · | · | **29** | · | 0,88 |
| 15. `r_topic` | · | · | · | 4 | · | · | · | · | 4 | · | · | · | 1 | · | **21** | 0,78 |

381 justes sur 450, F1 macro 0,845.

### Lecture

69 erreurs sur 450. Confusions les plus fréquentes :

| attendu | prédit | cas | lecture |
|---|---|---|---|
| `r_product_of` | `r_own-1` | 6 | « plat du cuisinier », « article du journaliste », « thèse du doctorant » : B est une personne et A un artefact, comme pour la possession ; seule la pragmatique sépare « qui l'a fait » de « à qui il est ». Déjà parmi les plus faibles sans DEF (0,57). |
| `r_processus_agent` | `r_has_causatif` | 4 | « pleurs du bébé », « rires des enfants », « huées de la foule » : B est l'agent du bruit ou sa cause, les deux lectures se défendent. Ce sont aussi quatre pluriels, ce que vise la lemmatisation. |
| `r_topic` | `r_holo` | 4 | « foire du livre », « salon de l'automobile », « marché du samedi » : un événement et ce qu'il rassemble, proche d'un tout et de ses parties. |
| `r_topic` | `r_processus>instr-1` | 4 | « leçon de conduite », « permis de chasse » : l'objet porte sur l'activité et sert à l'exercer. |
| `r_objet>matiere` | `r_quantificateur` | 3 | « gâteau de riz », « galette de sarrasin » : B est une matière comestible, comme dans « kilo de riz » ; même construction NoDet+NoDef, DEF ne peut pas les séparer. |

- **Ce que DEF a corrigé.** Sans DEF, la première confusion était `r_holo` → `r_depict`
  (7 cas : « refrain de la chanson », « préface du recueil »). Elle disparaît :
  `r_holo` passe à 30 sur 30. Dans le corpus, l'holonymie est toujours en Det+Def
  (« refrain **de la** chanson ») et la dépiction presque toujours en Det+NoDef (« photo
  **d'une** famille ») : la correction tient à cette régularité (voir les réserves).
  Les confusions qui restent sont entre types de **même** construction : `r_product_of` et
  `r_own-1` (tous deux Det+Def), `r_objet>matiere` et `r_quantificateur` (tous deux
  NoDet+NoDef).
- **Ambiguïté légitime.** Pour 46 erreurs sur 69, le type attendu arrive **deuxième** ;
  pour 40, à moins de 5 % du premier. Beaucoup sont défendables, et le sujet lui-même
  donne « portrait de sa mère » comme ambigu. Une évaluation multi-étiquette les
  compterait en partie justes.
- **Base contre algorithme** (catégorisation faite sur les signatures initiales, 110
  erreurs). Aucune erreur ne vient d'un terme absent de JDM : tous les termes y sont.
  4 % viennent d'une dispersion morphologique (forme au pluriel pauvre), ce que vise la
  lemmatisation ; 75 % touchent un terme qui appartient à plusieurs classes du corpus, ce
  qui relève de l'algorithme et de l'annotation plus que de la base ; 21 % un terme
  polysémique.
- **L'hypothèse de polysémie n'est pas confirmée.** L'article attribue ~75 % de ses échecs
  à la polysémie. Chez nous (mêmes signatures initiales), le taux d'erreur des exemples qui
  contiennent un terme polysémique dépasse celui des autres de 8 points seulement (25,9 %
  contre 17,7 %, sur 79 exemples sans terme polysémique) : la polysémie aggrave, elle
  n'explique pas l'essentiel.

---

## Le pipeline

```
data/corpus/raw/          15 fichiers, 80 syntagmes annotés chacun
   │  corpus_check.py     découpe A / de / B, calcule det + définitude
   ▼
data/corpus/clean/        1200 lignes propres + termes.csv (1867 termes)
   │  jdm_collect.py      interroge l'API JeuxDeMots — ~1 h 40, mis en cache
   │  lemmes.py           r_lemma et r_pos, lemmes des pluriels — ~30 min, mis en cache
   ▼
data/collecte/            1 ligne JSON par terme : hyperonymes, relations, annotations
   │  signatures.py       signatures initiales (symboles binaires)
   ▼
data/signatures/          1867 signatures, une par terme
   │  grasp.py            un arbre par type, fusion des deux nœuds les plus proches
   ▼
data/modeles/             arbres_somme.json (régénérable par grasp.py, non versionné)
   │  grille.py           compare les configurations en validation croisée, sans test
   │  variantes_signatures.py  compare les signatures en validation croisée, sans test
   │  experiences.py      expériences 1 à 3 et lemmatisation, blocs au choix
   │  evaluation_finale.py / evaluation_signatures.py  évaluations finales sur le test
   ▼
data/resultats/           predictions_finales*.json, matrices, experiences.json
   │  predire.py          un syntagme quelconque -> sa relation, expliquée
   ▼
                          l'outil de démonstration
```

## Les modules

| module | rôle |
|---|---|
| `config.py` | toutes les constantes, dont la configuration retenue. N'importe aucun autre module. |
| `jdm_client.py` | client HTTP JDM : cache disque, reprises, politesse |
| `corpus_check.py` | contrôle du corpus, découpage A / B, traits DEF |
| `jdm_collect.py` | collecte des traits bruts de 1867 termes |
| `lemmes.py` | lemmes des noms au pluriel par `r_lemma` et `r_pos`, modes de lemmatisation |
| `signatures.py` | signatures initiales des termes, similarité cosinus |
| `blocs.py` | blocs H, TRT, SST, DEF : restriction d'une signature, ajout de DEF côté B |
| `grasp.py` | construction des arbres, en union ou en somme |
| `classify.py` | score (formule 3), descente, métriques, intervalle bootstrap |
| `grille.py` | grille de configurations en validation croisée, ne lit pas le test |
| `variantes_signatures.py` | variantes de construction des signatures en validation croisée, ne lit pas le test |
| `experiences.py` | expériences 1 à 3 de l'article et lemmatisation, blocs au choix, VC puis test avec IC |
| `evaluation_finale.py` | évaluation des signatures initiales, lit le test |
| `evaluation_signatures.py` | compare signatures retenues et initiales sur le test, sans DEF |
| `predire.py` | prédiction expliquée d'un syntagme quelconque, configuration finale |
| `rejouer.py` | relance tests et chaîne dans l'ordre après un changement de `config.py` |

## Lancer une expérience avec les blocs voulus

```
python3 src/experiences.py                          # Exp. 1 à 3, les deux méthodes, puis le test
python3 src/experiences.py --sans-test              # validation croisée seule
python3 src/experiences.py --blocs H+TRT,H+TRT+DEF  # combinaisons au choix
python3 src/experiences.py --methodes retenue       # une seule méthode
python3 src/experiences.py --lemmes --sans-test     # compare les modes de lemmatisation
python3 src/experiences.py --rapport-seulement      # réaffiche les tableaux, rien n'est relu
```

Blocs : `H`, `TRT`, `SST`, `DEF`, joints par `+` (DEF ne peut pas être seul). Les
tableaux sortent en Markdown ; tous les chiffres sont gardés dans
`data/resultats/experiences.json`, la matrice de confusion de la configuration finale dans
`data/resultats/matrice_confusion_configuration_finale.csv`. Environ 4 minutes pour tout,
sur 6 cœurs.

## L'outil de démonstration

```
python3 src/predire.py "saucisse de Toulouse"
python3 src/predire.py                      # boucle interactive
python3 src/predire.py --fichier liste.txt  # un syntagme par ligne, sortie CSV
```

Options : `--top N` (types affichés), `--detail` (signatures complètes), `--sans-api`
(hors ligne, signatures déjà connues seulement). Pour chaque syntagme, l'outil affiche le
classement des types, le **chemin de descente** dans l'arbre gagnant avec le score à
chaque niveau, le nœud d'arrêt (racine, nœud interne ou feuille), sa part du type et les
exemples d'entraînement qu'il couvre, et les **symboles décisifs** : ceux de
l'intersection qui pèsent le plus dans le profil du nœud. Un écart de moins de 5 % avec
le 2ᵉ type affiche « décision serrée ». Si aucun nœud ne partage le moindre symbole, il
refuse de répondre. Classer un exemple prend 1,4 ms, hors appels à l'API.

L'outil applique la configuration finale, DEF compris : le déterminant et la définitude
viennent du découpage du syntagme. Sur les 450 syntagmes du test, il redonne exactement
les 450 prédictions de `experiences.py`.

## Tests

```
python3 -m unittest discover -s tests      # ou : pytest tests
```

48 tests, une seconde : cosinus de vecteurs connus (homothétie, symétrie, symbole
étranger), fusion commutative et idempotente (au cosinus près pour la somme), arbres
(2n − 1 nœuds, jamais de fusion entre types), dix découpages pièges (« de l' », « d'une »,
apostrophe courbe, nom propre, possessif, prépositions multiples…), non-fuite (splits
disjoints, plis étanches et stratifiés, idf calculée sur le seul entraînement), blocs,
lemmes et bootstrap.

## Changer un paramètre et tout réévaluer

Les réglages sont dans `config.py`. Après un changement (`H_TOP`, `TRT_POLITIQUE`,
`BLOCS_RETENUS`, `LEMMATISATION`…) :

```
python3 src/rejouer.py --sans-test   # tests, signatures, arbres, validation croisée
python3 src/rejouer.py               # ajoute les évaluations qui lisent le test
```

La collecte n'est jamais rejouée : elle stocke les traits bruts, sans coupure, et aucun
réglage n'en dépend. Aucun appel réseau.

## Discipline expérimentale

- **Tout choix s'est fait sur l'entraînement seul**, en validation croisée (5 plis
  stratifiés, répétés avec 3 graines) : la configuration parmi 61, les signatures parmi
  27 variantes, le mode de lemmatisation. Règle de choix : une option ne remplace la
  référence que si sa différence moyenne, appariée pli par pli, dépasse son écart-type ;
  entre options indiscernables, la plus simple.
- **Le test n'est plus vierge pour autant** : il a été lu pour chaque méthode évaluée
  (seuil, union, signatures initiales, signatures retenues) et pour les expériences 1 à
  3. Aucune configuration n'a été choisie sur ces chiffres, donc chaque F1 de test reste
  une estimation honnête de sa propre généralisation ; mais un réglage guidé par eux ne
  le serait plus. `--rapport-seulement` reconstruit les sorties sans relire le test.
- Les statistiques tirées des données (idf, centiles, types fréquents) ne portent que sur
  les termes d'entraînement du pli ; un test le vérifie.
- Tout est **déterministe** : graines fixées, ex æquo départagés par l'ordre du corpus.
- `data/cache/jdm/` (ignoré par git) garde les réponses de l'API. La fonction de nommage
  des fichiers de cache ne doit jamais changer.

## Pistes

1. **Récupérer le corpus de l'article**, publié par les auteurs : la seule action qui
   transforme une comparaison entre deux systèmes sur deux jeux de données en une vraie
   reproduction.
2. **Désambiguïser** par les raffinements de sens déjà collectés (5 222, jamais utilisés).
3. **Comprendre pourquoi l'arbre n'apporte rien de plus que les racines** : les arbres en
   somme sont des peignes (profondeur 40 à 49 pour 50 feuilles), sans sous-familles.

## Conventions

- Noms de fonctions et de variables **en français**, une docstring d'une ligne chacune.
- Fonctions courtes, une responsabilité. **Pas de classes, pas de dataclasses.**
  Dictionnaires, listes et ensembles.
- Erreurs attrapées par type précis, **jamais d'`except` nu**.
- Les chemins d'URL de l'API JDM restent **en anglais** : ce sont des littéraux du
  protocole, pas des noms à traduire.
- Chiffres à la française (virgule décimale).
