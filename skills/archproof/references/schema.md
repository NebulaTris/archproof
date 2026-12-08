# Model schema

One JSON file describes the whole chart. `scripts/build.py` embeds it in `assets/template.html`; the renderer does all layout, so the model only says *what* exists and roughly *where* on a grid. A small complete example is in `example.json`.

## Top level

```json
{
  "repo": {
    "name": "orders-service",
    "tagline": "one line: what this repo is",
    "path": "/abs/path/to/repo",
    "commit": "full HEAD sha at mapping time",
    "sourceBase": "https://github.com/acme/orders-service/blob/main/",
    "sourceStyle": "github"
  },
  "legend": [ { "kind": "http", "label": "HTTP / REST", "color": "t1" } ],
  "streams": [ { "id": "orders", "label": "Order events", "file": "config/topics.yaml", "lines": "12-18",
                 "match": "orders.placed.v1", "summary": "optional: what flows on it" } ],
  "root": "system",
  "brand": { "name": "Acme", "paper": "#ffffff", "ink": "#111827", "accent": "#e4572e", "font": "Inter" },
  "tour": [ { "view": "system", "title": "Start here", "text": "1-3 sentences", "node": "core", "flow": "place" } ],
  "views": { "<viewId>": { "...": "map view or detail view" } }
}
```

- `brand` (optional): `{"name": "Acme", "paper": "#ffffff", "ink": "#111827", "accent": "#e4572e", "font": "Inter"}`. Becomes the default theme, with every other colour mixed from these three. Optional extras from a design system: `surface` (cards and panels), `muted` (secondary text), `line` (borders), `accents` (up to three secondary colours for groups and line kinds), `display` (heading font), `mono` (code font), `fontUrl` (a `https://fonts.googleapis.com/...` or `fonts.bunny.net` stylesheet, so the fonts load for every reader). Colours are `#rrggbb`. `scripts/brand.py` writes this from a DESIGN.md (Markdown tables or YAML front matter, as on getdesign.md), CSS, JSON tokens or Tailwind config.
- `tour`: a guided walk for a first-time reader, 4-8 stops. Each stop opens `view` and shows `title` and `text`; `node` (a box id in that view) pins and centres that box, or `flow` (a flow id in that view) plays that flow. Go from the big picture down: the system, the main module, the most important flow, one class map, one key function.

- Copy `path`, `commit`, `sourceBase`, `sourceStyle` from `scripts/repo_info.py`. Empty `sourceBase` is fine: links then open the local file. `path` also builds the open-in-editor links, which show only when the chart is opened from disk.
- `legend`: one legend for the whole model, 4-7 edge kinds that really occur (use, http, call, db, queue/events, scheduled, build/deploy, ui-render...). Every edge's `kind` must be listed here; a view may use only some of them.
- Every id (views, groups, nodes, flows, streams, legend kinds) is a plain slug: letters, digits and `_ . : -`, starting with a letter or digit, e.g. `order-api` or `l3-upsert`. The validator rejects anything else, because ids end up in the chart's HTML and URL.
- `streams` (optional): named channels through a shared box such as a broker, declared once for the whole chart. `file`/`lines` point at where the channel is configured (a topic, subscription, queue or event name) and `match` is that name exactly as written there; the validator checks it sits inside those lines at the mapped commit. Tag each edge that carries the channel with `"stream": "<id>"`. Each stream gets its own shade of its edges' kind colour (the second of a kind is dashed), hovering one lights the whole stream and shows it in the side panel, and tracing through a box follows the stream it arrived by. Give a stream's edges one kind; an edge carries at most one stream.
- Colors everywhere are palette names, never hex: `flow` green, `acc` yellow, `ko` red, `t1` blue, `t2` purple, `t3` pink, `hi` grey-blue, `dim` muted.

## Map view (levels 1-3)

```json
{
  "type": "map", "level": 1,
  "title": "short title", "subtitle": "one line",
  "parent": null,
  "groups": [ { "id": "svc", "label": "Swimlane title", "sub": "short mono subtitle", "color": "flow" } ],
  "nodes": [ {
    "id": "core", "label": "Display name", "sub": "short mono subtitle",
    "shape": "hub", "group": "svc", "col": 2, "row": 0,
    "opens": "comp",
    "file": "src/Core.java", "lines": "10-120",
    "summary": "1-2 sentences shown in the side panel",
    "members": [ { "name": "placeOrder()", "opens": "fn-place-order" } ]
  } ],
  "edges": [ { "from": "user", "to": "core", "label": "place order", "kind": "http" } ],
  "flows": [ { "id": "place", "name": "Place an order", "description": "one line",
               "steps": [ { "edge": 0, "note": "one sentence about this hop",
                            "explain": "optional: 1-3 sentences on what happens here and how" } ] } ]
}
```

Edge fields: `from`, `to`, `kind` are required; `label`, `summary` (one sentence shown when the line is hovered), `stream` and `evidence` are optional.

`evidence` proves an edge from the code: `{"file": "src/orders/api.py", "lines": "14", "match": "from .service import place_order"}`. `match` is text copied exactly from one of those lines (the import, call, HTTP route, SQL, publish or subscribe that makes the edge true), and the validator checks it is there at the mapped commit. Give evidence to every edge between two parts of the repo (`box`, `class` and `hub` nodes on level 2 and below); without it the validator warns `edge-unproven`. For edges to actors, stores and external systems, give evidence too whenever a line of code shows the connection (a client constructor, a connection string, a route handler). Readers see it when they hover the line, with a link to the code.

Node fields: `id`, `label`, `shape`, `group`, `col`, `row` are required; the rest optional. `icon` (optional) names a cloud service or product as a Diagrams node, e.g. `"icon": "aws.storage.S3"`, so the map shows its logo and the Diagrams export uses it (references/cloud.md). `file` may be a folder ending in `/` ("config/", "data/") when a box stands for a set of files, such as a folder of presets or several similar scripts; leave out `lines` then. The validator checks the folder exists, and coverage counts everything under it.

`focus: true` marks a box as one of the 1-2 parts that matter most on its map: it takes the theme's accent colour while everything else stays quiet. More than 2 per map and nothing stands out (the validator warns).

Optional reader fields on levels 1-2: `why`, one sentence on why this part matters to the product or the business ("Every login depends on this check"), shown under the summary; and `tags`, short labels such as `ai`, `data`, `security`, `user-facing`, shown in the side panel. Tag every part that calls a model, builds prompts, retrieves context, runs evals or guards model output with `ai`: it gets an AI badge on the map.

### Text limits

The renderer wraps or cuts text that doesn't fit; the full text still shows in the side panel. The validator warns past these:

| text | max chars |
|---|---|
| box / store / external / actor `label` | 19 |
| their `sub` | 46 (wraps onto two lines of 24) |
| class `label` | 24 |
| member `name` | 27 |
| hub `sub` | 14 (hub labels wrap; a longer sub wraps onto two smaller lines inside the ring and is cut if it still does not fit) |
| edge `label` | 40 (a label that fits its arrow on one line always shows; a longer one wraps and shows on hover) |

| shape | use for |
|---|---|
| `hub` | a module you drill into from level 1 (glowing circle) |
| `box` | a component or package |
| `actor` | a person or role |
| `store` | database, cache, bucket, file store |
| `external` | a system outside the repo |
| `class` | a class/file at level 3, with 3-6 `members` |

### Layout rules (the validator enforces the hard ones)

- Grid is about 7 columns × 5 rows (`col` 0-6, `row` 0-4). The canvas is wide, so prefer columns over rows.
- One node per cell.
- A group's swimlane is the bounding rectangle of its nodes, so each group's nodes must form a contiguous block and no other group's node may sit inside that rectangle.
- Put sources on the left and sinks on the right so most edges run left-to-right or top-to-bottom.
- Edges are drawn as right-angle routes between node sides and detour around nodes in their way. Columns have a fixed width; empty rows collapse. So a node with many edges reads best with its neighbours fanned out in one column beside it (a vertical fan), and two nodes that talk a lot belong in adjacent columns of the same row.
- Keep each map to roughly 12-22 nodes and 25 edges or fewer. Above that the routing tangles; drop weak edges or split the map into two views.
- `flows[].steps[].edge` is a 0-based index into that view's `edges`. Level 1 and 2 maps need 1-3 flows; level 3 maps may have them.
- Every `opens` and `parent` must name a view that exists.

## Detail view (level 4: one function or method)

```json
{
  "type": "detail", "level": 4,
  "title": "OrderService.placeOrder()",
  "parent": "orders-classes",
  "file": "src/orders/OrderService.java", "lines": "42-88",
  "signature": "public Order placeOrder(Cart cart)",
  "summary": "2-4 sentences: what it does, how, and why it matters",
  "steps": [ "validates the cart", "prices each line", "saves the order", "publishes OrderPlaced" ],
  "calledBy": [ { "label": "OrderController.create()", "opens": "fn-create" } ],
  "calls":    [ { "label": "OrderRepository.save()" } ]
}
```

- `lines` is `"42"` or `"42-88"`, 1-based and inclusive, from the first decorator or annotation line to the end of the body.
- `parent` is the level 3 view that owns the function's code, even when other views also link to it.
- `calledBy` / `calls` list the real callers and callees. Name them `Class.method()` or `function()`: the validator warns if a callee's name is not in this function's lines, or if a linked caller's lines never mention this function. When the call doesn't name the function (PyTorch's `model(x)` runs `forward`, `obj()` runs `__call__`, a decorator or callback), add `match` with the call-site text exactly as written, e.g. `{ "label": "GPT.forward()", "match": "model(X, Y)" }`; the validator then checks that text instead of the name. Give `opens` to those that have a view; the rest stay plain labels.
