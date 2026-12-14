# photoshare

A tiny photo-upload app, written from scratch as an [Archproof](https://github.com/NebulaTris/archproof) demo.
It uses S3, SQS, SNS, DynamoDB, ElastiCache (Redis) and a Lambda, so its map shows cloud services with their icons.
MIT licensed. Not meant for production.

- `photoshare.archproof.html`: the map (open it in a browser).
- `photoshare.archproof.json`: the model it was built from.
- `photoshare_diagrams.py`: every level as [Diagrams](https://diagrams.mingrammer.com) code
  (run the skill's `setup.py` once, install Graphviz, then `python3 photoshare_diagrams.py`).
