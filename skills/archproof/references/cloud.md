# Cloud services, icons and Diagrams export

Archproof shows a box that stands for a cloud service, datastore or queue with that product's icon,
and can write any map as [Diagrams](https://diagrams.mingrammer.com) code (architecture as Python).

## What the scaffold finds by itself

`scripts/cloud.py` (run it alone with `python3 cloud.py <repo>` to see the list) looks for:

- **Calls in the code.** `boto3.client("s3")` / `.resource("dynamodb")` (any AWS service in its table),
  `@aws-sdk/client-<service>` and `new AWS.<Service>()` in JavaScript, `aws-sdk-go-v2/service/<service>` in Go,
  and imports of known clients: Redis, PostgreSQL, MySQL, MongoDB, Kafka, RabbitMQ, Celery, Elasticsearch,
  Google Cloud Storage / Pub/Sub / BigQuery / Firestore, Azure Blob Storage / Service Bus / Cosmos DB.
  Each becomes one box per service, with an edge from every module that uses it and the line that proves it.
  A service replaces the generic library box it came from (no separate `boto3` box).
- **Declarations.** `resource "aws_…" / "google_…" / "azurerm_…"` blocks in Terraform, and `image:` lines in
  docker-compose files. A declaration of a service the code uses becomes that box's `file` and `lines`, so the
  box is proven twice. A Lambda / Cloud Function whose `handler` points at a file in the repo marks that file's
  box with the function's icon ("runs as AWS Lambda"). Other declared resources go to an "Infrastructure" group
  on the system map with their declaration as proof and no arrows (nothing in the code calls them).
- Redis in the code plus ElastiCache in Terraform (or PostgreSQL / MySQL plus RDS) are one box with the
  cloud icon.

Read what it found, keep what matters, and add anything it missed (a service reached over plain HTTP, say)
with an `icon` and evidence where a line shows it.

## The `icon` field

Any node can carry `"icon": "<provider>.<type>.<Class>"`, the name of a node in the Diagrams library, for
example `aws.storage.S3`, `aws.integration.SQS`, `gcp.analytics.Pubsub`, `azure.database.CosmosDb`,
`k8s.compute.Pod`, `onprem.inmemory.Redis`, `onprem.database.Postgresql`, `onprem.queue.Kafka`,
`saas.chat.Slack`. Browse them at https://diagrams.mingrammer.com/docs/nodes/aws (and the other providers).
The validator rejects a name in the wrong format, and warns when the installed Diagrams library has no such node.

## Logos

The skill ships no logo files. Once `setup.py` has installed the `diagrams` Python package (into `$ARCHPROOF_HOME/pylib`), `build.py`
embeds the PNG that package ships for each icon, and the map draws it on a small light tile so every logo reads
on every theme, including a team's own DESIGN.md brand. Without the package, the box keeps its plain glyph and
shows the provider's name (AWS, GCP, AZURE, K8S) in its corner. Provider logos are trademarks of their owners
and are used here, as in Diagrams, to identify the services.

## Diagrams export

- In the chart: Download → "Diagrams, as code (Python)" for this view, or "Diagrams, every level".
  The file uses the theme on screen: page and text colours, the accent for arrows, groups as clusters,
  fonts from the brand.
- From a script: `python3 export.py <model.json> --diagrams arch.py [--view <id>] [--render]`. It uses the
  model's `brand` (DESIGN.md) when there is one, else the default theme. `--render` runs it to draw the PNGs.
- Each box becomes the Diagrams class for its `icon`; boxes without one get a language icon from their file
  (Python, JavaScript, Go…), or a plain one from their shape (users, storage, internet, server).
- Every arrow between parts of the code is written with the file and line that prove it as a comment.
- Icons sit on cards: light cards on a dark page, so dark logos stay visible; surface cards on a light page.
- Rendering needs the `diagrams` package (`setup.py` installs it) and Graphviz (`brew install graphviz`, `apt install graphviz`).
