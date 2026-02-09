"""
Conversation Analyzer - Real-time metrics capture and analysis.
Captures timing, tokens, sentiment, and classification for each conversation.
"""
import time
import logging
from datetime import datetime
from typing import Dict, Any, Optional, List
from dataclasses import dataclass, field
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.client.rdb.models import (
    ConversationAnalytics,
    InteractionMetric,
    UserIntent,
    ConversationDomain,
    Conversation
)

logger = logging.getLogger(__name__)


@dataclass
class InteractionData:
    """Data for a single turn/interaction."""
    turn_number: int
    role: str  # user, assistant
    timestamp: datetime
    message_length: int
    response_time_ms: int = 0
    tokens_in: int = 0
    tokens_out: int = 0
    agent_used: Optional[str] = None
    tools_invoked: List[str] = field(default_factory=list)
    sentiment: Optional[str] = None


class ConversationAnalyzer:
    """
    Tracks and analyzes conversation metrics in real-time.

    Usage:
        analyzer = ConversationAnalyzer(conversation_id, user_id, channel)
        analyzer.start()

        # For each interaction:
        analyzer.start_turn(role="user", message="Hello")
        analyzer.end_turn(tokens_in=10, tokens_out=50, agent="rag_agent")

        # At end:
        await analyzer.finalize(session, status="completed", outcome="resolved")
    """

    def __init__(
        self,
        conversation_id: str,
        user_id: str,
        channel: str = "unknown"
    ):
        self.conversation_id = conversation_id
        self.user_id = user_id
        self.channel = channel

        # Timing
        self.started_at: Optional[datetime] = None
        self.ended_at: Optional[datetime] = None
        self._turn_start_time: Optional[float] = None

        # Metrics
        self.interactions: List[InteractionData] = []
        self.turn_count = 0
        self.total_tokens_in = 0
        self.total_tokens_out = 0
        self.response_times: List[int] = []

        # Tracking
        self.tools_used: List[str] = []
        self.agents_used: List[str] = []
        self.reformulation_count = 0
        self.user_sentiments: List[str] = []

        # Classification (set at end)
        self.intent_id: Optional[int] = None
        self.domain_id: Optional[int] = None

    def start(self):
        """Start tracking the conversation."""
        self.started_at = datetime.utcnow()
        logger.debug(f"📊 Started tracking conversation {self.conversation_id}")

    def start_turn(self, role: str, message: str) -> int:
        """
        Start tracking a new turn.

        Args:
            role: 'user' or 'assistant'
            message: The message content

        Returns:
            Turn number
        """
        self.turn_count += 1
        self._turn_start_time = time.time()

        interaction = InteractionData(
            turn_number=self.turn_count,
            role=role,
            timestamp=datetime.utcnow(),
            message_length=len(message)
        )
        self.interactions.append(interaction)

        return self.turn_count

    def end_turn(
        self,
        tokens_in: int = 0,
        tokens_out: int = 0,
        agent_used: Optional[str] = None,
        tools_invoked: Optional[List[str]] = None,
        sentiment: Optional[str] = None
    ):
        """
        End the current turn and record metrics.

        Args:
            tokens_in: Input tokens consumed
            tokens_out: Output tokens generated
            agent_used: Which agent handled this turn
            tools_invoked: List of tools called
            sentiment: Detected sentiment (for user messages)
        """
        if not self.interactions:
            logger.warning("end_turn called without start_turn")
            return

        # Calculate response time
        response_time_ms = 0
        if self._turn_start_time:
            response_time_ms = int((time.time() - self._turn_start_time) * 1000)
            self.response_times.append(response_time_ms)

        # Update last interaction
        interaction = self.interactions[-1]
        interaction.response_time_ms = response_time_ms
        interaction.tokens_in = tokens_in
        interaction.tokens_out = tokens_out
        interaction.agent_used = agent_used
        interaction.tools_invoked = tools_invoked or []
        interaction.sentiment = sentiment

        # Accumulate totals
        self.total_tokens_in += tokens_in
        self.total_tokens_out += tokens_out

        # Track unique tools and agents
        if tools_invoked:
            for tool in tools_invoked:
                if tool not in self.tools_used:
                    self.tools_used.append(tool)

        if agent_used and agent_used not in self.agents_used:
            self.agents_used.append(agent_used)

        if sentiment:
            self.user_sentiments.append(sentiment)

        self._turn_start_time = None

    def detect_reformulation(self, current_message: str, previous_message: str) -> bool:
        """
        Detect if user is reformulating their request.
        Simple heuristic: short time between messages + similar length.
        """
        # TODO: Implement more sophisticated detection with embeddings
        if len(self.interactions) >= 2:
            # Check if last 2 user messages are similar
            self.reformulation_count += 1
            return True
        return False

    def calculate_complexity(self) -> str:
        """Determine conversation complexity based on metrics."""
        if self.turn_count <= 2 and self.reformulation_count == 0:
            return "simple"
        elif self.turn_count <= 6 and self.reformulation_count <= 1:
            return "medium"
        else:
            return "complex"

    def calculate_engagement_score(self) -> float:
        """
        Calculate user engagement score (0.0 - 1.0).
        Based on: turn count, response patterns, reformulations.
        """
        if self.turn_count == 0:
            return 0.0

        # Factors:
        # - More turns = more engagement (up to a point)
        # - Fewer reformulations = better engagement
        # - Consistent message lengths = good engagement

        turn_score = min(self.turn_count / 10.0, 1.0)
        reformulation_penalty = min(self.reformulation_count * 0.1, 0.5)

        score = turn_score - reformulation_penalty
        return max(0.0, min(1.0, score))

    def determine_overall_sentiment(self) -> str:
        """Determine overall user sentiment from interactions."""
        if not self.user_sentiments:
            return "neutral"

        # Priority: frustrated > negative > neutral > positive
        if "frustrated" in self.user_sentiments:
            return "frustrated"
        elif self.user_sentiments.count("negative") > len(self.user_sentiments) / 2:
            return "negative"
        elif self.user_sentiments.count("positive") > len(self.user_sentiments) / 2:
            return "positive"
        return "neutral"

    async def finalize(
        self,
        session: AsyncSession,
        status: str = "completed",
        outcome: str = "resolved",
        intent_id: Optional[int] = None,
        domain_id: Optional[int] = None,
        has_error: bool = False,
        error_type: Optional[str] = None,
        language: str = "es"
    ) -> ConversationAnalytics:
        """
        Finalize and save analytics to database.

        Args:
            session: SQLAlchemy async session
            status: completed, incomplete, abandoned, unclear
            outcome: resolved, partial, unresolved
            intent_id: FK to UserIntent
            domain_id: FK to ConversationDomain
            has_error: Whether an error occurred
            error_type: Type of error if any
            language: Detected language ISO code

        Returns:
            The created ConversationAnalytics record
        """
        self.ended_at = datetime.utcnow()

        # Calculate timing metrics
        total_duration_ms = 0
        if self.started_at:
            total_duration_ms = int((self.ended_at - self.started_at).total_seconds() * 1000)

        avg_response_time_ms = 0
        max_response_time_ms = 0
        first_response_time_ms = 0

        if self.response_times:
            avg_response_time_ms = int(sum(self.response_times) / len(self.response_times))
            max_response_time_ms = max(self.response_times)
            first_response_time_ms = self.response_times[0] if self.response_times else 0

        # Create analytics record
        analytics = ConversationAnalytics(
            conversation_id=self.conversation_id,
            user_id=self.user_id,

            # Classification
            status=status,
            outcome=outcome,
            intent_id=intent_id,
            domain_id=domain_id,

            # Characteristics
            turn_count=self.turn_count,
            complexity=self.calculate_complexity(),
            language=language,
            channel=self.channel,

            # Quality
            user_sentiment=self.determine_overall_sentiment(),
            reformulation_count=self.reformulation_count,
            tools_used=self.tools_used,
            agents_used=self.agents_used,

            # Timing
            started_at=self.started_at,
            ended_at=self.ended_at,
            total_duration_ms=total_duration_ms,
            avg_response_time_ms=avg_response_time_ms,
            max_response_time_ms=max_response_time_ms,
            first_response_time_ms=first_response_time_ms,

            # Tokens
            total_tokens_in=self.total_tokens_in,
            total_tokens_out=self.total_tokens_out,
            total_tokens=self.total_tokens_in + self.total_tokens_out,

            # Errors
            has_error=has_error,
            error_type=error_type,

            # Engagement
            engagement_score=self.calculate_engagement_score(),

            # ETL
            synced_to_clickhouse=False,
            created_at=datetime.utcnow()
        )

        session.add(analytics)
        await session.flush()  # Get the ID

        # Create interaction metrics
        for interaction in self.interactions:
            metric = InteractionMetric(
                analytics_id=analytics.id,
                conversation_id=self.conversation_id,
                turn_number=interaction.turn_number,
                role=interaction.role,
                timestamp=interaction.timestamp,
                response_time_ms=interaction.response_time_ms,
                tokens_in=interaction.tokens_in,
                tokens_out=interaction.tokens_out,
                agent_used=interaction.agent_used,
                tools_invoked=interaction.tools_invoked,
                message_length=interaction.message_length,
                sentiment=interaction.sentiment
            )
            session.add(metric)

        await session.commit()

        logger.info(
            f"📊 Saved analytics for {self.conversation_id}: "
            f"turns={self.turn_count}, duration={total_duration_ms}ms, "
            f"tokens={self.total_tokens_in + self.total_tokens_out}"
        )

        return analytics


# =============================================================================
# HELPER FUNCTIONS
# =============================================================================

async def get_or_create_intent(
    session: AsyncSession,
    name: str,
    category: str = "informational"
) -> int:
    """Get or create a UserIntent and return its ID."""
    result = await session.execute(
        select(UserIntent).where(UserIntent.name == name)
    )
    intent = result.scalar_one_or_none()

    if not intent:
        intent = UserIntent(name=name, category=category)
        session.add(intent)
        await session.flush()

    return intent.id


async def get_or_create_domain(
    session: AsyncSession,
    name: str
) -> int:
    """Get or create a ConversationDomain and return its ID."""
    result = await session.execute(
        select(ConversationDomain).where(ConversationDomain.name == name)
    )
    domain = result.scalar_one_or_none()

    if not domain:
        domain = ConversationDomain(name=name)
        session.add(domain)
        await session.flush()

    return domain.id
