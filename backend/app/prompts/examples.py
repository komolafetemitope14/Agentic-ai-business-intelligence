"""Curated fictional examples for Text-to-SQL prompting."""

from backend.app.schemas.prompt import (
    BusinessQuestion,
    FewShotExample,
)


TEXT_TO_SQL_EXAMPLES: tuple[FewShotExample, ...] = (
    FewShotExample(
        question=BusinessQuestion(
            question="What is the total revenue?"
        ),
        sql=(
            "SELECT SUM(revenue) AS total_revenue "
            "FROM example_sales;"
        )
    ),
    FewShotExample(
        question=BusinessQuestion(
            question="What is the average employee salary?"
        ),
        sql=(
            "SELECT AVG(salary) AS average_salary "
            "FROM example_employees;"
        )
    ),
    FewShotExample(
        question=BusinessQuestion(
            question="How many unique customers placed orders?"
        ),
        sql=(
            "SELECT COUNT(DISTINCT customer_id) "
            "AS unique_customers "
            "FROM example_orders;"
        )
    ),
    FewShotExample(
        question=BusinessQuestion(
            question="What is the total revenue by region?"
        ),
        sql=(
            "SELECT region, SUM(revenue) AS total_revenue "
            "FROM example_sales "
            "GROUP BY region "
            "ORDER BY total_revenue DESC, region ASC;"
        )
    ),
    FewShotExample(
        question=BusinessQuestion(
            question="Which five products generated the most revenue?"
        ),
        sql=(
            "SELECT product, SUM(revenue) AS total_revenue "
            "FROM example_sales "
            "GROUP BY product "
            "ORDER BY total_revenue DESC, product ASC "
            "LIMIT 5;"
        )
    ),
    FewShotExample(
        question=BusinessQuestion(
            question="What is the overall profit margin percentage?"
        ),
        sql=(
            "SELECT 100.0 * SUM(profit) "
            "/ NULLIF(SUM(revenue), 0) AS profit_margin "
            "FROM example_sales;"
        )
    ),
    FewShotExample(
        question=BusinessQuestion(
            question="What is the monthly revenue trend?"
        ),
        sql=(
            "SELECT DATE_TRUNC('month', order_date) AS month, "
            "SUM(revenue) AS total_revenue "
            "FROM example_sales "
            "WHERE order_date IS NOT NULL "
            "GROUP BY month "
            "ORDER BY month ASC;"
        )
    ),
    FewShotExample(
        question=BusinessQuestion(
            question="How many shipments took more than five days?"
        ),
        sql=(
            "SELECT COUNT(*) AS delayed_shipments "
            "FROM example_shipments "
            "WHERE delivery_days > 5;"
        )
    ),
)
