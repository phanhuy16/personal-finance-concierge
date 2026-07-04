import datetime
import logging
import os
from typing import List, Dict, Any, Optional
from google.cloud import firestore
from google.api_core.exceptions import GoogleAPIError

logger = logging.getLogger(__name__)

class FirestoreService:
    _client = None
    _mock_db: Dict[str, Dict[str, Any]] = {}

    @classmethod
    def get_client(cls):
        if cls._client is not None:
            return cls._client

        # Try to initialize Google Cloud Firestore
        project_id = os.environ.get("GOOGLE_CLOUD_PROJECT") or os.environ.get("PROJECT_ID")
        try:
            if project_id:
                cls._client = firestore.Client(project=project_id)
                logger.info(f"Firestore client initialized for project: {project_id}")
            else:
                cls._client = firestore.Client()
                logger.info("Firestore client initialized with default project credentials")
            return cls._client
        except Exception as e:
            logger.warning(f"Failed to initialize Firestore client ({e}). Falling back to In-Memory mock storage.")
            cls._client = "MOCK"
            return cls._client

    @classmethod
    def reset_mock_db(cls):
        cls._mock_db = {"expenses": {}, "budgets": {}}

    @classmethod
    def get_collection(cls, collection_name: str) -> List[Dict[str, Any]]:
        client = cls.get_client()
        if client == "MOCK":
            return list(cls._mock_db.setdefault(collection_name, {}).values())

        try:
            docs = client.collection(collection_name).stream()
            result = []
            for doc in docs:
                data = doc.to_dict()
                data["id"] = doc.id
                result.append(data)
            return result
        except Exception as e:
            logger.error(f"Firestore get_collection failed: {e}. Returning mock data.")
            return list(cls._mock_db.setdefault(collection_name, {}).values())

    @classmethod
    def get_document(cls, collection_name: str, doc_id: str) -> Optional[Dict[str, Any]]:
        client = cls.get_client()
        if client == "MOCK":
            return cls._mock_db.setdefault(collection_name, {}).get(doc_id)

        try:
            doc_ref = client.collection(collection_name).document(doc_id)
            doc = doc_ref.get()
            if doc.exists:
                data = doc.to_dict()
                data["id"] = doc.id
                return data
            return None
        except Exception as e:
            logger.error(f"Firestore get_document failed: {e}.")
            return cls._mock_db.setdefault(collection_name, {}).get(doc_id)

    @classmethod
    def create_document(cls, collection_name: str, data: Dict[str, Any], doc_id: Optional[str] = None) -> str:
        client = cls.get_client()
        if doc_id is None:
            import uuid
            doc_id = str(uuid.uuid4())

        if "id" not in data:
            data["id"] = doc_id

        if client == "MOCK":
            cls._mock_db.setdefault(collection_name, {})[doc_id] = data
            return doc_id

        try:
            doc_ref = client.collection(collection_name).document(doc_id)
            doc_ref.set(data)
            return doc_id
        except Exception as e:
            logger.error(f"Firestore create_document failed: {e}. Saving to mock storage.")
            cls._mock_db.setdefault(collection_name, {})[doc_id] = data
            return doc_id

    @classmethod
    def delete_document(cls, collection_name: str, doc_id: str) -> bool:
        client = cls.get_client()
        if client == "MOCK":
            collection = cls._mock_db.setdefault(collection_name, {})
            if doc_id in collection:
                del collection[doc_id]
                return True
            return False

        try:
            doc_ref = client.collection(collection_name).document(doc_id)
            doc_ref.delete()
            return True
        except Exception as e:
            logger.error(f"Firestore delete_document failed: {e}.")
            collection = cls._mock_db.setdefault(collection_name, {})
            if doc_id in collection:
                del collection[doc_id]
                return True
            return False
