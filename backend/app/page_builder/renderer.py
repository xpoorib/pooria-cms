"""Safe HTML renderer for page builder documents.

The renderer walks the validated node tree and emits HTML. It is the *only*
path that turns builder data into markup, and it is strictly allowlisted:

* Text content is HTML-escaped (never interpreted as markup).
* Attributes are limited to a known, safe set per element.
* Inline styles are produced by :class:`NodeStyle.to_css`, which rejects
  control characters.
* The ``html`` component is rendered as *escaped text*, never raw HTML, unless
  an explicit safe-mode flag is passed (used only by trusted system templates).

This guarantees that untrusted page data cannot inject scripts.
"""

from __future__ import annotations

from html import escape

from app.core.hooks import HookRegistry
from app.core.logging import get_logger
from app.page_builder.registry import ComponentRegistry, get_default_registry
from app.page_builder.schema import Node, PageDocumentSchema

logger = get_logger("app.page_builder.renderer")

# Per-component allowed attributes (beyond style/class/id).
_ALLOWED_ATTRS: dict[str, set[str]] = {
    "image": {"src", "alt", "loading"},
    "button": {"href"},
    "heading": {},
    "text": {},
    "spacer": {},
    "html": {},
}

_LAYOUT_TAGS = {
    "section": "section",
    "container": "div",
    "row": "div",
    "column": "div",
}


def _esc(value: str) -> str:
    return escape(str(value), quote=True)


def _attr(name: str, value: str) -> str:
    return f' {name}="{_esc(value)}"'


def _column_width_class(width: str) -> str:
    mapping = {
        "1": "pb-col-1",
        "1/2": "pb-col-half",
        "1/3": "pb-col-third",
        "2/3": "pb-col-twothird",
        "1/4": "pb-col-quarter",
        "auto": "pb-col-auto",
    }
    return mapping.get(width, "pb-col-auto")


class PageRenderer:
    """Render a :class:`PageDocumentSchema` to safe HTML."""

    def __init__(
        self,
        registry: ComponentRegistry | None = None,
        hooks: HookRegistry | None = None,
    ) -> None:
        self.registry = registry or get_default_registry()
        self.hooks = hooks

    def render(self, document: PageDocumentSchema) -> str:
        parts = ['<div class="pb-page">']
        for node in document.nodes:
            parts.append(self._render_node(node))
        parts.append("</div>")
        html = "\n".join(parts)
        if self.hooks is not None:
            html = self.hooks.apply("page_builder.render", html)
        return html

    def _render_node(self, node: Node) -> str:
        if not self.registry.has(node.type):
            # Unknown node -> render nothing but log (defensive).
            logger.warning("Skipping unknown builder node type %r", node.type)
            return ""

        comp = self.registry.get(node.type)
        # Defensive: never let bad/missing props crash a render of untrusted
        # data. Skip the node (log) instead.
        try:
            props = self.registry.validate_props(node.type, node.props)
        except ValueError as exc:
            logger.warning("Skipping builder node %r with invalid props: %s", node.type, exc)
            return ""
        style_css = node.style.to_css()

        if comp is not None and comp.kind == "layout":
            return self._render_layout(node, props, style_css)
        return self._render_widget(node, props, style_css)

    def _render_layout(self, node: Node, props: dict, style_css: str) -> str:
        tag = _LAYOUT_TAGS.get(node.type, "div")
        classes = [f"pb-{node.type}"]
        if node.type == "column":
            classes.append(_column_width_class(props.get("width", "auto")))
        if node.type == "section" and not props.get("boxed", True):
            classes.append("pb-fullwidth")
        cls = " ".join(classes)

        attrs = [f'class="{_esc(cls)}"', f'id="{_esc(node.id)}"']
        if style_css:
            attrs.append(f'style="{_esc(style_css)}"')

        inner = "".join(self._render_node(c) for c in node.children)
        return f"<{tag} {' '.join(attrs)}>{inner}</{tag}>"

    def _render_widget(self, node: Node, props: dict, style_css: str) -> str:
        wrapper_attrs = [f'class="pb-widget pb-{node.type}"', f'id="{_esc(node.id)}"']
        if style_css:
            wrapper_attrs.append(f'style="{_esc(style_css)}"')
        wrapper = f"<div {' '.join(wrapper_attrs)}>"
        body = self._widget_body(node.type, props)
        return f"{wrapper}{body}</div>"

    def _widget_body(self, type: str, props: dict) -> str:
        if type == "heading":
            level = props.get("level", "h2")
            tag = level if level in {"h1", "h2", "h3", "h4"} else "h2"
            return f"<{tag}>{_esc(props.get('text', ''))}</{tag}>"
        if type == "text":
            paragraphs = _split_paragraphs(props.get("text", ""))
            return "".join(f"<p>{_esc(p)}</p>" for p in paragraphs)
        if type == "button":
            href = props.get("url", "#") or "#"
            variant = props.get("variant", "primary")
            # Restrict to http(s) and relative URLs; block javascript: etc.
            safe_href = _safe_url(href)
            return (
                f'<a class="pb-button pb-button-{variant}" href="{_esc(safe_href)}">'
                f"{_esc(props.get('label', ''))}</a>"
            )
        if type == "image":
            src = _safe_url(props.get("src", ""))
            alt = props.get("alt", "")
            caption = props.get("caption")
            img = f'<img src="{_esc(src)}" alt="{_esc(alt)}" loading="lazy" />'
            if caption:
                return f"<figure>{img}<figcaption>{_esc(caption)}</figcaption></figure>"
            return img
        if type == "spacer":
            height = props.get("height", "24px")
            return f'<div class="pb-spacer" style="height:{_esc(height)}"></div>'
        if type == "html":
            # NEVER raw HTML from page data: escape it. This is a hard security
            # boundary. Trusted system templates bypass the builder entirely.
            return _esc(props.get("content", ""))
        return ""


def _split_paragraphs(text: str) -> list[str]:
    return [p for p in str(text).split("\n\n") if p.strip()]


def _safe_url(url: str) -> str:
    """Allow only http(s), protocol-relative, root-relative, and anchor URLs."""
    if not url:
        return ""
    stripped = url.strip()
    low = stripped.lower()
    if low.startswith(("http://", "https://", "/", "#", "mailto:")):
        return stripped
    if low.startswith("//"):
        return stripped
    # Reject anything else (javascript:, data:, file:, etc.)
    return ""


def render_document(document: PageDocumentSchema | dict) -> str:
    """Convenience: validate (if needed) and render a document."""
    if isinstance(document, dict):
        from app.page_builder.schema import validate_document

        document = validate_document(document)
    return PageRenderer().render(document)
