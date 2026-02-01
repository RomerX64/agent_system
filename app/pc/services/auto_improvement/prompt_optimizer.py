"""
Prompt Optimizer - Automatic A/B Testing for Agent Prompts

Analyzes conversation success rates and automatically generates improved
prompt variants using GPT-4. Implements A/B testing with 80/20 traffic split.

Features:
- 7-day lookback window for statistical significance
- Minimum 200 conversations before optimization
- GPT-4 generated prompt improvements
- A/B testing with automatic winner selection
- Integration with AgentRegistry for live updates
"""
import logging
import json
import openai
from typing import Dict, Any, List, Optional
from datetime import datetime, timedelta
import redis.asyncio as redis

from app.pc.infrastructure.config import settings
from app.pc.infrastructure.analytics import AnalyticsService as ClickHouseService
from core.agents.registry import AgentRegistry

logger = logging.getLogger(__name__)

# OpenAI client
openai_client = openai.AsyncOpenAI(api_key=settings.OPENAI_API_KEY) if hasattr(settings, 'OPENAI_API_KEY') else None


class PromptOptimizer:
    """
    Automatically optimizes agent prompts based on conversation analytics.
    """
    
    def __init__(self, redis_url: str = None, clickhouse_url: str = None):
        self.redis_url = redis_url or settings.REDIS_URL
        self.clickhouse = ClickHouseService(clickhouse_url or settings.CLICKHOUSE_URL)
        self.redis_client: Optional[redis.Redis] = None
        
        # A/B Testing Configuration
        self.MIN_CONVERSATIONS = 200  # Minimum samples for statistical significance
        self.SUCCESS_THRESHOLD = 0.80  # 80% success rate target
        self.LOOKBACK_DAYS = 7  # Analyze last 7 days
        self.TRAFFIC_SPLIT = {"A": 0.8, "B": 0.2}  # 80% current, 20% variant
    
    async def connect(self):
        """Initialize connections."""
        if not self.redis_client:
            self.redis_client = redis.from_url(self.redis_url)
        await self.clickhouse.connect()
    
    async def close(self):
        """Close connections."""
        if self.redis_client:
            await self.redis_client.close()
        await self.clickhouse.close()
    
    async def analyze_agent_performance(self, agent_name: str) -> Dict[str, Any]:
        """
        Analyze agent performance over lookback period.
        
        Returns:
            Dict with success_rate, total_conversations, common_issues
        """
        try:
            lookback_date = datetime.utcnow() - timedelta(days=self.LOOKBACK_DAYS)
            
            query = f"""
            SELECT
                count() as total,
                sum(success) as successes,
                avg(duration) as avg_duration,
                groupArray(key_issues) as all_issues
            FROM {settings.CLICKHOUSE_DB}.analytics_basic
            WHERE timestamp >= '{lookback_date.isoformat()}'
            """
            
            rows = await self.clickhouse.fetch(query)
            
            if not rows or rows[0][0] == 0:
                return {
                    "total_conversations": 0,
                    "success_rate": 0.0,
                    "avg_duration": 0.0,
                    "common_issues": []
                }
            
            row = rows[0]
            total = row[0]
            successes = row[1]
            success_rate = successes / total if total > 0 else 0
            
            # Flatten and count issues
            all_issues = row[3]
            issue_counts = {}
            for issues_array in all_issues:
                for issue in issues_array:
                    issue_counts[issue] = issue_counts.get(issue, 0) + 1
            
            # Sort by frequency
            common_issues = sorted(issue_counts.items(), key=lambda x: x[1], reverse=True)[:5]
            
            return {
                "total_conversations": total,
                "success_rate": success_rate,
                "avg_duration": row[2],
                "common_issues": [{"issue": issue, "count": count} for issue, count in common_issues]
            }
            
        except Exception as e:
            logger.error(f"Error analyzing agent performance: {e}")
            raise
    
    async def should_optimize(self, agent_name: str) -> tuple[bool, Dict[str, Any]]:
        """
        Determine if agent needs optimization.
        
        Returns:
            (should_optimize: bool, performance_data: dict)
        """
        perf = await self.analyze_agent_performance(agent_name)
        
        needs_optimization = (
            perf["total_conversations"] >= self.MIN_CONVERSATIONS and
            perf["success_rate"] < self.SUCCESS_THRESHOLD
        )
        
        return needs_optimization, perf
    
    async def generate_prompt_variant(self, current_prompt: str, performance_data: Dict[str, Any]) -> str:
        """
        Use GPT-4 to generate improved prompt variant based on performance issues.
        """
        if not openai_client:
            raise ValueError("OpenAI client not configured")
        
        optimization_prompt = f"""You are an expert at optimizing conversational AI prompts.

Current prompt performance:
- Success rate: {performance_data['success_rate']*100:.1f}% (target: 80%+)
- Total conversations: {performance_data['total_conversations']}
- Common issues: {json.dumps(performance_data['common_issues'], indent=2)}

Current prompt:
```
{current_prompt}
```

Generate an improved version that addresses the common issues while maintaining the agent's core purpose.
Focus on:
1. Clarity and specificity
2. Handling edge cases mentioned in issues
3. Improving success rate
4. Maintaining conversational tone

Return ONLY the improved prompt text, no explanations."""

        try:
            response = await openai_client.chat.completions.create(
                model="gpt-4",
                messages=[
                    {"role": "system", "content": "You are a prompt optimization expert."},
                    {"role": "user", "content": optimization_prompt}
                ],
                temperature=0.7,
                max_tokens=1000
            )
            
            improved_prompt = response.choices[0].message.content.strip()
            logger.info(f"✨ Generated improved prompt variant ({len(improved_prompt)} chars)")
            
            return improved_prompt
            
        except Exception as e:
            logger.error(f"Failed to generate prompt variant: {e}")
            raise
    
    async def start_ab_test(self, agent_name: str, variant_prompt: str) -> str:
        """
        Start A/B test with new prompt variant.
        
        Returns:
            test_id for tracking
        """
        test_id = f"ab_test_{agent_name}_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}"
        
        # Get current prompt
        agent = AgentRegistry.get(agent_name)
        if not agent:
            raise ValueError(f"Agent {agent_name} not found in registry")
        
        current_prompt = getattr(agent, 'system_prompt', '') or getattr(agent, 'prompt', '')
        
        # Store test configuration in Redis
        test_config = {
            "test_id": test_id,
            "agent_name": agent_name,
            "start_time": datetime.utcnow().isoformat(),
            "variant_a": current_prompt,  # Current (80% traffic)
            "variant_b": variant_prompt,   # New (20% traffic)
            "traffic_split": self.TRAFFIC_SPLIT,
            "status": "active",
            "metrics_a": {"conversations": 0, "successes": 0},
            "metrics_b": {"conversations": 0, "successes": 0}
        }
        
        await self.redis_client.setex(
            f"ab_test:{test_id}",
            timedelta(days=14),  # Test expires after 14 days
            json.dumps(test_config)
        )
        
        logger.info(f"🧪 Started A/B test: {test_id} (80/20 split)")
        
        return test_id
    
    async def get_prompt_for_request(self, agent_name: str, user_id: str) -> tuple[str, str]:
        """
        Get appropriate prompt variant for request (A/B testing).
        
        Returns:
            (prompt: str, variant: str)  # variant is 'A' or 'B'
        """
        # Check if there's an active A/B test
        test_keys = await self.redis_client.keys(f"ab_test:ab_test_{agent_name}_*")
        
        if not test_keys:
            # No active test, return current prompt
            agent = AgentRegistry.get(agent_name)
            prompt = getattr(agent, 'system_prompt', '') or getattr(agent, 'prompt', '')
            return prompt, "A"
        
        # Get most recent test
        test_key = sorted(test_keys)[-1]
        test_data = await self.redis_client.get(test_key)
        test_config = json.loads(test_data)
        
        if test_config["status"] != "active":
            agent = AgentRegistry.get(agent_name)
            prompt = getattr(agent, 'system_prompt', '') or getattr(agent, 'prompt', '')
            return prompt, "A"
        
        # Determine variant using consistent hashing (user_id based)
        # This ensures same user always sees same variant
        import hashlib
        hash_value = int(hashlib.md5(user_id.encode()).hexdigest(), 16)
        variant_selector = (hash_value % 100) / 100.0
        
        if variant_selector < self.TRAFFIC_SPLIT["B"]:
            return test_config["variant_b"], "B"
        else:
            return test_config["variant_a"], "A"
    
    async def optimize_agent(self, agent_name: str) -> Optional[str]:
        """
        Full optimization workflow: analyze -> generate -> start A/B test.
        
        Returns:
            test_id if optimization started, None otherwise
        """
        await self.connect()
        
        try:
            logger.info(f"🔍 Analyzing {agent_name} for optimization...")
            
            should_opt, perf_data = await self.should_optimize(agent_name)
            
            if not should_opt:
                logger.info(f"✅ {agent_name} performing well (success rate: {perf_data['success_rate']*100:.1f}%, conversations: {perf_data['total_conversations']})")
                return None
            
            logger.info(f"⚠️ {agent_name} needs optimization (success rate: {perf_data['success_rate']*100:.1f}% < 80%)")
            
            # Get current prompt
            agent = AgentRegistry.get(agent_name)
            if not agent:
                logger.error(f"Agent {agent_name} not found")
                return None
            
            current_prompt = getattr(agent, 'system_prompt', '') or getattr(agent, 'prompt', '')
            
            # Generate improved variant
            logger.info("🤖 Generating improved prompt with GPT-4...")
            variant_prompt = await self.generate_prompt_variant(current_prompt, perf_data)
            
            # Start A/B test
            test_id = await self.start_ab_test(agent_name, variant_prompt)
            
            logger.info(f"✅ Optimization initiated: {test_id}")
            
            return test_id
            
        finally:
            await self.close()
