# Page Builder

The visual page builder stores a page's structure as a **validated, versioned
JSON document** and renders it to HTML through a single, allowlisted renderer.

## Document schema

```json
{
  "version": 1,
  "nodes": [
    {
      "id": "sec1",
      "type": "section",
      "props": { "boxed": true },
      "style": { "background_color": "#fff", "padding": "24px" },
      "responsive": {},
      "children": [
        { "id": "h1", "type": "heading", "props": { "text": "Welcome", "level": "h1" } },
        { "id": "b1", "type": "button", "props": { "label": "Start", "url": "/start", "variant": "primary" } }
      ]
    }
  ],
  "global_styles": {}
}
```

- Every node has a unique `id`, a `type` registered in the component registry,
  validated `props`, an allowlisted `style`, and `children` (for layout nodes).
- The schema is enforced by Pydantic (`extra="forbid"`); unknown fields are
  rejected at save time.

## Components

Built-in layout nodes: `section`, `container`, `row`, `column`.
Built-in widgets: `heading`, `text`, `button`, `image`, `spacer`, `html`.

Each component declares its prop types (`string`, `text`, `url`, `image`,
`boolean`, `number`, `select`) with defaults and required flags. List them via
`GET /api/v1/page-builder/components`. Plugins/themes can register additional
components through the registry at startup.

## Rendering & security

`POST /api/v1/page-builder/render` accepts a document and returns safe HTML.
The renderer (`app.page_builder.renderer`):

- HTML-escapes **all** text content and the `html` widget's content.
- Emits only allowlisted attributes per element.
- Produces inline styles via `NodeStyle.to_css`, rejecting values that contain
  `; ! } { < >`.
- Allows only `http(s)`, `mailto:`, root-relative, and anchor URLs; blocks
  `javascript:`, `data:`, `file:`.
- Skips unknown node types and nodes with invalid props rather than crashing.

There is **no** code path that interprets raw HTML/JS from page data.

## API

- `GET /api/v1/page-builder/components` — list registered components.
- `GET /api/v1/page-builder/documents/{content_id}` — load a page's document.
- `PUT /api/v1/page-builder/documents/{content_id}` — save (increments version).
- `POST /api/v1/page-builder/render` — render a document to HTML (preview).
