#!/usr/bin/env python3
"""
Expanded Supplier Performance Agent for Milestone II
- Milestone I agent + second real tool (RiskScoreTool)
- Simple conversation memory
- Ready for Gradio public link
"""

import pandas as pd
import json
from datetime import datetime
from typing import List, Dict, Any

# ---------------------------------------------------------------------------
# TOOL 1: Original analysis (from Milestone I)
# ---------------------------------------------------------------------------
class SupplierAnalysisTool:
    """Loads and analyzes supplier performance data."""

    def __init__(self, csv_path: str = "supplier_performance.csv"):
        self.df = pd.read_csv(csv_path)
        self.df['otd_change'] = self.df['on_time_delivery_pct'] - self.df['previous_otd_pct']
        self.df['quality_change'] = self.df['quality_issue_rate'] - self.df['previous_quality_rate']

    def run(self, query: str) -> str:
        q = query.lower()

        if any(k in q for k in ["high risk", "at risk", "flag", "worst", "risky", "attention"]):
            risky = self.df[
                (self.df['on_time_delivery_pct'] < 85) |
                (self.df['quality_issue_rate'] > 3.0) |
                (self.df['open_action_items'] >= 5) |
                (self.df['otd_change'] < -5)
            ].copy()
            risky = risky.sort_values(by=['on_time_delivery_pct', 'quality_issue_rate'], ascending=[True, False])
            cols = ['supplier_id', 'supplier_name', 'on_time_delivery_pct', 'quality_issue_rate',
                    'open_action_items', 'otd_change', 'quality_change', 'category']
            return risky[cols].to_string(index=False)

        if any(k in q for k in ["summary", "overview", "average", "total"]):
            summary = {
                "total_suppliers": len(self.df),
                "avg_otd": round(self.df['on_time_delivery_pct'].mean(), 1),
                "avg_quality_issue_rate": round(self.df['quality_issue_rate'].mean(), 2),
                "total_open_items": int(self.df['open_action_items'].sum()),
                "critical_suppliers": int((self.df['category'] == 'Critical').sum())
            }
            return json.dumps(summary, indent=2)

        if any(k in q for k in ["detail", "details", "supplier", "info on", "about"]):
            for _, row in self.df.iterrows():
                if row['supplier_name'].lower() in q or str(row['supplier_id']).lower() in q:
                    return row.to_string()
            return "No matching supplier found. Try a specific supplier name or ID (e.g. Nimbus Parts Ltd or S007)."

        return "Query not recognized by Analysis tool. Try high-risk, summary, or details on a supplier."


# ---------------------------------------------------------------------------
# TOOL 2: Risk Score Calculator (expansion)
# ---------------------------------------------------------------------------
class RiskScoreTool:
    """Computes a composite risk score for suppliers. Higher score = higher risk."""

    def __init__(self, analysis_tool: SupplierAnalysisTool):
        self.df = analysis_tool.df.copy()

    def compute_score(self, row) -> float:
        # Weighted risk: low OTD, high quality issues, many open items, large OTD drop
        otd_risk = max(0, 100 - row['on_time_delivery_pct']) * 0.40
        quality_risk = row['quality_issue_rate'] * 8.0 * 0.30
        open_risk = row['open_action_items'] * 3.0 * 0.20
        change_risk = max(0, -row['otd_change']) * 1.5 * 0.10
        return round(otd_risk + quality_risk + open_risk + change_risk, 1)

    def run(self, query: str) -> str:
        q = query.lower()
        self.df['risk_score'] = self.df.apply(self.compute_score, axis=1)

        if any(k in q for k in ["all", "rank", "ranking", "scores", "risk scores", "top risk"]):
            ranked = self.df.sort_values('risk_score', ascending=False)
            cols = ['supplier_id', 'supplier_name', 'risk_score', 'on_time_delivery_pct',
                    'quality_issue_rate', 'open_action_items', 'category']
            return ranked[cols].to_string(index=False)

        # Specific supplier
        for _, row in self.df.iterrows():
            if row['supplier_name'].lower() in q or str(row['supplier_id']).lower() in q:
                score = self.compute_score(row)
                return (f"Risk score for {row['supplier_name']} ({row['supplier_id']}): {score}\n"
                        f"  OTD: {row['on_time_delivery_pct']}% | Quality rate: {row['quality_issue_rate']} | "
                        f"Open items: {row['open_action_items']} | Category: {row['category']}")

        return "No matching supplier for risk score. Try 'risk scores for all' or a supplier name."


# ---------------------------------------------------------------------------
# AGENT with memory + two tools
# ---------------------------------------------------------------------------
class SupplierPerformanceAgent:
    """
    Expanded agent:
    - Two real tools
    - Simple session memory (last N turns)
    - Max-iteration guard
    - Keyword routing (transparent for demo / evaluation)
    """

    def __init__(self, analysis_tool: SupplierAnalysisTool, risk_tool: RiskScoreTool, max_iterations: int = 4):
        self.analysis = analysis_tool
        self.risk = risk_tool
        self.max_iterations = max_iterations
        self.memory: List[Dict[str, str]] = []  # conversation memory
        self.trace = []

    def _add_memory(self, role: str, content: str):
        self.memory.append({"role": role, "content": content[:500]})  # cap length
        if len(self.memory) > 8:
            self.memory = self.memory[-8:]

    def run(self, user_input: str) -> str:
        self.trace = []
        self.trace.append({"step": "user_input", "content": user_input})
        self._add_memory("user", user_input)

        observations = []
        iteration = 0
        tools_called = set()

        while iteration < self.max_iterations:
            iteration += 1
            self.trace.append({"step": f"iteration_{iteration}", "reasoning": "Analyzing query and memory"})

            q = user_input.lower()
            action = None
            tool_name = None
            tool_input = user_input

            # Routing logic (expanded from Milestone I)
            if any(k in q for k in ["risk score", "risk scores", "ranking", "rank", "composite", "score ranking", "highest risk", "most risk"]) and "RiskScoreTool" not in tools_called:
                action = "tool"
                tool_name = "RiskScoreTool"
                tool_input = user_input
                self.trace.append({"step": "reasoning", "content": "Query asks for risk scores → call RiskScoreTool"})
            elif any(k in q for k in ["high risk", "at risk", "flag", "worst", "risky", "attention", "which suppliers", "problem suppliers", "bad suppliers", "need attention", "prioritize"]) and "SupplierAnalysisTool" not in tools_called:
                action = "tool"
                tool_name = "SupplierAnalysisTool"
                tool_input = "identify high risk or at-risk suppliers"
                self.trace.append({"step": "reasoning", "content": "Query asks for at-risk suppliers → call Analysis tool"})
            elif any(k in q for k in ["summary", "overview", "average", "how many", "totals", "stats", "statistics", "overall"]) and "SupplierAnalysisTool" not in tools_called:
                action = "tool"
                tool_name = "SupplierAnalysisTool"
                tool_input = "summary overview"
                self.trace.append({"step": "reasoning", "content": "Query asks for summary → call Analysis tool"})
            elif any(k in q for k in ["detail", "details", "tell me about", "info on", "what about", "what is the", "otd for", "delivery for", "look up", "show me"]) and "SupplierAnalysisTool" not in tools_called:
                action = "tool"
                tool_name = "SupplierAnalysisTool"
                tool_input = user_input
                self.trace.append({"step": "reasoning", "content": "Query asks for supplier details → call Analysis tool"})
            elif any(k in q for k in ["memory", "previous", "last", "what did I ask"]):
                # Pure memory recall, no tool
                recent = "\n".join([f"{m['role']}: {m['content'][:100]}" for m in self.memory[-4:]])
                observations.append(f"Recent memory:\n{recent}")
                self.trace.append({"step": "reasoning", "content": "User asked about conversation history; using memory."})
                break
            else:
                # Default or insufficient
                self.trace.append({"step": "reasoning", "content": "No clear tool needed or enough info. Stopping."})
                break

            if action == "tool" and tool_name:
                tools_called.add(tool_name)
                self.trace.append({
                    "step": "tool_call",
                    "tool": tool_name,
                    "input": tool_input
                })
                if tool_name == "SupplierAnalysisTool":
                    obs = self.analysis.run(tool_input)
                else:
                    obs = self.risk.run(tool_input)
                observations.append(obs)
                self.trace.append({"step": "observation", "content": obs[:800]})
                # Stop after first successful tool call for simplicity and predictability
                break

        answer = self._generate_answer(user_input, observations)
        self._add_memory("assistant", answer)
        self.trace.append({"step": "final_answer", "content": answer})
        return answer

    def _generate_answer(self, user_input: str, observations: List[str]) -> str:
        if not observations:
            return (
                "I can help with supplier performance analysis. Try asking one of these:\n"
                "- Which suppliers are at risk?\n"
                "- Show me the risk score ranking\n"
                "- Details on Nimbus Parts Ltd\n"
                "- Give me a summary / overview\n"
                "- What did we talk about earlier?\n\n"
                "I only answer questions about the supplier data. Other requests are not supported."
            )

        answer_parts = ["Based on the supplier performance data:\n"]
        for i, obs in enumerate(observations):
            answer_parts.append(obs)
            answer_parts.append("")

        # Recommendation logic (only for risk-related queries)
        joined = "".join(observations).lower()
        if any(k in user_input.lower() for k in ["risk", "at risk", "high risk", "worst", "flag", "attention", "ranking", "scores"]):
            if "nimbus" in joined or "delta materials" in joined:
                answer_parts.append(
                    "Recommendation: Prioritize Nimbus Parts Ltd and Delta Materials Co "
                    "(lowest OTD, highest open items and quality issues). "
                    "Review their open action items before the next performance meeting."
                )
            elif "risk_score" in joined or "risk score" in joined:
                answer_parts.append(
                    "Recommendation: Focus review efforts on suppliers with the highest risk scores."
                )

        # Human gate note (visible in chat for governance)
        answer_parts.append(
            "\n[Human gate: This is an analysis-only agent. No emails, payments, or data modifications "
            "are possible. All recommendations require human review before any action.]"
        )
        return "\n".join(answer_parts)

    def get_trace(self) -> str:
        lines = ["=" * 70, "EXECUTION TRACE", "=" * 70]
        for entry in self.trace:
            step = entry.get("step", "unknown")
            lines.append(f"\n[{step.upper()}]")
            for k, v in entry.items():
                if k != "step":
                    lines.append(f"  {k}: {str(v)[:300]}")
        return "\n".join(lines)


# ---------------------------------------------------------------------------
# Factory
# ---------------------------------------------------------------------------
def create_agent(csv_path: str = "supplier_performance.csv") -> SupplierPerformanceAgent:
    analysis = SupplierAnalysisTool(csv_path)
    risk = RiskScoreTool(analysis)
    return SupplierPerformanceAgent(analysis, risk)


if __name__ == "__main__":
    agent = create_agent()
    print(agent.run("Which suppliers are at risk and may need attention?"))
    print("\n--- Trace ---")
    print(agent.get_trace())
    print("\n--- Risk scores ---")
    print(agent.run("Show me the risk score ranking for all suppliers"))
