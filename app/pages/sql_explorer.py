from ui import explain, footer, header, insight, pd, plot, section, st, go, SERIES
from p2p.agent.guardrails import GuardrailError, check_sql
from p2p.data import query

header("Data", "SQL Explorer", "Ask the warehouse directly. Start from a saved business question or write your own read-only SQL.")

SAVED = {
    "Backlog movement per week (window functions)": ("""select week_start, sum(created_lines) as created, sum(received_lines + cancelled_lines) as closed,
       sum(open_lines) as open_lines,
       sum(open_lines) - lag(sum(open_lines)) over (order by week_start) as net_change
from marts.fct_backlog_weekly
group by week_start
order by week_start desc
limit 26""", "How did the backlog move in the last six months?"),
    "Lead time percentiles by origin and category": ("""select supplier_origin, category, count(*) as lines,
       median(po_to_delivery_days) as p50_days,
       quantile_cont(po_to_delivery_days, 0.9) as p90_days
from marts.fct_requisition_line
where delivered_on is not null and supplier_origin in ('Local', 'Foreign')
group by supplier_origin, category
order by p50_days desc""", "Which categories are slowest, and how long is the tail?"),
    "Supplier Pareto (cumulative spend)": ("""select supplier_name, supplier_origin, round(total_po_value_usd) as spend_usd,
       round(sum(total_po_value_usd) over (order by total_po_value_usd desc) / sum(total_po_value_usd) over (), 3) as cumulative_share,
       round(otif_rate, 3) as otif
from marts.dim_supplier
where total_po_value_usd is not null
order by spend_usd desc""", "Which suppliers make up 70% of spend, and how reliable are they?"),
    "Critical open lines by age (QUALIFY)": ("""select section_name, pr_line_key, supplier_origin, lifecycle_status, age_days, round(line_value_usd) as value_usd
from marts.fct_requisition_line
where is_open and is_critical
qualify row_number() over (partition by section_name order by age_days desc) <= 2
order by age_days desc""", "Which critical lines have waited the longest in each section?"),
    "KPI history (governed KPI table)": ("""select month_start, kpi_name, round(kpi_value, 3) as value, target, status
from kpis.kpi_monthly_company
where kpi_id in ('K01', 'K11')
order by month_start desc, kpi_name""", "How did cycle time and OTIF evolve against target?"),
    "Approval policy before and after April 2024": ("""select approval_level,
       median(approval_days) filter (where po_created_on < '2024-04-01') as p50_before,
       median(approval_days) filter (where po_created_on >= '2024-04-01') as p50_after,
       count(distinct po_number) filter (where po_created_on < '2024-04-01') as pos_before,
       count(distinct po_number) filter (where po_created_on >= '2024-04-01') as pos_after
from marts.fct_requisition_line
where approval_days is not null
group by approval_level""", "Did the new delegation of authority speed up approvals?"),
}
choice = st.selectbox("Saved business question", list(SAVED))
sql_text, question = SAVED[choice]
insight(f"<b>Question:</b> {question}")
q = st.text_area("SQL (DuckDB dialect, read-only: schemas marts, kpis, reference)", sql_text, height=220)
if st.button("Run query", type="primary"):
    try:
        safe = check_sql(q)
        df = query(safe)
        st.success(f"{len(df):,} rows")
        st.dataframe(df, width="stretch", hide_index=True)
        num = df.select_dtypes("number").columns.tolist()
        if len(df.columns) >= 2 and num and df.columns[0] not in num:
            first, value = df.columns[0], num[0]
            nice = lambda c: c.replace("_", " ").capitalize()  # noqa: E731
            if pd.api.types.is_datetime64_any_dtype(df[first]):  # time series: line chart
                d = df.sort_values(first)
                fig = go.Figure(go.Scatter(x=d[first], y=d[value], mode="lines", line=dict(color=SERIES[0], width=2)))
                fig.update_layout(height=320, yaxis_title=nice(value))
            else:  # categories: horizontal bars, so long names stay readable
                d = df.head(20)
                fig = go.Figure(go.Bar(y=d[first].astype(str), x=d[value], orientation="h", marker_color=SERIES[0]))
                fig.update_layout(height=max(280, 24 * len(d) + 60), yaxis=dict(autorange="reversed"), xaxis_title=nice(value),
                                  margin=dict(l=8))
            section(f"{nice(value)} by {nice(first).lower()}" + (" (first 20 rows)" if len(df) > 20 and not pd.api.types.is_datetime64_any_dtype(df[first]) else ""))
            plot(fig)
        st.download_button("Download result (CSV)", df.to_csv(index=False).encode(), "query_result.csv", "text/csv")
    except GuardrailError as e:
        st.error(f"Query blocked by the safety rules: {e}")
    except Exception as e:  # noqa: BLE001
        st.error(f"The query failed: {e}")

with st.expander("Available tables and columns"):
    tables = query("""select table_schema || '.' || table_name as table_name, string_agg(column_name, ', ' order by ordinal_position) as columns
                      from information_schema.columns where table_schema in ('marts', 'kpis', 'reference') group by 1 order by 1""")
    st.dataframe(tables, hide_index=True, width="stretch")

explain(
    "Pick a saved question to see the SQL behind it, edit it and run it. Results can be downloaded. The same read-only rules apply to the "
    "AI agent when it writes SQL.",
    "Queries run on DuckDB over the dbt marts. A guardrail allows a single SELECT on the analytical schemas only, blocks functions that "
    "read files or change data, and caps results at 200 rows. Notebook 04 contains ten more advanced queries (gaps and islands, ASOF "
    "joins, cohorts, process mining, SCD type 2).")
footer()
