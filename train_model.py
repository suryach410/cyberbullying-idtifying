# train_model.py
import pandas as pd, numpy as np, re, pickle
from sklearn.model_selection import train_test_split
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import classification_report, accuracy_score
import nltk
nltk.download('stopwords', quiet=True)


class CyberbullyingDetector:
    def __init__(self):
        self.vectorizer = TfidfVectorizer(max_features=5000, stop_words='english', ngram_range=(1,2))
        self.model = LogisticRegression(class_weight='balanced', max_iter=1000)
        self.label_map = {'IH': 1, 'NB': 0}

    def preprocess(self, text):
        if not isinstance(text, str): text = str(text)
        text = text.lower()
        text = re.sub(r'[^\w\s]', '', text)
        return ' '.join(text.split())

    def train(self, csv_path='cyberbullying_dataset1.csv'):
        df = pd.read_csv(csv_path, on_bad_lines='skip')
        df['label'] = df['label'].map(self.label_map)
        df = df.dropna(subset=['label'])
        df['label'] = df['label'].astype(int)
        df['processed'] = df['message_text'].apply(self.preprocess)
        X_train, X_test, y_train, y_test = train_test_split(
            df['processed'], df['label'], test_size=0.2, random_state=42, stratify=df['label'])
        X_train_v = self.vectorizer.fit_transform(X_train)
        X_test_v  = self.vectorizer.transform(X_test)
        self.model.fit(X_train_v, y_train)
        y_pred   = self.model.predict(X_test_v)
        accuracy = accuracy_score(y_test, y_pred)
        print(f"[MODEL] Accuracy: {accuracy:.4f}")
        print(classification_report(y_test, y_pred, target_names=['Normal','Bullying']))
        return accuracy

    def predict(self, text):
        processed = self.preprocess(text)
        vec  = self.vectorizer.transform([processed])
        pred = self.model.predict(vec)[0]
        proba = self.model.predict_proba(vec)[0]
        return {'is_bully': bool(pred), 'confidence': float(max(proba)), 'text': text}

    def save_model(self, mp='cyberbullying_model.pkl', vp='vectorizer.pkl'):
        with open(mp,'wb') as f: pickle.dump(self.model, f)
        with open(vp,'wb') as f: pickle.dump(self.vectorizer, f)
        print(f"[MODEL] Saved")

    def load_model(self, mp='cyberbullying_model.pkl', vp='vectorizer.pkl'):
        with open(mp,'rb') as f: self.model = pickle.load(f)
        with open(vp,'rb') as f: self.vectorizer = pickle.load(f)
        print("[MODEL] Loaded")


if __name__ == '__main__':
    d = CyberbullyingDetector()
    d.train()
    d.save_model()
