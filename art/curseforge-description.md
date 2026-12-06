# Talent Order

Talent Order adds a panel to the right of the talent window. The panel lists your planned talent order level by level and crosses each talent off as you pick it.

## Features
- **The whole plan at a glance:** each row shows the level range, talent name, target rank, tree and position.
- **Live tracking:** a talent is crossed off as soon as you click it, before you press Apply Changes.
- **Next talent highlighted:** the next talent to take is gold with an arrow and shows how many ranks you already have.
- **Works with both specs:** each spec group gets its own plan. A plan you choose yourself always wins. Otherwise the addon picks the plan that best matches your points, then the class default.
- **Lightweight:** no libraries and no setup.

## Included plans
- Mage: Frost
- Paladin: Retribution, Holy

Other classes show no panel for now.

## Commands
`/talentorder` or `/torder`
- `/torder` or `/torder toggle`: show or hide the panel
- `/torder next`: switch to the next plan for your class (same as the Plan button in the panel header)
- `/torder debug`: print your class, spec group, plan and talent ranks

## Adding your own plan
Plans live in `Plans.lua`. The README included with the addon explains the format.
