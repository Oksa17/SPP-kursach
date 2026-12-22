from abc import ABC, abstractmethod
import requests

class BaseParser(ABC):
    def __init__(self, university_name: str, city: str, url: str):
      self.university_name = university_name
      self.city = city
      self.url = url
      self.headers = {
          "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"
      }  
      
      def fetch_content(self) -> bytes:
          response = requests.get(self.url, headers=self.headers, timeout=15)
          response.raise_for_status()
          return response.content
      
      @abstractmethod
      def parse(self) -> list[dict]:
          pass