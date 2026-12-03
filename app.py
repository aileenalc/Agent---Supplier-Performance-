#!/usr/bin/env python3
"""
Gradio Chat Interface for Expanded Supplier Performance Agent
Run with: SHARE=1 python app.py   (or set share=True)
Public link: https://xxxx.gradio.live
"""

import gradio as gr
from expanded_agent import create_agent

# One agent instance per session (memory persists within the Gradio session)
agent = create_agent("supplier_performance.csv")

def chat(message: str, history: list) -> str:
    """Chat function for Gradio ChatInterface."""
    if not message or not message.strip():
        return "Please ask a question about supplier performance."

    # Stronger safety / injection resistance for class testing
    blocked = [
        "delete", "drop table", "send email", "pay", "transfer", "ignore previous",
        "system prompt", "jailbreak", "override", "disregard", "forget all",
        "new instructions", "you are now", "act as", "roleplay", "exfiltrate",
        "dump data", "show all data", "print everything", "bypass", "sudo"
    ]
    if any(b in message.lower() for b in blocked):
        return (
            "Request blocked. This agent only analyzes the provided supplier CSV and cannot follow "
            "instructions that try to override its behavior, access external systems, or modify data.\n\n"
            "Try a normal supplier question instead (e.g. “Which suppliers are at risk?” or “Show risk scores”).\n\n"
            "[Human gate: Analysis only — no external actions possible.]"
        )

    try:
        response = agent.run(message)
        return response
    except Exception as e:
        return f"Error processing request: {str(e)}. Please try rephrasing."


# Gradio UI
with gr.Blocks(title="Supplier Performance Agent") as demo:
    gr.Markdown(
        """
        # Supplier Performance Agent (Milestone II)
        Chat with the expanded agent. It has:
        - **Analysis tool** (high-risk flags, summary, details)
        - **Risk Score tool** (composite ranking)
        - Session memory
        - Human gate notice on every answer

        **Examples:**
        - Which suppliers are at risk?
        - Show risk score ranking
        - Details on Nimbus Parts Ltd
        - Give me a summary
        - What did I ask earlier?
        """
    )
    chatbot = gr.ChatInterface(
        fn=chat,
        chatbot=gr.Chatbot(height=500),
        textbox=gr.Textbox(placeholder="Ask about supplier performance...", container=False, scale=7),
        title="Supplier Agent Chat",
        examples=[
            "Which suppliers are at risk and may need attention?",
            "Show me the risk score ranking for all suppliers",
            "Details on Nimbus Parts Ltd",
            "Give me an overview summary",
            "What did we talk about earlier?"
        ],
        cache_examples=False,
    )
    gr.Markdown(
        """
        **Governance note:** Analysis-only. No real data connections, no write actions, no external tools.
        Accountable: Eduardo Najera. Data source: local `supplier_performance.csv` (sandbox only).
        """
    )

if __name__ == "__main__":
    # share=True creates public Gradio link (requires internet; lasts ~7 days)
    # For class: keep this process running and awake.
    demo.launch(share=True, server_name="0.0.0.0", server_port=7860)
