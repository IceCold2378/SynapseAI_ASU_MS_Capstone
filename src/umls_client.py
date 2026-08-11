import requests
from functools import lru_cache
from typing import Optional, Tuple, List
import os
from dotenv import load_dotenv
from src.ssl_bootstrap import configure_ssl_certificates, get_ssl_cert_path

load_dotenv()
configure_ssl_certificates()

class UMLSClient:
    """
    Client for interacting with the UMLS Terminology Services (UTS) REST API.
    """
    
    BASE_URL = "https://uts-ws.nlm.nih.gov/rest"

    def __init__(self, api_key: Optional[str] = None, version: str = 'current'):
        self.api_key = api_key or os.getenv("UMLS_API_KEY")
        if not self.api_key:
            raise ValueError("UMLS API key is required. Provide it in __init__ or set UMLS_API_KEY in .env")
        self.version = version

    @lru_cache(maxsize=128)
    def get_cui(self, term: str) -> Optional[Tuple[str, str]]:
        """
        Search for a term and return its CUI and name.
        Uses SNOMEDCT_US as the vocabulary.
        """
        endpoint = f"{self.BASE_URL}/search/{self.version}"
        params = {
            'apiKey': self.api_key,
            'string': term,
            'sabs': 'SNOMEDCT_US',
            'returnIdType': 'concept'
        }
        
        try:
            response = requests.get(endpoint, params=params, verify=get_ssl_cert_path() or True)
            response.raise_for_status()
            data = response.json()
            
            results = data.get('result', {}).get('results', [])
            if results:
                first_result = results[0]
                return first_result.get('ui'), first_result.get('name')
        except Exception as e:
            print(f"Error fetching CUI for '{term}': {e}")
            
        return None

    @lru_cache(maxsize=256)
    def get_synonyms(self, cui: str) -> List[str]:
        """
        Get atom synonym terms for a given CUI from standard vocabularies.
        """
        endpoint = f"{self.BASE_URL}/content/{self.version}/CUI/{cui}/atoms"
        params = {
            'apiKey': self.api_key,
            'sabs': 'SNOMEDCT_US,MSH,ICD10CM,MTH',
            'pageSize': 25,
        }
        try:
            response = requests.get(endpoint, params=params, verify=get_ssl_cert_path() or True, timeout=6)
            if response.status_code == 200:
                data = response.json()
                results = data.get('result', [])
                synonyms = []
                seen = set()
                for item in results:
                    name = item.get('name')
                    if name and name.lower() not in seen:
                        seen.add(name.lower())
                        synonyms.append(name)
                return synonyms
        except Exception as e:
            print(f"[UMLS Error] Synonyms for '{cui}': {e}")
        return []

    def resolve_concept(self, term: str, known_cui_map: Optional[dict] = None) -> Optional[Tuple[str, str]]:
        """
        Resolve any arbitrary clinical phrase to its standard CUI and canonical name.
        Optionally matches against a known CUI map (e.g. {cui: disease_name}).
        """
        cui_res = self.get_cui(term)
        if not cui_res:
            return None
        cui, umls_name = cui_res
        if known_cui_map and cui in known_cui_map:
            return cui, known_cui_map[cui]
        return cui, umls_name


if __name__ == "__main__":
    client = UMLSClient()
    term = "Diabetes"
    print(f"Searching for term: {term}")
    result = client.get_cui(term)
    if result:
        cui, name = result
        print(f"Found: CUI={cui}, Name={name}")
        synonyms = client.get_synonyms(cui)
        print(f"Synonyms: {synonyms[:5]}")
    else:
        print("No results found.")
