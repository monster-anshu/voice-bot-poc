import json
from datetime import datetime

from fastapi import WebSocket
from loguru import logger
from pipecat.runner.utils import _detect_transport_type_from_message


async def parse_telephony_websocket(websocket: WebSocket):
    """Parse telephony WebSocket messages and return transport type and call data.

    Returns:
        tuple: (transport_type: str, call_data: dict)

        call_data contains provider-specific fields:

        - Acefone::

            {
                "stream_id": str,
                "call_id": str,
                "body": dict
            }

    Example usage::

        transport_type, call_data = await parse_telephony_websocket(websocket)
        if transport_type == "twilio":
            user_id = call_data["body"]["user_id"]
    """
    # Read first two messages
    start_data = websocket.iter_text()

    try:
        # First message
        first_message_raw = await start_data.__anext__()
        logger.trace(f"First message: {first_message_raw}")
        try:
            first_message = json.loads(first_message_raw)
        except json.JSONDecodeError:
            first_message = {}

        # Second message
        second_message_raw = await start_data.__anext__()
        logger.trace(f"Second message: {second_message_raw}")
        try:
            second_message = json.loads(second_message_raw)
        except json.JSONDecodeError:
            second_message = {}

        # Try auto-detection on both messages
        detected_type_first = _detect_transport_type_from_message(first_message)
        detected_type_second = _detect_transport_type_from_message(second_message)

        # Use the successful detection
        if detected_type_first != "unknown":
            transport_type = detected_type_first
            call_data_raw = first_message
            logger.debug(f"Detected transport: {transport_type} (from first message)")
        elif detected_type_second != "unknown":
            transport_type = detected_type_second
            call_data_raw = second_message
            logger.debug(f"Detected transport: {transport_type} (from second message)")
        else:
            transport_type = "unknown"
            call_data_raw = second_message
            logger.warning("Could not auto-detect transport type")
        # Extract provider-specific data
        if transport_type == "twilio":
            start_data = call_data_raw.get("start", {})
            body_data = start_data.get("customParameters", {}) or {}
            direction = start_data.get("direction")

            body_data["customer_number"] = (
                start_data.get("from", None)
                if direction == "inbound"
                else start_data.get("to", None)
            )
            body_data["did_number"] = (
                start_data.get("to", None)
                if direction == "inbound"
                else start_data.get("from", None)
            )

            body_data["call_id"] = start_data.get("callSid")
            now = datetime.now()
            body_data["call_time"] = now.strftime("%H:%M:%S")  # 16:32:10
            body_data["call_date"] = now.strftime("%b %d %Y")  # Jan 26 2025
            body_data["call_datetime_iso"] = now.isoformat()  # 2026-01-15T16:32:10.123456
            body_data["call_datetime"] = now.strftime("%b %d %Y, %H:%M:%S")

            call_data = {
                "stream_id": start_data.get("streamSid"),
                "call_id": start_data.get("callSid"),
                # All custom parameters
                "body": body_data,
            }
        else:
            call_data = {}

        logger.debug(f"Parsed - Type: {transport_type}, Data: {call_data}")
        return transport_type, call_data

    except Exception as e:
        logger.error(f"Error parsing telephony WebSocket: {e}")
        raise
