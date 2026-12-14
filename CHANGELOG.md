# Changelog

## 1.3.0
- When no plan matches a spec's talents (5 or more points spent, fewer than half on any plan's talents), the panel now says "No plan for this spec" instead of showing a plan that does not fit.
- Import while that tab is open saves the plan for that spec, and Plan > can assign one of your plans to it, even if you only have one plan.
- When two plans match equally well, the first of them is now chosen.

## 1.2.2
- Fixed /ginvite and accepting guild invites being blocked while the addon was loaded.
- The addon no longer replaces Blizzard's slash command table.
- `/torder delete` now asks you to type it again within 10 seconds instead of showing a Blizzard popup.

## 1.2.1
- On screens too narrow for the panel beside the talent window, the panel moves to the left side, or shrinks to fit, instead of covering the window.
- The panel now draws above the minimap and other frames.

## 1.2.0
- The plans that shipped with the addon were removed. Every plan is now imported: paste a talent list from a guide, or a share string.
- The panel shows an Import prompt until your class has a plan, and the commands say so when there is nothing to export, delete or list.
- Plan choice: your saved choice, then the best match for your points, then the first plan for your class.

## 1.1.0
- Import and export plans: paste a talent list (one talent per line) or a share string, or copy a plan out as either.
- Imported plans are saved account-wide and join the Plan button's cycle. Any class can import a plan, including classes with no built-in plan.
- New Import and Export buttons in the panel header; new commands `import`, `export`, `delete` and `list`.
- A plan row shows just the tree name when the position is unknown.
- The next talent to pick is now green instead of gold.

## 1.0.0
- First version: talent order panel on the right of the talent window, with Mage Frost and Paladin Retribution/Holy plans.
