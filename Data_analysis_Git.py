import requests
import os # Importar para acessar variáveis de ambiente
import pandas as pd
from collections import Counter

# --- API e Tratamento de Erros (COM TOKEN) ---

class GitHubService:
    """Encapsula a comunicação com a API do GitHub e o tratamento de erros."""
    
    def __init__(self, username, token=None):
        self.username = username
        self.base_url = "https://api.github.com/users"
        self.headers = {}
        
        # Configuração do cabeçalho de Autorização
        if token:
            self.headers['Authorization'] = f"token {token}"
            print("Token de Acesso configurado.")
        else:
            print("Aviso: Nenhuma autenticação (token) configurada. O limite de taxa (rate limit) é de 60 requisições/hora.")

    def _make_request(self, url):
        """Método privado para lidar com a requisição e o status code."""
        try:
            # O header configurado é passado para a requisição
            response = requests.get(url, headers=self.headers)
            response.raise_for_status() # Lança exceção para status codes 4xx/5xx
            return response.json()
        except requests.exceptions.HTTPError as e:
            if response.status_code == 404:
                raise ValueError(f"Erro: Usuário ou recurso não encontrado ({self.username}).")
            if response.status_code == 403:
                # Agora o 403 pode indicar que o token está expirado ou Rate Limit foi atingido
                rate_limit_reset = response.headers.get('X-RateLimit-Reset')
                raise ConnectionError(f"Erro: Limite de taxa da API atingido (Status 403). Reset em: {rate_limit_reset}")
            raise ConnectionError(f"Erro HTTP inesperado: {e}")
        except requests.exceptions.RequestException as e:
            raise ConnectionError(f"Erro de conexão: {e}")

    def get_user_data(self):
        """Busca dados básicos do perfil."""
        url = f"{self.base_url}/{self.username}"
        return self._make_request(url)
    
    def get_user_repos(self):
        """Busca todos os repositórios do usuário (sem paginação)."""
        # 'per_page' para 100
        url = f"{self.base_url}/{self.username}/repos?per_page=100" 
        return self._make_request(url)

# --- Algoritmo de Análise ---

class GitHubAnalyzer:
    """Implementa o algoritmo de análise GCS."""
    
    def __init__(self, username, token=None):
        # O token é passado para o Service
        self.service = GitHubService(username, token=token)
        self.user_data = None
        self.repos_data = None

    def calculate_gcs(self):
        """Calcula o GitHub Contributor Score (GCS)."""
        self.user_data = self.service.get_user_data()
        self.repos_data = self.service.get_user_repos()

        # 1. Componente de Impacto e Popularidade
        total_stars = sum(repo['stargazers_count'] for repo in self.repos_data)
        total_forks = sum(1 for repo in self.repos_data if repo['fork'])
        followers = self.user_data.get('followers', 0)
        
        c_impacto = (total_stars * 0.5) + (total_forks * 0.3) + (followers * 0.2)
        
        # 2. Componente de Profundidade de Conhecimento
        languages = [repo['language'] for repo in self.repos_data if repo['language']]
        unique_languages = len(set(languages))
        
        total_size_bytes = sum(repo['size'] for repo in self.repos_data) * 1024
        
        c_profundidade = (unique_languages * 5) + (total_size_bytes / 1_000_000)

        # 3. Componente de Atividade 
        owned_repos = len([repo for repo in self.repos_data if not repo['fork']])
        c_atividade = owned_repos * 10
        
        # GCS Final: Média ponderada dos componentes
        gcs_score = c_impacto + c_profundidade + c_atividade

        return {
            "GCS_Score": round(gcs_score, 2),
            "Impacto": round(c_impacto, 2),
            "Profundidade": round(c_profundidade, 2),
            "Atividade": round(c_atividade, 2),
            "Linguagem Mais Usada": Counter(languages).most_common(1)[0][0] if languages else "N/A"
        }


# --- Uso Prático---

# Carrega o token da variável de ambiente. Se não encontrar, será 'None'.
GITHUB_PAT = os.environ.get('GITHUB_TOKEN')

try:
    # O token é passado para o construtor do Analyzer
    analyzer = GitHubAnalyzer("Lukiamlucky", token=GITHUB_PAT) 
    analysis_results = analyzer.calculate_gcs()
    
    print("\n##  Relatório GCS ")
    print(f"Usuário: {analyzer.service.username}")
    print("-" * 30)
    for key, value in analysis_results.items():
        print(f"| {key.ljust(25)} | {value}")
    
except (ValueError, ConnectionError) as e:
    print(f"\nErro de Análise: {e}")
