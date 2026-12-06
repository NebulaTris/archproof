import time

from .search import SearchIndex
from .store import NoteStore
from .sync import Syncer


def run(every=60):
    """Rebuilds the search index and pushes changes, once a minute."""
    store = NoteStore()
    index = SearchIndex()
    syncer = Syncer(store)
    while True:
        index.rebuild(store.all())
        syncer.push()
        time.sleep(every)
