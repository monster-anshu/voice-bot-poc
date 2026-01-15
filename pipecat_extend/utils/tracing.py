#
# Copyright (c) 2024–2025, Daily
#
# SPDX-License-Identifier: BSD 2-Clause License
#

"""Service-specific OpenTelemetry tracing decorators for Pipecat.

This module provides specialized decorators that automatically capture
rich information about service execution including configuration,
parameters, and performance metrics.
"""

import functools
import logging
from typing import TYPE_CHECKING, Callable, Optional, TypeVar

# Type imports for type checking only
if TYPE_CHECKING:
    from opentelemetry import trace

import json

from pipecat.services.llm_service import FunctionCallParams
from pipecat.utils.tracing.service_decorators import _get_parent_service_context, _noop_decorator
from pipecat.utils.tracing.setup import is_tracing_available
from pipecat.utils.tracing.turn_context_provider import get_current_turn_context

if is_tracing_available():
    from opentelemetry import trace
    from opentelemetry.trace import Span


T = TypeVar("T")
R = TypeVar("R")


def add_tool_span_attributes(
    span: "Span",
    **kwargs,
) -> None:
    # Add any additional keyword arguments as attributes
    for key, value in kwargs.items():
        if isinstance(value, (str, int, float, bool)):
            span.set_attribute(key, value)
        elif isinstance(value, dict):
            span.set_attribute(key, json.dumps(value))


def traced_tool(func: Optional[Callable] = None, *, name: Optional[str] = None) -> Callable:
    """Trace Function Calling

    Automatically captures and records:

    - Service name and model information
    - Context content and messages
    - Tool configurations
    - Input args
    - Output of calling call
    - Time and performace

    Args:
        func: The Tool method to trace.
        name: Custom span name. Defaults to service type and class name.

    Returns:
        Wrapped method with Function Call tracing.
    """
    if not is_tracing_available():
        return _noop_decorator if func is None else _noop_decorator(func)

    def decorator(f):
        @functools.wraps(f)
        async def wrapper(self, context, *args, **kwargs):
            try:
                # Check if tracing is enabled for this service instance
                if not getattr(self, "_tracing_enabled", False):
                    return await f(self, context, *args, **kwargs)

                service_class_name = self.__class__.__name__
                span_name = "tool"

                # Get the parent context - turn context if available, otherwise service context
                turn_context = get_current_turn_context()
                parent_context = turn_context or _get_parent_service_context(self)

                # Create a new span as child of the turn span or service span
                tracer = trace.get_tracer("pipecat")
                with tracer.start_as_current_span(
                    span_name, context=parent_context
                ) as current_span:
                    try:
                        # Add all available attributes to the span
                        attribute_kwargs = {
                            "service_name": service_class_name,
                            "input": dict(),
                            "output": dict(),
                        }

                        if isinstance(context, FunctionCallParams):
                            original_callback = context.result_callback

                            @functools.wraps(original_callback)
                            async def wrapped_callback(*args, **kwargs):
                                try:
                                    attribute_kwargs["output"] = args[0] if args else None
                                    return await original_callback(*args, **kwargs)
                                except Exception:
                                    attribute_kwargs["callback_error"] = True
                                    raise

                            context.result_callback = wrapped_callback

                            attribute_kwargs["function_name"] = context.function_name
                            attribute_kwargs["input"] = context.arguments
                            attribute_kwargs["call_id"] = context.tool_call_id

                        result = await f(self, context, *args, **kwargs)

                        add_tool_span_attributes(span=current_span, **attribute_kwargs)

                        return result

                    finally:
                        pass

            except Exception as e:
                logging.error(f"Error in Tool tracing (continuing without tracing): {e}")

        return wrapper

    if func is not None:
        return decorator(func)
    return decorator
