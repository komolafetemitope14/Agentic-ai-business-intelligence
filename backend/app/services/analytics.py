from backend.app.services.database import DatabaseService


class AnalyticsService:
    """Calculate business metrics using analytical SQL queries."""

    def __init__(self, database: DatabaseService):
        self.database = database

    def get_sales_summary(self) -> dict:
        """Return key business performance metrics."""

        query = """
            SELECT
                COALESCE(SUM(revenue), 0) AS total_revenue,
                COALESCE(SUM(profit), 0) AS total_profit,
                COUNT(DISTINCT order_id) AS total_orders,
                COALESCE(SUM(quantity), 0) AS total_units_sold
            FROM sales
        """

        result = self.database.execute_query(query)

        row = result.iloc[0]

        total_revenue = float(row["total_revenue"])
        total_profit = float(row["total_profit"])
        total_orders = int(row["total_orders"])
        total_units_sold = int(row["total_units_sold"])

        average_order_value = (
            total_revenue / total_orders
            if total_orders > 0
            else 0.0
        )

        profit_margin = (
            total_profit / total_revenue * 100
            if total_revenue != 0
            else 0.0
        )

        return {
            "total_revenue": total_revenue,
            "total_profit": total_profit,
            "total_orders": total_orders,
            "total_units_sold": total_units_sold,
            "average_order_value": round(
                average_order_value,
                2
            ),
            "profit_margin": round(
                profit_margin,
                2
            )
        }

    def get_revenue_by_region(self) -> list[dict]:
        """Return revenue grouped by sales region."""

        query = """
            SELECT
                region,
                COALESCE(SUM(revenue), 0) AS total_revenue
            FROM sales
            GROUP BY region
            ORDER BY total_revenue DESC, region ASC
        """

        result = self.database.execute_query(query)

        return [
            {
                "region": str(row.region),
                "total_revenue": float(row.total_revenue)
            }
            for row in result.itertuples(index=False)
        ]

    def get_revenue_by_product(self) -> list[dict]:
        """Return revenue grouped by product."""

        query = """
            SELECT
                product,
                COALESCE(SUM(revenue), 0) AS total_revenue
            FROM sales
            GROUP BY product
            ORDER BY total_revenue DESC, product ASC
        """

        result = self.database.execute_query(query)

        return [
            {
                "product": str(row.product),
                "total_revenue": float(row.total_revenue)
            }
            for row in result.itertuples(index=False)
        ]
