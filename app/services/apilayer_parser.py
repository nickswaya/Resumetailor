import httpx
import logging
from typing import Dict

from app.core.config import settings

logger = logging.getLogger(__name__)

class APILayerParsingError(Exception):
    """Custom exception for APILayer API errors"""
    pass

class APILayerParser:
    """
    Client for the APILayer Resume Parser API.
    """
    BASE_URL = "https://api.apilayer.com/resume_parser/upload"

    def __init__(self):
        if not settings.API_LAYER_KEY:
            raise ValueError("API_LAYER_KEY is not set in the environment.")
        self.api_key = settings.API_LAYER_KEY

    async def parse_resume(self, file_content: bytes) -> Dict:
        """
        Parses a resume by uploading its content to the APILayer API.

        Args:
            file_content: The binary content of the resume file.

        Returns:
            A dictionary containing the parsed resume data.
            
        Raises:
            APILayerParsingError: If the API call fails.
        """
        headers = {
            "Content-Type": "application/octet-stream",
            "apikey": self.api_key
        }

        async with httpx.AsyncClient() as client:
            try:
                response = await client.post(
                    self.BASE_URL,
                    headers=headers,
                    content=file_content,
                    timeout=60.0 # 60-second timeout
                )

                response.raise_for_status()  # Raise an exception for bad status codes (4xx or 5xx)

                return response.json()

            except httpx.HTTPStatusError as e:
                logger.error(f"APILayer API request failed with status {e.response.status_code}: {e.response.text}")
                raise APILayerParsingError(f"API Error: {e.response.status_code} - {e.response.text}")
            except httpx.RequestError as e:
                logger.error(f"An error occurred while requesting from APILayer API: {e}")
                raise APILayerParsingError(f"Request Error: {e}")
            except Exception as e:
                logger.error(f"An unexpected error occurred: {e}")
                raise APILayerParsingError(f"An unexpected error occurred: {e}")
