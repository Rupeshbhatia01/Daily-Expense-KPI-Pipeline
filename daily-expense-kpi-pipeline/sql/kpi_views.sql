-- Analytical Views for Power BI / BI Dashboards
-- Run after SQLAlchemy creates the base tables (expenses, expense_categories, daily_kpis).

CREATE OR REPLACE VIEW vw_daily_expense_summary AS
SELECT
    kpi_date,
    total_spend,
    tx_count,
    avg_tx_amount,
    essential_spend,
    discretionary_spend,
    rolling_7d_avg,
    ROUND(
        CASE WHEN total_spend > 0
             THEN (essential_spend / total_spend) * 100
             ELSE 0
        END, 2
    ) AS essential_pct
FROM daily_kpis
ORDER BY kpi_date DESC;

CREATE OR REPLACE VIEW vw_category_monthly_kpi AS
WITH monthly AS (
    SELECT
        DATE_TRUNC('month', e.expense_date)::date AS month_start,
        c.name AS category_name,
        c.is_essential,
        c.monthly_budget,
        SUM(e.amount) AS actual_spend,
        COUNT(e.id) AS tx_count
    FROM expenses e
    JOIN expense_categories c ON e.category_id = c.id
    GROUP BY 1, 2, 3, 4
)
SELECT
    month_start,
    category_name,
    is_essential,
    monthly_budget,
    actual_spend,
    tx_count,
    (monthly_budget - actual_spend) AS budget_remaining,
    ROUND(
        CASE WHEN monthly_budget > 0
             THEN (actual_spend / monthly_budget) * 100
             ELSE 0
        END, 2
    ) AS budget_utilization_pct,
    CASE
        WHEN actual_spend > monthly_budget THEN 'Over Budget'
        WHEN actual_spend >= monthly_budget * 0.85 THEN 'Near Limit'
        ELSE 'On Track'
    END AS budget_status
FROM monthly
ORDER BY month_start DESC, actual_spend DESC;
