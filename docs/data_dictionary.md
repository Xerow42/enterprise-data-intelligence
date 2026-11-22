# Retail data dictionary

## Monthly net sales before refunds

This measure answers “How much merchandise did we sell each month after line discounts?” Amounts are in euros. The prices are before tax, and the measure excludes shipping and refunds.

For each order line, calculate `quantity × unit_price_eur − line_discount_eur`. The discount is a euro amount for the whole line and is subtracted once. Match each line to its order using `order_id`. Sum the line amounts by the calendar year and month of `order_date`, keeping euro cents.

## Sample inputs

These fixed examples were written for this project. They contain fictional orders with hand-calculated expected results.

| File | One row represents | Unique key |
| --- | --- | --- |
| `data/sample/orders.csv` | One order | `order_id` |
| `data/sample/order_items.csv` | One line within an order | `order_id` and `line_number` together |

| Field | Meaning |
| --- | --- |
| `order_id` | Text identifier shared by both files. Each line must match exactly one order. |
| `order_date` | Date the order was placed, written as YYYY-MM-DD. |
| `line_number` | Integer identifying a line within its order. |
| `product_id` | Text identifier for the product on that line. |
| `quantity` | Number of units sold on the line, a positive integer. |
| `unit_price_eur` | Pre-tax euro price of one unit, with two decimal places. |
| `line_discount_eur` | Total euro discount for the line, with two decimal places. |

## Expected monthly result

| Order month | Manual calculation in euros | Monthly net sales before refunds |
| --- | --- | ---: |
| 2026-01 | (2 × 20.00 − 5.00) + (1 × 15.00 − 0.00) | €50.00 |
| 2026-02 | 3 × 10.00 − 0.00 | €30.00 |
