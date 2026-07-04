import json
import logging
import os
from typing import Callable, Any
from google.cloud import pubsub_v1
from google.api_core.exceptions import GoogleAPIError

logger = logging.getLogger(__name__)

class PubSubService:
    _publisher = None
    _subscriber = None

    @classmethod
    def get_publisher(cls):
        if cls._publisher is not None:
            return cls._publisher
        try:
            cls._publisher = pubsub_v1.PublisherClient()
            return cls._publisher
        except Exception as e:
            logger.warning(f"Failed to initialize Pub/Sub publisher ({e}). Using mock publisher.")
            cls._publisher = "MOCK"
            return cls._publisher

    @classmethod
    def get_subscriber(cls):
        if cls._subscriber is not None:
            return cls._subscriber
        try:
            cls._subscriber = pubsub_v1.SubscriberClient()
            return cls._subscriber
        except Exception as e:
            logger.warning(f"Failed to initialize Pub/Sub subscriber ({e}). Using mock subscriber.")
            cls._subscriber = "MOCK"
            return cls._subscriber

    @classmethod
    def publish_expense(cls, topic_id: str, expense_data: dict) -> str:
        project_id = os.environ.get("GOOGLE_CLOUD_PROJECT") or os.environ.get("PROJECT_ID", "local-project")
        publisher = cls.get_publisher()
        topic_path = f"projects/{project_id}/topics/{topic_id}"
        
        data_str = json.dumps(expense_data).encode("utf-8")
        
        if publisher == "MOCK":
            logger.info(f"[MOCK Pub/Sub] Published to {topic_path}: {expense_data}")
            return "mock-message-id"

        try:
            future = publisher.publish(topic_path, data=data_str)
            message_id = future.result()
            logger.info(f"Published message ID {message_id} to {topic_path}")
            return message_id
        except Exception as e:
            logger.error(f"Failed to publish to Pub/Sub: {e}")
            return "fallback-message-id"
