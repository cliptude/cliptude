"""MCP element tools: save_character, list_characters, delete_character (free). A saved character, prop or location
is reference pictures and a description reused by generate_image, edit_image, generate_video and short_drama
(character_id, or several as element_ids); create_character_sheet makes a character's pictures. The server is
videos/characters.py."""

from __future__ import annotations

from collections.abc import Callable
from typing import Annotated, Any

from mcp.types import ToolAnnotations
from pydantic import Field


def register_character_tools(mcp: Any, client: Callable[[], Any], err: Callable[[Exception], dict[str, Any]]) -> None:
    def _call(method: str, path: str, body: dict[str, Any] | None = None) -> dict[str, Any]:
        try:
            if body is None:
                return client().request(method, path)
            return client().request(method, path, json_body={k: v for k, v in body.items() if v is not None})
        except Exception as exc:
            return err(exc)

    @mcp.tool(title="Save character, prop or location", annotations=ToolAnnotations(read_only_hint=False, destructive_hint=False,
                                                                   open_world_hint=True))
    def save_character(
        name: Annotated[str, Field(min_length=1, max_length=80)],
        image_urls: Annotated[list[str], Field(description="1-4 public https pictures, the face/front first (a person: only yourself, someone who agreed, or an invented character)")],
        description: Annotated[str | None, Field(max_length=2000, description="Look and personality (or the object's / place's look), added to every prompt")] = None,
        gender: Annotated[str | None, Field(description="male or female (detected from the first picture otherwise)")] = None,
        kind: Annotated[str | None, Field(description="character (default: a person, mascot, creature), prop (an object) or location (a place)")] = None,
    ) -> dict[str, Any]:
        """Save a character, a prop or a location to reuse by id across images, videos and drama episodes (character_id, or several together as element_ids). Products for ads: save_product. Free."""
        return _call("POST", "/api/v1/characters", {"name": name, "image_urls": image_urls,
                                                    "description": description, "gender": gender, "kind": kind})

    @mcp.tool(title="List characters", annotations=ToolAnnotations(read_only_hint=True, open_world_hint=False))
    def list_characters(
        kind: Annotated[str | None, Field(description="Only character, prop or location")] = None,
    ) -> dict[str, Any]:
        """The user's saved characters, props and locations (id, kind, name, pictures) for character_id / element_ids."""
        return _call("GET", "/api/v1/characters" + (f"?kind={kind}" if kind in ("character", "prop", "location") else ""))

    @mcp.tool(title="Delete character", annotations=ToolAnnotations(read_only_hint=False, destructive_hint=True,
                                                                     open_world_hint=False))
    def delete_character(
        character_id: Annotated[str, Field(min_length=8)],
    ) -> dict[str, Any]:
        """Delete a saved character, prop or location (media already made with it stays). Only when the user asks."""
        return _call("DELETE", f"/api/v1/characters/{character_id}")
