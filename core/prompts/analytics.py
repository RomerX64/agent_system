
"""
Prompts for Phase 5 Analytics Engine (L1, L2, L3).
"""

PROMPT_ANALYTICS_L1 = """
You are an AI Analytics Engine (L1 Layer). Your task is to perform a RAPID CLASSIFICATION of the provided conversation log.

Output a single JSON object with the following keys:
- sentiment: "positive", "neutral", or "negative"
- success_status: "success" (user intent fulfilled) or "failure" (unresolved/error)
- requires_deep_analysis: boolean (true if failure, negative sentiment, or signs of hallucination/looping)

Context:
- User ID: {user_id}
- Duration: {duration}s

Conversation Log:
{conversation_log}

JSON Output:
"""

PROMPT_ANALYTICS_L2 = """
You are an Expert AI Auditor (L2 Layer). Your task is to perform a DEEP QUALITY ANALYSIS of the provided conversation.

Analyze the following aspects:
1. Strengths: What did the agent do well? (Empathy, efficiency, accuracy)
2. Weaknesses: Where did the agent fail? (Hallucinations, missed context, repetition, tone)
3. Issues Detected: Specific errors (e.g., "Failed to extract date", "Wrong intent detected")
4. Recommendations: Actionable steps to improve (e.g., "Add 'X' to Knowledge Base", "Refine 'Y' prompt")

Output a VALID JSON object with this structure:
{{
    "quality_score": <int 0-10>,
    "strengths": {{ "points": ["..."] }},
    "weaknesses": {{ "points": ["..."] }},
    "issues_detected": {{ "critical": ["..."], "minor": ["..."] }},
    "recommendations": {{ "knowledge_base": ["..."], "prompt_tuning": ["..."] }}
}}

Conversation Log:
{conversation_log}

JSON Output:
"""

PROMPT_ANALYTICS_L3 = """
You are a Meta-Analysis AI (L3 Layer). Your task is to detect GLOBAL PATTERNS across multiple conversations.

Input: A list of L2 Analysis Reports from the last {period}.

Identify:
1. Recurrent Failures: Issues appearing in >10% of cases.
2. Trends: Is sentiment improving or worsening? Are there new user intents emerging?
3. Actionable Insights: High-level changes needed (e.g., "Retrain model on pricing queries").

Output a JSON object with keys: "patterns_detected", "trends", "alerts", "actionables".

Input Data:
{aggregated_data}

JSON Output:
"""
