"""Módulo de NLP: preprocesamiento, TF-IDF y clasificador de intenciones (SVM lineal)."""
import unicodedata

import numpy as np
import pandas as pd
from nltk.stem import SnowballStemmer
from nltk.tokenize import RegexpTokenizer
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics import (accuracy_score, classification_report, confusion_matrix)
from sklearn.model_selection import StratifiedKFold, cross_val_score, train_test_split
from sklearn.naive_bayes import MultinomialNB
from sklearn.pipeline import make_pipeline
from sklearn.svm import LinearSVC

from config import CSV_INTENCIONES, SEMILLA

_stemmer = SnowballStemmer("spanish")
_tokenizador = RegexpTokenizer(r"[a-z]+")

STOP = {
    "a", "al", "algo", "con", "como", "cual", "cuando", "de", "del", "el", "ella", "en",
    "es", "esta", "estan", "este", "esto", "la", "las", "le", "lo", "los", "me", "mi",
    "mis", "muy", "no", "o", "para", "pero", "por", "porque", "que", "se", "si", "sin",
    "su", "sus", "te", "tengo", "tiene", "un", "una", "uno", "y", "ya", "yo", "quiero",
    "necesito", "puedo", "estoy", "son", "hay", "mas", "tu", "tus", "nos", "ser", "soy",
}


def normalizar(texto):
    """Minúsculas y sin acentos."""
    texto = texto.lower().strip()
    return "".join(c for c in unicodedata.normalize("NFD", texto)
                   if unicodedata.category(c) != "Mn")


def preprocesar(texto):
    """Normalización, tokenización, eliminación de stopwords y stemming."""
    tokens = _tokenizador.tokenize(normalizar(texto))
    return [_stemmer.stem(t) for t in tokens if t not in STOP]


def _softmax(valores):
    e = np.exp(valores - valores.max())
    return e / e.sum()


class ClasificadorIntenciones:
    """Entrena con el CSV de consultas y expone predicción con confianza y métricas."""

    TEMPERATURA = 4.0   # escala de los márgenes del SVM para convertirlos en una confianza relativa

    def __init__(self, ruta_csv=CSV_INTENCIONES):
        df = pd.read_csv(ruta_csv, encoding="utf-8-sig")
        self.df = df
        x_ent, x_pru, y_ent, y_pru = train_test_split(
            df["texto"], df["intencion"], test_size=0.20, stratify=df["intencion"],
            random_state=SEMILLA)
        self.vectorizador = TfidfVectorizer(tokenizer=preprocesar, lowercase=False,
                                            token_pattern=None, ngram_range=(1, 2),
                                            sublinear_tf=True)
        m_ent = self.vectorizador.fit_transform(x_ent)
        m_pru = self.vectorizador.transform(x_pru)
        bayes = MultinomialNB(alpha=0.5).fit(m_ent, y_ent)
        svm = LinearSVC(C=1.0, random_state=SEMILLA).fit(m_ent, y_ent)
        exac_b = accuracy_score(y_pru, bayes.predict(m_pru))
        exac_s = accuracy_score(y_pru, svm.predict(m_pru))
        self.modelo = svm if exac_s >= exac_b else bayes
        self.clases = list(self.modelo.classes_)

        pred = self.modelo.predict(m_pru)
        cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=SEMILLA)
        pipeline = make_pipeline(
            TfidfVectorizer(tokenizer=preprocesar, lowercase=False, token_pattern=None,
                            ngram_range=(1, 2), sublinear_tf=True),
            LinearSVC(C=1.0, random_state=SEMILLA))
        puntajes = cross_val_score(pipeline, df["texto"], df["intencion"], cv=cv)
        self.metricas = {
            "ejemplos": int(len(df)),
            "intenciones": int(df["intencion"].nunique()),
            "entrenamiento": int(len(x_ent)),
            "prueba": int(len(x_pru)),
            "accuracy_naive_bayes": round(float(exac_b), 3),
            "accuracy_svm": round(float(exac_s), 3),
            "cv_media": round(float(puntajes.mean()), 3),
            "cv_desviacion": round(float(puntajes.std()), 3),
            "modelo": type(self.modelo).__name__,
            "reporte": classification_report(y_pru, pred, digits=3, zero_division=0,
                                             output_dict=True),
            "matriz": confusion_matrix(y_pru, pred, labels=self.clases).tolist(),
            "clases": self.clases,
        }

    def predecir(self, texto):
        """Devuelve (intención, confianza). Sin términos útiles se considera fuera de alcance."""
        if not preprocesar(texto):
            return "fuera_de_alcance", 1.0
        vector = self.vectorizador.transform([texto])
        if hasattr(self.modelo, "decision_function"):
            puntajes = self.modelo.decision_function(vector)[0]
            probas = _softmax(puntajes * self.TEMPERATURA)
        else:
            probas = self.modelo.predict_proba(vector)[0]
        i = int(np.argmax(probas))
        return self.clases[i], float(probas[i])
