# Decisions needed from the team (ShopScope backend)

The foundation currently matches the shared spec exactly. These problems were found
while reading the specs. Items 1 to 8 change shared contracts, so Haris and Arslan
must agree before we build on top. Mark each Agree / Disagree.

1. **adjust_stock must not commit.** Haris's spec says "save, commit, return". If a sale has
   3 items and item 3 fails, items 1 and 2 are already saved, so the sale is NOT all-or-nothing.
   Change: `adjust_stock` only changes the row and flushes. The sale / purchase / return
   service commits once at the end.
2. **Purchase order of steps.** Purchases calculates the new average cost BEFORE the row is
   locked, so a sale landing in between gives a wrong average. Change: call `adjust_stock`
   first (it locks the row), then calculate the average from the locked values
   (old stock = new stock minus the quantity bought), all in the same transaction.
3. **Lock products in a fixed order.** A sale with several items must call `adjust_stock` in
   increasing `product_id` order, otherwise two carts can deadlock each other.
4. **Save the cost on every sale line.** `SaleItem` only stores `unit_price`. Without a
   `unit_cost` snapshot (cost at the time of sale), profit can never be calculated correctly
   later. Add `SaleItem.unit_cost`. Return items also need the refund amount.
5. **Return limit must count earlier returns.** The spec compares a return only with the
   original sale, so two partial returns could together return more than was sold.
   The check must be: sold quantity minus already returned quantity.
6. **Record why stock changed.** `adjust_stock` receives a reason but never stores it. Add a
   `stock_movements` table (product, change, reason, stock after, who, when) written by
   `adjust_stock`, plus a route for manual adjustments (damaged goods, count corrections).
   The proposal gives the stock keeper "stock adjustments", but no route exists.
7. **Money as float.** Floats cause rounding errors in money. Proposal: `Numeric(12,2)` /
   `Decimal`. This changes what Haris's code receives, so everyone switches together.
8. **`require_role` takes several roles.** Sales allow cashier OR owner, products allow owner
   OR stock_keeper. Change signature to `require_role(*roles)`. Existing one-role calls still work.
9. **Password library.** `passlib` breaks with newer `bcrypt` versions; we pin `bcrypt` to an
   older release when we reach auth.
10. **Unassigned backend work.** Analytics endpoints, CSV import, backup and restore, and the
    PDF report have no specification in either folder. Who builds them?
