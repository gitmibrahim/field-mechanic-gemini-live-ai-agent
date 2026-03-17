"""
GCS Client

Handles:
- Manual PDF storage and retrieval
- Session photo uploads
- Repair history archives
"""

import logging
from google.cloud import storage
from typing import Optional
import asyncio

logger = logging.getLogger(__name__)

class GCSClient:
    def __init__(self, project_id: str, bucket_name: str):
        self.client = storage.Client(project=project_id)
        self.bucket = self.client.bucket(bucket_name)
    
    async def upload_session_photo(
        self,
        session_id: str,
        image_data: bytes,
        filename: str
    ) -> str:
        """Upload repair session photo"""
        try:
            blob_path = f"sessions/{session_id}/photos/{filename}"
            blob = self.bucket.blob(blob_path)
            blob.upload_from_string(image_data, content_type="image/jpeg")
            logger.info(f"Uploaded photo to {blob_path}")
            return blob_path
        except Exception as e:
            logger.error(f"Error uploading photo: {e}")
            raise
    
    async def get_manual(self, model_id: str, manual_name: str) -> Optional[bytes]:
        """Retrieve manual PDF"""
        try:
            blob_path = f"manuals/{model_id}/{manual_name}"
            blob = self.bucket.blob(blob_path)
            data = blob.download_as_bytes()
            return data
        except Exception as e:
            logger.error(f"Error retrieving manual: {e}")
            return None
    
    async def list_manuals(self, model_id: str) -> list:
        """List available manuals for model"""
        try:
            blobs = self.client.list_blobs(
                self.bucket.name,
                prefix=f"manuals/{model_id}/"
            )
            return [blob.name for blob in blobs]
        except Exception as e:
            logger.error(f"Error listing manuals: {e}")
            return []
