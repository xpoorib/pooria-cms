"""Component registry for the page builder.

Each component declares a ``kind`` (layout vs widget), a name, an allowlisted
set of prop names with their value types, and whether it may contain children.

The registry is populated at startup with the built-in components and is the
extension point where plugins/themes can register additional widgets.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal

from app.core.logging import get_logger

logger = get_logger("app.page_builder.registry")

ComponentKind = Literal["layout", "widget"]


@dataclass
class PropDef:
    name: str
    type: str  # "string" | "text" | "url" | "image" | "boolean" | "number" | "select"
    required: bool = False
    default: Any = None
    options: list[str] = field(default_factory=list)
    max_length: int = 5000


@dataclass
class ComponentDef:
    type: str
    kind: ComponentKind
    label: str
    description: str = ""
    props: list[PropDef] = field(default_factory=list)
    can_have_children: bool = False
    is_container: bool = False


class ComponentRegistry:
    """Registry of builder components."""

    def __init__(self) -> None:
        self._components: dict[str, ComponentDef] = {}

    def register(self, comp: ComponentDef) -> None:
        if comp.type in self._components:
            logger.warning("Overwriting registered component %r", comp.type)
        self._components[comp.type] = comp

    def get(self, type: str) -> ComponentDef | None:
        return self._components.get(type)

    def has(self, type: str) -> bool:
        return type in self._components

    def all(self) -> list[ComponentDef]:
        return list(self._components.values())

    def validate_props(self, type: str, props: dict[str, Any]) -> dict[str, Any]:
        """Validate and coerce props against the component definition.

        Unknown props are dropped; missing required props raise ValueError.
        """
        comp = self.get(type)
        if comp is None:
            raise ValueError(f"Unknown component type {type!r}")
        result: dict[str, Any] = {}
        allowed = {p.name: p for p in comp.props}
        for name, value in props.items():
            if name not in allowed:
                continue  # silently drop unknown props
            result[name] = self._coerce(allowed[name], value)
        for name, pdef in allowed.items():
            if name not in result:
                if pdef.required:
                    raise ValueError(f"Missing required prop {name!r} for {type!r}")
                result[name] = pdef.default
        return result

    @staticmethod
    def _coerce(pdef: PropDef, value: Any) -> Any:
        if pdef.type == "boolean":
            return bool(value)
        if pdef.type == "number":
            try:
                return int(value)
            except (TypeError, ValueError):
                return pdef.default
        if pdef.type == "select" and pdef.options:
            sval = str(value)
            return sval if sval in pdef.options else pdef.default
        # string / text / url / image -> string, length-bounded
        sval = "" if value is None else str(value)
        return sval[: pdef.max_length]

    def clear(self) -> None:
        self._components.clear()


# ---------------------------------------------------------------------------
# Built-in components
# ---------------------------------------------------------------------------


def build_default_registry() -> ComponentRegistry:
    """Build a registry seeded with the built-in components."""
    reg = ComponentRegistry()
    reg.register(
        ComponentDef(
            type="section",
            kind="layout",
            label="Section",
            description="A full-width horizontal section.",
            props=[
                PropDef("boxed", "boolean", default=True),
                PropDef("class_name", "string", max_length=80),
            ],
            can_have_children=True,
            is_container=True,
        )
    )
    reg.register(
        ComponentDef(
            type="container",
            kind="layout",
            label="Container",
            description="A centered content container.",
            props=[PropDef("max_width", "string", default="1200px")],
            can_have_children=True,
            is_container=True,
        )
    )
    reg.register(
        ComponentDef(
            type="row",
            kind="layout",
            label="Row",
            description="A flex row of columns.",
            props=[
                PropDef("gap", "string", default="16px"),
                PropDef(
                    "align",
                    "select",
                    options=["start", "center", "end", "stretch"],
                    default="stretch",
                ),
            ],
            can_have_children=True,
            is_container=True,
        )
    )
    reg.register(
        ComponentDef(
            type="column",
            kind="layout",
            label="Column",
            description="A column inside a row.",
            props=[
                PropDef(
                    "width",
                    "select",
                    options=["auto", "1", "1/2", "1/3", "2/3", "1/4"],
                    default="auto",
                )
            ],
            can_have_children=True,
            is_container=True,
        )
    )
    reg.register(
        ComponentDef(
            type="heading",
            kind="widget",
            label="Heading",
            description="A section heading.",
            props=[
                PropDef("text", "string", required=True, max_length=300),
                PropDef("level", "select", options=["h1", "h2", "h3", "h4"], default="h2"),
            ],
        )
    )
    reg.register(
        ComponentDef(
            type="text",
            kind="widget",
            label="Text",
            description="A paragraph of text.",
            props=[PropDef("text", "text", required=True)],
        )
    )
    reg.register(
        ComponentDef(
            type="button",
            kind="widget",
            label="Button",
            description="A call-to-action button.",
            props=[
                PropDef("label", "string", required=True, max_length=120),
                PropDef("url", "url", default="#"),
                PropDef(
                    "variant",
                    "select",
                    options=["primary", "secondary", "ghost"],
                    default="primary",
                ),
            ],
        )
    )
    reg.register(
        ComponentDef(
            type="image",
            kind="widget",
            label="Image",
            description="A responsive image.",
            props=[
                PropDef("src", "image", required=True),
                PropDef("alt", "string", max_length=255, default=""),
                PropDef("caption", "string", max_length=255),
            ],
        )
    )
    reg.register(
        ComponentDef(
            type="spacer",
            kind="widget",
            label="Spacer",
            description="Vertical spacing.",
            props=[PropDef("height", "string", default="24px")],
        )
    )
    reg.register(
        ComponentDef(
            type="html",
            kind="widget",
            label="Custom HTML",
            description="Sanitized HTML (text-only by default; raw HTML stripped).",
            props=[PropDef("content", "text")],
        )
    )
    return reg


# Process-wide default registry.
_default_registry: ComponentRegistry | None = None


def get_default_registry() -> ComponentRegistry:
    global _default_registry
    if _default_registry is None:
        _default_registry = build_default_registry()
    return _default_registry
