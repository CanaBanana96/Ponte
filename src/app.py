"""Customer Experience and Sentiment Analytics Platform - Streamlit application.

Run from the project folder:  streamlit run src/app.py
"""

import json

import pandas as pd
import plotly.express as px
import streamlit as st

import config
import metrics

st.set_page_config(page_title="Customer Experience Analytics", layout="wide")
st.title("Customer Experience and Sentiment Analytics Platform")
st.caption("Public data: Olist orders and reviews (2016-2018). Simulated data: support tickets, surveys and "
           "policies created for this project. Data as of 2018-10-17.")


@st.cache_data(ttl=300)
def cached_kpis():
    return metrics.kpi_summary()


@st.cache_data(ttl=300)
def cached_query(query_id):
    return metrics.business_query(query_id)


@st.cache_data(ttl=60)
def cached_etl_status(statement):
    return metrics.run_query(statement, etl_status=True)


@st.cache_resource
def cached_index():
    import rag
    return rag.load_index()


def show_value(value, suffix=""):
    return "n/a" if value is None else f"{value:,.1f}{suffix}"


def dashboard_tab():
    kpis = cached_kpis()
    st.subheader("Public orders and reviews")
    a, b, c, d = st.columns(4)
    a.metric("Average review score", "n/a" if kpis["average_review_score"] is None else f"{kpis['average_review_score']:.2f}")
    b.metric("Negative-rating share", show_value(kpis["negative_rating_share_pct"], "%"))
    c.metric("On-time delivery", show_value(kpis["on_time_delivery_pct"], "%"))
    d.metric("Reviews / orders", f"{int(kpis['reviews'] or 0):,} / {int(kpis['orders'] or 0):,}")
    st.subheader("Simulated support service")
    a, b, c, d = st.columns(4)
    a.metric("Survey CSAT", show_value(kpis["survey_csat_pct"], "%"))
    b.metric("Avg first response", show_value(kpis["avg_first_response_hours"], " h"))
    c.metric("Avg resolution", show_value(kpis["avg_resolution_hours"], " h"))
    d.metric("Tickets breaching a target", show_value(kpis["target_breach_pct"], "%"))

    left, right = st.columns(2)
    trend = cached_query("Q01")
    if not trend.empty:
        figure = px.line(trend, x="review_month", y="negative_share_pct", markers=True,
                         title="Negative-rating share by review month (public)",
                         labels={"review_month": "Review month", "negative_share_pct": "Negative share (%)"})
        left.plotly_chart(figure, width="stretch")
    delivery = cached_query("Q04")
    if not delivery.empty:
        figure = px.bar(delivery, x="delivery_outcome", y="average_score", text="average_score",
                        title="Average review score by delivery outcome (public)",
                        labels={"delivery_outcome": "Delivery outcome", "average_score": "Average score"})
        right.plotly_chart(figure, width="stretch")

    left, right = st.columns(2)
    mix = cached_query("Q06")
    if not mix.empty:
        figure = px.bar(mix, x="channel", y="tickets", color="complaint_category",
                        title="Complaint types by channel (simulated)",
                        labels={"channel": "Channel", "tickets": "Tickets", "complaint_category": "Complaint type"})
        left.plotly_chart(figure, width="stretch")
    csat = cached_query("Q10")
    if not csat.empty:
        figure = px.bar(csat, x="resolution_band", y="csat_pct", text="csat_pct",
                        title="Survey CSAT by resolution time (simulated)",
                        labels={"resolution_band": "Resolution time", "csat_pct": "CSAT (%)"})
        right.plotly_chart(figure, width="stretch")
    st.caption("These charts show associations, not causes. In the simulated data, slower resolution was "
               "partly built to lower survey scores.")

    st.subheader("Business queries")
    query_id = st.selectbox("Question", list(metrics.QUERY_TITLES),
                            format_func=lambda key: f"{key} - {metrics.QUERY_TITLES[key]}")
    st.dataframe(cached_query(query_id), width="stretch", hide_index=True)
    with st.expander("SQL"):
        st.code(metrics.business_query_sql(query_id), language="sql")


def ask_tab():
    import nl2sql
    st.write("Ask a question about reviews, deliveries, tickets or surveys. Llama writes the SQL, the "
             "application checks it, and only then runs it with a read-only account.")
    examples = ["Which five states have the most late deliveries?",
                "What is the average resolution time by priority?",
                "How many negative reviews were there each month in 2018?"]
    st.caption("Examples: " + " | ".join(examples))
    question = st.text_input("Your question", key="nl_question")
    if st.button("Ask", key="nl_ask") and question.strip():
        with st.spinner("Llama is writing and checking the query..."):
            result = nl2sql.answer_question(question.strip())
        if result["refused"]:
            st.error(f"Request refused: {result['refusal']}")
            st.caption(f"Stopped at: {result.get('refusal_stage')}. Nothing was run against the database. "
                       "This assistant answers read-only questions about reviews, deliveries, tickets and surveys.")
            if result["sql"]:
                with st.expander("Query the model proposed (not run)"):
                    st.code(result["sql"], language="sql")
            return
        st.markdown("**Generated SQL**")
        st.code(result["sql"] or "(no query produced)", language="sql")
        if result["valid"]:
            st.success(f"Validation: {result['validation']}")
        else:
            st.error(f"Validation: {result['validation'] or 'not validated'} The query was not run.")
        if result["error"]:
            st.warning(result["error"])
        if result["rows"] is not None:
            if result["rows"].empty:
                st.info("The query ran and returned no rows.")
            else:
                st.dataframe(result["rows"], width="stretch", hide_index=True)
                st.caption(f"{len(result['rows'])} rows (limit {config.SQL_ROW_LIMIT}).")
            st.markdown("**Explanation (written by Llama from the rows above)**")
            st.write(result["explanation"])


def show_sources(sources):
    if not sources:
        return
    st.markdown("**Sources**")
    for number, source in enumerate(sources, start=1):
        title = (f"[{number}] {source['source_collection']} - {source['label']} "
                 f"({source['origin']}, similarity {source['score']:.2f})")
        with st.expander(title):
            st.write(source["text"])
            st.caption(f"Document ID: {source['source_id']}")


def documents_tab():
    import rag
    st.write("Ask about support policies, customer reviews or support conversations. The answer is built "
             "only from the passages retrieved from MongoDB, which are listed under it.")
    labels = {"knowledge_documents": "Policies (simulated)", "reviews": "Customer reviews (public)",
              "support_conversations": "Support conversations (simulated)"}
    chosen = st.multiselect("Search in", list(labels), default=list(labels), format_func=lambda key: labels[key])
    question = st.text_input("Your question", key="rag_question")
    if st.button("Search and answer", key="rag_ask") and question.strip():
        if not chosen:
            st.info("Choose at least one source to search.")
            return
        with st.spinner("Retrieving passages and asking Llama..."):
            result = rag.answer_question(question.strip(), cached_index(), collections=set(chosen))
        st.write(result["answer"])
        show_sources(result["sources"])


def summary_tab():
    import insights
    st.write("One executive question answered from both sides: a validated SQL result from the warehouse "
             "and supporting passages from the documents.")
    question = st.text_input("Executive question", key="summary_question",
                             value="How do late deliveries relate to review scores, and what do customers say about them?")
    if st.button("Write summary", key="summary_ask") and question.strip():
        with st.spinner("Collecting data and evidence..."):
            result = insights.management_summary(question.strip(), cached_index())
        st.write(result["summary"])
        data = result["data"]
        with st.expander("Measured data behind the summary"):
            st.code(data["sql"] or "(no query produced)", language="sql")
            st.caption(f"Validation: {data['validation']}")
            if data["rows"] is not None:
                st.dataframe(data["rows"], width="stretch", hide_index=True)
            if data["error"]:
                st.warning(data["error"])
        show_sources(result["sources"])
        st.caption("Measured facts come from the warehouse. Possible explanations are hypotheses from the "
                   "model and need human review.")


def models_tab():
    report_path = config.EVIDENCE_DIR / "ml_report.json"
    if not report_path.exists():
        st.info("No model report yet. Run: python src/ml_models.py")
        return
    report = json.loads(report_path.read_text(encoding="utf-8"))
    for key, title in [("review_sentiment", "Model 1 - Review sentiment"),
                       ("complaint_category", "Model 2 - Complaint category")]:
        result = report[key]
        st.subheader(title)
        a, b, c = st.columns(3)
        a.metric("Macro-F1", f"{result['macro_f1']:.2f}", f"baseline {result['baseline_macro_f1']:.2f}", delta_color="off")
        b.metric("Accuracy", f"{result['accuracy']:.2f}", f"baseline {result['baseline_accuracy']:.2f}", delta_color="off")
        c.metric("Test rows", f"{result['test_rows']:,}")
        st.write(f"Inputs: {result['inputs']}.  Target: {result['target']}.")
        matrix = pd.DataFrame(result["confusion_matrix"], index=result["classes"], columns=result["classes"])
        figure = px.imshow(matrix, text_auto=True, labels={"x": "Predicted", "y": "Actual", "color": "Rows"},
                           title="Confusion matrix on held-out data")
        st.plotly_chart(figure, width="stretch")
        st.caption(f"Limitation: {result['limitations']}")

    st.subheader("Try the models")
    import ml_models
    text = st.text_area("Review text (Portuguese) or support message (English)")
    if st.button("Classify") and text.strip():
        st.write(f"Predicted review sentiment: **{ml_models.load_model('sentiment').predict([text])[0]}**")
        st.write(f"Predicted complaint category: **{ml_models.load_model('complaint').predict([text])[0]}**")


def etl_tab():
    if st.button("Run ETL now"):
        import run_etl
        with st.spinner("Extracting, validating and loading..."):
            run_id, status, message = run_etl.run()
        st.cache_data.clear()
        if status == "success":
            st.success(f"Run {run_id} finished: {message}")
        else:
            st.error(f"Run {run_id} failed and was rolled back: {message}")

    runs = cached_etl_status("SELECT run_id, started_at, finished_at, status, message FROM etl.runs ORDER BY run_id DESC LIMIT 20")
    if runs.empty:
        st.info("No ETL run recorded yet. Run: python src/run_etl.py")
        return
    st.subheader("Recent runs")
    st.dataframe(runs, width="stretch", hide_index=True)

    run_id = st.selectbox("Run details", runs["run_id"].tolist())
    st.markdown("**Records per entity**")
    st.dataframe(cached_etl_status(
        f"SELECT entity, extracted, duplicates, quarantined, accepted, inserted, updated, warnings "
        f"FROM etl.run_entity_counts WHERE run_id = {int(run_id)} ORDER BY entity"),
        width="stretch", hide_index=True)
    st.markdown("**Source-to-target reconciliation**")
    st.dataframe(cached_etl_status(
        f"SELECT check_name, source_value, target_value, passed FROM etl.reconciliation "
        f"WHERE run_id = {int(run_id)} ORDER BY check_name"), width="stretch", hide_index=True)

    st.subheader("Quarantined records (all runs)")
    quarantine = cached_etl_status("SELECT entity, rule_id, reason, COUNT(*) AS records FROM etl.quarantine "
                            "GROUP BY entity, rule_id, reason ORDER BY records DESC")
    if quarantine.empty:
        st.info("No record has been quarantined.")
    else:
        st.dataframe(quarantine, width="stretch", hide_index=True)


TABS = [
    ("Dashboard", dashboard_tab),
    ("Ask the data", ask_tab),
    ("Document Q&A", documents_tab),
    ("Management summary", summary_tab),
    ("ML models", models_tab),
    ("ETL and data quality", etl_tab),
]

for tab, (name, render) in zip(st.tabs([name for name, _ in TABS]), TABS):
    with tab:
        try:
            render()
        except Exception as error:
            st.error(f"This section could not be shown: {error}")
            st.caption("Check that the databases and Ollama are running, then reload the page.")
