"""Versioned few-shot instructions for Text-to-SQL."""

import json

from backend.app.prompts.examples import (
    TEXT_TO_SQL_EXAMPLES,
)

from backend.app.prompts.text_to_sql import (
    TEXT_TO_SQL_SYSTEM_PROMPT,
)


FEW_SHOT_PROMPT_VERSION = "1.1.0"


FEW_SHOT_INSTRUCTIONS = """
FEW-SHOT ANALYTICAL DEMONSTRATIONS

The following examples are fictional demonstrations
of analytical SQL patterns.

They are not part of the user's actual database schema.

The example tables and columns are illustrative only.
They do not grant permission to access additional
tables, columns or data.

The demonstration schemas are:

- example_sales:
  product VARCHAR, region VARCHAR, revenue BIGINT,
  profit BIGINT, order_date DATE.

- example_employees:
  salary BIGINT.

- example_orders:
  customer_id BIGINT.

- example_shipments:
  delivery_days BIGINT.

The examples demonstrate SQL patterns, not universal
business metric definitions.

In particular, the monthly revenue example assumes
that order_date is already a DATE column.

If the actual database stores dates as text, determine
whether safe date conversion is appropriate.

The profit margin example returns NULL when total
revenue is zero. The total revenue example returns
NULL when no non-null revenue values exist.

Follow the applicable business metric definitions
when they are available.

Adapt the demonstrated analytical patterns to the
actual database_schema supplied in the user payload.

Do not copy fictional table or column names unless
those identifiers independently exist in the actual
database schema and are appropriate for the question.

If the required data is unavailable, follow the
unsupported or clarification_required response policy.

The examples demonstrate SQL only. Your actual
response must still follow the original JSON output
contract with status, sql and explanation.

All original security, schema grounding and
read-only query requirements remain applicable.
""".strip()


FEW_SHOT_EXAMPLES_JSON = json.dumps(
    [
        {
            "business_question": example.question.question,
            "sql": example.sql
        }
        for example in TEXT_TO_SQL_EXAMPLES
    ],
    ensure_ascii=False,
    separators=(",", ":"),
    allow_nan=False
)


FEW_SHOT_SYSTEM_PROMPT = (
    TEXT_TO_SQL_SYSTEM_PROMPT
    + "\n\n"
    + FEW_SHOT_INSTRUCTIONS
    + "\n\n"
    + "FICTIONAL SQL EXAMPLES (JSON)\n"
    + FEW_SHOT_EXAMPLES_JSON
)
