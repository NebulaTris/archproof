import math
import re
from collections import Counter, defaultdict


def tokenize(text):
    return [w for w in re.findall(r"[a-z0-9]+", text.lower()) if len(w) > 1]


class SearchIndex:
    """A small in-memory TF-IDF index over notes."""

    def __init__(self):
        self.postings = defaultdict(dict)
        self.count = 0

    def add(self, note):
        terms = Counter(tokenize(note.words()))
        for term, n in terms.items():
            self.postings[term][note.id] = n
        self.count += 1

    def rebuild(self, notes):
        self.postings.clear()
        self.count = 0
        for note in notes:
            self.add(note)

    def query(self, text, limit=10):
        scores = Counter()
        for term in tokenize(text):
            hits = self.postings.get(term, {})
            if not hits:
                continue
            idf = math.log(1 + self.count / len(hits))
            for note_id, n in hits.items():
                scores[note_id] += n * idf
        return [note_id for note_id, _ in scores.most_common(limit)]
