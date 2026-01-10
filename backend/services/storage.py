"""
S3 storage service for image uploads.
"""
import os
import uuid
from typing import Optional
from io import BytesIO

import boto3
from botocore. exceptions import ClientError


class S3StorageService: 
    """Handles image uploads to AWS S3."""
    
    def __init__(self):
        self.bucket = os.getenv("AWS_S3_BUCKET")
        if not self.bucket:
            raise ValueError("AWS_S3_BUCKET environment variable not set")
        
        self. s3_client = boto3.client(
            's3',
            aws_access_key_id=os.getenv("AWS_ACCESS_KEY_ID"),
            aws_secret_access_key=os.getenv("AWS_SECRET_ACCESS_KEY"),
            region_name=os.getenv("AWS_REGION", "us-east-1"),
        )
    
    def upload_bytes(
        self,
        data: bytes,
        user_id: str,
        file_extension: str = ".jpg",
        content_type: str = "image/jpeg",
    ) -> str:
        """
        Upload image bytes to S3.
        
        Args:
            data: Image bytes
            user_id: User ID for organizing files
            file_extension: File extension (e.g., '. jpg', '.png')
            content_type: MIME type
            
        Returns:
            Public URL of uploaded file
            
        Raises:
            Exception: If upload fails
        """
        # Generate unique filename
        filename = f"{user_id}/{uuid.uuid4()}{file_extension}"
        
        try: 
            self.s3_client.put_object(
                Bucket=self.bucket,
                Key=filename,
                Body=BytesIO(data),
                ContentType=content_type,
            )
            
            # Return URL
            region = os.getenv("AWS_REGION", "us-east-1")
            return f"https://{self.bucket}.s3.{region}.amazonaws.com/{filename}"
            
        except ClientError as e:
            raise Exception(f"S3 upload failed: {e}")
    
    def delete_by_url(self, url: str) -> None:
        """
        Delete file from S3 by URL.
        
        Args:
            url: Full S3 URL
        """
        try:
            # Extract key from URL (handles both formats)
            if ". s3." in url:
                key = url.split(".amazonaws.com/", 1)[1]
            else:
                key = url. split(f"{self.bucket}.s3.amazonaws.com/", 1)[1]
            
            self.s3_client.delete_object(Bucket=self.bucket, Key=key)
        except Exception as e:
            print(f"S3 delete warning: {e}")