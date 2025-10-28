import streamlit as st
import matplotlib.pyplot as plt
import seaborn as sns
import pandas as pd
from collections import defaultdict
from models import QuestionDataset, QuizGenerator, QuizCorrector, Question


class QuizView:
    """
    Handles all Streamlit rendering and user interactions.
    """
    def __init__(self, dataset: QuestionDataset):
        # enregistrement data et extraction de tous les domaines
        self.dataset = dataset
        self.ALL_TAGS = dataset.get_all_tags()
        self.SS = st.session_state
        self._ensure_state()
        self._inject_theme()

    def _ensure_state(self):
        defaults = {
            "page": "home",           # "home" | "select" | "quiz" | "results"
            "selected_tags": [],
            "questions": [],         
            "answers": {},          
            "current_idx": 0,         # index question en cours
            "scores": [],
            "total": None,
            "generated": False,
            "tag_flags": None,        
            "multi_flags": {},        
        }
        for k, v in defaults.items():
            if k not in self.SS:
                self.SS[k] = v

    def _inject_theme(self):
        st.markdown("""
        <style>
        .main { padding-top: 1rem; }
        h1, h2, h3 { letter-spacing: .2px; }
        .app-hero {
          background: linear-gradient(90deg, #d7263d 0%, #ff6b6b 100%);
          color: white; padding: 22px 24px; border-radius: 16px; margin-bottom: 18px;
          box-shadow: 0 10px 28px rgba(215,38,61,.25);
        }
        .app-hero h1 { margin: 0; font-size: 1.8rem; }
        .app-hero p { margin: 6px 0 0; opacity: .96; }
        .card {
          background: #fff; border: 1px solid #f1d0d4; border-radius: 14px; padding: 16px 18px;
          box-shadow: 0 4px 14px rgba(215,38,61,.08); margin-bottom: 14px;
        }
        .hint {
          background: #fff1f1; border: 1px solid #ffd4d4; color: #6b1b22;
          padding: 8px 10px; border-radius: 10px; font-size: .95rem; margin: 8px 0 12px 0;
        }
        .app-footer { color:#7a7a7a; font-size:.85rem; margin-top: 10px; text-align:center; }
        </style>
        """, unsafe_allow_html=True)

    def reset_quiz(self):
        # Remet l'app à zéro
        for k in ["selected_tags", "questions", "scores"]:
            self.SS[k] = []
        for k in ["answers"]:
            self.SS[k] = {}
        self.SS["total"] = None
        self.SS["generated"] = False
        self.SS["current_idx"] = 0
        self.SS["tag_flags"] = None
        self.SS["multi_flags"] = {}
        # Nettoyage des widgets potentiels
        for i in range(1000):
            self.SS.pop(f"q_{i}_radio", None)
            self.SS.pop(f"q_{i}_multi", None)

    def select_fields(self):
        # Garde les tags cochés mais vide questions/réponses/scores pour générer un nouveau quiz
        kept_tags = self.SS.get("selected_tags", [])
        self.SS["questions"] = []
        self.SS["answers"] = {}
        self.SS["scores"] = []
        self.SS["total"] = None
        self.SS["generated"] = False
        self.SS["current_idx"] = 0
        self.SS["tag_flags"] = {t: (t in kept_tags) for t in self.ALL_TAGS}
        self.SS["multi_flags"] = {}
        self.SS["page"] = "select"

    # Utile pour UI

    def show_header(self):
        st.markdown("""
        <div class="app-hero">
          <h1>YourQuiz</h1>
          <p>Dans votre espace de formation, choisissez le ou les domaine(s) qui vous intéressent le plus et entraînez-vous pas à pas</p>
        </div>
        """, unsafe_allow_html=True)

    def single_or_multi_hint(self, q: Question):
        if q.is_single():
            st.markdown('<div class="hint"> Une seule réponse possible</div>', unsafe_allow_html=True)
        else:
            st.markdown('<div class="hint"> Plusieurs réponses possibles</div>', unsafe_allow_html=True)

    def show_progress(self, i: int, total: int):
        st.progress((i + 1) / max(1, total), text=f"Question {i+1}/{total}")

    # Sélecteur de domaines 
    def tag_selector_grid(self, all_tags, selected_tags_key="selected_tags", cols=3, title="Domaines disponibles"):
        st.subheader(title)

        if not isinstance(self.SS.get("tag_flags"), dict) or set(self.SS["tag_flags"].keys()) != set(all_tags):
            self.SS["tag_flags"] = {t: False for t in all_tags}

        # Précocher selon la sélection globale existante
        current = set(self.SS.get(selected_tags_key, []))
        for t in all_tags:
            if t in current:
                self.SS["tag_flags"][t] = True

        # Grille
        rows = (len(all_tags) + cols - 1) // cols
        idx = 0
        for _ in range(rows):
            cols_objs = st.columns(cols)
            for c in cols_objs:
                if idx < len(all_tags):
                    tag = all_tags[idx]
                    self.SS["tag_flags"][tag] = c.checkbox(
                        tag,
                        value=self.SS["tag_flags"][tag],
                        key=f"tag_{tag}"
                    )
                    idx += 1

        # Boutons tout séléctionner / désélectionner
        cc1, cc2 = st.columns(2)
        with cc1:
            if st.button("Tout sélectionner", key="btn_tags_all"):
                self.SS["tag_flags"] = {t: True for t in all_tags}
                self.SS[selected_tags_key] = list(all_tags)
                st.rerun()
        with cc2:
            if st.button("Tout désélectionner", key="btn_tags_none"):
                self.SS["tag_flags"] = {t: False for t in all_tags}
                self.SS[selected_tags_key] = []
                st.rerun()

        # Synchronise la liste globale
        chosen = [t for t, v in self.SS["tag_flags"].items() if v]
        self.SS[selected_tags_key] = chosen
        return chosen

    # Widgets de réponse 
    def render_single_choice(self, i, q, key_prefix="q"):
        options = q.choices
        chosen_prev = (self.SS["answers"].get(i, []) or [None])[0]
        try:
            choice = st.segmented_control(
                label="Votre choix",
                label_visibility="collapsed",
                options=options,
                default=chosen_prev if chosen_prev in options else None,
                key=f"{key_prefix}_{i}_seg"
            )
        except Exception:
            choice = st.selectbox(
                label="Choix unique",
                options=["—"] + options,
                index=(["—"] + options).index(chosen_prev) if chosen_prev in options else 0,
                key=f"{key_prefix}_{i}_sel"
            )
            if choice == "—":
                choice = None
        return choice

    def render_multi_choice(self, i, q, key_prefix="q", ncols=3):
        if i not in self.SS["multi_flags"] or set(self.SS["multi_flags"][i].keys()) != set(q.choices):
            self.SS["multi_flags"][i] = {opt: False for opt in q.choices}

        # Rétablir les sélections précédentes
        prev = set(self.SS["answers"].get(i, []))
        for opt in q.choices:
            if opt in prev:
                self.SS["multi_flags"][i][opt] = True

        # Grille
        rows = (len(q.choices) + ncols - 1) // ncols
        idx = 0
        for _ in range(rows):
            cols = st.columns(ncols)
            for col in cols:
                if idx < len(q.choices):
                    opt = q.choices[idx]
                    self.SS["multi_flags"][i][opt] = col.checkbox(
                        opt,
                        value=self.SS["multi_flags"][i][opt],
                        key=f"{key_prefix}_{i}_opt_{idx}"
                    )
                    idx += 1

        selected = [opt for opt, flag in self.SS["multi_flags"][i].items() if flag]
        return selected

    # Bilan par domaine 
    @staticmethod
    def compute_domain_breakdown(questions, per_q_scores, selected_tags):
        selected = set(selected_tags or [])
        per_tag_score = defaultdict(float)
        per_tag_max = defaultdict(float)

        for i, q in enumerate(questions):
            q_tags = set(q.tags)
            if selected:
                q_tags = q_tags & selected
            if not q_tags:
                continue
            k = len(q_tags)
            gain = per_q_scores[i] / k
            cap = 1.0 / k
            for t in q_tags:
                per_tag_score[t] += gain
                per_tag_max[t] += cap

        per_tag_score = {t: round(v, 3) for t, v in per_tag_score.items() if per_tag_max.get(t, 0) > 0}
        per_tag_max = {t: round(v, 3) for t, v in per_tag_max.items() if per_tag_max.get(t, 0) > 0}
        return per_tag_score, per_tag_max

    # App 

    def generate_quiz(self, selected_tags):
        gen = QuizGenerator(self.dataset, seed=None)
        questions = gen.generate(selected_tags)

        self.SS["questions"] = [q.to_dict() for q in questions]
        self.SS["answers"] = {}
        self.SS["scores"] = []
        self.SS["total"] = None
        self.SS["generated"] = len(questions) > 0
        self.SS["current_idx"] = 0
        self.SS["multi_flags"] = {}

        if len(questions) == 0:
            st.warning("Aucune question ne correspond à ces tags. Essayez avec d'autres tags.")
        else:
            st.success("Quiz généré !")
            self.SS["page"] = "quiz"

    def redo_same_quiz(self):
        self.generate_quiz(self.SS["selected_tags"])

    # Pages 

    def page_home(self):
        self.show_header()
        st.write(
            "Bienvenue sur YourQuiz !\n "
            "Choisissez en fonction de ce qui vous intéresse et évaluez vous-même votre niveau."
        )
        st.markdown("### Ici, on vous garantit de :")
        st.markdown("- Valider les notions clés par thématique\n- Évaluer votre niveau\n- Vous améliorer")

        st.markdown("### Vous êtes prêt(e) ?")
        if st.button("S’exercer", type="primary"):
            self.SS["page"] = "select"
            st.rerun()

    def page_select(self):
        self.show_header()
        st.subheader("Sélection des domaines")
        st.write("Choisissez un ou plusieurs domaines.")

        chosen = self.tag_selector_grid(self.ALL_TAGS, selected_tags_key="selected_tags", cols=3,
                                        title="Domaines disponibles")

        st.markdown("---")
        if st.button("Générer le quiz", type="primary"):
            self.generate_quiz(chosen)
            st.rerun()

        if st.button("Retour à l'accueil"):
            self.reset_quiz()
            self.SS["page"] = "home"
            st.rerun()

    def page_quiz(self):
        self.show_header()

        if not self.SS["generated"] or not self.SS["questions"]:
            st.info("Aucun quiz en cours. Allez à la sélection pour générer un quiz.")
            if st.button("Aller à la sélection"):
                self.SS["page"] = "select"
                st.rerun()
            return

        questions = [Question.from_dict(d) for d in self.SS["questions"]]
        i = self.SS["current_idx"]
        q = questions[i]
        total = len(questions)

        self.show_progress(i, total)

        st.markdown('<div class="card">', unsafe_allow_html=True)
        st.markdown(f"### Q{i+1}. {q.question}")
        self.single_or_multi_hint(q)

        if q.is_single():
            choice = self.render_single_choice(i, q)
            self.SS["answers"][i] = [choice] if choice else []
        else:
            selected = self.render_multi_choice(i, q)
            self.SS["answers"][i] = selected

        st.markdown('</div>', unsafe_allow_html=True)

        colA, colB, colC = st.columns([1, 1, 1])
        with colA:
            if st.button("Précédent", disabled=(i == 0)):
                self.SS["current_idx"] = max(0, i - 1)
                st.rerun()
        with colB:
            if i < total - 1:
                if st.button("Suivant", type="primary"):
                    self.SS["current_idx"] = min(total - 1, i + 1)
                    st.rerun()
            else:
                if st.button("Valider", type="primary"):
                    scores, total_score = QuizCorrector.evaluate(questions, self.SS["answers"], round_digits=3)
                    self.SS["scores"] = scores
                    self.SS["total"] = total_score
                    self.SS["page"] = "results"
                    st.rerun()
        with colC:
            if st.button("Accueil"):
                self.reset_quiz()
                self.SS["page"] = "home"
                st.rerun()

    def page_results(self):
        self.show_header()
        questions = [Question.from_dict(d) for d in self.SS["questions"]]
        scores = self.SS["scores"]
        total = self.SS["total"]

        if not scores:
            st.info("Pas de résultats à afficher. Lancez un quiz puis validez.")
            if st.button("Aller à l'accueil"):
                self.reset_quiz()
                self.SS["page"] = "home"
                st.rerun()
            return

        #  KPIs globaux 
        col1, col2, col3 = st.columns(3)
        with col1:
            st.metric("Score total", f"{total} / {len(scores)}")
        with col2:
            pct = round(100 * total / max(1, len(scores)), 1)
            st.metric("Réussite", f"{pct}%")
        with col3:
            st.metric("Questions", f"{len(scores)}")

        # Scores par domaine
        per_tag_score, per_tag_max = self.compute_domain_breakdown(questions, scores, self.SS["selected_tags"])
        if per_tag_score:
            st.subheader("Scores par domaine")

            rows = []
            for t in sorted(per_tag_score.keys()):
                sc = per_tag_score[t]
                mx = per_tag_max.get(t, 0.0) or 1.0
                rows.append((t, sc, mx, 100 * sc / mx))

            df = pd.DataFrame({
                "Domaine": [r[0] for r in rows],
                "Score":   [r[1] for r in rows],
                "Max":     [r[2] for r in rows],
                "Taux (%)": [round(r[3], 1) for r in rows],
            })

            st.dataframe(
                df.assign(Score=df["Score"].round(3), Max=df["Max"].round(3))[["Domaine", "Score", "Max", "Taux (%)"]],
                hide_index=True
            )

            # Taux de réussite par domaine graphique
            st.subheader("Taux de réussite par domaine")
            fig2, ax2 = plt.subplots(figsize=(8, max(2, 0.45 * len(df))))
            df_plot = df.sort_values("Taux (%)", ascending=True)
            sns.barplot(
                data=df_plot,
                y="Domaine",
                x="Taux (%)",
                hue="Domaine",
                palette="Reds",
                dodge=False,
                ax=ax2
            )
            leg = ax2.get_legend()
            if leg:
                leg.remove()

            ax2.set_xlim(0, 100)
            ax2.set_xlabel("Taux de réussite (%)")
            ax2.set_ylabel("")
            for i, v in enumerate(df_plot["Taux (%)"].tolist()):
                ax2.text(min(v + 1, 99.5), i, f"{v:.1f}%", va="center")
            st.pyplot(fig2)

            # graphique global
            st.subheader("Taux de réussite global")
            fig, ax = plt.subplots()
            avg = (total / max(1, len(scores)))  # 0..1
            vals = [avg, 1 - avg]
            labels = ["Réussi", "À améliorer"]
            ax.pie(vals, labels=labels, startangle=90, wedgeprops=dict(width=0.45))
            ax.set_title("Taux de réussite global")
            ax.text(0, 0, f"{round(avg*100,1)}%", ha='center', va='center', fontsize=14, fontweight='bold')
            st.pyplot(fig)

            #  Voir la correction (par domaine) 
            with st.expander("Voir la correction"):
                tag_focus = st.selectbox(
                    "Choisir un domaine",
                    options=["(Tous)"] + df["Domaine"].tolist(),
                    index=0
                )
                for i, q in enumerate(questions):
                    qtags = set(q.tags)
                    if tag_focus != "(Tous)" and tag_focus not in qtags:
                        continue
                    user_sel = set(self.SS["answers"].get(i, []))
                    correct = q.correct
                    s = scores[i]
                    badge = "✅" if (s == 1.0 if q.is_single() else s > 0.0) else "❌"
                    st.markdown(f"{badge} **Q{i+1}. {q.question}** — score : {s}")
                    if q.is_single():
                        st.write(f"Votre réponse : {', '.join(user_sel) or '—'}")
                        st.write(f"Réponse correcte : {', '.join(correct)}")
                    else:
                        fb = QuizCorrector.feedback_multiple(correct, user_sel)
                        st.write(f"Choix corrects : {', '.join(fb['good_picked']) or '—'}")
                        st.write(f"Choix incorrects : {', '.join(fb['wrong']) or '—'}")
                        st.write(f"Correctes manquées : {', '.join(fb['missed']) or '—'}")
                    st.markdown("---")

        # Actions 
        st.markdown("---")
        colA, colB, colC = st.columns([1, 1, 1])
        with colA:
            if st.button("Refaire", type="primary"):
                self.redo_same_quiz()
                st.rerun()
        with colB:
            if st.button("Choisir d'autres domaines"):
                self.select_fields()
                st.rerun()
        with colC:
            if st.button("Retour à l'accueil"):
                self.reset_quiz()
                self.SS["page"] = "home"
                st.rerun()

    # Router 

    def route(self):
        if self.SS["page"] == "home":
            self.page_home()
        elif self.SS["page"] == "select":
            self.page_select()
        elif self.SS["page"] == "quiz":
            self.page_quiz()
        elif self.SS["page"] == "results":
            self.page_results()


# --- STREAMLIT APP ENTRY POINT ---
st.set_page_config(page_title="OOP Quiz Generator", layout="wide")
st.title("Interactive OOP Quiz Generator")

# Load dataset singleton
dataset = QuestionDataset("quiz_dataset.json")
quiz_view = QuizView(dataset)

# Router 
quiz_view.route()

# Footer
st.markdown('<div class="app-footer">© 2025 — Zineb MAKIK</div>', unsafe_allow_html=True)