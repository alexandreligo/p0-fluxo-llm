# Imagem leve para manter o arquivo .tar bem abaixo do limite de 1024 MB do Devel LLM Portal
FROM python:3.12-slim

WORKDIR /app

# Instala primeiro as dependências para aproveitar o cache do Docker
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copia apenas o código e os testes (nunca copie o .env real para dentro da imagem!)
COPY src/ ./src/
COPY tests/ ./tests/

# Executa os testes unitários durante o build para garantir integridade básica
RUN python3 -m unittest discover -s tests -v

# Flag -u garante que os logs e a saída do script apareçam imediatamente na aba Logs do Devel
CMD ["python3", "-u", "src/main.py"]
