# Talent Order

Talent Order adds a panel to the right of the talent window. The panel lists your planned talent order level by level and crosses each talent off as you pick it.

## Features
- **The whole plan at a glance:** each row shows the level range, talent name, target rank, tree and position.
- **Live tracking:** a talent is crossed off as soon as you click it, before you press Apply Changes.
- **Next talent highlighted:** the next talent to take is green with an arrow and shows how many ranks you already have.
- **Works with both specs:** each spec group gets its own plan. A plan you choose yourself always wins. Otherwise the addon picks the plan that best matches your points, then the class default.
- **Import and share plans:** paste a talent list or a TalentOrder share string to add your own plan (any class), or export any plan to send to a friend. Imported plans are saved for your whole account.
- **Lightweight:** no libraries and no setup.

## Included plans
- Mage: Frost
- Paladin: Retribution, Holy

Other classes show no panel for now.

## Commands
`/talentorder` or `/torder`
- `/torder` or `/torder toggle`: show or hide the panel
- `/torder next`: switch to the next plan for your class (same as the Plan button in the panel header)
- `/torder import` / `/torder export`: open the import or export window (also the Import and Export buttons in the panel header)
- `/torder list`: list your class's plans
- `/torder delete`: delete the plan shown (imported plans only)
- `/torder debug`: print your class, spec group, plan and talent ranks

## Adding your own plan
The easy way is `/torder import`: paste a talent list or a share string. The README included with the addon explains both formats. Built-in plans live in `Plans.lua`.
