# Line Items

- `LineItemEditor` in `index.html` is the only food and service editor. Add Quote or Invoice and Add Food & Services both use it.
- `guestCount` is optional. Entrées, sides, desserts, beverages, packages and servings start at it. Fees, and saved foods sold by the tray or pan, start at 1. An amount someone typed is never changed.
- Adding to a saved order shows New Items and New Total in the footer. On the order screen, + Add Item beside the item count is the only way in.
- Both quote screens use the `quote-dialog` frame: 12px cards, a client-visibility badge, and totals that end where the line totals end.
- When the main button already sends the email, More shows View Send History instead of Send an Email. The client link button is amber while the link works and reads Client Link Is Off when it does not.
- Delivery, setup, staffing, rental and fees sit under "Delivery & Flat Fees", after the food, and save in that order.
