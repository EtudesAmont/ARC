from dotenv import load_dotenv
import os
import time
from typing import Dict, Any, Optional, Union
from datetime import datetime
from pathlib import Path

from unstract.llmwhisperer import LLMWhispererClientV2
from unstract.llmwhisperer.client_v2 import LLMWhispererClientException

load_dotenv()


class WhispererAPI:
    """
    A normalized API wrapper for the LLMWhisperer service.
    Provides methods to extract text from PDFs and other documents.
    """

    def __init__(self, poll_interval: int = 5):
        """
        Initialize the WhispererAPI with the LLMWhisperer client.
        
        Args:
            poll_interval: Time in seconds between status checks when waiting for results
        """
        self.client = LLMWhispererClientV2()
        self.poll_interval = poll_interval
        self._last_whisper_hash = None
    
    def submit_document(self, file_path: str, output_mode: str = "layout_preserving") -> Dict[str, Any]:
        """
        Submit a document for extraction to the LLMWhisperer service.
        
        Args:
            file_path: Path to the document file (PDF, etc.)
            output_mode: The output mode for extraction (default: layout_preserving)
            
        Returns:
            Dict containing response with whisper_hash and status_code
            
        Raises:
            LLMWhispererClientException: If the submission fails
        """
        try:
            result = self.client.whisper(
                file_path=file_path,
                output_mode=output_mode
            )
            self._last_whisper_hash = result.get("whisper_hash")
            return result
        except LLMWhispererClientException as e:
            raise e
    
    def get_status(self, whisper_hash: Optional[str] = None) -> Dict[str, Any]:
        """
        Check the status of a document extraction process.
        
        Args:
            whisper_hash: The hash identifier of the submitted document.
                         If None, uses the last submitted hash.
                         
        Returns:
            Dict containing status information
            
        Raises:
            ValueError: If no whisper_hash is provided and no previous submission exists
            LLMWhispererClientException: If the status check fails
        """
        whisper_hash = whisper_hash or self._last_whisper_hash
        if not whisper_hash:
            raise ValueError("No whisper_hash provided and no previous submission found")
            
        try:
            return self.client.whisper_status(whisper_hash=whisper_hash)
        except LLMWhispererClientException as e:
            raise e
    
    def retrieve_result(self, whisper_hash: Optional[str] = None) -> Dict[str, Any]:
        """
        Retrieve the extraction result for a processed document.
        
        Args:
            whisper_hash: The hash identifier of the submitted document.
                         If None, uses the last submitted hash.
                         
        Returns:
            Dict containing the extracted data
            
        Raises:
            ValueError: If no whisper_hash is provided and no previous submission exists
            LLMWhispererClientException: If the retrieval fails
        """
        whisper_hash = whisper_hash or self._last_whisper_hash
        if not whisper_hash:
            raise ValueError("No whisper_hash provided and no previous submission found")
            
        try:
            return self.client.whisper_retrieve(whisper_hash=whisper_hash)
        except LLMWhispererClientException as e:
            raise e
    
    def save_as_markdown(self, content: str, filename: Optional[str] = None, 
                         directory: str = None) -> str:
        """
        Save extraction results as a Markdown file in the specified directory.
        
        Args:
            content: The text content to save as Markdown
            filename: Optional custom filename (without extension)
                     If None, a timestamped filename will be generated
            directory: Target directory to save the file (default: /opt/repo/ARC/app/backend/data/raw)
            
        Returns:
            Path to the saved Markdown file
            
        Raises:
            IOError: If the file cannot be written
        """
        # Ensure the target directory exists
        Path(directory).mkdir(parents=True, exist_ok=True)
        
        # Generate filename if not provided
        if not filename:
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            filename = f'extraction_{timestamp}'
        
        # Ensure filename has .md extension
        if not filename.endswith('.md'):
            filename = f'{filename}.md'
        
        # Create full file path
        file_path = Path(directory) / filename
        
        # Write content to file
        try:
            with open(file_path, 'w', encoding='utf-8') as f:
                f.write(content)
            return str(file_path)
        except Exception as e:
            raise IOError(f"Failed to save Markdown file: {e}")
            
    def retrieve_and_save_as_markdown(self, whisper_hash: Optional[str] = None, 
                                      filename: Optional[str] = None,
                                      directory: str = '/opt/repo/ARC/app/backend/data/raw') -> Dict[str, str]:
        """
        Retrieve extraction results and save them directly as Markdown.
        
        Args:
            whisper_hash: The hash identifier of the submitted document.
                          If None, uses the last submitted hash.
            filename: Optional custom filename (without extension)
                      If None, a timestamped filename will be generated
            directory: Target directory to save the file
            
        Returns:
            Dict containing:
                - 'path': Path to the saved Markdown file
                - 'content': The extracted text content
            
        Raises:
            ValueError: If no whisper_hash is provided and no previous submission exists
            IOError: If the file cannot be written
            LLMWhispererClientException: If the retrieval fails
        """
        # Retrieve the extraction result
        result = self.retrieve_result(whisper_hash)
        
        # Extract the content from the result
        if 'text_content' in result:
            content = result['text_content']
        elif 'content' in result:
            content = result['content']
        else:
            raise ValueError("Extraction result does not contain text content")
        
        # Save as Markdown
        file_path = self.save_as_markdown(content, filename, directory)
        
        return {
            'path': file_path,
            'content': content
        }
    
    def extract_document(self, file_path: str, output_mode: str = "layout_preserving", 
                       verbose: bool = False) -> Union[str, Dict[str, Any]]:
        """
        Complete end-to-end document extraction process.
        Submits document, polls for completion, and returns the extracted text.
        
        Args:
            file_path: Path to the document file (PDF, etc.)
            output_mode: The output mode for extraction
            verbose: If True, prints status updates during processing
            
        Returns:
            By default, returns the extracted text as a string.
            If extraction fails, returns an error message.
            
        Raises:
            LLMWhispererClientException: If any step of the process fails
        """
        try:
            # Submit the document
            result = self.submit_document(file_path, output_mode)
            whisper_hash = result["whisper_hash"]
            
            if verbose and result["status_code"] == 202:
                print("Whisper request accepted.")
                print(f"Whisper hash: {whisper_hash}")
            
            # Poll for completion
            while True:
                if verbose:
                    print("Polling for whisper status...")
                    
                status = self.get_status(whisper_hash)
                status_value = status["status"]
                
                if verbose:
                    print(f"STATUS: {status_value}")
                    
                if status_value in ["delivered", "unknown"]:
                    break
                elif status_value == "processed":
                    if verbose:
                        print("Retrieving extraction result...")
                    extraction_data = self.retrieve_result(whisper_hash)
                    return extraction_data['extraction']["result_text"]
                
                # Wait before polling again
                time.sleep(self.poll_interval)
                
            return {"error": f"Extraction ended with status: {status_value}"}
            
        except LLMWhispererClientException as e:
            if verbose:
                print(f"Error during extraction: {e}")
            return {"error": str(e)}


def get_extraction_result(pdf_path: str = 'test.pdf') -> str:
    """
    Legacy function for backward compatibility.
    Uses the new WhispererAPI class to extract text from a PDF.
    
    Args:
        pdf_path: Path to the PDF file
        
    Returns:
        Extracted text from the PDF, or error message if extraction fails
    """
    api = WhispererAPI()
    result = api.extract_document(pdf_path, verbose=True)
    
    if isinstance(result, dict) and "error" in result:
        return f"Extraction failed: {result['error']}"
    
    return result

if __name__ == "__main__":
    # Simple one-line usage (same as before)
    text = get_extraction_result("my_document.pdf")

    # Initialize the API
    api = WhispererAPI()

    # Method 1: Extract a document and save as Markdown in two steps
    result = api.extract_document('path/to/document.pdf')
    markdown_path = api.save_as_markdown(result, filename='my_extraction')

    # Method 2: Retrieve and save an existing extraction in one step
    result = api.retrieve_and_save_as_markdown(
        whisper_hash='previously_generated_hash',
        filename='retrieved_extraction'
    )
    print(f"File saved at: {result['path']}")