# XTB Portfolio Tracker — obraz produkcyjny (Streamlit)
FROM python:3.12-slim

# Nie buforuj stdout/stderr (czytelne logi w Dockge) i nie trzymaj cache pip
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    # Katalog na pliki danych użytkownika (JSON) — montowany jako wolumen
    XTB_DATA_DIR=/data

WORKDIR /app

# Zależności osobno, żeby korzystać z cache warstw przy zmianie kodu
COPY requirements.txt ./
RUN pip install -r requirements.txt

# Kod aplikacji (to, co odfiltruje .dockerignore)
COPY . .

# Trwały katalog na pliki JSON (watchlista, preferencje, snapshoty, podatki...)
RUN mkdir -p /data
VOLUME ["/data"]

EXPOSE 8501

# Healthcheck korzysta z wbudowanego endpointu Streamlita (bez curl w obrazie slim)
HEALTHCHECK --interval=30s --timeout=5s --start-period=40s --retries=3 \
    CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://localhost:8501/_stcore/health', timeout=4).status==200 else 1)"

CMD ["streamlit", "run", "main.py", \
     "--server.port=8501", \
     "--server.address=0.0.0.0", \
     "--server.headless=true", \
     "--browser.gatherUsageStats=false"]
