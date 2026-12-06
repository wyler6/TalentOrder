# Talent Order

Shows a panel on the right of the talent window with your planned talent order. As you click talents, the matching entries are crossed off (clicks count right away, before you press Apply Changes).

- Each row: level range, talent name, target rank (`target/max`), tree and row,col.
- Done rows are grey with a strike-through and a check mark. The next talent to take is green with an arrow, and shows "(have N)" if you already have some ranks. A red "?" means the talent was not found in your tree.
- Plans exist for Mage (Frost) and Paladin (Retribution, Holy). Classes without a plan show no panel.
- The plan is chosen per spec group: a manual choice wins, otherwise the plan that best matches your points, otherwise the class default.

## Commands

`/talentorder` or `/torder`

- (no argument) or `toggle`: show or hide the panel
- `next`: switch to the next plan for your class (same as the Plan button in the panel header)
- `list`: print your class's plans in cycle order, marking the current and the custom ones
- `import`: open the import window (same as the Import button in the panel header)
- `export`: open the export window for the plan shown (same as the Export button)
- `delete`: delete the plan shown, after a confirmation (imported plans only)
- `debug`: print class, spec group, plan and each step's talent rank

## Importing and sharing plans

Use `/torder import` or the Import button in the panel header. Paste a plan, check the name, press Import. The plan is saved for your whole account, shown right away, and added to the Plan button's cycle. Importing a plan with the same name as one you already imported (same class) replaces it. Use `/torder delete` to remove an imported plan.

You can paste either of two formats.

**Text list**, one talent per line. The number is the cumulative rank you want after that line. A talent with no number is one rank above its previous line (or rank 1). Several lines for the same talent in a row become one step, so a per-point list works too. Level numbers are ignored (levels are computed: the first point is level 10, one per point). Blank lines and lines starting with `#`, `--` or `//` are skipped.

```
# Frost leveling
10-14: Improved Frostbolt 5/5
Level 11 Precision (2)
- Ice Lance
1. Frostbite x3
Winter's Chill = 5
Precision
```

Accepted rank styles: `5`, `x5`, `(5)`, `5/5`, `(5/5)`, `[5/5]`, `= 5`, `: 5`. Bullets (`-`, `*`) and level markers (`Level 12`, `12-14:`, `3.`) in front are fine. Names are matched without regard to case, and an unknown name gets a "did you mean" hint. Names are checked against your class's talents when the talent data is available.

**Share string**, one line starting with `TO1:`: `TO1:MAGE:Plan name:Ice Lance=1;Shatter=3`. It carries the class, the name and the talents with their cumulative ranks. A string for another class is accepted and saved too (for your alts, it shows on that class's characters), but its talent names are not checked.

To share or back up a plan, use `/torder export` (or the Export button), pick Share string or Text list, and press Ctrl+C (the text is already selected). Built-in plans can be exported too: export one as a text list, edit it, and import it under a new name.

Imported plans are saved in the account-wide saved variables (`TalentOrderDB.custom`). Which plan each character shows per spec group is saved per character.

## Adding a plan

Importing (above) is the easy way and needs no file edits. To add a built-in plan instead:

Edit `Plans.lua`. Add an entry to `ns.Plans` with `class` (e.g. `"MAGE"`), `display` and `steps`. Each step is `{ talent name, cumulative target rank, tree, row, col }`; the talent name must match the in-game name exactly. Level ranges are computed (the first point is level 10). Then add the plan key to `ns.PlanOrder[class]` and set the class default in `ns.DefaultPlan[class]` (group 1, group 2).
