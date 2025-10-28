import json
import random
from pathlib import Path
from typing import List, Dict, Tuple, Optional, Set

class Question:
    """
    Represents a single quiz question.
    - question: The question text.
    - choices: List of possible answers.
    - correct: List of correct answers.
    - mode: 'single' or 'multiple'.
    - tags: List of fields/tags for filtering.
    """
    # les attributs sont toutes privés pour éviter de les modifier au cours de l'éxécution
    def __init__(self, question: str, choices: List[str], correct: List[str], mode: str, tags: List[str]):
        self._question: str = str(question) # c est bien la question sous forme de str
        self._choices: List[str] = list(choices or []) #liste des propositions affichées
        self._correct: Set[str] = set(correct or []) # ensemble des bonnes réponses ici on a choisit les ensembles pour éviter les doublons et ils sont pratique pour la correction multiple et le filtrage
        self._mode: str = str(mode) # soit single ou multiple
        self._tags: Set[str] = set(tags or []) #domaines pour filtrage

        # garantir la validité de l'objet
        if self._mode not in {"single", "multiple"}:
            raise ValueError(f"Mode non valide: {self._mode}") 
        if not self._correct.issubset(set(self._choices)):
            raise ValueError("les bonnes réponses doivent exister toutes dans choices") # les bonnes réponses 
        if self.is_single() and len(self._correct) != 1:
            raise ValueError("Si single il doit y avoir qu une seule bonne réponse")
        
    # lecture seule
    # la question
    @property
    def question(self) -> str:
        return self._question
    # propositions de réponse
    @property
    def choices(self) -> List[str]:
        return list(self._choices)
    # bonnes réponses
    @property
    def correct(self) -> Set[str]:
        return set(self._correct)
    # mode
    @property
    def mode(self) -> str:
        return self._mode
    # domaines auquel appartient la quest
    @property
    def tags(self) -> Set[str]:
        return set(self._tags)

    # Vérification utile pour mode
    def is_single(self) -> bool:
        return self._mode == "single"
    def is_multiple(self) -> bool:
        return self._mode == "multiple"
    
    # Représentation JSON pratique pour stocker dans le session_state Streamlit
    def to_dict(self) -> dict:
        return {
            "question": self._question,
            "choices": list(self._choices),
            "correct": list(self._correct),
            "mode": self._mode,
            "tags": list(self._tags),
        }
    
    # symétrique de to_dict
    @staticmethod
    def from_dict(data: Dict) -> "Question":
        return Question(
            question=data["question"],
            choices=data["choices"],
            correct=data["correct"],
            mode=data["mode"],
            tags=data.get("tags", []),
        )

class QuestionDataset:
    """
    Singleton class to load quiz questions from a JSON file.
    - Loads all questions as Question objects.
    - Provides a method to get all unique tags for filtering.
    """
    _instance: Optional["QuestionDataset"] = None

    def __new__(cls, json_path: str):
        # Instanciation unique
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance
    
    def __init__(self, json_path: str):
        # Empêche la relecture si déjà chargée
        if getattr(self, "_loaded", False):
            return

        path = Path(json_path)
        if not path.exists():
            raise FileNotFoundError(f"Dataset non trouvé: {json_path}")
        with path.open("r", encoding="utf-8") as f:
            data = json.load(f)

        if not isinstance(data, list):
            raise ValueError("Le fichier JSON doit contenir une liste de questions.")

        self._all_questions: List[Question] = []

        # Construire proprement chaque Question et reporter les erreurs de données
        for idx, item in enumerate(data):
            try:
                q = Question(
                    question=item["question"],
                    choices=item["choices"],
                    correct=item["correct"],
                    mode=item["mode"],
                    tags=item.get("tags", [])
                )
                self._all_questions.append(q)
            except Exception as e:
                print(f"Erreur lors du chargement {idx} : {e}")

        self._loaded = True  # indiquer que l’instance est initialisée

    # liste de toutes les questions disponibles
    @property
    def all_questions(self) -> List[Question]:
        return self._all_questions
    

    # la liste triée des tags uniques utile à l’UI pour afficher des filtres stables
    def get_all_tags(self) -> List[str]:
            tags: Set[str] = set()
            for q in self._all_questions:
                tags.update(q.tags)
            return sorted(tags)
    

class QuizGenerator:
    """
    Generates a quiz from a dataset filtered by fields/tags.
    """
    def __init__(self, dataset: QuestionDataset, seed: Optional[int] = None):
        self._dataset = dataset
        self._rng = random.Random(seed)
    
    # conserve les questions qui ont une intersection non vide avec les tags demandés
    def filter_by_tags(self, tags: List[str]) -> List["Question"]:
        tags_set = set(tags or [])
        if not tags_set:
            return list(self._dataset.all_questions)
        kept = [q for q in self._dataset.all_questions if q.tags & tags_set]
        return kept
    
    def generate(self, tags: List[str]) -> List["Question"]:
        # filtre par tags puis mélange de toutes les quest
        pool = self.filter_by_tags(tags)
        pool = list(pool)
        self._rng.shuffle(pool)
        return pool


class QuizCorrector:
    """
    Corrects a quiz and calculates scores.
    """

    # score comme 1 si exactement la bonne réponse sélectionnée sinon 0
    @staticmethod
    def score_single(correct: set[str], selected: set[str]) -> float:
        return 1 if selected == correct else 0
    
    # Score conforme à la formule : max(0, TP/|C| - FP/|C|) avec TP = |Correcte ∩ Selectionnée|, FP = |Selectionnée \ Correcte|, |C| = nombre de bonnes réponses
    @staticmethod
    def score_multiple(correct: set[str], selected: set[str]) -> float:
        if not correct:
            return 0
        tp = len(correct & selected)
        fp = len(selected - correct)
        den = len(correct)
        return max(0, (tp - fp) / den)

    # evalue l’ensemble des questions et retourne (liste scores par question arrondis, total arrondi)
    @classmethod
    def evaluate(
        cls,
        questions: List["Question"],
        answers: Dict[int, List[str]],
        round_digits: int = 3
    ) -> Tuple[List[float], float]:
        per_q: List[float] = []

        for i, q in enumerate(questions):
            selected = set(answers.get(i, []) or [])
            correct = q.correct
            s = cls.score_single(correct, selected) if q.is_single() else cls.score_multiple(correct, selected)
            per_q.append(round(s, round_digits))
        return per_q, round(sum(per_q), round_digits)
    
    # utile pour UI: TP/FP/FN listes.
    @staticmethod
    def feedback_multiple(correct: Set[str], selected: Set[str]) -> Dict[str, List[str]]:
        wrong = list(selected - correct)
        good_picked = list(selected & correct)
        missed = list(correct - selected)
        return {
            "good_picked": sorted(good_picked),
            "wrong": sorted(wrong),
            "missed": sorted(missed),
        }
    
