# Talent Order

Talent Order adds a panel to the right of the talent window. It lists your planned talent order level by level, shows the talent to pick next in green, and crosses each talent off as you pick it.

## Features
- **The whole plan at a glance:** each row shows the level range, talent name, target rank, tree and position.
- **Live tracking:** a talent is crossed off as soon as you click it, before you press Apply Changes.
- **Next talent highlighted:** the next talent to take is green with an arrow and shows how many ranks you already have.
- **Bring your own plan:** paste a talent order from a leveling guide, or a share string from a friend. Export a plan to share it. Plans are saved for your whole account and work for every class.
- **Works with both specs:** each spec group gets its own plan. A plan you choose yourself always wins. Otherwise the addon picks the plan that best matches your points, then your first plan.
- **Lightweight:** no libraries.

## Getting started
The addon ships with no plans. Open your talent window: until your class has a plan, the panel shows an Import prompt. Click **Import** (or type `/torder import`), paste your talent order, check the name and press Import.

Paste a list with one talent per line. The number is the total rank you want after that line. Level numbers are ignored, so most guide formats work as they are:

```
10-14: Improved Frostbolt 5/5
Precision (2)
Ice Lance
Frostbite x3
```

Or paste a share string from a friend: one line starting with `TO1:`. Typos are caught before saving, with a "did you mean" hint.

## Commands
`/talentorder` or `/torder`
- `/torder` or `/torder toggle`: show or hide the panel
- `/torder import` / `/torder export`: open the import or export window (also the Import and Export buttons in the panel header)
- `/torder next`: switch to the next plan for your class (same as the Plan button in the panel header)
- `/torder list`: list your class's plans
- `/torder delete`: delete the plan shown (type it twice within 10 seconds to confirm)
- `/torder debug`: print your class, spec group, plan and talent ranks
