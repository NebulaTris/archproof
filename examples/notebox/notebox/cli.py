import argparse

from .models import Note
from .search import SearchIndex
from .store import NoteStore


def main():
    p = argparse.ArgumentParser(prog="notebox")
    sub = p.add_subparsers(dest="cmd", required=True)
    add = sub.add_parser("add")
    add.add_argument("title")
    add.add_argument("body")
    add.add_argument("--tag", action="append", default=[])
    find = sub.add_parser("find")
    find.add_argument("query")
    sub.add_parser("serve")
    sub.add_parser("worker")
    args = p.parse_args()

    store = NoteStore()
    if args.cmd == "add":
        note = store.save(Note(args.title, args.body, args.tag))
        print(f"saved note {note.id}")
    elif args.cmd == "find":
        index = SearchIndex()
        index.rebuild(store.all())
        for note_id in index.query(args.query):
            print(store.get(note_id).title)
    elif args.cmd == "serve":
        from .server import serve
        serve()
    elif args.cmd == "worker":
        from .worker import run
        run()


if __name__ == "__main__":
    main()
