# Logo prompt

The ChatGPT image prompt used for `art/logo.png`, kept so the art can be
regenerated or restyled later.

## Prompt

```
Create a square 1:1 logo for a World of Warcraft-style addon called "TalentOrder". In the center, show an aged parchment checklist with four short rows. The top two rows are crossed off with gold check marks, and the third row has a glowing gold arrow pointing at it to show it's next. Behind the parchment, add a faint talent tree: round glowing nodes joined by thin lines, a few lit gold and the rest dim. Put the word "TalentOrder" in a bold fantasy serif font in gold along the bottom, spelled exactly like that as one word. The style should look like a hand-painted fantasy game icon with a beveled dark bronze frame, warm gold and parchment colors on a deep blue-purple background, and soft rim lighting. Keep it simple and high-contrast so it still reads when shrunk to a small icon. Don't include any people, real game logos, or other text.
```

## Derived files

`pwsh tools/gen_icons.ps1` generates these from `logo.png`.

| File | Size | Purpose |
| --- | --- | --- |
| `logo.png` | 1254x1254 | source art, never shipped |
| `curseforge-logo-400.png` | 400x400 | CurseForge project avatar, uploaded on the website |
| `../Media/icon.tga` | 64x64 | in-game icon, referenced by `## IconTexture` in the .toc |
