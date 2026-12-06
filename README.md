# Talent Order

Shows a panel on the right of the talent window with your planned talent order. As you click talents, the matching entries are crossed off (clicks count right away, before you press Apply Changes).

- Each row: level range, talent name, target rank (`target/max`), tree and row,col.
- Done rows are grey with a strike-through and a check mark. The next talent to take is gold with an arrow, and shows "(have N)" if you already have some ranks. A red "?" means the talent was not found in your tree.
- Plans exist for Mage (Frost) and Paladin (Retribution, Holy). Classes without a plan show no panel.
- The plan is chosen per spec group: a manual choice wins, otherwise the plan that best matches your points, otherwise the class default.

## Commands

`/talentorder` or `/torder`

- (no argument) or `toggle`: show or hide the panel
- `next`: switch to the next plan for your class (same as the Plan button in the panel header)
- `debug`: print class, spec group, plan and each step's talent rank

## Adding a plan

Edit `Plans.lua`. Add an entry to `ns.Plans` with `class` (e.g. `"MAGE"`), `display` and `steps`. Each step is `{ talent name, cumulative target rank, tree, row, col }`; the talent name must match the in-game name exactly. Level ranges are computed (the first point is level 10). Then add the plan key to `ns.PlanOrder[class]` and set the class default in `ns.DefaultPlan[class]` (group 1, group 2).
