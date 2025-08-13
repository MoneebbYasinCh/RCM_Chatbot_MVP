import sys
import os

sys.path.append(os.path.dirname(__file__))

from Nodes.nl_to_sql.sql_checker_node import SQLCheckerNode


def main():
    sql_bad = (
        "SELECT\n"
        "EXTRACT(YEAR FROM TRANSACTIONDATE) AS payment_year,\n"
        "SUM(NVL(PAYMENT, 0)) AS total_payments\n"
        "FROM\n"
        "edwelt_trn.activityfact\n"
        "WHERE\n"
        "TYPE = 'PAYMENT'\n"
        "AND EXTRACT(YEAR FROM TRANSACTIONDATE) IN (2024, 2025)\n"
        "GROUP BY\n"
        "payment_year\n"
        "ORDER BY\n"
        "payment_year;\n"
    )

    state = {
        "task": "give a comparative analysis of the payments in 2025 vs 2024",
        "sql_query": sql_bad,
        "metadata_rag_results": [],  # rely on CSV augmentation
        "kpi_rag_results": [],
        "llm_check_result": {},
        "sql_check_result": {},
        "final_response": "",
        "messages": [],
    }

    checker = SQLCheckerNode()
    result_state = checker(state)
    res = result_state["sql_check_result"]
    print("is_valid:", res.get("is_valid"))
    print("was_corrected:", res.get("was_corrected"))
    print("corrected_sql:\n", res.get("corrected_sql"))
    print("issues_found:", res.get("issues_found"))


if __name__ == "__main__":
    main()


