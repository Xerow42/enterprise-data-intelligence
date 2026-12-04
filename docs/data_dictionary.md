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

## Published monthly measures

Gold contains one row per calendar month that has an accepted sales line. Money uses fixed-point decimal euros.

| Field | Meaning |
| --- | --- |
| `order_month` | First day of the calendar month of the valid order. |
| `gross_sales_eur` | Sum of quantity times pre-tax unit price before line discounts. |
| `discounts_eur` | Sum of whole-line discounts, applied once per accepted line. |
| `net_sales_before_refunds_eur` | Gross sales minus line discounts, excluding tax, shipping and refunds. |
| `orders_with_sales` | Distinct valid order IDs with at least one accepted line in the month. |
| `units_sold` | Sum of accepted quantities. |

## Quality rules

Identifiers are trimmed. Dates must be valid calendar dates written as YYYY-MM-DD (years 0001–9999). Line number and quantity must fit a positive 32-bit integer. Prices and discounts must be nonnegative decimals with at most two fractional digits and fit DECIMAL(12,2). A whole-line discount cannot exceed the gross line amount. Product and order identifiers must be populated.

A repeated order ID rejects every competing order row. A repeated order-line key rejects every row with that key, including differently padded line numbers that represent the same integer. Every accepted line must reference exactly one accepted order. The pipeline records one primary reason per rejected row. Missing keys and invalid line numbers take precedence over duplicate checks on lines. A file with a wrong header or the wrong number of fields fails the batch before publication. Blank physical lines are skipped.
