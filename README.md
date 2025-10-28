# Application YourQuiz

### Choix techniques et justifications

**1- Séparation claire métier / interface:**

- Toute la logique métier, structures de données, génération, correction, est dans models.py.
- L’UI Streamlit app.py ne fait que piloter le flux, rendre les widgets et afficher les résultats centralisés dans une classe QuizView.

**2- Singleton pour le dataset: QuestionDataset**

- Le JSON est lu une seule fois. Les autres instanciations renvoient la même instance ceci est performant et conforme à la consigne.

**3- Filtrage par domaines:**

- La génération retient les questions dont au moins un tag croise les tags sélectionnés et les questions sont mélangées pour varier les sessions.

**4- Scoring multiple conforme à la formule:**

### score=max(0, (∣ correct ∩ selected ∣−∣ selected − correct ∣) / ∣ correct ∣)
- Choix unique : 1 si la réponse est exactement correcte, sinon 0

**5- Bilan par domaine équitable**
- Si une question appartient à k tags, son score et son maximum (1) sont répartis à parts égales entre ces k tags (1/k), ainsi, une question multi domaines ne gonfle pas injustement un domaine.


### Implémentation models.py

**1- Question:**

- Encapsule : question, choices, correct, mode, tags (avec validations).

- Méthodes utilitaires : is_single(), is_multiple(), to_dict(), from_dict().

**2- QuestionDataset:**

- Charge le JSON une fois et construit des objets Question.

- Expose : all_questions : liste de toutes les questions, et get_all_tags() : l’ensemble des tags uniques, triés.

**3- QuizGenerator:**

- filter_by_tags(tags) : sélectionne les questions qui matchent au moins un tag.

- generate(tags) : filtre puis mélange (random) le pool.

**4- QuizCorrector:**

- Choix unique : 1 si exactement la bonne réponse, sinon 0.

- Choix multiples : formule du prof avec pénalité.

- evaluate(questions, answers) puis renvoie (scores par question, total).

### Interface Streamlit app.py: classe QuizView

1) Toute l’UI et la navigation sont encapsulées :

- État (st.session_state) initialisé dans _ensure_state() : page (home|select|quiz|results), selected_tags, questions, answers, current_idx, scores, total, generated, tag_flags, multi_flags

- Thème injecté via _inject_theme() (bandeau rouge, cartes, hints, footer)

- Sélection de domaines : tag_selector_grid(...) (grille de cases à cocher + “Tout sélectionner / Tout désélectionner”)

- Rendu des questions : single ou multiple

- Pages : page_home(), page_select(), page_quiz(), page_results()

- Routing : route() oriente vers la bonne page selon session_state["page"]


2) Résultats :

- KPIs globaux (score total, % de réussite, nb de questions)

- Table par domaine (score / max / taux %)

- Graphique taux de réussite par domaine 

- Graphique global 

- Voir la correction : filtre par domaine puis détail de correction question par question

*REMARQUE*: 

- Pondération par domaine: dans le calcul par domaine, si une question touche plusieurs domaines, son score et son maximum sont distribués équitablement entre ces domaines (1/k) cela empêche la double comptabilisation

3) Visualisations:

- Par domaine : barres horizontales ordonnées du plus faible au plus fort 

- Global : donut ( Réussi / À améliorer) avec le % au centre

4) Lancer l’application:

1- Installer les dépendances:

pip install -r requirements.txt

2- Démarrer Streamlit:

streamlit run app.py

3- Parcours utilisateur:

- Accueil puis bouton S’exercer:

![Page d'accueil](images/accueil.png)

- Sélection des domaines puis grille de tags et finalement Générer le quiz:

![domaines](images/domaines.png)

- On peut tout sélectionner ou désélectionner à la fois:

![domaines1](images/domaines1.png)

- Une fois nos domaines choisis on clique sur générer le quiz:

![domaines2](images/domaines2.png)

- dés qu'on clique pour générer le quiz , on se trouve devant la première question du quiz:

![QUIZ](images/Quiz.png)

- On choisis les réponses puis en clique sur suivant pour passer à la question suivante

![quiz1](images/quiz1.png)

- Ici la deuxieme question est à une seule reponses possible donc on se trouve obligé de choisir qu'une seule réponse:

![quiz2](images/quiz2.png)

- On continue ainsi jusqu'à ce qu on arrive à la dernière question et puis à la place de suivant on clique sur valider.

- Les résultats de notre quiz s'affichent et on trouve:

- KPIs : score total, % de réussite, nb de questions:

![score](images/score.png)

- Table par domaine : Score / Max / Taux (%)

![score_par_domaine](images/par_domaine.png)

- Graphique taux de réussite par domaine:

![sns](images/sns.png)

- Graphique global:

![plt](images/plt.png)

- Correction détaillée avec filtre par domaine:

![correction](images/correction.png)

- par exemple ici : il y avait une demi reponses correcte d ou l pénalisation dans les scores :
![corr](images/corr_manq.png)
![quiz2](images/corr_pen.png)
- Si jamais il y' avait des réponses incorrectes le score va etre 0.

- et finalement il y'a une possibilité de refaire le test, d'ajouter d'autres domaines ou de revenir complétement à l'acceuil:
![acces](images/accessibilite.png)

### Auteur: MAKIK Zineb
