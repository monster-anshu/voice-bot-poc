from pipecat.metrics.metrics import (
    MetricsData,
)


class STTUsageMetricsData(MetricsData):
    """Speech-to-Text usage metrics data."""

    start: float
    end: float
    duration: float
