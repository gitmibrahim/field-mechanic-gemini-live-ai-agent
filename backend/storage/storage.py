"""
Cloud Storage Clients
Firestore for checkpoints, GCS for manuals and photos
"""

import logging
from typing import Dict, Any, Optional
from google.cloud import firestore, storage

logger = logging.getLogger(__name__)

class FirestoreClient:
    """Firestore database client"""
    
    def __init__(self, project_id: str, db_id: str):
        self.project_id = project_id
        self.db_id = db_id
        self.client = firestore.AsyncClient(project=project_id, database=db_id)
        self.db = self.client
    
    async def save_checkpoint(self, session_id: str, checkpoint: Dict[str, Any]) -> None:
        """Save session checkpoint to Firestore"""
        try:
            doc_ref = self.db.collection("repair_sessions").document(session_id)
            await doc_ref.set(checkpoint)
            logger.info(f"Checkpoint saved to Firestore: {session_id}")
        except Exception as e:
            logger.error(f"Error saving checkpoint: {e}")
            raise
    
    async def get_checkpoint(self, session_id: str) -> Optional[Dict[str, Any]]:
        """Retrieve session checkpoint from Firestore"""
        try:
            doc_ref = self.db.collection("repair_sessions").document(session_id)
            doc = await doc_ref.get()
            if doc.exists:
                return doc.to_dict()
            return None
        except Exception as e:
            logger.error(f"Error retrieving checkpoint: {e}")
            return None
    
    async def search_manuals(self, query: str, model_id: str) -> Dict[str, Any]:
        """Search for manual pages (stub for vector search)"""
        try:
            # In production, use vector embeddings + Firestore indexing
            docs = self.db.collection("repair_manuals").where(
                "model_id", "==", model_id
            ).where(
                "keywords", "array-contains", query.lower()
            ).stream()
            
            results = [doc.to_dict() async for doc in docs]
            return {"results": results}
        except Exception as e:
            logger.error(f"Error searching manuals: {e}")
            return {"results": []}

class GCSClient:
    """Google Cloud Storage client"""
    
    def __init__(self, project_id: str, bucket_name: str):
        self.project_id = project_id
        self.bucket_name = bucket_name
        self.storage_client = storage.Client(project=project_id)
        self.bucket = self.storage_client.bucket(bucket_name)
    
    async def upload_photo(self, session_id: str, photo_bytes: bytes, photo_name: str) -> str:
        """Upload repair photo to GCS"""
        try:
            blob_path = f"sessions/{session_id}/photos/{photo_name}"
            blob = self.bucket.blob(blob_path)
            blob.upload_from_string(photo_bytes)
            logger.info(f"Photo uploaded to GCS: {blob_path}")
            return f"gs://{self.bucket_name}/{blob_path}"
        except Exception as e:
            logger.error(f"Error uploading photo: {e}")
            raise
    
    async def get_manual_pdf(self, model_id: str, manual_name: str) -> bytes:
        """Download OEM manual PDF from GCS"""
        try:
            blob_path = f"manuals/{model_id}/{manual_name}"
            blob = self.bucket.blob(blob_path)
            content = blob.download_as_bytes()
            logger.info(f"Manual downloaded from GCS: {blob_path}")
            return content
        except Exception as e:
            logger.error(f"Error downloading manual: {e}")
            raise

