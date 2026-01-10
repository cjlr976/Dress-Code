"""
AWS S3 storage service for image uploads.
"""
import os
import uuid
from typing import Optional
from urllib.parse import urlparse

import boto3
from botocore. exceptions import ClientError, BotoCoreError
from botocore.config import Config


class StorageError(Exception):
    """Base exception for storage operations."""
    pass


class S3StorageService:
    """
    Service for uploading and managing images in AWS S3.
    
    Environment variables required:
    - AWS_ACCESS_KEY_ID
    - AWS_SECRET_ACCESS_KEY
    - AWS_S3_BUCKET
    - AWS_REGION (optional, defaults to us-east-1)
    - AWS_S3_ENDPOINT_URL (optional, for localstack/minio)
    """
    
    def __init__(self):
        self.bucket_name = os.getenv("AWS_S3_BUCKET")
        if not self.bucket_name:
            raise StorageError("AWS_S3_BUCKET environment variable not set")
        
        region = os.getenv("AWS_REGION", "us-east-1")
        endpoint_url = os.getenv("AWS_S3_ENDPOINT_URL")  # For local testing
        
        # Configure S3 client with retry logic
        config = Config(
            region_name=region,
            retries={
                'max_attempts': 3,
                'mode': 'adaptive'
            },
            signature_version='s3v4',
        )
        
        self.s3_client = boto3.client(
            's3',
            config=config,
            endpoint_url=endpoint_url,
        )
        
        # Use CloudFront CDN URL if available, otherwise S3 direct
        self.cdn_base_url = os.getenv("AWS_CLOUDFRONT_URL")
        if not self.cdn_base_url:
            if endpoint_url:
                self.cdn_base_url = f"{endpoint_url}/{self.bucket_name}"
            else:
                self.cdn_base_url = f"https://{self.bucket_name}.s3.{region}.amazonaws.com"
    
    def _generate_key(self, user_id: str, file_extension: str) -> str:
        """
        Generate unique S3 object key with user partitioning.
        
        Format: users/{user_id}/{uuid}{extension}
        """
        file_uuid = str(uuid.uuid4())
        return f"users/{user_id}/{file_uuid}{file_extension}"
    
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
            data: Image bytes to upload
            user_id: User ID for organizing files
            file_extension: File extension (e.g., '. jpg', '.png')
            content_type:  MIME type of the file
            
        Returns:
            Public URL of uploaded file
            
        Raises:
            StorageError: If upload fails
        """
        key = self._generate_key(user_id, file_extension)
        
        try:
            self.s3_client.put_object(
                Bucket=self.bucket_name,
                Key=key,
                Body=data,
                ContentType=content_type,
                CacheControl='max-age=31536000',  # Cache for 1 year
                Metadata={
                    'user-id': user_id,
                },
            )
            
            return f"{self.cdn_base_url}/{key}"
            
        except (ClientError, BotoCoreError) as e:
            raise StorageError(f"Failed to upload to S3: {str(e)}")
    
    def delete_by_url(self, url: str) -> None:
        """
        Delete file from S3 given its URL.
        
        Args:
            url: Full URL of the file to delete
            
        Raises:
            StorageError: If deletion fails
        """
        try:
            # Extract key from URL
            parsed = urlparse(url)
            key = parsed.path.lstrip('/')
            
            # Remove bucket name if present in path
            if key.startswith(f"{self.bucket_name}/"):
                key = key[len(self.bucket_name) + 1:]
            
            self.s3_client.delete_object(
                Bucket=self.bucket_name,
                Key=key,
            )
            
        except (ClientError, BotoCoreError) as e:
            raise StorageError(f"Failed to delete from S3: {str(e)}")
    
    def delete_by_key(self, key: str) -> None:
        """
        Delete file from S3 by object key.
        
        Args:
            key: S3 object key
            
        Raises:
            StorageError: If deletion fails
        """
        try:
            self.s3_client.delete_object(
                Bucket=self.bucket_name,
                Key=key,
            )
        except (ClientError, BotoCoreError) as e:
            raise StorageError(f"Failed to delete from S3: {str(e)}")
    
    def generate_presigned_url(
        self,
        key: str,
        expiration:  int = 3600,
    ) -> str:
        """
        Generate presigned URL for private file access.
        
        Args:
            key: S3 object key
            expiration: URL validity in seconds (default 1 hour)
            
        Returns:
            Presigned URL
            
        Raises:
            StorageError: If generation fails
        """
        try: 
            url = self.s3_client. generate_presigned_url(
                'get_object',
                Params={
                    'Bucket': self.bucket_name,
                    'Key': key,
                },
                ExpiresIn=expiration,
            )
            return url
        except (ClientError, BotoCoreError) as e:
            raise StorageError(f"Failed to generate presigned URL: {str(e)}")
```