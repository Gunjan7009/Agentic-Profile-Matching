
from langgraph.graph import StateGraph, START, END
from langgraph.checkpoint.sqlite import SqliteSaver

from projects.recruitment_agent.agent.state import AgentState
from projects.recruitment_agent.agent.nodes import (
    extract_requirements_node,
    search_candidates_node,
    rank_candidates_node,
    round2_targeted_retrieval_node,
    deep_evaluate_candidates_node,
    generate_final_recommendations_node,
    generate_report_node,
)


def route_after_extraction(state: AgentState) -> str:
    return "end" if state.get("error") else "search"


def route_after_search(state: AgentState) -> str:
    return "end" if state.get("error") else "rank"


def route_after_ranking(state: AgentState) -> str:
    return "end" if state.get("error") else "round2"


def route_after_round2(state: AgentState) -> str:
    return "end" if state.get("error") else "deep_evaluation"


def route_after_deep_evaluation(state: AgentState) -> str:
    return "end" if state.get("error") else "recommendations"


def route_after_recommendations(state: AgentState) -> str:
    return "end" if state.get("error") else "report"


def route_after_report(state: AgentState) -> str:
    # A report-save error should not hide the generated report.
    return "end"


def build_recruitment_graph(checkpointer=None):
    """Build the multi-round recruitment screening workflow."""

    workflow = StateGraph(AgentState)

    # Register workflow nodes.
    workflow.add_node("extract_requirements", extract_requirements_node)
    workflow.add_node("search_candidates", search_candidates_node)
    workflow.add_node("rank_candidates", rank_candidates_node)
    workflow.add_node("round2_retrieval", round2_targeted_retrieval_node)
    workflow.add_node("deep_evaluation", deep_evaluate_candidates_node)
    workflow.add_node(
        "final_recommendations",
        generate_final_recommendations_node,
    )
    workflow.add_node("generate_report", generate_report_node)

    # Initial workflow.
    workflow.add_edge(START, "extract_requirements")

    workflow.add_conditional_edges(
        "extract_requirements",
        route_after_extraction,
        {
            "search": "search_candidates",
            "end": END,
        },
    )

    workflow.add_conditional_edges(
        "search_candidates",
        route_after_search,
        {
            "rank": "rank_candidates",
            "end": END,
        },
    )

    workflow.add_conditional_edges(
        "rank_candidates",
        route_after_ranking,
        {
            "round2": "round2_retrieval",
            "end": END,
        },
    )

    workflow.add_conditional_edges(
        "round2_retrieval",
        route_after_round2,
        {
            "deep_evaluation": "deep_evaluation",
            "end": END,
        },
    )

    workflow.add_conditional_edges(
        "deep_evaluation",
        route_after_deep_evaluation,
        {
            "recommendations": "final_recommendations",
            "end": END,
        },
    )

    workflow.add_conditional_edges(
        "final_recommendations",
        route_after_recommendations,
        {
            "report": "generate_report",
            "end": END,
        },
    )

    workflow.add_conditional_edges(
        "generate_report",
        route_after_report,
        {
            "end": END,
        },
    )

    return workflow.compile(checkpointer=checkpointer)


def build_recruitment_graph_with_sqlite(db_path: str):
    """Build the graph with persistent SQLite conversation checkpoints."""

    connection_context = SqliteSaver.from_conn_string(db_path)
    checkpointer = connection_context.__enter__()

    graph = build_recruitment_graph(checkpointer=checkpointer)

    return graph, connection_context
