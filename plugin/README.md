# Cliptude plugin for Claude

This plugin bundles the Cliptude connector (`https://mcp.cliptude.com/directory/mcp`) with one skill, **cliptude**:
review, edit and export the videos on your Cliptude account from Claude.

- **Review** a video scene by scene: contact sheets of every picture, clip and graphic with the narration under each.
- **Edit** the timeline exactly: cut, move or trim items, fix the words on a graphic, swap in your own footage, photos
  or music, change transitions, turn captions on and restyle them, set the background, show your logo, add a sound
  effect from the catalog. Every edit is saved as a version you can restore.
- **Export** a new MP4 and get its publish kit: thumbnails, title ideas, YouTube description, chapters and tags.
- **Cut 9:16 clips** from a finished video.
- **Organise** your media library and your channels' brand kits.

Install it from the Claude directory, connect Cliptude on the plugin's Connectors tab and sign in with your Cliptude
account. Editing is free. The first export of each project is free; a later export costs credits and is shown to you
for approval first.

**Data the plugin sends.** The skill runs in Claude and sends nothing itself. The connector sends Cliptude what you ask
it to work with: which video to open, timeline changes, and any pictures, clips or audio you add to your library.
Cliptude stores these with your account. Sign-in uses OAuth on cliptude.com; the plugin holds no API keys. See the
[privacy policy](https://cliptude.com/privacy/) and [terms](https://cliptude.com/terms/).

The CLI and the self-hosted MCP server live in the [repository root](https://github.com/cliptude/cliptude).
