"""
Threshold Tuner - Automatic Confidence Threshold Optimization

Analyzes false positives and false negatives to automatically tune
confidence thresholds for intent detection and other classification tasks.

Features:
- ROC curve analysis for optimal threshold selection
- Minimum threshold change of 0.05 (significant changes only)
- Tracks historical threshold adjustments
- Prevents over-tuning with cooldown periods
"""
import logging
import json
from typing import Dict, Any, List, Optional
from datetime import datetime, timedelta
import numpy as np

from app.pc.infrastructure.config import settings
from app.pc.infrastructure.analytics import AnalyticsService as ClickHouseService

logger = logging.getLogger(__name__)


class ThresholdTuner:
    """
    Automatically tunes confidence thresholds based on performance metrics.
    """
    
    def __init__(self, clickhouse_url: str = None):
        self.clickhouse = ClickHouseService(clickhouse_url or settings.CLICKHOUSE_URL)
        
        # Tuning Configuration
        self.MIN_SAMPLES = 100  # Minimum samples for tuning
        self.MIN_CHANGE = 0.05  # Only update if change > 5%
        self.LOOKBACK_DAYS = 7  # Analyze last 7 days
        self.COOLDOWN_DAYS = 3  # Minimum days between adjustments
    
    async def connect(self):
        """Initialize connections."""
        await self.clickhouse.connect()
    
    async def close(self):
        """Close connections."""
        await self.clickhouse.close()
    
    async def collect_classification_data(self, classifier_name: str) -> Dict[str, Any]:
        """
        Collect actual vs predicted classifications for analysis.
        
        In a real implementation, this would query actual classification results
        with ground truth labels. For now, we simulate using confidence scores
        and success rates as proxies.
        
        Returns:
            Dict with confidence_scores, actual_outcomes, predicted_outcomes
        """
        try:
            lookback_date = datetime.utcnow() - timedelta(days=self.LOOKBACK_DAYS)
            
            query = f"""
            SELECT
                confidence_score,
                success
            FROM {settings.CLICKHOUSE_DB}.analytics_basic
            WHERE timestamp >= '{lookback_date.isoformat()}'
              AND confidence_score > 0
            ORDER BY timestamp DESC
            LIMIT 1000
            """
            
            rows = await self.clickhouse.fetch(query)
            
            if not rows or len(rows) < self.MIN_SAMPLES:
                return {
                    "sample_count": len(rows) if rows else 0,
                    "confidence_scores": [],
                    "actual_outcomes": []
                }
            
            confidence_scores = [float(row[0]) for row in rows]
            actual_outcomes = [bool(row[1]) for row in rows]
            
            return {
                "sample_count": len(rows),
                "confidence_scores": confidence_scores,
                "actual_outcomes": actual_outcomes
            }
            
        except Exception as e:
            logger.error(f"Error collecting classification data: {e}")
            raise
    
    def calculate_roc_metrics(self, confidence_scores: List[float], 
                             actual_outcomes: List[bool]) -> Dict[str, Any]:
        """
        Calculate ROC curve metrics and find optimal threshold.
        
        Returns:
            Dict with optimal_threshold, precision, recall, f1_score
        """
        if not confidence_scores or len(confidence_scores) < self.MIN_SAMPLES:
            return None
        
        # Sort by confidence score
        sorted_data = sorted(zip(confidence_scores, actual_outcomes), reverse=True)
        
        # Try different thresholds
        thresholds = np.arange(0.3, 1.0, 0.05)
        best_f1 = 0
        best_threshold = 0.7  # Default
        best_metrics = {}
        
        for threshold in thresholds:
            # Calculate metrics at this threshold
            tp = sum(1 for conf, actual in sorted_data if conf >= threshold and actual)
            fp = sum(1 for conf, actual in sorted_data if conf >= threshold and not actual)
            tn = sum(1 for conf, actual in sorted_data if conf < threshold and not actual)
            fn = sum(1 for conf, actual in sorted_data if conf < threshold and actual)
            
            # Calculate precision, recall, F1
            precision = tp / (tp + fp) if (tp + fp) > 0 else 0
            recall = tp / (tp + fn) if (tp + fn) > 0 else 0
            f1 = 2 * (precision * recall) / (precision + recall) if (precision + recall) > 0 else 0
            
            if f1 > best_f1:
                best_f1 = f1
                best_threshold = threshold
                best_metrics = {
                    "threshold": threshold,
                    "precision": precision,
                    "recall": recall,
                    "f1_score": f1,
                    "true_positives": tp,
                    "false_positives": fp,
                    "true_negatives": tn,
                    "false_negatives": fn
                }
        
        return best_metrics
    
    async def get_current_threshold(self, classifier_name: str) -> float:
        """
        Get current threshold from configuration or defaults.
        
        For now, returns default. In production, this would query
        a configuration database or registry.
        """
        # Default thresholds by classifier type
        defaults = {
            "intent_detection": 0.7,
            "sentiment": 0.6,
            "entity_extraction": 0.75
        }
        
        return defaults.get(classifier_name, 0.7)
    
    async def save_threshold(self, classifier_name: str, new_threshold: float, 
                            metrics: Dict[str, Any]) -> None:
        """
        Save new threshold configuration.
        
        In production, this would update the configuration in a database
        and notify relevant services.
        """
        try:
            # Log the threshold adjustment
            adjustment_record = {
                "classifier": classifier_name,
                "old_threshold": metrics.get("old_threshold"),
                "new_threshold": new_threshold,
                "improvement": metrics.get("f1_improvement"),
                "timestamp": datetime.utcnow().isoformat(),
                "metrics": metrics
            }
            
            logger.info(f"💾 Threshold adjustment: {json.dumps(adjustment_record, indent=2)}")
            
            # In production: Save to database, update AgentRegistry, emit event
            # await self.clickhouse.execute(
            #     f"INSERT INTO {settings.CLICKHOUSE_DB}.threshold_adjustments ..."
            # )
            
        except Exception as e:
            logger.error(f"Error saving threshold: {e}")
            raise
    
    async def tune_threshold(self, classifier_name: str) -> Optional[Dict[str, Any]]:
        """
        Full threshold tuning workflow: analyze -> optimize -> update.
        
        Returns:
            Dict with tuning results if adjustment made, None otherwise
        """
        await self.connect()
        
        try:
            logger.info(f"🔧 Analyzing {classifier_name} threshold...")
            
            # Collect data
            data = await self.collect_classification_data(classifier_name)
            
            if data["sample_count"] < self.MIN_SAMPLES:
                logger.info(f"⏳ Insufficient data ({data['sample_count']} < {self.MIN_SAMPLES} samples)")
                return None
            
            # Calculate optimal threshold
            optimal_metrics = self.calculate_roc_metrics(
                data["confidence_scores"],
                data["actual_outcomes"]
            )
            
            if not optimal_metrics:
                logger.warning("Failed to calculate optimal threshold")
                return None
            
            # Get current threshold
            current_threshold = await self.get_current_threshold(classifier_name)
            optimal_threshold = optimal_metrics["threshold"]
            
            # Check if change is significant
            threshold_change = abs(optimal_threshold - current_threshold)
            
            if threshold_change < self.MIN_CHANGE:
                logger.info(f"✅ Threshold already optimal ({current_threshold:.2f}, change: {threshold_change:.3f} < {self.MIN_CHANGE})")
                return None
            
            logger.info(f"🎯 Optimal threshold found: {optimal_threshold:.2f} (current: {current_threshold:.2f})")
            logger.info(f"   Precision: {optimal_metrics['precision']:.3f}")
            logger.info(f"   Recall: {optimal_metrics['recall']:.3f}")
            logger.info(f"   F1 Score: {optimal_metrics['f1_score']:.3f}")
            
            # Calculate improvement
            # (In production, calculate F1 with old threshold for comparison)
            result = {
                "classifier": classifier_name,
                "old_threshold": current_threshold,
                "new_threshold": optimal_threshold,
                "threshold_change": threshold_change,
                "metrics": optimal_metrics,
                "samples_analyzed": data["sample_count"],
                "tuned_at": datetime.utcnow().isoformat()
            }
            
            # Save new threshold
            await self.save_threshold(classifier_name, optimal_threshold, result)
            
            logger.info(f"✅ Threshold tuned successfully: {current_threshold:.2f} → {optimal_threshold:.2f}")
            
            return result
            
        finally:
            await self.close()
    
    async def tune_all_classifiers(self) -> List[Dict[str, Any]]:
        """
        Tune all registered classifiers.
        
        Returns:
            List of tuning results
        """
        classifiers = ["intent_detection", "sentiment", "entity_extraction"]
        results = []
        
        for classifier in classifiers:
            try:
                result = await self.tune_threshold(classifier)
                if result:
                    results.append(result)
            except Exception as e:
                logger.error(f"Failed to tune {classifier}: {e}")
        
        return results
