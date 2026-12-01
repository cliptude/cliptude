"""get_skill (Cliptude's agent skills, served live) and intake (one round of questions before a video).

The descriptions stay short and fixed: a changed description makes claude.ai ask the user to approve the
connector again, so what changes lives in the skill text and the server's answers, not here.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Annotated, Any

from mcp.types import ToolAnnotations
from pydantic import Field


def register_agent_tools(mcp: Any, client: Callable[[], Any], err: Callable[[Exception], dict[str, Any]]) -> None:
    @mcp.tool(title="Get skill", annotations=ToolAnnotations(read_only_hint=True, open_world_hint=False))
    def get_skill(
        name: Annotated[str | None, Field(description="cliptude, cliptude-plan or cliptude-script; omit to list them")] = None,
        section: Annotated[str | None, Field(description="Only this section (a heading from the list)")] = None,
        offset: Annotated[int, Field(ge=0, description="Continue a long skill from next_offset")] = 0,
    ) -> dict[str, Any]:
        """The current version of a Cliptude skill (how to plan, script and make videos with these tools). Read it before you start, even if you have a copy installed: it is updated as Cliptude changes. Long skills come in parts: call again with offset=next_offset until it is null."""
        try:
            return client().get_skill(name, section=section, offset=offset)
        except Exception as exc:
            return err(exc)

    @mcp.tool(title="Intake", annotations=ToolAnnotations(read_only_hint=True, open_world_hint=False))
    def intake(
        request: Annotated[str, Field(max_length=4000, description="The user's request, in their own words")],
        topic: Annotated[str | None, Field(description="The topic or title, if the user gave one")] = None,
        script: Annotated[str | None, Field(description="The user's finished script, if they pasted one")] = None,
        has_voiceover: Annotated[bool | None, Field(description="True when the user gave a voiceover recording")] = None,
        template_id: Annotated[str | None, Field(description="A template the user picked")] = None,
        duration: Annotated[str | None, Field(description="A length bucket the user asked for, e.g. 8-10")] = None,
        look: Annotated[str | None, Field(description="A Look slug the user asked for")] = None,
        captions: Annotated[bool | None, Field(description="Only if the user said")] = None,
        thumbnail_reference_url: Annotated[str | None, Field(description="A YouTube link whose thumbnail style the user wants")] = None,
        thumbnail_prompt: Annotated[str | None, Field(description="The user's thumbnail brief")] = None,
        brand_kit_id: Annotated[int | None, Field(description="The channel's brand kit, if the user named it")] = None,
    ) -> dict[str, Any]:
        """Call first for any new video. Free, creates nothing. Returns what is already decided (locked, with locked_summary to state in one sentence), the few questions still open (ask: put them all to the user in ONE message), an intake_id for create_job / create_plan_job, and next (what to do)."""
        body = {k: v for k, v in {
            "request": request, "topic": topic, "script": script, "has_voiceover": has_voiceover,
            "template_id": template_id, "duration": duration, "look": look, "captions": captions,
            "thumbnail_reference_url": thumbnail_reference_url, "thumbnail_prompt": thumbnail_prompt,
            "brand_kit_id": brand_kit_id,
        }.items() if v is not None}
        try:
            return client().intake(body)
        except Exception as exc:
            return err(exc)
