from langgraph.graph import END, START, StateGraph
from typing_extensions import TypedDict


class AgentState(TypedDict):
    message: str
    response: str


def build_graph() -> StateGraph:
    def respond(state: AgentState) -> AgentState:
        return {"message": state["message"], "response": f"Echo: {state['message']}"}

    workflow = StateGraph(AgentState)
    workflow.add_node("respond", respond)
    workflow.add_edge(START, "respond")
    workflow.add_edge("respond", END)
    return workflow
