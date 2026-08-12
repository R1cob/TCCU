"""
Case Pipeline -- CFPB Complaint Triage Inference
====================================================

The full inference pipeline for the case management app: text cleaning,
feature engineering, and the CasePipeline class that runs product/issue/
dispute prediction end to end. This is the actively deployed pipeline --
app.py imports CasePipeline directly.

Required artifact files 
--------------------------------------------------------------------------
  vectorizer.pkl                        fitted TfidfVectorizer
  trained_model_prod_lgbm_t0.10.pkl     Stage 1 (product) -- dict of
                                          {'model': lgb.Booster, 'optimal_threshold'}
  prod_classes.pkl                      sorted list[str], index -> product label
  trained_model_issue_lgbm_t0.10.pkl    Stage 2 (issue) -- dict of
                                          {'model': lgb.Booster, 'optimal_threshold'}
  issue_classes.pkl                     sorted list[str], index -> issue label
  tunedlgbm_model_at_17.joblib          Stage C escalation model -- dict of
                                          {'model', 'optimal_threshold'} (still
                                          on the 40-feature version; the newer
                                          tunedlgbm_model_at_172.joblib needs 50
                                          features and its column list/order
                                          isn't available yet -- not wired in)
"""

import gc
import os
import re

import joblib
import nltk
import numpy as np
import pandas as pd
import scipy.sparse as sp
from nltk.corpus import stopwords, wordnet
from nltk.stem import WordNetLemmatizer
from textblob import TextBlob


# --------------------------------------------------------------------------- #
# NLTK setup
# --------------------------------------------------------------------------- #
_NLTK_RESOURCES = {
    "punkt": "tokenizers/punkt",
    "punkt_tab": "tokenizers/punkt_tab",
    "stopwords": "corpora/stopwords",
    "wordnet": "corpora/wordnet",
    "averaged_perceptron_tagger": "taggers/averaged_perceptron_tagger",
    "averaged_perceptron_tagger_eng": "taggers/averaged_perceptron_tagger_eng",
    "tagsets": "help/tagsets",
}


def _ensure_nltk_resources():
    for name, path in _NLTK_RESOURCES.items():
        try:
            nltk.data.find(path)
        except LookupError:
            try:
                nltk.download(name, quiet=True)
            except Exception:
                pass


_ensure_nltk_resources()

BOILERPLATE_REDACT = re.compile(
    r"(on behalf of|pursuant to|in accordance with|"
    r"enclosed please find|please be advised|"
    r"this letter is to|i am writing to)",
    re.IGNORECASE,
)

BASIC_STOP = {
    "i", "me", "my", "myself", "we", "our", "ours", "ourselves",
    "you", "your", "yours", "yourself", "yourselves",
    "he", "him", "his", "himself", "she", "her", "hers", "herself",
    "it", "its", "itself", "they", "them", "their", "theirs", "themselves",
    "what", "which", "who", "whom", "this", "that", "these", "those",
    "am", "is", "are", "was", "were", "be", "been", "being",
    "have", "has", "had", "having", "do", "does", "did", "doing",
    "a", "an", "the", "and", "but", "if", "or", "because", "as",
    "until", "while", "of", "at", "by", "for", "with", "about",
    "against", "between", "into", "through", "during", "before", "after",
    "above", "below", "to", "from", "up", "down", "in", "out",
    "on", "off", "over", "under", "again", "further", "then", "once",
    "here", "there", "when", "where", "why", "how",
    "all", "any", "both", "each", "few", "more", "most", "other",
    "some", "such", "no", "nor", "not", "only", "own",
    "same", "so", "than", "too", "very", "s", "t",
    "can", "will", "just", "don", "should", "now",
    "said", "say", "tell", "told", "ask", "asked", "know", "knew",
    "think", "thought",
}
DOMAIN_STOP = {
    "filed", "filing", "request", "requested", "requesting",
    "equifax", "experian", "transunion", "due",
}
ALL_STOPWORDS = BASIC_STOP | DOMAIN_STOP | set(stopwords.words("english"))

CALENDAR_LAG_PATTERN = re.compile(
    r"\b(?:in|back in|since|during|from|around)\s+([12]\d{3})\b|"
    r"\b(\d+)\s+(day|week|month|year)s?\s+(?:ago|back|prior)\b",
    re.IGNORECASE,
)

# Below this many surviving tokens, treat the prediction as low-signal.
MIN_RELIABLE_WORDS = 8

MAX_LAG_DAYS = 6 * 365
LAG_BINS = [-2, -0.1, 30, 180, 365, 2190]
LAG_LABELS = ["Unknown", "0-30 Days", "1-6 Months", "6-12 Months", "1-6 Years"]

ISSUE_TRANSITION_PATTERN = re.compile(
    r"(?:;\s+|\n+|<\s*br\s*/?>|(?:\bfirst(?:ly)?\b|\bsecond(?:ly)?\b|\bthird(?:ly)?\b)|"
    r"\balso\b|\bfurthermore\b|\badditionally\b|\bin\s+addition\b)",
    re.IGNORECASE,
)


def calculate_issue_count(text):
    if not isinstance(text, str) or not text.strip():
        return 0
    transitions = len(ISSUE_TRANSITION_PATTERN.findall(text))
    return min(1 + transitions, 10)


LEMMATIZER = WordNetLemmatizer()


def _wordnet_pos(tag):
    if tag.startswith("J"):
        return wordnet.ADJ
    if tag.startswith("V"):
        return wordnet.VERB
    if tag.startswith("R"):
        return wordnet.ADV
    return wordnet.NOUN


def clean_text(texts, batch_size=5000):
    cleaned = []
    for start in range(0, len(texts), batch_size):
        batch = texts[start:start + batch_size]
        batch_tokens = []
        for text in batch:
            if not isinstance(text, str) or pd.isna(text):
                batch_tokens.append([])
                continue
            text = text.lower()
            text = BOILERPLATE_REDACT.sub(" ", text)
            text = re.sub(r"\b[xX]{2,}\b", " ", text)
            text = re.sub(r"[^\w\s]", " ", text)
            tokens = [
                t for t in text.split()
                if any(c.isalpha() for c in t) and len(t) > 1 and t not in ALL_STOPWORDS
            ]
            batch_tokens.append(tokens)
        tagged_batch = nltk.pos_tag_sents(batch_tokens)
        for tagged in tagged_batch:
            lemmas = [LEMMATIZER.lemmatize(w, _wordnet_pos(t)) for w, t in tagged]
            cleaned.append(" ".join(lemmas))
    return cleaned


def extract_lag_days(text, sub_date):
    if not text:
        return -1
    match = CALENDAR_LAG_PATTERN.search(text)
    if not match:
        return -1
    if match.group(1):
        try:
            mentioned_year = int(match.group(1))
            sub_dt = pd.to_datetime(sub_date)
            if pd.isna(sub_dt):
                return -1
            year_gap = sub_dt.year - mentioned_year
            return year_gap * 365 if year_gap >= 0 else -1
        except Exception:
            return -1
    try:
        val = int(match.group(2))
        unit = match.group(3).lower()
        if "day" in unit:
            return val
        if "week" in unit:
            return val * 7
        if "month" in unit:
            return val * 30
        if "year" in unit:
            return val * 365
    except Exception:
        pass
    return -1


class CasePipeline:
    """Loads every model artifact once at construction time and exposes .run() for repeated single-complaint inference."""

    def __init__(self, model_dir=None):
        if model_dir is None:
            model_dir = os.environ.get(
                "PIPELINE_MODEL_DIR", "/content/drive/MyDrive/data_split"
            )
        self.model_dir = model_dir
        try:
            self.vectorizer = joblib.load(f"{model_dir}/vectorizer.pkl")
            prod_artifact = joblib.load(f"{model_dir}/trained_model_prod_lgbm_t0.10.pkl")
            self.prod_classes = list(joblib.load(f"{model_dir}/prod_classes.pkl"))
            issue_artifact = joblib.load(f"{model_dir}/trained_model_issue_lgbm_t0.10.pkl")
            self.issue_classes = list(joblib.load(f"{model_dir}/issue_classes.pkl"))

            
            structured_artifact = joblib.load(f"{model_dir}/tunedlgbm_model_at_17.joblib")
        except FileNotFoundError as e:
            raise RuntimeError(
                f"Failed to load a model artifact from model_dir='{model_dir}': {e}"
            ) from e

        
        if isinstance(prod_artifact, dict):
            self.model_prod = prod_artifact["model"]
            self.prod_confidence_threshold = float(prod_artifact["optimal_threshold"])
        else:
            self.model_prod = prod_artifact
            self.prod_confidence_threshold = 0.0

        if isinstance(issue_artifact, dict):
            self.model_issue = issue_artifact["model"]
            self.issue_confidence_threshold = float(issue_artifact["optimal_threshold"])
        else:
            self.model_issue = issue_artifact
            self.issue_confidence_threshold = 0.0

        if isinstance(structured_artifact, dict):
            self.structured_model = structured_artifact["model"]
            self.dispute_threshold = float(structured_artifact["optimal_threshold"])
        else:
            self.structured_model = structured_artifact
            self.dispute_threshold = 0.5

        self._base_numeric_cols = ["year", "month"]
        self._sentiment_text_cols = [
            "narrative_length",
            "blob_polarity",
            "blob_subjectivity",
            "blob_is_negative",
            "blob_is_positive",
            "nlp_issue_count",
            "narrative_word_count",
        ]
        self._prod_cols = [f"prod_{label}" for label in self.prod_classes]
        self._issue_cols = [f"issue_{label}" for label in self.issue_classes]
        self._lag_cols = [f"lag_{label}" for label in LAG_LABELS]
        self._numeric_cols = (
            self._base_numeric_cols
            + self._sentiment_text_cols
            + self._prod_cols
            + self._issue_cols
            + self._lag_cols
        )

    # ------------------------------------------------------------------ #
    # Stage 1 -- Product classifier
    # Path: vectorizer.transform(cleaned_narrative) -> Booster.predict()
    # gives an (1, 9) probability row directly (native multiclass output,
    # no predict_proba/.classes_ -- label comes from prod_classes[argmax]).
    # ------------------------------------------------------------------ #
    def _predict_product(self, X_tfidf):
        prod_probs = np.asarray(self.model_prod.predict(X_tfidf))[0]
        ranked_ids = np.argsort(prod_probs)
        top_id = int(ranked_ids[-1])
        second_id = int(ranked_ids[-2])
        third_id = int(ranked_ids[-3])
        return {
            "id": top_id,
            "label": self.prod_classes[top_id],
            "confidence": float(prod_probs[top_id]),
            "label2": self.prod_classes[second_id],
            "confidence2": float(prod_probs[second_id]),
            "label3": self.prod_classes[third_id],
            "confidence3": float(prod_probs[third_id]),
            "below_threshold": float(prod_probs[top_id]) < self.prod_confidence_threshold,
            "probs": prod_probs,  # chained into Stage 2
        }

    # ------------------------------------------------------------------ #
    # Stage 2 -- Issue classifier, chained on Stage 1's probability vector
    # Path: hstack([tfidf_matrix, stage1_probs]) -> Booster.predict()
    # ------------------------------------------------------------------ #
    def _predict_issue(self, X_tfidf, product_probs):
        product_probs_sparse = sp.csr_matrix(
            np.asarray(product_probs, dtype=np.float64).reshape(1, -1)
        )
        X_stage2 = sp.hstack([X_tfidf, product_probs_sparse], format="csr")
        issue_probs = np.asarray(self.model_issue.predict(X_stage2))[0]
        ranked_ids = np.argsort(issue_probs)
        top_id = int(ranked_ids[-1])
        second_id = int(ranked_ids[-2])
        third_id = int(ranked_ids[-3])
        return {
            "id": top_id,
            "label": self.issue_classes[top_id],
            "confidence": float(issue_probs[top_id]),
            "label2": self.issue_classes[second_id],
            "confidence2": float(issue_probs[second_id]),
            "label3": self.issue_classes[third_id],
            "confidence3": float(issue_probs[third_id]),
            "below_threshold": float(issue_probs[top_id]) < self.issue_confidence_threshold,
        }

    # ------------------------------------------------------------------ #
    # Stage C -- Structured LightGBM: escalation / dispute risk
    # ------------------------------------------------------------------ #
    def _predict_dispute(self, df_input):
        X_aligned = df_input.reindex(columns=self._numeric_cols, fill_value=0)
        X_aligned = X_aligned.fillna(0).values

        dispute_prob = float(self.structured_model.predict_proba(X_aligned)[0, 1])
        is_disputed = dispute_prob >= self.dispute_threshold
        dispute_label = "Yes" if is_disputed else "No"
        dispute_confidence = dispute_prob if is_disputed else (1.0 - dispute_prob)
        return {"prediction": dispute_label, "confidence": dispute_confidence, "probability": dispute_prob}

    def run(self, narrative_text, date_received_str, date_sent_to_company_str=None):
        """
        Orchestrates the full path:
          1. Clean narrative (single cleaned_narrative, no nouns_only)
          2. Stage 1: TF-IDF -> Booster => product_group (prediction + confidence)
          3. Stage 2: TF-IDF + chained product probs -> Booster => issue_group
             (prediction + confidence)
          4. Feature engineering (sentiment, lag, one-hot encodings)
          5. Stage C: LightGBM @ tuned threshold => dispute escalation
             (Yes/No + confidence)

        Also returns "low_signal": True when the cleaned narrative has
        fewer than MIN_RELIABLE_WORDS surviving tokens 
        """
        if not narrative_text or not isinstance(narrative_text, str) or not narrative_text.strip():
            raise ValueError("narrative_text must be a non-empty string")

        if date_sent_to_company_str is None:
            date_sent_to_company_str = date_received_str

        df_input = pd.DataFrame({
            "consumer_complaint_narrative": [narrative_text],
            "date_received": [date_received_str],
            "date_sent_to_company": [date_sent_to_company_str],
        })

        # --- cleaning ---
        cleaned_narrative = clean_text(df_input["consumer_complaint_narrative"].tolist())[0]
        df_input["cleaned_narrative"] = cleaned_narrative

        X_tfidf = self.vectorizer.transform([cleaned_narrative])

        # --- Stage 1: Product ---
        product_result = self._predict_product(X_tfidf)
        df_input["product_group"] = product_result["label"]

        # --- Stage 2: Issue (chained on Stage 1 probs) ---
        issue_result = self._predict_issue(X_tfidf, product_result["probs"])
        df_input["issue_group"] = issue_result["label"]

        # --- Feature engineering ---
        blob = TextBlob(narrative_text)
        df_input["blob_polarity"] = blob.sentiment.polarity
        df_input["blob_subjectivity"] = blob.sentiment.subjectivity
        df_input["blob_is_negative"] = int(blob.sentiment.polarity < -0.05)
        df_input["blob_is_positive"] = int(blob.sentiment.polarity > 0.05)
        df_input["nlp_issue_count"] = calculate_issue_count(narrative_text)
        df_input["narrative_length"] = len(cleaned_narrative)
        cleaned_word_count = len(cleaned_narrative.split())
        df_input["narrative_word_count"] = cleaned_word_count
        # Unreliable if EITHER signal fires: too few surviving tokens for
        # real TF-IDF signal, or the model's own top prediction falls below
        # its validated per-stage confidence floor.
        low_signal = (
            cleaned_word_count < MIN_RELIABLE_WORDS
            or product_result["below_threshold"]
            or issue_result["below_threshold"]
        )

        df_input["date_received"] = pd.to_datetime(df_input["date_received"], errors="coerce")
        df_input["date_sent_to_company"] = pd.to_datetime(
            df_input["date_sent_to_company"], errors="coerce"
        )

        df_input["incident_lag_days"] = [
            extract_lag_days(text, sub_date)
            for text, sub_date in zip(
                df_input["consumer_complaint_narrative"].fillna(""),
                df_input["date_received"],
            )
        ]
        df_input["incident_lag_days"] = df_input["incident_lag_days"].clip(
            lower=-1, upper=MAX_LAG_DAYS
        )
        df_input["lag_category"] = pd.cut(
            df_input["incident_lag_days"], bins=LAG_BINS, labels=LAG_LABELS
        )

        current_year = pd.Timestamp.now().year
        df_input["year"] = df_input["date_sent_to_company"].dt.year.fillna(current_year).astype(int)
        df_input["month"] = df_input["date_sent_to_company"].dt.month.fillna(1).astype(int)

        lag_encod = pd.get_dummies(df_input["lag_category"], prefix="lag", drop_first=False).astype(int)
        prod_encod = pd.get_dummies(df_input["product_group"], prefix="prod", drop_first=False).astype(int)
        issue_encod = pd.get_dummies(df_input["issue_group"], prefix="issue", drop_first=False).astype(int)
        df_input = pd.concat([df_input, lag_encod, prod_encod, issue_encod], axis=1)

        # --- Stage C: Dispute escalation ---
        dispute_result = self._predict_dispute(df_input)

        gc.collect()

        return {
            "product_group": {
                "prediction": product_result["label"],
                "confidence": product_result["confidence"],
                "prediction2": product_result["label2"],
                "confidence2": product_result["confidence2"],
                "prediction3": product_result["label3"],
                "confidence3": product_result["confidence3"],
            },
            "issue_group": {
                "prediction": issue_result["label"],
                "confidence": issue_result["confidence"],
                "prediction2": issue_result["label2"],
                "confidence2": issue_result["confidence2"],
                "prediction3": issue_result["label3"],
                "confidence3": issue_result["confidence3"],
            },
            "dispute": {"prediction": dispute_result["prediction"], "confidence": dispute_result["confidence"]},
            "low_signal": low_signal,
        }


if __name__ == "__main__":
    pass
